"""E216: DominateEnemySpecialPower -- retail's one use, the Allied spy's bribe (AlliedInfiltrationInfantry:
SpecialPower_Bribe, UnpackTime 0 s, PackTime 3.66 s, BUSY_DURING_PACK, DominateRadius 65, PermanentlyConvert true,
ENEMIES VEHICLE INFANTRY).

A p1 spy with four s1 things around it, all holding fire (NO_ATTACK): an infantry 40 east, a vehicle 50 west, an
infantry 90 north (outside the radius), a sentry gun 50 south (a structure: not in Include). At GO the map presses the
bribe button (Command_ActivateBribeSpecialPower).
Prediction: the near infantry and the vehicle change hands, the far one and the structure do not; when: at the press
(UnpackTime 0) or once the pack is over (3.66 s = 55 frames).
Counters: frame (stops at END = GO + 120), Inf / Veh = frames from GO the near infantry / the vehicle is still s1's
(stops when it is not), Taken at END = near infantry 1 + vehicle 10 + far infantry 100 + structure 1000, the ones p1
owns.

b (review 1124 P2, a press while the first one's pack is on): four more spies on other lanes, each an s1 infantry 40
east (One) and one 300 north (Two, out of the radius). At GO each spy's press takes One; then Two is teleported 40
west of it and the spy pressed again: D the same frame (same script, after the first press), P 1 s on (inside the
3.66 s pack), R 5 s on (the pack over, the 10 s reload not); C the control, Two teleported before its one press (is
a teleport seen by a press the same frame?). Four counter lines: One / Two at END = the spots' One / Two p1 owns, D 1
+ P 10 + R 100 + C 1000; W = frames from the second press that Two is still s1's, D's x 1 + P's x 1000.
Bench 1124: One 1111, Two 0 -- the control too, so a teleport and a press in one script tell nothing: c.
c: as b with Own (a p1 infantry 40 west of each spy from the start, not an enemy) for Two, handed to s1 by
NAMED_TRANSFER_OWNERSHIP_PLAYER where b teleports Two (C: is a hand-over seen by a press the same frame?).
Bench 1124: as b. d tells apart "one press takes one infantry" and "a change the same frame is unseen": LATE below.
Bench 1124 d: One 1111, Two 1111, W 0 -- the second presses take (no pack / reload gate on a script's press) and b / c
miss only what the script changed that frame (readings).
Prediction: a script's cast heeds no reload (read, l2_ability.md): R takes Two; BUSY_DURING_PACK: D and P not.
"""
from maps import probe_range
from modkit.parts import Mission, Script, Test, status

SPY, BUTTON = 'AlliedInfiltrationInfantry', 'Command_ActivateBribeSpecialPower'
GO, LONG = 30, 120
VICTIMS = [('Inf', 'SovietAntiVehicleInfantry', 40.0, 0.0, 1), ('Veh', 'SovietAntiInfantryVehicle', -50.0, 0.0, 10),
           ('Far', 'SovietAntiVehicleInfantry', 0.0, 90.0, 100), ('Str', 'SovietBaseDefenseGround', 0.0, -50.0, 1000)]


# b: spot -> (lane, the second press's frames after GO; None: the control's one press, after the teleport)
AGAIN = {'D': ('high gun', 0), 'P': ('order gun', 15), 'R': ('removed gun', 75), 'C': ('switch gun', None)}


def mission():
    m = Mission(name='CampDominE', map=probe_range, units=[])
    m.put(SPY, 'base gun', 0.0, 0.0, role='spy', name='E216 spy')
    for role, template, dx, dy, _ in VICTIMS:
        m.put(template, 'base gun', dx, dy, side='s1', role=role, name='E216 ' + role, angle=0.0)
    for k, (lane, _) in AGAIN.items():
        m.put(SPY, lane, 0.0, 0.0, role='spy ' + k, name='E216 spy ' + k)
        for who, dx, dy in (('One', 40.0, 0.0), ('Two', 0.0, 300.0)):
            m.put(VICTIMS[0][1], lane, dx, dy, side='s1', role=who + k, name=f'E216 {who} {k}', angle=0.0)
        m.put(VICTIMS[0][1], lane, -40.0, 30.0, role='Own' + k, name=f'E216 Own {k}', angle=0.0)
        m.waypoint('beside ' + k, 'Test E216 ' + k, lane, -40.0, 0.0)
    return m


def _quiet(m, roles):
    return Script('Test - quiet', [], [('UNIT_CHANGE_OBJECT_STATUS', m.role(r).name, status('NO_ATTACK'), 1)
                                       for r in roles])


def check(m):
    end = GO + LONG
    spy, them = m.role('spy').name, m.player('s1')
    t = Test()
    t.counters = [('E216Frame', '完成帧'), ('E216Inf', '近步兵'), ('E216Veh', '近车'), ('E216Taken', '换手')]
    t.scripts = [Script('Test - clock', [('COUNTER', 'E216Frame', 0, end)],
                        [('INCREMENT_COUNTER', 1, 'E216Frame')], once=False),
                 Script('Test - reveal', [], [('MAP_REVEAL_ALL_PERM', m.player('p1'))]),
                 _quiet(m, [r for r, *_ in VICTIMS] + [w + k for k in AGAIN for w in ('One', 'Two')]),
                 Script('Test - go', [('COUNTER', 'E216Frame', 2, GO)],
                        [('NAMED_USE_COMMANDBUTTON_ABILITY', spy, BUTTON)])]
    for role, _, _, _, weight in VICTIMS:
        who = m.role(role).name
        if role in ('Inf', 'Veh'):
            t.scripts.append(Script('Test - wait ' + role, [('COUNTER', 'E216Frame', 3, GO),
                                                            ('COUNTER', 'E216Frame', 0, end),
                                                            ('NAMED_OWNED_BY_PLAYER', them, who)],
                                    [('INCREMENT_COUNTER', 1, 'E216' + role)], once=False))
        t.scripts.append(Script('Test - taken ' + role, [('COUNTER', 'E216Frame', 2, end),
                                                         ('NAMED_OWNED_BY_PLAYER', m.player('p1'), who)],
                                [('INCREMENT_COUNTER', weight, 'E216Taken')]))
    t.expect = [('完成帧', 0, 'ever==', end)]
    t.bench = [('bench_camera', dict(x=1150, y=550, look=False)),
               ('bench_watch', dict(seconds=end // 15 + 25, every=1, sheet=False, lines=4))]
    return t


def steps(later):
    """b / c: a lane's [(frame, actions)], 'move' and 'press' named (AGAIN)."""
    if later is None:
        return [(GO, ['move', 'press'])]
    if later == 0:
        return [(GO, ['press', 'move', 'press'])]
    return [(GO, ['press']), (GO + later, ['move', 'press'])]


# d: Own handed over a while before the press that should take it -- C 1 s before the one press (one press takes two
# infantry?), P / R 10 frames before the second, D the second once the 10 s reload is over
LATE = {'D': [(GO, ['press']), (GO + 5, ['move']), (GO + 165, ['press'])],
        'P': [(GO, ['press']), (GO + 5, ['move']), (GO + 15, ['press'])],
        'R': [(GO, ['press']), (GO + 65, ['move']), (GO + 75, ['press'])],
        'C': [(GO - 15, ['move']), (GO, ['press'])]}


def again(m, two='Two', plan=None, end=GO + LONG):
    """b (c: two='Own'; d: plan LATE): a second press while the first one's pack is on (module docstring)."""
    p1, them = m.player('p1'), m.player('s1')
    t = Test()
    t.counters = [('E216Frame', '完成帧'), ('E216One', 'One'), ('E216Two', 'Two'), ('E216W', 'W')]
    t.scripts = [Script('Test - clock', [('COUNTER', 'E216Frame', 0, end)],
                        [('INCREMENT_COUNTER', 1, 'E216Frame')], once=False),
                 Script('Test - reveal', [], [('MAP_REVEAL_ALL_PERM', p1)]),
                 _quiet(m, [r for r, *_ in VICTIMS] + [w + k for k in AGAIN for w in ('One', 'Two', 'Own')])]
    for i, (k, (_, later)) in enumerate(AGAIN.items()):
        spy, name = m.role('spy ' + k).name, m.role(two + k).name
        press = ('NAMED_USE_COMMANDBUTTON_ABILITY', spy, BUTTON)
        move = (('UNIT_TELEPORT_TO_WAYPOINT', name, m.mark('beside ' + k)) if two == 'Two' else
                ('NAMED_TRANSFER_OWNERSHIP_PLAYER', name, them))
        lane = plan[k] if plan else steps(later)
        second = max(f for f, acts in lane if 'press' in acts)
        t.scripts += [Script(f'Test - go {k} {j}', [('COUNTER', 'E216Frame', 2, f)],
                             [{'move': move, 'press': press}[a] for a in acts]) for j, (f, acts) in enumerate(lane)]
        if k in 'DP':
            t.scripts.append(Script(f'Test - wait {k}', [('COUNTER', 'E216Frame', 3, second),
                                                         ('COUNTER', 'E216Frame', 0, end),
                                                         ('NAMED_OWNED_BY_PLAYER', them, name)],
                                    [('INCREMENT_COUNTER', 1000 ** i, 'E216W')], once=False))
        for who, role in (('One', 'One'), ('Two', two)):
            t.scripts.append(Script(f'Test - taken {who} {k}', [('COUNTER', 'E216Frame', 2, end),
                                                               ('NAMED_OWNED_BY_PLAYER', p1, m.role(role + k).name)],
                                    [('INCREMENT_COUNTER', 10 ** i, 'E216' + who)]))
    t.expect = [('完成帧', 0, 'ever==', end)]
    t.bench = [('bench_watch', dict(seconds=end // 15 + 25, every=1, sheet=False, lines=4))]
    return t


def no_bribe(m):
    """X40: identical infantry 40 away on D (control) and P (NO_BRIBE set before the press)."""
    t = check(m)
    end = GO + LONG
    bit = status('NO_BRIBE')
    t.counters = [('E216Frame', '完成帧'), ('NoBribeBit', '设位'),
                  ('NoBribeAlive', '存活'), ('NoBribeOwner', '归属')]
    t.scripts = t.scripts[:3]
    t.scripts.append(Script('Test - protect', [('COUNTER', 'E216Frame', 2, GO // 2)],
                            [('UNIT_CHANGE_OBJECT_STATUS', m.role('OneP').name, bit, 1)]))
    for lane, weight, side in [('D', 1, 'p1'), ('P', 2, 's1')]:
        spy, victim = m.role('spy ' + lane).name, m.role('One' + lane).name
        t.scripts += [
            Script('Test - read bit ' + lane, [('COUNTER', 'E216Frame', 2, GO - 1),
                                              ('UNIT_HAS_OBJECT_STATUS', victim, bit)],
                   [('INCREMENT_COUNTER', weight, 'NoBribeBit')]),
            Script('Test - bribe ' + lane, [('COUNTER', 'E216Frame', 2, GO)],
                   [('NAMED_USE_COMMANDBUTTON_ABILITY', spy, BUTTON)]),
            Script('Test - alive ' + lane, [('COUNTER', 'E216Frame', 2, end),
                                           ('NAMED_NOT_DESTROYED', victim)],
                   [('INCREMENT_COUNTER', weight, 'NoBribeAlive')]),
            Script('Test - owner ' + lane, [('COUNTER', 'E216Frame', 2, end),
                                           ('NAMED_OWNED_BY_PLAYER', m.player(side), victim)],
                   [('INCREMENT_COUNTER', weight, 'NoBribeOwner')]),
        ]
    return t


MISSION = {'engine_dominate_e': mission}
CHECKS = {'engine_dominate_e': {'a': check, 'b': again, 'c': lambda m: again(m, 'Own'),
                                'd': lambda m: again(m, 'Own', LATE, GO + 180), 'nob': no_bribe}}
