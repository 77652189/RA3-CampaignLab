"""X23: press the Uprising fortress transform button on one of two named ships.

The source maps name JapanFortressShip. Spawn both copies and a stock dolphin
with the same script action in probe_air's trench. Read survival first, then
give both fortresses the same shore-bound move to look for a mode difference.
The dolphin's move stays in water and checks that placement and orders work.
"""
from maps import probe_air
from modkit.parts import Mission, Script, Test, square
from modkit import benchscript as s8

FORTRESS = 'JapanFortressShip'
BUTTON = 'Command_ToggleJapanFortressShipTransformMode'
SITE = 'air sea S'
LANES = (
    ('Pressed', FORTRESS, 600, -150, 1050, -150),
    ('Idle', FORTRESS, 600, 150, 1050, 150),
    ('Stock', 'AlliedAntiNavalScout', 500, -70, 500, 70),
)


def mission():
    m = Mission(name='CampFortBtn', map=probe_air, units=[])
    for name, template, x, y, gx, gy in LANES:
        m.spawns.add(template)
        m.waypoint(name, f'X23 {name} start', SITE, x, y)
        m.waypoint(f'{name} Goal', f'X23 {name} goal', SITE, gx, gy)
    return m


def go(m):
    t = Test()
    t.scripts.append(Script('Test - spawn ships', [], [
        ('MAP_REVEAL_ALL_PERM', m.player('p1')),
        *(('CREATE_NAMED_ON_TEAM_AT_WAYPOINT', name, template, m.team('p1'), m.mark(name))
          for name, template, *_ in LANES),
    ]))
    s8.at(t, 'press fortress', 4.0, [
        ('NAMED_USE_COMMANDBUTTON_ABILITY', 'Pressed', BUTTON), ('SET_FLAG', 'X23 press sent', 1),
    ])
    s8.at(t, 'move ships', 10.0, [
        ('MOVE_NAMED_UNIT_TO', name, m.mark(f'{name} Goal')) for name, *_ in LANES
    ])
    s8.total(t, 'CNV_FortressLive', '活', [
        (1 << i, ('NAMED_NOT_DESTROYED', name)) for i, (name, *_) in enumerate(LANES)
    ] + [(8, ('FLAG', 'X23 press sent', 1))])
    for name, *_ in LANES:
        goal = f'{name} Goal'
        t.areas[goal] = square(*m.point(goal), 55)
    s8.total(t, 'CNV_FortressGoal', '到', [
        (1 << i, ('NAMED_INSIDE_AREA', name, f'{name} Goal')) for i, (name, *_) in enumerate(LANES)
    ])
    s8.watch(t, 34.0)
    return t


MISSION = {'engine_fortress_button': mission}
CHECKS = {'engine_fortress_button': {'go': go}}
