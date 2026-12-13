"""Compare the empty retail UnitCrate with UnitType set to an Allied Engineer.

Predict that a right-click on the filled crate consumes it and gives one
engineer to the collector's player. Script movement through the other crate
should leave it standing. The empty crate is the control for the unit reward.
"""
from modkit.parts import square
from checks import engine_healcrate as crates
from checks.engine_objectbatch import clone


STOCK = 'UnitCrate'
FILLED = 'CNVXUnitCrate'
REWARD = 'AlliedEngineer'


def mission(filled=False):
    m = crates.pickup_mission('CampUnitFilled' if filled else 'CampUnitCrate', FILLED if filled else STOCK)
    m.spawns.add(REWARD)
    if filled:
        crate = clone('Neutral/Crates/UnitCrate.xml', STOCK, FILLED)
        crate.xml = crate.xml.replace('UnitType=""', f'UnitType="{REWARD}"', 1)
        m.units.append(crate)
    return m


def check(m):
    t = crates.pickup(m)
    owners = []
    players = (m.player('p1'), m.player('s2'), '<All Players>')
    for lane_bit, lane in enumerate(('switch', 'low')):
        area = lane + ' reward area'
        t.areas[area] = square(*m.site(lane + ' gun'), 100)
        for owner_bit, player in enumerate(players):
            owners.append((1 << (3 * lane_bit + owner_bit),
                           ('PLAYER_HAS_COMPARISON_UNIT_TYPE_IN_TRIGGER_AREA', player, 3, 1, REWARD, area)))
    crates.s8.total(t, 'X Reward', '新单位归属', owners)
    t.expect = [('箱位', 0, 'ever==', 3), ('过点', 0, 'ever==', 1)]
    crates.pickup_view(m, t)
    return t


MISSION = {'engine_unitcrate': mission, 'engine_unitcrate_fill': lambda: mission(True)}
CHECKS = {build: {'a': check} for build in MISSION}
