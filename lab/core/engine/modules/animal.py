"""AnimalAIUpdate (A587, bench engine_animal_e w): a civilian's idle wander. Every WanderUpdateTimer, while it stands
with no way of its own, WanderPercentage times in a hundred it walks MinDistance..MaxDistance in a direction of its
own, in a straight line at its speed (the bench: of three retail CivilianFemale01, the two with the module out of a
half-side 8 square at f84 and f162 and never back, the one without it never). INFERRED: the draws are a stream of its
own (the game's random stream is not followed), no route, Radius unread. Its flee (FleeRadius ...) is not modelled:
six benches (E192, A546) scared none."""
import math
import random

from engine.kernel import factory, interfaces, module
from engine.ports import templates

FPS = 15


class AnimalData(module.ModuleData):
    def __init__(self, every=15, percent=0.0, near=0.0, far=0.0):
        self.every, self.percent, self.near, self.far = every, percent, near, far

    @classmethod
    def parse(cls, head, inner):
        a = lambda k: templates.num(templates.attr(head, k), 0.0)      # noqa: E731
        return cls(max(1, round(templates.secs(templates.attr(head, 'WanderUpdateTimer') or '1s') * FPS)),
                   a('WanderPercentage'), a('MinDistance'), a('MaxDistance'))


@factory.module('AnimalAIUpdate')
class Animal(module.Module, interfaces.Update):
    """In the frame order's frame_movers cell: a draw every `every` frames, a frame's step while it wanders."""
    DATA = AnimalData
    PHASE = 'frame_movers'
    STATE = ('goal',)
    ALIGN = {'wander': 'a civilian (AnimalAIUpdate) standing idle walks off MinDistance..MaxDistance in a straight line '
                       'WanderPercentage times in a hundred every WanderUpdateTimer (bench A587 engine_animal_e w: out '
                       'of an 8 square at f84 / f162; its own random draws, no route)'}
    goal = None         # (x, y) it is walking to

    def update(self, frame):
        b, d = self.thing, self.data
        if not b.alive:
            return interfaces.SLEEP
        if self.goal:
            dx, dy = self.goal[0] - b.x, self.goal[1] - b.y
            far, step = math.hypot(dx, dy), b.speed / FPS
            if far > step > 0 and not (b.path or b.dest):
                b.x, b.y = b.x + dx / far * step, b.y + dy / far * step
                return 1
            if far <= step:
                b.x, b.y = self.goal
            self.goal = None
        elif not (b.path or b.dest):
            draw = random.Random(f'wander {b.serial} {frame}')
            if draw.random() * 100 < d.percent:
                self.world.used.add('wander')
                turn, far = draw.random() * 2 * math.pi, d.near + draw.random() * (d.far - d.near)
                self.goal = (b.x + math.cos(turn) * far, b.y + math.sin(turn) * far)
                return 1
        return d.every
