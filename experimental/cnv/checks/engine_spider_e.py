"""E178: retail SpiderHole toggle and single-module removal.

At frame 45 both infantry press the original toggle; at 120 the isolated
infantry presses it again. The other infantry starts beside a friendly
vehicle. XML predicts toggle status 7 on entry and 0 on exit, alive bit 8.
SpiderHoleUpdate scans vehicles within radius 5 every half second; whether
that forces exit is a hypothesis, not an implemented rule. Freeze status
at 90/180 (quiet + 100 * contact), and count accepted cast observations.
No forced infantry status or health input. See work/re/e178_spider.md.
MEASURED: both arms freeze 180/1515/1508/3. Toggle snapshots replay;
cast events remain strict xfail (Sim zero). Equal status readings do not
identify the vehicle scan effect or prove the radius precondition.
"""
import re
from pathlib import Path

import labpaths
from maps import probe_range
from parts import Mission, Script, Test, Unit, square


def tankbuster(enabled):
    tag = 'On' if enabled else 'Off'
    xml = (Path(labpaths.SDK3) / 'SageXML/Japan/Units/JapanAntiVehicleInfantry.xml').read_text(encoding='utf-8-sig')
    # The same SDK file also declares an unrelated pre-burrowed retail variant.
    xml, n = re.subn(r'<GameObject\s+id="JapanAntiVehicleInfantry_Ambush".*?</GameObject>', '', xml, flags=re.S)
    assert n == 1
    ident = 'CNVE178' + tag
    xml = xml.replace('id="JapanAntiVehicleInfantry"', f'id="{ident}"', 1)
    if not enabled:
        xml, n = re.subn(r'<SpiderHoleUpdate\b.*?</SpiderHoleUpdate>', '', xml, flags=re.S)
        assert n == 1
    return Unit(ident, xml, abilities={'toggle': 'Command_ToggleSpiderHole',
                                       'power': 'SpecialPower_ToggleSpiderHole'})


def mission(enabled=True):
    unit = tankbuster(enabled)
    tag = 'On' if enabled else 'Off'
    m = Mission(name='CampSpider' + tag, map=probe_range, units=[unit], facts={'enabled': enabled})
    for role, site in [('quiet', 'base gun'), ('contact', 'order gun')]:
        m.put(unit.id, site, role=role, name='E178 ' + role)
    m.put('AlliedAntiVehicleVehicleTech1', 'order gun', role='vehicle', name='E178 vehicle')
    return m


def check(m):
    t = Test()
    t.counters = [('E178Frame', '完成帧'), ('E178Entry', '入洞快照'),
                  ('E178Exit', '出洞快照'), ('E178Cast', '施放观测')]
    t.scripts = [
        Script('Test - reveal', [], [('MAP_REVEAL_ALL_PERM', m.player('p1'))]),
        Script('Test - clock', [('COUNTER', 'E178Frame', 0, 180)],
               [('INCREMENT_COUNTER', 1, 'E178Frame')], once=False),
        Script('Test - enter', [('COUNTER', 'E178Frame', 2, 45)], [
            ('NAMED_USE_COMMANDBUTTON_ABILITY', m.role(role).name, 'Command_ToggleSpiderHole')
            for role in ('quiet', 'contact')]),
        Script('Test - exit', [('COUNTER', 'E178Frame', 2, 120)], [
            ('NAMED_USE_COMMANDBUTTON_ABILITY', m.role('quiet').name, 'Command_ToggleSpiderHole')]),
        Script('Test - cast', [('PLAYER_TRIGGERED_SPECIAL_POWER', m.player('p1'),
                              'SpecialPower_ToggleSpiderHole')],
               [('INCREMENT_COUNTER', 1, 'E178Cast')], once=False)]
    for frame, counter in [(90, 'E178Entry'), (180, 'E178Exit')]:
        for role, scale in [('quiet', 1), ('contact', 100)]:
            name = m.role(role).name
            bits = [(1, ('UNIT_HAS_OBJECT_STATUS', name, 'IN_SPIDER_HOLE')),
                    (2, ('UNIT_HAS_OBJECT_STATUS', name, 'IMMOBILE_ALLOW_ROTATE')),
                    (4, ('UNIT_HAS_OBJECT_STATUS', name, 'NO_ATTACK')),
                    (8, ('NAMED_NOT_DESTROYED', name))]
            for value, condition in bits:
                t.scripts.append(Script(f'Test - sample {frame} {role} {value}',
                    [('COUNTER', 'E178Frame', 2, frame), condition],
                    [('INCREMENT_COUNTER', value * scale, counter)]))
    # Prior prediction: both enter via the toggle; quiet exits by second press.
    # Contact response is deliberately not predicted until the scan is observed.
    t.expect = [('完成帧', 0, 'ever==', 180), ('入洞快照', 0, 'ever>=', 815),
                ('出洞快照', 0, 'ever>=', 808), ('施放观测', 0, 'ever>=', 2)]
    t.bench = [('bench_watch', dict(seconds=45, every=1, sheet=False, lines=4))]
    return t


MISSION = {'spideron_e': mission, 'spideroff_e': lambda: mission(False)}
CHECKS = {name: {'a': check} for name in MISSION}
CONTROLS = {'spideroff_e': 'spideron_e'}

CRUSH_LANES = ('base gun', 'high gun', 'order gun')


def crush_mission():
    on, off = tankbuster(True), tankbuster(False)
    m = Mission(name='CampSpiderCr', map=probe_range, units=[on, off], ext=True)
    for i, (site, unit) in enumerate(zip(CRUSH_LANES, (on, off, on))):
        m.put(unit.id, site, role=f'infantry {i}', name=f'Spider Infantry {i}')
        m.put('SovietAntiVehicleVehicleTech1', site, -150, 0, angle=0., side='s1',
              role=f'tank {i}', name=f'Spider Tank {i}')
    return m


def crush_check(m, aim_at_center=False):
    """E553: INFERRED from A419, the live hole module protects against crush.

    All lanes receive the same crossing order with hold fire. Lanes 0 and 1
    dig in; lane 2 stays upright to confirm the crossing can crush infantry.
    Each counter uses bits 1/2/4 for intact, removed and standing lanes.
    Check b adds a move to the infantry's position before the exit order
    and puts the NO_COLLISIONS mask in the tens digit of the hole counter.
    """
    t = Test()
    t.counters = [('Hole', '入洞'), ('Cross', '穿心'), ('Arrived', '抵达'), ('Alive', '存活')]
    lanes = [(m.role(f'infantry {i}').name, m.role(f'tank {i}').name) for i in range(len(CRUSH_LANES))]
    exit_frame, sample_frame = (150, 270) if aim_at_center else (90, 210)
    t.scripts = [
        Script('Test - hold', [], [('MAP_REVEAL_ALL_PERM', m.player('p1'))]
               + [('UNIT_SET_STANCE', name, 3) for lane in lanes for name in lane]),
        Script('Test - clock', [('COUNTER', 'SpiderFrame', 0, 300)],
               [('INCREMENT_COUNTER', 1, 'SpiderFrame')], once=False),
        Script('Test - dig in', [('COUNTER', 'SpiderFrame', 2, 45)], [
            ('NAMED_USE_COMMANDBUTTON_ABILITY', infantry, 'Command_ToggleSpiderHole')
            for infantry, _ in lanes[:2]]),
    ]
    for i, (site, (infantry, tank)) in enumerate(zip(CRUSH_LANES, lanes)):
        x, y = m.site(site)
        center, goal = f'Spider Center {i}', f'Spider Goal {i}'
        t.waypoints[goal] = (x + 150, y)
        t.areas[center] = square(x, y, 9)
        t.areas[goal] = square(x + 150, y, 20)
        if aim_at_center:
            t.waypoints[center] = (x, y)
            t.scripts += [
                Script(f'Test - to center {i}', [('COUNTER', 'SpiderFrame', 2, 90)],
                       [('MOVE_NAMED_UNIT_TO', tank, center)]),
                Script(f'Test - collision bit {i}', [('COUNTER', 'SpiderFrame', 2, 75),
                       ('UNIT_HAS_OBJECT_STATUS', infantry, 'NO_COLLISIONS')],
                       [('INCREMENT_COUNTER', 10 * (1 << i), 'Hole')]),
            ]
        t.scripts += [
            Script(f'Test - cross {i}', [('COUNTER', 'SpiderFrame', 2, exit_frame)],
                   [('MOVE_NAMED_UNIT_TO', tank, goal)]),
            Script(f'Test - hole {i}', [('COUNTER', 'SpiderFrame', 2, 75),
                   ('UNIT_HAS_OBJECT_STATUS', infantry, 'IN_SPIDER_HOLE')],
                   [('INCREMENT_COUNTER', 1 << i, 'Hole')]),
            Script(f'Test - center {i}', [('NAMED_INSIDE_AREA', tank, center)],
                   [('INCREMENT_COUNTER', 1 << i, 'Cross')]),
            Script(f'Test - arrived {i}', [('NAMED_INSIDE_AREA', tank, goal)],
                   [('INCREMENT_COUNTER', 1 << i, 'Arrived')]),
            Script(f'Test - alive {i}', [('COUNTER', 'SpiderFrame', 2, sample_frame),
                   ('NAMED_NOT_DESTROYED', infantry)],
                   [('INCREMENT_COUNTER', 1 << i, 'Alive')]),
        ]
    t.expect = [(label, sample_frame // 15 + 1, '==', value)
                for (_, label), value in zip(t.counters, (13 if aim_at_center else 3, 7, 7, 1))]
    t.bench = [('bench_watch', dict(seconds=42, every=1, sheet=False, lines=4))]
    return t


MISSION['spidercrush_e'] = crush_mission
CHECKS['spidercrush_e'] = {'a': crush_check, 'b': lambda m: crush_check(m, aim_at_center=True)}
