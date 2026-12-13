"""X21: predict west and east movers choose different nearest engineers.

Both targets are friendly and a closer conscript is the wrong type. The
unordered tank stays at its start and both candidate engineers stay alive.
Tank bits are west=1, east=2, idle=4. Arrival stores these bits in the
ones digit for the west area and tens for the east area.
"""
from modkit.parts import Test, square
from modkit import benchscript as s8

STARTS = {'West tank': (2450, 1950), 'East tank': (3000, 1950), 'Idle tank': (2650, 2200)}
TARGETS = {'West': (2100, 1950), 'East': (3350, 1950)}
ENGINEER = 'SovietEngineer'
ACTION = 'UNIT_ATTACK_MOVE_TOWARDS_NEAREST_OBJECT_TYPE'


def mission():
    m = s8.border_mission('CampUnitNear')
    for name, (x, y) in STARTS.items():
        s8.put(m, s8.TANK, x, y, name=name, role=name)
    for name, (x, y) in TARGETS.items():
        s8.put(m, ENGINEER, x, y, name=name, role=name)
    s8.put(m, 'SovietAntiInfantryInfantry', 2725, 1950, name='Decoy', role='Decoy')
    return m


def go(m):
    t = Test()
    s8.at(t, 'unit near', 5.0, [(ACTION, name, ENGINEER.lower()) for name in ('West tank', 'East tank')])
    for name, (x, y) in STARTS.items():
        t.areas[f'X21 {name}'] = square(x, y, 85)
    for name, (x, y) in TARGETS.items():
        t.areas[f'X21 {name}'] = square(x, y, 120)
    tanks = list(STARTS)
    s8.total(t, 'CNV_UnitNearStart', '起', [
        (1 << i, ('NAMED_INSIDE_AREA', name, f'X21 {name}')) for i, name in enumerate(tanks)])
    s8.total(t, 'CNV_UnitNearArrival', '到', [
        (10 ** j * (1 << i), ('NAMED_INSIDE_AREA', name, f'X21 {target}'))
        for j, target in enumerate(TARGETS) for i, name in enumerate(tanks)])
    s8.total(t, 'CNV_UnitNearAlive', '活', [
        (1 << i, ('NAMED_NOT_DESTROYED', name)) for i, name in enumerate((*TARGETS, 'Decoy'))])
    s8.watch(t, 24.0)
    return t


MISSION = {'engine_unit_near': mission}
CHECKS = {'engine_unit_near': {'go': go}}
