"""RESET prediction: zero countdown makes both retail Iron Curtains ready.

At ten seconds send one enemy spy and one mutually allied spy. Predict enemy
consumed, full-health building keeps owner and loses ready; ally refuses and
keeps ready. No power is fired and no positive countdown is set: normal elapsed
time cannot turn an already ready power off. This measures ready state only,
not the reset duration, cooldown progress, effect execution or other templates.

E61 measured a: s1-s8 1011100/1011100; s9-s10 1111100/1111100;
s11-s20 1001100/1111100; s21-s36 1101100/1111100.
b (zero at 12, enter at 30): s1-s7 1011100/1011100;
s8-s30 1111100/1111100; s31-s40 1001100/1111100;
s41-s56 1101100/1111100. Positive power is present throughout.
Both runs violate the initial prediction of a full retail reload. In b the
condition is true before the zero command. Readiness semantics and actual
cooldown are unresolved; no RESET model or module coverage is claimed.
Original predictions intentionally remain failing. Paused after two runs;
see work/re/e/e_infreset_e61.md and strict xfail named replays.
"""
from modkit.model import Script, Test, counted, status

POWER = 'SpecialPowerIronCurtain'


def check(m, late=False):
    t = Test()
    p, ally = m.player('p1'), m.player('s2')
    t.scripts = [Script('Test - start', [], [
        ('MAP_REVEAL_ALL_PERM', p),
        ('PLAYER_RELATES_PLAYER', p, ally, (2, 0.0, 'Friend')),
        ('PLAYER_RELATES_PLAYER', ally, p, (2, 0.0, 'Friend')),
        ('SET_MILLISECOND_TIMER', 'Reset ready', 12.0 if late else 2.0),
        ('SET_MILLISECOND_TIMER', 'Reset enter', 30.0 if late else 10.0)]),
        Script('Test - ready', [('TIMER_EXPIRED', 'Reset ready')], [
            ('NAMED_SET_SPECIAL_POWER_COUNTDOWN', m.role(role).name, POWER, 0)
            for role in ('enemy', 'ally')]),
        Script('Test - enter', [('TIMER_EXPIRED', 'Reset enter')], [
            ('NAMED_GARRISON_SPECIFIC_BUILDING', m.role(role + ' spy').name, m.role(role).name)
            for role in ('enemy', 'ally')])]
    for role, side in (('enemy', 's1'), ('ally', 's2')):
        c = 'Reset ' + role
        counted(c, role, t, health=m.role(role).name)
        for label, cond, value in (
                ('owner', ('NAMED_OWNED_BY_PLAYER', m.player(side), m.role(role).name), 1000),
                ('spy', ('NAMED_NOT_DESTROYED', m.role(role + ' spy').name), 10000),
                ('ready', ('SKIRMISH_SPECIAL_POWER_READY', m.player(side), POWER), 100000),
                ('powered', ('PLAYER_EXCESS_POWER_COMPARE_VALUE', m.player(side), 3, 0), 1000000)):
            t.scripts.append(Script('Test - ' + role + label, [cond],
                                    [('INCREMENT_COUNTER', value, c)], once=False))
    # Keep the original failed predictions; b shifts both actions to distinguish
    # a start-up transient from a repeated short readiness interruption.
    t.expect = [('enemy', 14 if late else 4, '==', 1111100, 27 if late else 7),
                ('ally', 14 if late else 4, '==', 1111100),
                ('enemy', 38 if late else 18, '==', 1001100)]
    t.bench = [('bench_watch', dict(seconds=55 if late else 35, every=1, sheet=False, lines=2))]
    return t


def check_prototype(m, click=False):
    """A1 sets UNATTACKABLE. The RESET include defaults to ENEMIES, even with that status set."""
    t = Test(counters=[('ResetFrame', '帧'), ('ResetSpy', '间谍')])
    spy, building = m.role('spy').name, m.role('prototype').name
    side = m.role('prototype').side
    t.scripts = [
        Script('Test - start', [], [('MAP_REVEAL_ALL_PERM', m.player()),
                                    ('UNIT_CHANGE_OBJECT_STATUS', building, 'UNATTACKABLE', 1)]),
        Script('Test - frame', [('COUNTER', 'ResetFrame', 0, 150)],
               [('INCREMENT_COUNTER', 1, 'ResetFrame')], once=False),
        Script('Test - occupied', [('UNIT_HAS_OBJECT_STATUS', building, status('CONTAINER_OCCUPIED'))],
               [('SET_COUNTER', 'ResetOccupied', 1)]),
        Script('Test - spy zero', [], [('SET_COUNTER', 'ResetSpy', 0)], once=False),
    ]
    # Alive 1; ever occupied 2; selected 4 (bench input witness).
    for bit, cond in ((1, ('NAMED_NOT_DESTROYED', spy)), (2, ('COUNTER', 'ResetOccupied', 2, 1)),
                      (4, ('NAMED_SELECTED', spy))):
        t.scripts.append(Script(f'Test - spy {bit}', [cond], [('INCREMENT_COUNTER', bit, 'ResetSpy')], once=False))
    counted('ResetOwner', '原主', t, owner=building, player=m.player(side))
    counted('ResetHealth', '血量', t, health=building)

    watch = dict(every=1, sheet=False, lines=4)
    t.bench = []
    if click:
        x, y = m.point('spy')
        bx, by = m.point('prototype')
        view = (x, (y + by) / 2)
        t.waypoints['Reset view'] = view
        t.scripts.append(Script('Test - view', [('COUNTER', 'ResetFrame', 3, 15)],
                                [('MOVE_CAMERA_TO', 'Reset view', 0.5, 0.0, 1.0, 1.0)]))
        t.bench = [('bench_watch', dict(watch, seconds=2)),
                   ('bench_view', dict(x=view[0], y=view[1], look=True)),
                   ('bench_box', dict(x0=x - 45, y0=y - 40, x1=x + 45, y1=y + 40, look=True)),
                   ('bench_click', dict(x=bx, y=by, right=True, look=True))]
    else:
        t.scripts.append(Script('Test - enter', [('COUNTER', 'ResetFrame', 3, 30)],
                                [('NAMED_GARRISON_SPECIFIC_BUILDING', spy, building)]))
    t.bench.append(('bench_watch', dict(watch, seconds=13)))
    t.expect = [('帧', 0, 'ever==', 150), ('原主', 2, '==', 1), ('血量', 2, '==', 100)]
    t.expect.append(('间谍', 0, 'ever==', 5) if click else ('间谍', 10, '==', int(side == 'civ')))
    return t


def check_prototype_repeat(m):
    """Send a second spy after the first has entered the enemy Chronosphere."""
    second = 'Reset second spy'
    m.put('AlliedInfiltrationInfantry', 'west field', 60, -180, name=second)
    t = check_prototype(m)
    t.scripts.extend([
        Script('Test - second spy alive', [('NAMED_NOT_DESTROYED', second)],
               [('INCREMENT_COUNTER', 8, 'ResetSpy')], once=False),
        Script('Test - second enter', [('COUNTER', 'ResetFrame', 3, 150)],
               [('NAMED_GARRISON_SPECIFIC_BUILDING', second, m.role('prototype').name)]),
    ])
    t.expect[-1:] = [('间谍', 0, 'ever==', 8), ('间谍', 0, 'ever==', 0)]
    return t


def check_timers(m):
    """A543: the hosts' own SPECIALPOWER1_READY every frame (not SKIRMISH_SPECIAL_POWER_READY, which holds a false
    read 150 frames, A434). Countdowns 0 at 1 s, both spies sent at 15 s. Rows: 模型位 ic 1 / still 2 / chrono 4,
    间谍位 ic 1 / chrono 2, 逻辑帧. Prediction (RESET = the host's timer restarts, cursor Infiltrate_ResetTimer):
    7 from ~f15; at entry ic and chrono drop; chrono stays off to the end (180 s); ic back after its own first charge
    (~150 frames, namedcount b) if that is what the curtain's charge is, still stays on."""
    from modkit import benchscript as s8
    t = Test()
    hosts = (('ic', 'SpecialPowerIronCurtain'), ('still', 'SpecialPowerIronCurtain'),
             ('chrono', 'SpecialPowerChronosphereObjectSelect'))
    t.scripts = [Script('Test - start', [], [('MAP_REVEAL_ALL_PERM', m.player('p1'))])]
    s8.at(t, 'zero', 1., [('NAMED_SET_SPECIAL_POWER_COUNTDOWN', m.role(r).name, p, 0) for r, p in hosts])
    s8.at(t, 'enter', 15., [('NAMED_GARRISON_SPECIFIC_BUILDING', m.role(r + ' spy').name, m.role(r).name)
                            for r in ('ic', 'chrono')])
    s8.total(t, 'ResetT Model', '模型位', [(2 ** k, ('UNIT_HAS_MODELCONDITION', m.role(r).name, 'SPECIALPOWER1_READY'))
                                         for k, (r, _) in enumerate(hosts)])
    s8.total(t, 'ResetT Spy', '间谍位', [(2 ** k, ('NAMED_NOT_DESTROYED', m.role(r + ' spy').name))
                                       for k, r in enumerate(('ic', 'chrono'))])
    s8.frames(t, 'ResetT Frame', '逻辑帧', [])
    s8.watch(t, 50., .5)
    t.expect = [('模型位', 3, '==', 7), ('间谍位', 3, '==', 3)]
    return t


CHECKS = {'engine_infreset_t': {'a': check_timers}, 'engine_infreset': {'a': check, 'b': lambda m: check(m, late=True)},
          'engine_infreset_a1': {'a': check_prototype, 'b': lambda m: check_prototype(m, click=True)},
          'engine_infreset_a1_enemy': {'c': check_prototype, 'd': check_prototype_repeat}}
