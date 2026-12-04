"""Crate effects on a human player's pickup: heal (engine_healcrate_r b), attribute modifier
(engine_secretfile_e b, hung by the order layer), cash (engine_moneycrate_e a and engine_salvagecrate_e a),
veterancy (engine_vetcrate_e a) and a unit reward (engine_unitcrate_fill a).

ObjectFilter selects recipients. The bench backs fully healing nearby units of the collector's owner and
excluding a nearby enemy. INFERRED: centre-to-centre healing range, the exact collision shape/timing and
healing allied players' units. Other pickup gates and crate effects, AI collection and custom ObjectFilter rules
remain gaps.
"""
import math

from engine.kernel import factory, interfaces, module
from engine.ports import templates


class HealCrateData(module.ModuleData):
    def __init__(self, radius, include, exclude):
        self.radius, self.include, self.exclude = radius, include, exclude

    @classmethod
    def parse(cls, head, inner):
        f = templates.child(inner, 'ObjectFilter')
        return cls(templates.num(templates.attr(head, 'Range')),
                   templates.words(f, 'Include'), templates.words(f, 'Exclude'))


@factory.module('HealCrateCollide')
class HealCrate(module.Module, interfaces.CrateCollect):
    DATA = HealCrateData

    def collect(self, collector, allied):
        # The active order represents the crate's collector registration.
        if not _collecting(self, collector):
            return False
        self.heal(allied)
        return True

    def heal(self, allied):
        _heal_in_range(self.thing, self.data, self.world.living(), allied)


def _heal_in_range(crate, data, units, eligible):
    for unit in units:
        if ((data.include and not data.include & unit.kinds) or data.exclude & unit.kinds
                or not eligible(unit)
                or math.hypot(crate.x - unit.x, crate.y - unit.y) > data.radius):
            continue
        body = unit.find(interfaces.Body)
        if body is not None:
            body.attempt_healing(math.inf)


def _collecting(crate_module, collector):
    return collector.mode == 'collect_crate' and collector.goal is crate_module.thing


class AttributeCrateData(module.ModuleData):
    def __init__(self, modifier):
        self.modifier = modifier

    @classmethod
    def parse(cls, head, inner):
        return cls(templates.attr(head, 'AttributeModifier'))


@factory.module('AttributeCrateCollide')
class AttributeCrate(module.Module, interfaces.CrateCollect):
    DATA = AttributeCrateData

    def collect(self, collector, allied):
        return _collecting(self, collector)

    def worn(self):
        return self.data.modifier


class MoneyCrateData(module.ModuleData):
    def __init__(self, amount):
        self.amount = amount

    @classmethod
    def parse(cls, head, inner):
        return cls(templates.num(templates.attr(head, 'MoneyProvided')))


@factory.module('MoneyCrateCollide')
class MoneyCrate(module.Module, interfaces.CrateCollect):
    DATA = MoneyCrateData

    def collect(self, collector, allied):
        if not _collecting(self, collector):
            return False
        # INFERRED: a pickup pays directly, bypassing income sharing and the money cap.
        self.world.pay(collector, self.data.amount)
        return True


class SalvageCrateData(MoneyCrateData):
    @classmethod
    def parse(cls, head, inner):
        # Only the retail fixed-resource arm. Other rewards, odds and AI pickup are gaps.
        chance_fields = ('PorterChance', 'BannerChance', 'LevelUpChance')
        fixed = (not inner.strip() and templates.attr(head, 'AllowAIPickup') in ('false', '0')
                 and all(templates.num(templates.attr(head, field), -1) == 0 for field in chance_fields)
                 and templates.num(templates.attr(head, 'ResourceChance')) == 100
                 and templates.num(templates.attr(head, 'MinimumResource')) == 1000
                 and templates.num(templates.attr(head, 'MaximumResource')) == 1000)
        return cls(1000 if fixed else None)


@factory.module('SalvageCrateCollide')
class SalvageCrate(MoneyCrate):
    DATA = SalvageCrateData

    def collect(self, collector, allied):
        if self.data.amount is None:
            self.world.gap('物体模块', 'SalvageCrateCollide/variant', '仅原版固定资金配置已对拍')
            return False
        return super().collect(collector, allied)


class RandomCrateData(MoneyCrateData):
    def __init__(self, amount, heals, veterancy, bomb, shroud, attribute):
        super().__init__(amount)
        self.heals = heals
        self.veterancy = veterancy
        self.bomb = bomb
        self.shroud = shroud
        self.attribute = attribute

    @classmethod
    def parse(cls, head, inner):
        money = templates.num(templates.attr(head, 'MoneyCrateChance', '0'), -1)
        unit = templates.num(templates.attr(head, 'UnitCrateChance', '0'), -1)
        heal = templates.num(templates.attr(head, 'HealCrateChance', '0'), -1)
        vet = templates.num(templates.attr(head, 'VeterancyCrateChance', '0'), -1)
        bomb = templates.num(templates.attr(head, 'BombCrateChance', '0'), -1)
        shroud = templates.num(templates.attr(head, 'ShroudCrateChance', '0'), -1)
        attribute = templates.num(templates.attr(head, 'AttributeCrateChance', '0'), -1)
        fixed = not inner.strip() and templates.attr(head, 'AllowAIPickup', 'false') in ('false', '0')
        supported = fixed and attribute == 0
        odds = money, unit, heal, vet, bomb, shroud
        amount = ({(0, 0): 0, (0, 100): 0, (100, 0): 1000}.get((money, unit))
                  if supported and heal == vet == bomb == shroud == 0 else None)
        return cls(amount, supported and odds == (0, 0, 100, 0, 0, 0),
                   supported and odds == (0, 0, 0, 100, 0, 0), supported and odds == (0, 0, 0, 0, 100, 0),
                   supported and odds == (0, 0, 0, 0, 0, 100), fixed and attribute == 100 and odds == (0,) * 6)


@factory.module('RandomCrateCollide')
class RandomCrate(MoneyCrate):
    DATA = RandomCrateData
    UNIT_COLLECTORS = frozenset(('AlliedAntiInfantryInfantry', 'AlliedAntiVehicleVehicleTech1',
                                 'AlliedAntiVehicleInfantry'))
    # X157/X162: at 70, the same-owner Guardian heals and hostile and mutually allied Guardians stay at half health.
    # INFERRED: the ordinary HealCrate's range and kind filters. Asymmetric relationships remain a gap.
    HEAL = HealCrateData(100, frozenset(('INFANTRY', 'HORDE', 'VEHICLE', 'HUGE_VEHICLE')),
                         frozenset(('AIRCRAFT', 'STRUCTURE')))

    def collect(self, collector, allied):
        if not _collecting(self, collector):
            return False
        if self.data.heals:
            _heal_in_range(self.thing, self.HEAL, self.world.living(), lambda unit: unit.owner == collector.owner)
            return True
        if self.data.veterancy:
            return True
        if self.data.bomb:
            # INFERRED: reuse the SDK BombCrate's weapon at the random crate centre.
            # Spawning the temporary bomb object and its shockwave remain gaps.
            self.world.fire(self.thing, 'BombCrateWarhead')
            return True
        if self.data.shroud:
            # X160: witnesses across the map stayed visible through the final sample.
            # INFERRED: reveal the collector's entire map until the mission ends.
            self.world.reveal_map(collector.owner)
            return True
        if self.data.attribute:
            self.world.gap('物体模块', 'RandomCrateCollide/attribute', '固定属性箱已核对消耗，奖励字段待证')
            return True
        amount = self.data.amount
        if amount is None:
            self.world.gap('物体模块', 'RandomCrateCollide/variant', '混合概率、其他奖励和 AI 拾取未对拍')
            return False
        if amount:
            self.world.pay(collector, amount)
            return True
        # X154–X156: renaming the all-zero SDK crate preserves these three same-owner rewards.
        # INFERRED: other custom templates with the same parsed settings behave likewise.
        if collector.template in self.UNIT_COLLECTORS:
            # INFERRED: spawn at the crate centre in the pickup frame.
            self.world.make(collector, collector.template, self.thing.x, self.thing.y)
        else:
            self.world.gap('物体模块', 'RandomCrateCollide/unit', '其他全零箱拾取者或奖励模板未建模')
        return True

    def promotions(self, collector):
        if self.data.veterancy:
            # X158 measured a nearby same-owner veteran at 40. INFERRED: use the ordinary crate's range and cap.
            yield from _veterancy_recipients(self.thing, collector, self.world.living(), radius=50, cap=9)


class UnitCrateData(module.ModuleData):
    def __init__(self, unit_type, count):
        self.unit_type, self.count = unit_type, count

    @classmethod
    def parse(cls, head, inner):
        return cls(templates.attr(head, 'UnitType'), templates.num(templates.attr(head, 'UnitCount')))


@factory.module('UnitCrateCollide')
class UnitCrate(module.Module, interfaces.CrateCollect):
    DATA = UnitCrateData

    def collect(self, collector, allied):
        if not _collecting(self, collector):
            return False
        if self.data.count != 1:
            self.world.gap('物体模块', 'UnitCrateCollide/variant', '只对拍了 UnitCount=1 的单位箱')
            return False
        if self.data.unit_type:
            # INFERRED: exact placement at the crate centre and use of other reward templates.
            self.world.make(collector, self.data.unit_type, self.thing.x, self.thing.y)
        return True


class VeterancyCrateData(module.ModuleData):
    def __init__(self, radius, cap, special):
        self.radius, self.cap, self.special = radius, cap, special

    @classmethod
    def parse(cls, head, inner):
        return cls(templates.num(templates.attr(head, 'RangeOfEffect')),
                   int(templates.num(templates.attr(head, 'AffectsUpToLevel'))),
                   any(templates.attr(head, field) in ('true', '1') for field in ('AddsOwnerVeterancy', 'IsPilot')))


@factory.module('VeterancyCrateCollide')
class VeterancyCrate(module.Module, interfaces.CrateCollect):
    DATA = VeterancyCrateData

    def collect(self, collector, allied):
        if not _collecting(self, collector):
            return False
        if self.data.special or self.data.cap <= 0:
            self.world.gap('物体模块', 'VeterancyCrateCollide/variant', '全局、驾驶员或默认等级上限未对拍')
            return False
        return True

    def promotions(self, collector):
        return _veterancy_recipients(self.thing, collector, self.world.living(), self.data.radius, self.data.cap)


def _veterancy_recipients(crate, collector, units, radius, cap):
    yield collector, cap
    # INFERRED: same owner only, centre-to-centre from the crate; other owners and the exact boundary are gaps.
    for unit in units:
        if (unit is not collector and unit.owner == collector.owner
                and math.hypot(unit.x - crate.x, unit.y - crate.y) <= radius):
            yield unit, cap
