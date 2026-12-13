"""Cast the stock Cash Bounty protocol on three identical Hammer Tanks.

Predict that all three carry a helper, but only the first death pays the
caster 250 credits. The NO_REFUND tank dies next and the third tank drives
outside the cast circle to distinguish a following helper from a static one.
"""
from modkit import benchscript as s8
from maps import probe_range
from modkit.parts import Mission, Script, Test, square, status


SITE = 'pace goal'
POWER = 'SpecialPower_ProductionKickbacks'
HELPER = 'SovietProductionKickbackHelper'
HOST = 'SovietAntiVehicleVehicleTech1'
LANES = (('Bounty', -75), ('Blocked', 0), ('Moving', 75))


def mission():
    m = Mission(name='CampBnty', map=probe_range, units=[])
    m.ext = True
    m.spawns.add(HELPER)
    m.put('SovietConstructionYard', SITE, 0, 850, role='yard')
    for name, dx in LANES:
        m.put(HOST, SITE, dx, 0, side='s1', name=name)
    m.waypoint('cast', 'Bounty center', SITE)
    m.waypoint('move', 'Bounty mover goal', SITE, 75, 230)
    return m


def check(m, trace=False):
    t = Test()
    p1, s1 = m.player('p1'), m.player('s1')
    x, y = m.site(SITE)
    start = [('MAP_REVEAL_ALL_PERM', p1), ('PLAYER_SET_MONEY', p1, 1000),
             ('PLAYER_SET_MONEY', s1, 1000), ('PLAYER_GRANT_SPECIAL_POWER', POWER, p1)]
    start += [('UNIT_CHANGE_OBJECT_STATUS', name, status('NO_ATTACK'), 1) for name, _ in LANES]
    t.scripts.append(Script('Test - setup', [], start))
    s8.frames(t, 'Frame', '帧数', [])

    bits = [(1 << i, ('NAMED_NOT_DESTROYED', name)) for i, (name, _) in enumerate(LANES)]
    bits += [(8, ('UNIT_HAS_OBJECT_STATUS', 'Blocked', status('NO_REFUND'))),
             (16, ('FLAG', 'Bounty cast seen', 1)),
             (32, ('NAMED_INSIDE_AREA', 'Moving', 'Mover goal'))]
    t.areas['Mover goal'] = square(*m.point('move'), 34)
    for i, (name, dx) in enumerate(LANES):
        t.areas[name] = square(x + dx, y, 32)
        bits.append((64 << i, ('PLAYER_HAS_COMPARISON_UNIT_TYPE_IN_TRIGGER_AREA', p1, 3, 1, HELPER, name)))
    bits.append((512, ('PLAYER_HAS_COMPARISON_UNIT_TYPE_IN_TRIGGER_AREA', p1, 3, 1, HELPER, 'Mover goal')))
    if trace:
        m.ext_logs = ('units65to310', 'target')
        for i, area in enumerate((*[name for name, _ in LANES], 'Mover goal')):
            bits.append((1024 << i, ('PLAYER_HAS_COMPARISON_UNIT_TYPE_IN_TRIGGER_AREA', s1, 3, 1, HELPER, area)))
        for i, player in enumerate((p1, s1)):
            bits.append((16384 << i, ('PLAYER_HAS_NUMBER_OBJECTS_WITH_OBJECT_STATUS', player, 3, 1, status('ATTACHED'))))
    s8.total(t, 'Evidence', '状态', bits)
    for player, counter, label in [(p1, 'Caster cash', '施方资金'), (s1, 'Target cash', '目标资金')]:
        t.counters.append((counter, label))
        t.scripts.append(Script(f'Test - {counter}', [], [('SET_PLAYER_MONEY_TO_COUNTER', player, counter)], once=False))

    t.scripts.append(Script('Test - observe cast', [('PLAYER_TRIGGERED_SPECIAL_POWER', p1, POWER)],
                            [('SET_FLAG', 'Bounty cast seen', 1)]))
    for frame, name, actions in [
        (75, 'cast', [('PLAYER_FIRE_SPECIAL_POWER_AT_WAYPOINT', p1, POWER, m.mark('cast'))]),
        (130, 'move', [('MOVE_NAMED_UNIT_TO', 'Moving', m.mark('move'))]),
        (200, 'kill first', [('NAMED_KILL', 'Bounty')]),
        (230, 'ban refund', [('UNIT_CHANGE_OBJECT_STATUS', 'Blocked', status('NO_REFUND'), 1)]),
        (270, 'kill blocked', [('NAMED_KILL', 'Blocked')]),
    ]:
        t.scripts.append(Script(f'Test - {name}', [('COUNTER', 'Frame', 2, frame)], actions))

    s8.watch(t, 21 if trace else 29, every=.4)
    t.bench.insert(0, ('bench_camera', dict(x=x, y=y + 85, look=False)))
    return t


MISSION = {'engine_kickback': mission}


def manager(m, retry=True):
    """Compare Cash Bounty before grant, after casting, and after SDK reload."""
    t = Test()
    p1 = m.player('p1')
    t.scripts.append(Script('Test - setup', [], [('MAP_REVEAL_ALL_PERM', p1)] + [
        ('UNIT_CHANGE_OBJECT_STATUS', name, status('NO_ATTACK'), 1) for name, _ in LANES
    ]))
    s8.frames(t, 'Frame', '帧数', [])
    grant, first, last = (30, 75, 1965) if retry else (90, 150, 2040)
    cast = [('PLAYER_FIRE_SPECIAL_POWER_AT_WAYPOINT', p1, POWER, m.mark('cast'))]
    schedule = [(grant, [('PLAYER_GRANT_SPECIAL_POWER', POWER, p1)]), (first, cast), (last, cast)]
    if retry:
        schedule.append((200, cast))
    for frame, actions in sorted(schedule):
        t.scripts.append(Script(f'Test - power action {frame}', [('COUNTER', 'Frame', 2, frame)], actions))
    s8.total(t, 'Ready', '就绪', [(1, ('SKIRMISH_SPECIAL_POWER_READY', p1, POWER))])
    s8.frames(t, 'Cast', '施放数', [('PLAYER_TRIGGERED_SPECIAL_POWER', p1, POWER)])
    s8.watch(t, 24, every=1)
    t.bench.append(('bench_watch', dict(seconds=115, every=3, sheet=False, lines=len(t.counters))))
    return t


CHECKS = {'engine_kickback': {
    'native': check, 'trace': lambda m: check(m, trace=True),
    'manager': manager, 'charge': lambda m: manager(m, retry=False),
}}
