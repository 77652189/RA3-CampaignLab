"""Isolate the bombing-run beacon's InvalidTargetsDeathUpdate.

Predict all three preplaced beacons live before frame 60. Set the stock
InvalidStatus on two of them. Only the stock beacon receiving that status
should disappear before the shared 15-second lifetime expires.
"""
import re
from pathlib import Path

import labpaths
from maps import probe_range
from modkit.parts import Mission, Script, Test, Unit, status


STOCK = 'SovietBombingRunBeacon'
CONTROL = 'CNVX56BeaconOff'
RELEASED = 'OCLMONITOR_MONITOR_RELEASED'
MODULE = r'\s*<InvalidTargetsDeathUpdate\b[^>]*/>'
ARMS = (
    ('idle', '未标记', STOCK, 'base gun'),
    ('on', '原版', STOCK, 'high gun'),
    ('off', '删模块', CONTROL, 'order gun'),
)


def mission():
    source = Path(labpaths.SDK3) / 'SageXML/Soviet/Props' / (STOCK + '.xml')
    xml = source.read_text(encoding='ascii').replace(f'id="{STOCK}"', f'id="{CONTROL}"', 1)
    xml, removed = re.subn(MODULE, '', xml)
    assert removed == 1
    m = Mission(name='CampInvTarget', map=probe_range, units=[Unit(CONTROL, xml)])
    for role, _, template, site in ARMS:
        m.put(template, site, side='p1', role=role, name='X56 beacon ' + role)
    return m


def observe(t, role, label, name, marked, bit):
    counter = 'X56_' + role
    t.counters.append((counter, label))
    t.scripts += [
        Script('Test - clear ' + role, [], [('SET_COUNTER', counter, 0)], once=False),
        Script('Test - alive ' + role, [('NAMED_NOT_DESTROYED', name)],
               [('INCREMENT_COUNTER', 1, counter)], once=False),
        Script('Test - bit ' + role, [('UNIT_HAS_OBJECT_STATUS', marked, bit)],
               [('INCREMENT_COUNTER', 2, counter)], once=False),
    ]
    return counter


def check(m):
    t = Test()
    bit = status(RELEASED)
    t.counters = [('X56Frame', '逻辑帧')]
    t.scripts = [
        Script('Test - frame', [], [('INCREMENT_COUNTER', 1, 'X56Frame')], once=False),
        Script('Test - release', [('COUNTER', 'X56Frame', 2, 60)], [
            ('UNIT_CHANGE_OBJECT_STATUS', m.role(role).name, bit, 1) for role in ('on', 'off')]),
    ]
    for role, label, _, _ in ARMS:
        name = m.role(role).name
        observe(t, role, label, name, name, bit)
    t.bench = [('bench_watch', dict(seconds=20, every=.5, sheet=False, lines=4))]
    return t


def attack_mission():
    """Keep the weapon identical and vary the module and the victim's status."""
    sage = Path(labpaths.SDK3) / 'SageXML'
    module = re.search(MODULE, (sage / 'Soviet/Props' / (STOCK + '.xml')).read_text(encoding='ascii')).group()
    tank = 'JapanAntiVehicleVehicleTech1'
    source = (sage / 'Japan/Units' / (tank + '.xml')).read_text(encoding='utf-8-sig')
    land, end, _ = source.partition('</GameObject>')
    custom = 'CNVX56Attack'
    xml = (land + end + '\n</AssetDeclaration>').replace(f'id="{tank}"', f'id="{custom}"', 1)
    xml = xml.replace('</Behaviors>', module + '\n</Behaviors>', 1)
    m = Mission(name='CampInvAttack', map=probe_range, units=[Unit(custom, xml)])
    for role, _, _, site in ARMS:
        m.put(tank if role == 'off' else custom, site, side='p1', role=role, name='X56 tank ' + role)
        m.put('SovietPowerPlant', site, 0, 140, side='s1', role=role + ' target', name='X56 yard ' + role)
    return m


def attack_check(m):
    t = Test()
    bit = status(RELEASED)
    t.counters = [('X56Frame', '逻辑帧')]
    t.scripts = [Script('Test - frame', [], [('INCREMENT_COUNTER', 1, 'X56Frame')], once=False)]
    for role, label, _, _ in ARMS:
        name, target = m.role(role).name, m.role(role + ' target').name
        t.scripts.append(Script('Test - attack ' + role, [('COUNTER', 'X56Frame', 2, 30)],
                                [('NAMED_ATTACK_NAMED', name, target)]))
        counter = observe(t, role, label, name, target, bit)
        t.scripts += [
            Script('Test - hit ' + role, [('UNIT_HEALTH', target, 0, 100)],
                   [('SET_FLAG', 'X56 hit ' + role, 1)]),
            Script('Test - hit seen ' + role, [('FLAG', 'X56 hit ' + role, 1)],
                   [('INCREMENT_COUNTER', 4, counter)], once=False),
        ]
        if role != 'idle':
            t.scripts.append(Script('Test - mark target ' + role, [('COUNTER', 'X56Frame', 2, 85)],
                                    [('UNIT_CHANGE_OBJECT_STATUS', target, bit, 1)]))
    t.bench = [('bench_watch', dict(seconds=12, every=.5, sheet=False, lines=4))]
    return t


MISSION = {'engine_invalidtarget': mission, 'engine_invalidattack': attack_mission}
CHECKS = {'engine_invalidtarget': {'a': check}, 'engine_invalidattack': {'a': attack_check}}
