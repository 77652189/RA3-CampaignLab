"""CaptureAndGiveUpgradeBehavior's capture state and production upgrade tiers."""
from engine.kernel import factory, interfaces, module
from engine.ports import templates


class CaptureVeterancyData(module.ModuleData):
    def __init__(self, tiers):
        self.tiers = tiers

    @classmethod
    def parse(cls, head, inner):
        tiers = {}
        for rule, _ in templates.blocks(inner, 'UpgradeMap'):
            amount = templates.num(templates.attr(rule, 'OwnershipAmount'))
            tiers.setdefault(amount, templates.attr(rule, 'ProvidedUpgrade'))
        return cls(tuple(tiers.items()))


@factory.module('CaptureAndGiveUpgradeBehavior')
class CaptureVeterancy(module.Module, interfaces.CaptureVeterancy):
    DATA = CaptureVeterancyData
    STATE = ('active',)
    RECORDED = ()
    active = False

    def activate(self):
        self.active = True

    def active_tiers(self):
        return self.data.tiers if self.active else None
