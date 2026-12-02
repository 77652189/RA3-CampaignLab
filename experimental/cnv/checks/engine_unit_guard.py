"""X22: compare a named guard order to an idle soldier around one friendly target.

The team-order reading predicts both Javelins stay at their starts. A held
Hammer near the engineer tests for an engagement away from those starts.
A later explicit attack gives a positive control for hitting the Hammer.
The near counter reserves bits 4 and 8 for a living ward and the order marker.
"""
from parts import Script, Test, counted, square
from checks import engine_scripts8 as s8

STARTS = {'Guard': (2100, 1950), 'Idle': (3400, 1950)}
TARGET = (2750, 1950)


def mission():
    m = s8.border_mission('CampUnitGuard')
    for name, (x, y) in STARTS.items():
        s8._put(m, 'AlliedAntiVehicleInfantry', x, y, name=name, role=name)
    s8._put(m, 'AlliedEngineer', *TARGET, name='Ward', role='Ward')
    s8._put(m, 'SovietAntiVehicleVehicleTech1', 2750, 2160, side='s1', name='Hammer', role='Hammer')
    return m


def go(m):
    t = Test()
    t.scripts.append(Script('Test - hold Hammer', [], [('NAMED_SET_DISABLED', 'Hammer', 'HELD', 1)]))
    s8.at(t, 'guard order', 3.0, [('UNIT_GUARD_OBJECT', 'Guard', 'Ward'), ('SET_FLAG', 'X22 guard ordered', 1)])
    s8.at(t, 'explicit attack', 18.0, [('NAMED_ATTACK_NAMED', 'Guard', 'Hammer')])
    for name, (x, y) in STARTS.items():
        t.areas[f'X22 {name} start'] = square(x, y, 85)
    t.areas['X22 ward area'] = square(*TARGET, 130)
    s8.total(t, 'CNV_UnitGuardStart', '起', [
        (1 << i, ('NAMED_INSIDE_AREA', name, f'X22 {name} start')) for i, name in enumerate(STARTS)])
    near = [(1 << i, ('NAMED_INSIDE_AREA', name, 'X22 ward area')) for i, name in enumerate(STARTS)]
    near += [(4, ('NAMED_NOT_DESTROYED', 'Ward')), (8, ('FLAG', 'X22 guard ordered', 1))]
    s8.total(t, 'CNV_UnitGuardNear', '近', near)
    counted('CNV_UnitGuardHammer', '血', t, health='Hammer')
    s8.frames(t, 'CNV_UnitGuardFrame', '帧', [])
    s8.watch(t, 28.0)
    return t


MISSION = {'engine_unit_guard': mission}
CHECKS = {'engine_unit_guard': {'go': go}}
