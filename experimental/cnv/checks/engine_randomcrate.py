"""Compare the stock all-zero RandomCrate with only MoneyCrateChance set to 100.

Predict that both clicked crates disappear and the scripted walkers leave
their controls standing. The SDK describes a unit-crate fallback at zero;
we predict zero credits there and a one-time owner payment in the money arm.
"""
from parts import Script, counted, kindof, square
from checks import engine_healcrate as crates
from checks.engine_objectbatch import clone


STOCK = 'RandomCrate'
MONEY = 'CNVXRandomMoney'
JAVELIN = 'AlliedAntiVehicleInfantry'
# Reward checks vary the collector's template or the human player's faction.
SCENES = {'r': (crates.MAN, None), 'j': (JAVELIN, None), 's': (JAVELIN, 'Soviet')}
SOVIET_REWARDS = ((32, 'SovietAntiInfantryInfantry'), (64, 'SovietAntiVehicleInfantry'))


def mission(money=False):
    m = crates.pickup_mission('CampRandMoney' if money else 'CampRandCrate', MONEY if money else STOCK)
    if money:
        crate = clone('Neutral/Crates/RandomCrate.xml', STOCK, MONEY)
        crate.xml = crate.xml.replace('MoneyCrateChance="0.0"', 'MoneyCrateChance="100.0"', 1)
        m.units.append(crate)
    return m


def check(m):
    t = crates.pickup(m)
    for side, label, counter in [('p1', '玩家资金', 'CashOwn'), ('s2', '对手资金', 'CashOther')]:
        t.counters.append((counter, label))
        t.scripts.append(Script(f'Test - {counter}', [],
                                [('SET_PLAYER_MONEY_TO_COUNTER', m.player(side), counter)], once=False))
    t.expect.append(('对手资金', 0, '==', 0))
    crates.pickup_view(m, t)
    return t


def reward(m, variant):
    """Count and identify the extra infantry beside the right-click collector."""
    collector, faction = SCENES[variant]
    if faction:
        m.sides['p1'] = {'playerFaction': f'PlayerTemplate:{faction}'}
    unit = m.role('switch man')
    m.find(unit.name).template = unit.template = collector
    t = crates.pickup(m)
    pickup, control = 'X crate pickup', 'X crate control'
    for area, lane in ((pickup, 'switch'), (control, 'low')):
        t.areas[area] = square(*m.site(lane + ' gun'), 160)
    infantry = kindof('INFANTRY')
    counted('X Crate Infantry', '拾取步兵', t, area=pickup, kind=infantry, most=4)
    peacekeepers_needed = 2 if collector == crates.MAN else 1
    owners = [(bit, ('PLAYER_HAS_COMPARISON_UNIT_TYPE_IN_TRIGGER_AREA', player, 3, minimum, crates.MAN, pickup))
              for bit, player, minimum in ((1, m.player('p1'), peacekeepers_needed), (2, m.player('s2'), 1),
                                           (4, '<All Players>', peacekeepers_needed))]
    owners.append((8, ('PLAYER_HAS_COMPARISON_UNIT_KIND_IN_TRIGGER_AREA', m.player('p1'), 3, 2, infantry, control)))
    if collector == JAVELIN:
        owners.append((16, ('PLAYER_HAS_COMPARISON_UNIT_TYPE_IN_TRIGGER_AREA', m.player('p1'), 3, 2, JAVELIN, pickup)))
    if faction == 'Soviet':
        m.spawns.update(template for _, template in SOVIET_REWARDS)
        owners.extend((bit, ('PLAYER_HAS_COMPARISON_UNIT_TYPE_IN_TRIGGER_AREA', m.player('p1'), 3, 1, template, pickup))
                      for bit, template in SOVIET_REWARDS)
    crates.s8.total(t, 'X Crate Reward', '奖励位', owners)
    stock = m.role('switch cash').template == STOCK
    t.expect.append(('拾取步兵', 0, 'ever==', 2 if stock else 1))
    if collector == crates.MAN:
        t.expect.append(('奖励位', 0, 'ever==', 5 if stock else 0))
    crates.pickup_view(m, t)
    return t


MISSION = {'engine_randomcrate': mission, 'engine_randomcrate_money': lambda: mission(True)}
CHECKS = {build: {'a': check, **{v: (lambda m, v=v: reward(m, v)) for v in SCENES
                                 if v == 'r' or build == 'engine_randomcrate'}}
          for build in MISSION}
