"""Compare the level-one Desolator strike with and without its bomber update.

The OCL specifies a spawn 750 units out and a three-second approach.
The pre-run estimate used the base seven-second delay, while the
campaign override uses two seconds. Expect the stock bomber to cross
the strike zone and hurt the tank. With only ParabolicCurveUpdate
removed, expect no crossing or damage. The counters sample ownership,
nearby aircraft of the same template, and target health.
"""
import re
from pathlib import Path

import labpaths
from maps import probe_range
from modkit.parts import Mission, Script, Test, counted, kindof, square


BOMBER = 'SovietSupportBomber'
POWER = 'SpecialPower_DesolatorBomb_Level1'


def mission():
    m = Mission(name='CampParabolic', map=probe_range, units=[])
    m.ext = True
    m.spawns.add(BOMBER)
    m.put('SovietConstructionYard', 'pace goal', 0, 1300, role='yard')
    m.put('AlliedAntiVehicleVehicleTech1', 'pace goal', side='s1', role='tank', name='Curve target')
    m.waypoint('strike', 'Curve strike', 'pace goal')
    return m


def check(m, remove=False, track=False):
    if remove:
        source = Path(labpaths.SDK3) / f'SageXML/Soviet/Units/{BOMBER}.xml'
        xml, removed = re.subn(r'\s*<ParabolicCurveUpdate\b[^>]*/>', '', source.read_text(encoding='utf-8-sig'))
        assert removed == 1
        link = 'GameObject:' + BOMBER
        m.assets.append((source.name, xml, link))
        m.replaces.append(link)

    t, player = Test(), m.player('p1')
    tank = m.role('tank').name
    t.areas['strike'] = square(*m.point('strike'), 170)
    t.counters = [('CurveFrame', '帧数')]
    t.scripts = [
        Script('Test - setup', [], [('MAP_REVEAL_ALL_PERM', player),
                                   ('UNIT_CHANGE_OBJECT_STATUS', tank, 'NO_ATTACK', 1)]),
        Script('Test - frame', [], [('INCREMENT_COUNTER', 1, 'CurveFrame')], once=False),
        Script('Test - cast', [('COUNTER', 'CurveFrame', 2, 150)],
               [('PLAYER_FIRE_SPECIAL_POWER_AT_WAYPOINT', player, POWER, m.mark('strike'))]),
    ]
    if track:
        # INFERRED: the approach is from the yard side of the target.
        # No other aircraft are placed on this map.
        x, y = m.point('strike')
        for counter, label, offset in [('CurveApproach', '外区', 510), ('CurveTarget', '靶区', 0)]:
            t.areas[counter] = square(x, y + offset, 220)
            counted(counter, label, t, kind=kindof('AIRCRAFT'), area=counter, most=1)
        counted('CurveHealth', '血量', t, health=tank)
        # Stock: outside zone, then target zone and damage. Without the
        # update: no traversal or damage if the cast returns.
        t.bench = [('bench_camera', dict(x=x, y=y + 240, look=False)),
                   ('bench_watch', dict(seconds=26, every=.3, sheet=False, lines=4))]
        return t

    counted('CurveOwned', '飞机', t, template=BOMBER, player=player)
    counted('CurveNear', '近区', t, template=BOMBER, player=player, area='strike', most=1)
    counted('CurveHealth', '血量', t, health=tank)
    t.expect = [('近区', 15, '==', 0, 34), ('血量', 16, '==', 100, 34)] if remove else [
        ('近区', 15, 'ever>=', 1, 25), ('血量', 21, 'ever<=', 99, 34),
    ]
    t.bench = [('bench_watch', dict(seconds=35, every=.4, sheet=False, lines=4))]
    return t


def without_update(m):
    return check(m, remove=True)


MISSION = {'engine_parabolic': mission}
CHECKS = {'engine_parabolic': {
    'a': check, 'b': without_update,
    'c': lambda m: check(m, track=True),
    'd': lambda m: check(m, remove=True, track=True),
}}
