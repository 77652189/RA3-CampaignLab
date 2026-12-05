"""SqueezeFlingUpdate vehicle gathering (X141/X172, engine_squeezefling readings).

INFERRED: one delayed move to the centre represents the settled observation.
The centre-distance boundary, moving targets and intermediate motion are gaps,
as are the infantry kill, other target classes, fling and stock effect lifetime.
"""
import math

from engine.kernel import factory, interfaces, module
from engine.ports import templates


class GatherData(module.ModuleData):
    def __init__(self, radius, excluded_kinds, excluded_status):
        self.radius = radius
        self.excluded_kinds = excluded_kinds
        self.excluded_status = excluded_status

    @classmethod
    def parse(cls, head, inner):
        filt, children = next(templates.blocks(inner, 'Filter'), ('', ''))
        radius = templates.num(templates.attr(head, 'EffectDistance'))
        if children.strip() or templates.attr(filt, 'Rule') != 'ANY' or 'VEHICLE' not in templates.words(filt, 'Include'):
            radius = 0
        return cls(radius, templates.words(filt, 'Exclude'), templates.words(filt, 'StatusBitFlagsExclude'))


@factory.module('SqueezeFlingUpdate')
class Gather(module.Module, interfaces.Update):
    DATA = GatherData
    PHASE = 'seq'
    STATE = ('waiting',)
    waiting = False

    def update(self, frame):
        host, data = self.thing, self.data
        if not host.alive or data.radius <= 0:
            return interfaces.SLEEP
        if not self.waiting:
            self.waiting = True
            return 60  # INFERRED: settled approximation at four seconds, using the 15 Hz logic clock.
        for target in self.world.living():
            if target is not host and target.surface == 'ground' and 'VEHICLE' in target.kinds and (
                    not data.excluded_kinds & target.kinds and
                    not data.excluded_status & module.status_now(target) and
                    math.hypot(target.x - host.x, target.y - host.y) <= data.radius):
                target.x, target.y = host.x, host.y
        self.world.gap('SqueezeFlingUpdate', host.template, '仅近似地面车辆入中心，未模拟轨迹、抛出和步兵击杀')
        return interfaces.SLEEP
