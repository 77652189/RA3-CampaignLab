"""Stock level-one balloon beacon against the same beacon without BombardAreaUpdate.

The stock module permits six drops with 0.5–2 s delays and offsets up to 50.
Each drop creates a balloon 350 above ground. Expect airborne balloons only
in the stock lane and damage on its centre target after the balloons descend.
"""
import re
from pathlib import Path

import labpaths
from maps import probe_range
from modkit.parts import Mission, Script, Test, Unit, counted, kindof, square


STOCK = 'BalloonBombEffectLvl1'
CONTROL = 'CNVBalloonOff'
BALLOON = 'JapanBalloonBomb'
TARGET = 'JapanAntiVehicleVehicleTech1'


def mission():
    m = Mission(name='CampBalloon', map=probe_range, units=[])
    m.ext = True
    source = Path(labpaths.SDK3) / 'SageXML/Japan/Props/BalloonBombEffect.xml'
    xml = source.read_text(encoding='ascii')
    start = xml.index('<GameObject')
    end = xml.index('</GameObject>', start) + len('</GameObject>')
    base = xml[start:end].replace('BaseBalloonBombEffect', CONTROL)
    base, edits = re.subn(r'\s*<BombardAreaUpdate\b.*?</BombardAreaUpdate>', '', base, flags=re.S)
    assert edits == 1
    m.units.append(Unit(CONTROL, xml[:start] + base + '\n</AssetDeclaration>'))
    m.spawns.update((STOCK, CONTROL, BALLOON))
    return m


def check(m, *, spread=False):
    t = Test()
    x, y = m.site('base gun')
    setup = [('MAP_REVEAL_ALL_PERM', m.player('p1')),
             ('SET_MILLISECOND_TIMER', 'Launch beacons', 3.0)]
    spawn = []
    for lane, dx, template in (('stock', -145, STOCK), ('off', 145, CONTROL)):
        name = 'Balloon target ' + lane
        m.put(TARGET, 'base gun', dx, 0, side='s1', role=name, name=name)
        setup.append(('UNIT_CHANGE_OBJECT_STATUS', name, 'NO_ATTACK', 1))
        t.waypoints[lane] = x + dx, y
        t.areas[lane] = square(x + dx, y, 100)
        spawn.append(('CREATE_NAMED_ON_TEAM_AT_WAYPOINT', 'Balloon beacon ' + lane, template, m.team('p1'), lane))
        if spread and lane == 'stock':
            for radius in (25, 50):
                area = f'within {radius}'
                t.areas[area] = square(x + dx, y, radius)
                counted(area, f'balloons {radius}', t, kind=kindof('AIRCRAFT'), area=area, most=7)
        counted(lane, lane + ' balloons', t, kind=kindof('AIRCRAFT'), area=lane, most=7)
        if not spread:
            counted(lane + ' HP', lane + ' target HP', t, health=name)
    t.scripts[:0] = [Script('Test - balloon setup', [], setup),
                    Script('Test - spawn beacons', [('TIMER_EXPIRED', 'Launch beacons')], spawn)]
    t.expect = [('stock balloons', 3, 'ever>=', 1, 18), ('off balloons', 3, '==', 0, 23)]
    if not spread:
        t.expect += [('stock target HP', 3, 'ever<=', 99, 23), ('off target HP', 3, '==', 100, 23)]
    t.bench = [('bench_watch', dict(seconds=23, every=.25 if spread else .4, sheet=False, lines=4))]
    return t


def spread_check(m):
    """Sample the stock balloon footprint in nested boxes without assuming a drop order."""
    return check(m, spread=True)


MISSION = {'engine_bombardarea': mission}
CHECKS = {'engine_bombardarea': {'a': check, 'b': spread_check}}
