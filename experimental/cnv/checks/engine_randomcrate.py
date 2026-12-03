"""Compare the stock all-zero RandomCrate with only MoneyCrateChance set to 100.

Predict that both clicked crates disappear and the scripted walkers leave
their controls standing. The SDK describes a unit-crate fallback at zero;
we predict zero credits there and a one-time owner payment in the money arm.
"""
from parts import Script
from checks import engine_healcrate as crates
from checks.engine_objectbatch import clone


STOCK = 'RandomCrate'
MONEY = 'CNVXRandomMoney'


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


MISSION = {'engine_randomcrate': mission, 'engine_randomcrate_money': lambda: mission(True)}
CHECKS = {build: {'a': check} for build in MISSION}
