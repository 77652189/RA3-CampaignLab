"""E224: StrafeAreaUpdate on a placed SovietSupportBomber_S07 -- does it bomb what it flies over?

Retail: SovietSupportBomber_S07 (a01 / a05 / j01 / s01 / s07 place it on the map and move it by script) carries a
StrafeAreaUpdate with SovietDesolatorBombWeapon (Radius 300). From the program (work/re a353_strafe.md): the module
starts in state 0, which its update skips; only its set-target call moves it on, and only the StrafeAreaSquad OCL nugget
and an OCL CreateObject nugget call that -- nothing a script does.
Prediction: a placed S07 sent by script over two enemy tanks (s1, NO_ATTACK, on its path) bombs nothing: both stay at
100 % while it passes over them, there and back. Counters: the two tanks' health, 1 while the bomber is over the far one.
"""
import re
from pathlib import Path

import labpaths
from maps import probe_range
from modkit.parts import Mission, Script, Test, counted, square

BOMBER, TANK = 'SovietSupportBomber_S07', 'AlliedAntiVehicleVehicleTech1'
GO, BACK, END = 30, 30 + 15 * 15, 30 + 15 * 32


def mission():
    m = Mission(name='CampStrafeE', map=probe_range, units=[])
    m.put(BOMBER, 'pace start', role='bomber', name='E224 Bomber', angle=0.0)
    for k in (1, 2):
        m.put(TANK, f'pace leg {k}', role=f'tank {k}', side='s1', name=f'E224 Tank {k}', angle=3.14159)
    m.waypoint('start', 'E224 Start', 'pace start')
    m.waypoint('goal', 'E224 Goal', 'pace goal', 300, 0)
    return m


def check(m):
    t = Test()
    bomber, over = m.role('bomber').name, 'E224 Over'
    t.areas[over] = square(*m.site('pace leg 2'), 100)
    counted('E224Near', '血近', t, health=m.role('tank 1').name)
    counted('E224Far', '血远', t, health=m.role('tank 2').name)
    counted('E224Over', '头顶', t, named=bomber, area=over)
    t.scripts += [Script('Test - clock', [('COUNTER', 'E224Frame', 0, END)],
                         [('INCREMENT_COUNTER', 1, 'E224Frame')], once=False),
                  Script('Test - start', [], [('MAP_REVEAL_ALL_PERM', m.player('p1'))] +
                         [('UNIT_CHANGE_OBJECT_STATUS', m.role(f'tank {k}').name, 'NO_ATTACK', 1) for k in (1, 2)]),
                  Script('Test - go', [('COUNTER', 'E224Frame', 2, GO)],
                         [('MOVE_NAMED_UNIT_TO', bomber, m.mark('goal'))]),
                  Script('Test - back', [('COUNTER', 'E224Frame', 2, BACK)],
                         [('MOVE_NAMED_UNIT_TO', bomber, m.mark('start'))])]
    t.expect = [('头顶', 0, 'ever>', 0)]
    t.bench = [('bench_camera', dict(x=1250, y=1200, look=False)),
               ('bench_watch', dict(seconds=END // 15 + 5, every=1, sheet=False, lines=3))]
    return t


SEED = 'JapanFinalSquadronSeed_L1'
PLANE = 'JapanFinalSquadronAircraft'
POWER = 'SpecialPowerFinalSquadron_L1'


def squadron():
    """Stock level-one power: the OCL sends five aircraft through the approach.

    The seed has radius 50 and allows two attacks per eligible target. Removing
    its chooser should leave the OCL flight intact and reduce focused damage.
    The aircraft keep their own chooser (radius 100), so damage may persist.
    """
    m = Mission(name='CampSquadron', map=probe_range, units=[])
    m.ext = True
    m.spawns.update((SEED, PLANE))
    m.waypoint('strike', 'Squadron strike', 'pace goal')
    m.put('JapanConstructionYard', 'pace goal', 0, 1350, role='yard')
    for role, dx in (('inner', 25), ('outer', 160)):
        m.put(TANK, 'pace goal', dx, 0, side='s1', role=role, name='Squadron ' + role)
    return m


def squadron_check(m, remove=False):
    if remove:
        source = Path(labpaths.SDK3) / f'SageXML/Japan/Props/{SEED}.xml'
        xml, edits = re.subn(r'\s*<StrafeAreaTargetChooser\b.*?</StrafeAreaTargetChooser>', '',
                            source.read_text(encoding='ascii'), flags=re.S)
        assert edits == 1
        link = 'GameObject:' + SEED
        m.assets.append((source.name, xml, link))
        m.replaces.append(link)
    t, player = Test(), m.player('p1')
    x, y = m.point('strike')
    setup = [('MAP_REVEAL_ALL_PERM', player), ('SET_MILLISECOND_TIMER', 'Squadron go', 3.0)]
    for role in ('inner', 'outer'):
        name = m.role(role).name
        setup.append(('UNIT_CHANGE_OBJECT_STATUS', name, 'NO_ATTACK', 1))
        counted(role, role + ' HP', t, health=name)
    for area, dy, radius in (('near', 0, 220), ('far', 800, 275)):
        t.areas[area] = square(x, y + dy, radius)
        label = 'near aircraft + seed' if area == 'near' else 'far aircraft'
        counted(area, label, t, template=PLANE, area=area, player=player, most=6)
    # Pack the seed flag into the near counter to fit the four HUD lines.
    t.scripts.append(Script('Test - add seed flag',
                            [('PLAYER_HAS_COMPARISON_UNIT_TYPE_IN_TRIGGER_AREA', player, 3, 1, SEED, 'near')],
                            [('INCREMENT_COUNTER', 100, 'near')], once=False))
    t.scripts[:0] = [Script('Test - squadron setup', [], setup),
                     Script('Test - squadron cast', [('TIMER_EXPIRED', 'Squadron go')],
                            [('PLAYER_FIRE_SPECIAL_POWER_AT_WAYPOINT', player, POWER, m.mark('strike'))])]
    t.expect = [('near aircraft + seed', 3, 'ever>=', 101, 17)]
    t.bench = [('bench_camera', dict(x=x, y=y, look=False)),
               ('bench_watch', dict(seconds=23, every=.25, sheet=False, lines=len(t.counters)))]
    return t


MISSION = {'engine_strafe_e': mission, 'engine_squadron_e': squadron}
CHECKS = {'engine_strafe_e': {'a': check},
          'engine_squadron_e': {'a': squadron_check, 'b': lambda m: squadron_check(m, remove=True)}}
