"""WallBuilderBehavior startup, including the wallinitalt NO_ATTACK override.

Data prediction: StartInSecondaryModel=true sets WALL_SEGMENT; false and the
identical no-module control do not. With an override, only that status is set.
Named rows encode alive*10 + the checked status.
The no-module control inherits BaseWallPiece, whose effective modules contain
no WallBuilderBehavior. Custom names are outside the retail ConnectingObjectFilter.

wallinitmodel:a (2026-12-04): alive / WALL_SEGMENT status / WALL_SEGMENT model / SPECIALPOWER1_READY model masks stay 7/3/1/2 from logic s2.73 through s15.53.
wallinitmix:a (2026-12-04): the two explicit startup model conditions give masks 7/3/3/2 from logic s2.87 through s15.8.
wallinitmix:c (2026-12-04): clearing object status on the named custom wall changes 7/3/3/2 to 7/1/3/2; both model conditions stay set.
wallhubadj:d (2026-12-03): a hub transferred by s7 leaves its adjacent segment with the original owner.
wallhubadj:e (2026-12-03): hub gone by s12.87; segment and original-owner count hold through s20.93.
wallhubadj:f (2026-12-03): segment gone by s12.8; transferred hub survives and both segment counts are zero.
wallhubadj:h (2026-12-03): after segment transfer, deleting the hub leaves the recipient's segment count at one.
wallhubadj:j (2026-12-03): deleting the transferred hub leaves the original owner's segment count at one.
wallalladj:i (2026-12-04): deleting the transferred segment leaves the original hub alive and both segment counts zero from s12.93.
wallalladj:j (2026-12-04): deleting the transferred hub leaves the original owner's segment count at one through s21.13.
wallalladj:l (2026-12-04): killing the transferred segment clears both segment counts from s13.07; the original hub survives.
wallalladj:m (2026-12-04): after both walls transfer and the hub is killed, only the recipient counts the surviving segment through s21.07.
wallalladj:n (2026-12-04): after both walls transfer and the hub is deleted, only the recipient counts the surviving segment through s21.0.
wallalladj:o (2026-12-04): after both walls transfer and the segment is deleted, the recipient's hub survives and both segment counts are zero from s13.0.
wallalladj:r (2026-12-04): returning the segment restores the original WALL_SEGMENT count at s12.93; the hub returns separately by s17.0.
wallalladj:s (2026-12-04): the hub returns by s13.0; the recipient still counts the segment until it returns by s16.93.
wallinitall:d (2026-12-03): after the spawned segment transfers, both owners count one WALL_SEGMENT by s6.8.
wallinitall:f (2026-12-04): the spawned hub returns by s13.07; both owners count one segment until the spawned segment returns by s16.07.
wallinitall:g (2026-12-04): the spawned segment returns by s12.93; the spawned hub returns separately by s16.93.
wallinitnear:a (2026-12-04): after the spawned hub is killed, both owners count one segment from s12.8.
wallinitnear:b (2026-12-04): after the spawned segment is killed, the hub survives and only the original owner counts a segment from s13.0.
walljpnnear:a (2026-12-04): after the spawned Japanese hub is killed, both owners count one segment from s12.93.
walljpnnear:b (2026-12-04): after the spawned Japanese segment is killed, the hub survives and only the original owner counts a segment from s12.93.
wallsovnear:a (2026-12-04): after the spawned Soviet hub is killed, both owners count one segment from s13.0.
wallsovnear:b (2026-12-04): after the spawned Soviet segment is killed, the hub survives and only the original owner counts a segment from s13.0.
wallmax2:j (2026-12-03): the endpoint beside the preplaced hub settles at 2 hubs, 0 WALL_SEGMENT, 9990 funds.
wallinitchild:a (2026-12-04): unnamed child / no-module / direct wall counts reach 1 / 1 / 1; NO_ATTACK goes 1, 1, 2.
wallinitover:a (2026-12-04): the unnamed child adds one WALL_SEGMENT at s2.93; the direct wall adds one NO_ATTACK at s10.87.
wallinitstop:a (2026-12-04): the parent adds one NO_ATTACK at s2.93; neither the no-module control nor the child adds another.
wallinitagain:a (2026-12-04): NO_ATTACK holds at one through the child spawn, then rises to two at s10.93.
wallinitnum:a (2026-12-04): numeric 0 / numeric 1 / no-module wall / WALL_SEGMENT count = 10 / 11 / 10 / 1.
wallinitflags:b (2026-12-04): after named creation, hub / secondary / no module (alive*10 + NO_ATTACK) / total WALL_SEGMENT = 10 / 11 / 10 / 2.
wallinitflags:c (2026-12-04): the two player-wide status counts reach one together after the unnamed secondary wall spawns.
wallmixhubs:a (2026-12-04): the far area goes from zero to one after unnamed spawn; the near hub survives with no connecting wall.
wallstarton:a (2026-12-04): 1100/1100/1100/2 late; the engineer takes the north detour.
wallstartoff:a (2026-12-04): 100/1100/1100/2 late; the north detour is identical in the unit trace.
"""
from parts import Script, Test, counted, kindof, square, status


# Adjacent wall variants: transfer roles, removal role and action, then return delays (segment, hub if split).
SCENES = {
    'd': (('hub',), None, 'NAMED_KILL'),
    'e': (('hub',), 'hub', 'NAMED_KILL'),
    'f': (('hub',), 'segment', 'NAMED_KILL'),
    'g': (('segment',), 'hub', 'NAMED_KILL'),
    'h': (('segment',), 'hub', 'NAMED_DELETE'),
    'i': (('segment',), 'segment', 'NAMED_DELETE'),
    'j': (('hub',), 'hub', 'NAMED_DELETE'),
    'k': (('hub',), 'segment', 'NAMED_DELETE'),
    'l': (('segment',), 'segment', 'NAMED_KILL'),
    'm': (('hub', 'segment'), 'hub', 'NAMED_KILL'),
    'n': (('hub', 'segment'), 'hub', 'NAMED_DELETE'),
    'o': (('hub', 'segment'), 'segment', 'NAMED_DELETE'),
    'p': (('hub', 'segment'), 'segment', 'NAMED_KILL'),
    'q': (('hub', 'segment'), None, None, 180),
    'r': (('hub', 'segment'), None, None, 180, 240),
    's': (('hub', 'segment'), None, None, 240, 180),
}


def adjacent_transfer(m, scene, spawn=False):
    roles, kill_role, removal_action, *return_delays = SCENES[scene]
    return transferred(m, return_delays=return_delays, roles=roles, kill_role=kill_role,
                       removal_action=removal_action, spawn=spawn)


STATUS_SCENES = {'t': None, 'u': 75}
FLAG_SCENES = {
    ('wallinitflags', 'a'): dict(wall_status=1),
    ('wallinitflags', 'b'): dict(spawn=True, wall_status=2),
    ('wallinitinherit', 'b'): dict(roles=('child', 'none', 'segment'),
                                  secondary_roles=('child', 'segment'), wall_status=2),
    ('wallinitinherit', 'c'): dict(spawn=True, roles=('child', 'none', 'segment'),
                                  secondary_roles=('child', 'segment'), wall_status=4),
    ('wallinitover', 'b'): dict(spawn=True, roles=('child', 'none', 'segment'), wall_status=2),
    ('wallinitstart', 'b'): dict(spawn=True, roles=('parent', 'none', 'child'),
                                secondary_roles=('child',), wall_status=0),
    ('wallinitstop', 'b'): dict(spawn=True, roles=('parent', 'none', 'child'),
                               secondary_roles=('parent',), wall_status=0),
    ('wallinitgrand', 'b'): dict(spawn=True, roles=('parent', 'child', 'grandchild'),
                                secondary_roles=('parent',), wall_status=0),
    ('wallinitagain', 'b'): dict(spawn=True, roles=('parent', 'child', 'grandchild'),
                                secondary_roles=('parent', 'grandchild'), wall_status=0),
}


def segment_status_override(m, transfer_at):
    """Clear the native segment flag, optionally transfer the wall, then restore it."""
    t = check(m, roles=('hub', 'segment'))
    wall = m.role('segment').name
    phases = ((45, 'clear', 0), (105, 'restore', 1))
    t.scripts[:0] = [
        Script('Test - start status timers', [], [('SET_TIMER', label, delay) for delay, label, _ in phases]),
        *(Script('Test - ' + label, [('TIMER_EXPIRED', label)],
                 [('UNIT_CHANGE_OBJECT_STATUS', wall, 'WALL_SEGMENT', flag)])
          for _, label, flag in phases),
    ]
    t.expect = [('hub', 2, '==', 10)]
    for start, end, flag in ((2, 3, 1), (5, 7, 0), (9, 11, 1)):
        t.expect += [('segment', start, '==', 10 + flag, end), ('WallStatus', start, '==', flag, end)]
    if transfer_at is not None:
        recipient = m.player('s1')
        timer = 'Transfer cleared wall'
        t.scripts[0].do.append(('SET_TIMER', timer, transfer_at))
        t.scripts += [
            Script('Test - transfer cleared wall', [('TIMER_EXPIRED', timer)],
                   [('NAMED_TRANSFER_OWNERSHIP_PLAYER', wall, recipient)]),
            Script('Test - confirm segment ownership', [('NAMED_OWNED_BY_PLAYER', recipient, wall)],
                   [('INCREMENT_COUNTER', 100, 'Wall segment')], once=False),
        ]
        counted('New owner wall status', 'NewWallStatus', t, status=status('WALL_SEGMENT'), player=recipient, most=4)
        t.expect = [('hub', 2, '==', 10)]
        for start, end, segment, original, received in ((2, 3, 11, 1, 0), (3.5, 5, 10, 0, 0),
                                                        (6, 7, 110, 0, 0), (9, 11, 111, 0, 1)):
            for label, value in zip(('segment', 'WallStatus', 'NewWallStatus'), (segment, original, received)):
                t.expect.append((label, start, '==', value, end))
        t.bench[0][1]['lines'] = len(t.counters)
    return t


SPAWNED_TRANSFER_SCENES = {'f': 's', 'g': 'r', 'h': 'p', 'i': 'm'}

UNNAMED_ALT_SCENES = {  # Spawn order, NO_ATTACK roles, measure the child's alternate status, optional WALL_SEGMENT roles.
    ('wallinitalt', 'c'): (('hub', 'none', 'segment'), ('segment',), False),
    ('wallinitflags', 'c'): (('hub', 'none', 'segment'), ('segment',), False, ('segment',)),
    ('wallinitchild', 'a'): (('child', 'none', 'segment'), ('child', 'segment'), False),
    ('wallinitinherit', 'a'): (('child', 'none', 'segment'), ('child', 'segment'), False, ('child', 'segment')),
    ('wallinitover', 'a'): (('child', 'none', 'segment'), ('segment',), True),
    ('wallinitstart', 'a'): (('parent', 'none', 'child'), ('child',), False),
    ('wallinitstop', 'a'): (('parent', 'none', 'child'), ('parent',), False),
    ('wallinitgrand', 'a'): (('parent', 'child', 'grandchild'), ('parent',), False),
    ('wallinitagain', 'a'): (('parent', 'child', 'grandchild'), ('parent', 'grandchild'), False),
}


def check(m, spawn=False, roles=('hub', 'segment', 'none'), secondary_status='WALL_SEGMENT', wall_status=None,
          secondary_roles=('segment',)):
    t = Test()
    t.scripts.append(Script('Test - reveal', [], [('MAP_REVEAL_ALL_PERM', m.player('p1'))]))
    for role in roles:
        counter = 'Wall ' + role
        wall = m.role(role)
        name = wall.name
        if spawn:
            name += ' spawned'
            t.scripts.append(Script('Test - spawn ' + role, [], [
                ('CREATE_NAMED_ON_TEAM_AT_WAYPOINT', name, wall.template, m.team('p1'), m.mark('spawn ' + role))]))
        t.counters.append((counter, role))
        t.scripts += [
            Script('Test - reset ' + role, [], [('SET_COUNTER', counter, 0)], once=False),
            Script('Test - alive ' + role, [('NAMED_NOT_DESTROYED', name)],
                   [('INCREMENT_COUNTER', 10, counter)], once=False),
            Script('Test - segment ' + role, [('UNIT_HAS_OBJECT_STATUS', name, status(secondary_status))],
                   [('INCREMENT_COUNTER', 1, counter)], once=False)]
    t.expect = [(role, 2, '==', 10 + int(role in secondary_roles)) for role in roles]
    if not spawn or secondary_status != 'WALL_SEGMENT':
        # Status counts are exact. A named spawn leaves the preplaced wall in place.
        counted('Wall status', 'WallStatus', t, status=status('WALL_SEGMENT'), player=m.player('p1'),
                most=1 + len(roles) * (2 if spawn else 1))
        expected_wall_status = int(secondary_status == 'WALL_SEGMENT') if wall_status is None else wall_status
        t.expect.append(('WallStatus', 2, '==', expected_wall_status))
    t.bench = [('bench_watch', dict(seconds=12, every=1, sheet=False, lines=len(t.counters)))]
    return t


MODEL_START_SCENES = {
    # (role whose status changes at s6, new status value, late object status mask)
    'a': (None, 0, 3),
    'b': ('default', 0, 2),
    'c': ('disabled', 1, 7),
    'd': ('custom', 0, 1),
}
MODEL_MIX_SCENES = {  # (status scene, create named replacements)
    'a': ('a', False),
    'b': ('a', True),
    'c': ('d', True),
}


def model_start(m, variant, default_model_mask=1, spawn=False):
    from checks import engine_scripts8 as s8

    change_role, status_value, late_status = MODEL_START_SCENES[variant]
    roles = ('default', 'custom', 'disabled')
    t = Test()
    names = {role: m.role(role).name for role in roles}
    if spawn:
        timer = 'Create replacement walls'
        t.scripts.append(Script('Test - remove preplaced walls', [], [
            *(('NAMED_DELETE', name) for name in names.values()),
            ('SET_TIMER', timer, 30),
        ]))
        names = {role: name + ' spawned' for role, name in names.items()}
        t.scripts.append(Script('Test - create replacement walls', [('TIMER_EXPIRED', timer)], [
            ('CREATE_NAMED_ON_TEAM_AT_WAYPOINT', names[role], m.role(role).template,
             m.team('p1'), m.mark('spawn ' + role)) for role in roles
        ]))
    if change_role:
        timer = 'Change wall status'
        t.scripts += [
            Script('Test - arm wall status change', [], [('SET_TIMER', timer, 90)]),
            Script('Test - change wall status', [('TIMER_EXPIRED', timer)], [
                ('UNIT_CHANGE_OBJECT_STATUS', names[change_role], 'WALL_SEGMENT', status_value)]),
        ]
    probes = (
        ('Alive', 'NAMED_NOT_DESTROYED', ()),
        ('Status', 'UNIT_HAS_OBJECT_STATUS', (status('WALL_SEGMENT'),)),
        ('Default', 'UNIT_HAS_MODELCONDITION', ('WALL_SEGMENT',)),
        ('Custom', 'UNIT_HAS_MODELCONDITION', ('SPECIALPOWER1_READY',)),
    )
    for label, action, args in probes:
        s8.total(t, 'Wall ' + label, label, [
            (1 << bit, (action, names[role], *args)) for bit, role in enumerate(roles)])
    t.expect = [('Alive', 3, '==', 7), ('Default', 3, '==', default_model_mask), ('Custom', 3, '==', 2),
                ('Status', 3, '==', 3, 5), ('Status', 8, '==', late_status)]
    s8.watch(t, 12)
    return t


def unnamed(m, roles=('hub', 'none', 'segment'), secondary_status='WALL_SEGMENT',
            secondary_roles=('segment',), observe_override=False, wall_segment_roles=()):
    """Spawn the controls in sequence and count each change in the configured status."""
    m.ext = True
    t = Test()
    p1 = m.player('p1')
    t.scripts.append(Script('Test - clear preplaced controls', [], [
        ('NAMED_DELETE', m.role(role).name) for role in roles]))
    for i, role in enumerate(roles):
        spawn = 'spawn ' + role
        t.scripts[0].do.append(('SET_TIMER', spawn, 30 + 60 * i))
        t.scripts.append(Script('Test - ' + spawn, [('TIMER_EXPIRED', spawn)], [
            ('CREATE_UNNAMED_ON_TEAM_AT_WAYPOINT', m.role(role).template, m.team('p1'), m.mark(spawn))]))
        if not (observe_override and role == 'none'):
            t.areas[spawn] = square(*m.point(spawn), 35)
            counted('Wall ' + role, role, t, kind=kindof('WALL_PIECE'), area=spawn, player=p1, most=2)
            t.expect.append((role, 14, '==', 1))
    counted('Wall status', 'WallStatus', t, status=status(secondary_status), player=p1, most=4)
    if wall_segment_roles:
        # Four HUD lines: keep the three area counts and put WALL_SEGMENT in the tens digit.
        segment_status = status('WALL_SEGMENT')
        for i in range(1, len(roles) + 1):
            t.scripts.append(Script(f'Test - add wall segment {i}',
                                    [('PLAYER_HAS_NUMBER_OBJECTS_WITH_OBJECT_STATUS', p1, 3, i, segment_status)],
                                    [('INCREMENT_COUNTER', 10, 'Wall status')], once=False))
            spawned = roles[:i]
            expected = sum(role in secondary_roles for role in spawned)
            expected += 10 * sum(role in wall_segment_roles for role in spawned)
            t.expect.append(('WallStatus', 4 * i, '==', expected, 4 * i + 1))
    else:
        t.expect.append(('WallStatus', 14, '==', sum(role in secondary_roles for role in roles)))
        if secondary_status != 'WALL_SEGMENT':
            t.expect.append(('WallStatus', 6, '==', sum(role in secondary_roles for role in roles[:2]), 9))
    if observe_override:
        counted('Override status', 'Override', t, status=status('WALL_SEGMENT'), player=p1, most=4)
        t.expect.append(('Override', 6, '==', 1, 15))
    t.bench = [('bench_watch', dict(seconds=20, every=0.5 if wall_segment_roles else 1,
                                  sheet=False, lines=len(t.counters)))]
    return t


HUB_SCENES = {
    'wallspawnhubs': {'a': 'scripted'},
    'wallmaphubs': {'a': 'preplaced'},
    'wallmixhubs': {'a': 'mixed', 'b': 'mixed_named'},
}


def wall_hubs(m, placement):
    """Look for automatically filled cells between two retail hubs on the same axis."""
    roles = ('hub', 'far hub')
    if placement == 'scripted':
        t = unnamed(m, roles=roles)
    else:
        t = check(m, roles=roles if placement == 'preplaced' else roles[:1], wall_status=0, secondary_roles=())
    if placement in ('mixed', 'mixed_named'):
        spawn = 'spawn far hub'
        args = (m.role('hub').template, m.team('p1'), m.mark(spawn))
        create = (('CREATE_NAMED_ON_TEAM_AT_WAYPOINT', 'Wall far hub', *args) if placement == 'mixed_named'
                  else ('CREATE_UNNAMED_ON_TEAM_AT_WAYPOINT', *args))
        t.scripts += [
            Script('Test - arm far hub', [], [('SET_TIMER', spawn, 90)]),
            Script('Test - spawn far hub', [('TIMER_EXPIRED', spawn)], [create]),
        ]
        t.areas[spawn] = square(*m.point(spawn), 35)
        counted('Wall far hub', 'far hub', t, kind=kindof('WALL_PIECE'), area=spawn, player=m.player('p1'), most=2)
        t.expect += [('far hub', 3, '==', 0, 5), ('far hub', 8, '==', 1)]
    x, y = m.point('spawn hub')
    _, far_y = m.point('spawn far hub')
    t.areas['Between hubs'] = square(x, (y + far_y) / 2, 45)
    counted('Wall middle', 'Middle', t, kind=kindof('WALL_PIECE'), area='Between hubs', player=m.player('p1'), most=4)
    t.expect.append(('Middle', 14, '==', 0))
    t.bench[0][1]['lines'] = len(t.counters)
    t.bench[0][1]['seconds'] = 20
    return t


def killed(m, kill_hub=False, roles=('hub', 'segment', 'none')):
    """Kill named preplaced wall controls and count the surviving segment status."""
    m.ext = True
    targets = ('hub',) if kill_hub else tuple(role for role in roles if role != 'hub')
    t = check(m, roles=roles)
    timer = 'Wall kill delay'
    t.scripts[:0] = [
        Script('Test - start wall kill timer', [], [('SET_TIMER', timer, 90)]),
        Script('Test - kill wall controls', [('TIMER_EXPIRED', timer)], [
            ('NAMED_KILL', m.role(role).name) for role in targets]),
    ]
    cleared = targets if kill_hub else (*targets, 'WallStatus')
    t.expect = [(*entry, 5) for entry in t.expect] + [
        (label, 12, '==', 0 if label in cleared else value) for label, _, _, value in t.expect]
    t.bench[0][1]['seconds'] = 18
    return t


def rebuilt_segment(m):
    """Replace a killed, preplaced Soviet segment at the same site and under the same name."""
    t = killed(m, roles=('hub', 'segment'))
    segment = m.role('segment')
    timer = 'Wall rebuild delay'
    site = 'Wall rebuild site'
    t.waypoints[site] = m.site('west field', 0, -105)
    t.scripts[0].do.append(('SET_TIMER', timer, 180))
    t.scripts.insert(2, Script('Test - rebuild wall segment', [('TIMER_EXPIRED', timer)], [
        ('CREATE_NAMED_ON_TEAM_AT_WAYPOINT', segment.name, segment.template, m.team('p1'), site)]))
    t.expect[-3:] = [('hub', 12, '==', 10), ('segment', 8, '==', 0, 11), ('WallStatus', 8, '==', 0, 11),
                     ('segment', 14, '==', 11), ('WallStatus', 14, '==', 1)]
    return t


def transferred(m, return_delays=(), kill_role=None, roles=('segment',), removal_action='NAMED_KILL',
                spawn=False):
    """Transfer named walls and count WALL_SEGMENT for both owners."""
    m.ext = True
    hub_transferred = 'hub' in roles
    segment_transferred = int('segment' in roles)
    if hub_transferred and removal_action == 'NAMED_DELETE' and (kill_role == 'hub' or segment_transferred):
        m.ext_logs = ('units175to210',)
    t = check(m, spawn=spawn, roles=('hub', 'segment'))
    new_owner = m.player('s1')
    named_walls = {role: m.role(role).name + (' spawned' if spawn else '') for role in ('hub', 'segment')}
    wall_names = [named_walls[role] for role in roles]
    if spawn:
        counted('Wall status', 'WallStatus', t, status=status('WALL_SEGMENT'), player=m.player('p1'), most=4)
    timer = 'Wall transfer delay'
    t.scripts[:0] = [
        Script('Test - start wall transfer timer', [], [('SET_TIMER', timer, 90)]),
        Script('Test - transfer wall ' + ' and '.join(roles), [('TIMER_EXPIRED', timer)], [
            ('NAMED_TRANSFER_OWNERSHIP_PLAYER', name, new_owner) for name in wall_names]),
    ]
    counted('New owner wall status', 'NewWallStatus', t, status=status('WALL_SEGMENT'), player=new_owner, most=4)
    original_segments = 2 if spawn else 1
    t.expect = t.expect[:2] + [('WallStatus', 2, '==', original_segments, 5), ('NewWallStatus', 2, '==', 0, 5),
                               ('WallStatus', 8, '==', original_segments - 1), ('NewWallStatus', 8, '==', 1)]
    if hub_transferred:
        t.scripts.append(Script('Test - confirm hub ownership',
                                [('NAMED_OWNED_BY_PLAYER', new_owner, wall_names[roles.index('hub')])],
                                [('INCREMENT_COUNTER', 100, 'Wall hub')], once=False))
        t.expect[0] = ('hub', 2, '==', 10, 5)
        t.expect[-2:] = [('hub', 8, '==', 110), ('WallStatus', 8, '==', original_segments - segment_transferred),
                         ('NewWallStatus', 8, '==', segment_transferred)]
    if return_delays:
        split_return = len(return_delays) == 2
        hub_first = split_return and return_delays[1] < return_delays[0]
        return_groups = [('segment',), ('hub',)] if split_return else [roles]
        names_by_role = dict(zip(roles, wall_names))
        returns = sorted(zip(return_delays, return_groups, strict=True))
        for i, (delay, group) in enumerate(returns):
            group_label = ' and '.join(group)
            back = 'Wall return delay ' + group_label if split_return else 'Wall return delay'
            t.scripts[0].do.append(('SET_TIMER', back, delay))
            t.scripts.insert(2 + i, Script('Test - return wall ' + group_label, [('TIMER_EXPIRED', back)], [
                ('NAMED_TRANSFER_OWNERSHIP_PLAYER', names_by_role[role], m.player('p1')) for role in group]))
        if hub_transferred:
            hub_last, hub_back = (15, 18) if split_return and not hub_first else (11, 14)
            t.expect[-3:-2] = [('hub', 8, '==', 110, hub_last), ('hub', hub_back, '==', 10)]
        segment_last, segment_back = (15, 18) if hub_first else (11, 14)
        t.expect[-2:] = [('WallStatus', 8, '==', original_segments - 1, segment_last),
                         ('NewWallStatus', 8, '==', 1, segment_last),
                         ('WallStatus', segment_back, '==', original_segments), ('NewWallStatus', segment_back, '==', 0)]
    if kill_role:
        death = 'Wall death delay'
        t.scripts[0].do.append(('SET_TIMER', death, 180))
        t.scripts.insert(2, Script('Test - kill transferred wall ' + kill_role, [('TIMER_EXPIRED', death)], [
            (removal_action, named_walls[kill_role])]))
        if hub_transferred:
            kills_hub = kill_role == 'hub'
            for index in ((-3,) if kills_hub else (1, -2)):
                t.expect[index] = (*t.expect[index], 10)
            if not kills_hub and segment_transferred:
                t.expect[-1] = (*t.expect[-1], 10)
            t.expect += [('hub', 14, '==', 0 if kills_hub else 110, 18),
                         ('segment', 14, '==', 11 if kills_hub else 0, 18),
                         ('WallStatus', 14, '==', original_segments - 1 + int(kills_hub) * (1 - segment_transferred), 18),
                         ('NewWallStatus', 14, '==', int(kills_hub) * segment_transferred, 18)]
        else:
            kills_hub = kill_role == 'hub'
            t.expect = [('hub', 2, '==', 10, 10) if kills_hub else ('hub', 2, '==', 10),
                        ('segment', 2, '==', 11, 10)] + t.expect[2:4] + [
                ('WallStatus', 8, '==', original_segments - 1), ('NewWallStatus', 8, '==', 1, 10),
                ('hub', 14, '==', 0 if kills_hub else 10, 18),
                ('segment', 14, '==', 11 if kills_hub else 0, 18),
                ('WallStatus', 14, '==', original_segments - 1, 18), ('NewWallStatus', 14, '==', int(kills_hub), 18)]
    t.bench[0][1].update(seconds=18, lines=len(t.counters))
    return t


def construction(m, reselect=False, grid_axis=False, middle_cells=False, segment_status=False, kill_area=None,
                 drag_preview=True, endpoint=(741, 284), count_segment_template=False, funds=10000, top_ups=(),
                 preplaced_hub=False):
    """Try an endpoint on or off the placement grid axis from a player-built or preplaced hub."""
    t = Test()
    p1 = m.player('p1')
    x, y = m.site('legs start')
    if preplaced_hub:
        # INFERRED from the bought hub's screen position in the fixed E646 view.
        m.put('AlliedWallPiece', 'legs start', 8, 8, role='first hub', name='UNIT - First wall hub')
    t.waypoints['Wall view'] = x, y
    t.scripts = [Script('Test - set up wall construction', [], [
        ('MAP_REVEAL_ALL_PERM', p1), ('PLAYER_SET_MONEY', p1, funds),
        ('MOVE_CAMERA_TO', 'Wall view', 0.5, 0.0, 1.0, 1.0)])]
    for label, template in [('Hubs', 'AlliedWallPiece'), ('Segments', 'AlliedWallSegmentPiece')]:
        if segment_status and label == 'Segments':
            counted('Wall status', 'WallStatus', t, status=status('WALL_SEGMENT'), player=p1, most=4)
            if not count_segment_template:
                continue
        t.counters.append(('Wall ' + label, label))
        t.scripts.append(Script('Test - count wall ' + label, [], [
            ('SET_PLAYER_OWNERSHIP_OF_TYPE_COUNTER', template, p1, 'Wall ' + label)], once=False))
    t.counters.append(('Wall funds', 'Funds'))
    t.scripts.append(Script('Test - read wall funds', [], [
        ('SET_PLAYER_MONEY_TO_COUNTER', p1, 'Wall funds')], once=False))
    if top_ups:
        t.counters.append(('Wall top-up', 'TopUp'))
    for count, (frame, amount) in enumerate(top_ups, 1):
        timer = f'Wall top-up delay {count}'
        t.scripts[0].do.append(('SET_TIMER', timer, frame))
        t.scripts.append(Script(f'Test - give wall top-up {count}', [('TIMER_EXPIRED', timer)], [
            ('PLAYER_GIVE_MONEY', p1, amount), ('SET_COUNTER', 'Wall top-up', count)]))
    if middle_cells:
        counter = 'Wall cells'
        t.counters.append((counter, 'Cells'))
        t.scripts.append(Script('Test - reset wall cells', [], [('SET_COUNTER', counter, 0)], once=False))
        # Ground centers of the two E336 preview cells, using the fixed camera.
        cells = [(1, 'Wall middle 1', 29, 18, 12), (2, 'Wall middle 2', 51, 35, 12)]
        if kill_area:
            cells.append((4, 'Wall first hub', 0, 0, 13))
        for bit, area, dx, dy, half in cells:
            t.areas[area] = square(x + dx, y + dy, half)
            t.scripts.append(Script('Test - count ' + area, [
                ('PLAYER_HAS_COMPARISON_UNIT_KIND_IN_TRIGGER_AREA', p1, 3, 1, kindof('WALL_PIECE'), area)],
                [('INCREMENT_COUNTER', bit, counter)], once=False))
    if kill_area:
        timer = 'Wall removal delay'
        t.scripts += [
            Script('Test - connection settled', [('COUNTER', 'Wall funds', 2, 9960),
                                                ('COUNTER', 'Wall status', 2, 2)],
                   [('SET_TIMER', timer, 45)]),
            Script('Test - kill wall in area', [('TIMER_EXPIRED', timer)],
                   [('UNIT_KILL_ALL_IN_AREA', p1, kill_area)]),
        ]
    watch = dict(every=.5, sheet=False, lines=len(t.counters))
    button = ('bench_click', dict(x=1137, y=323, world=False))
    t.bench = [('bench_start', dict(hold=False)),
               ('bench_watch', dict(watch, seconds=2)),
               ('bench_view', dict(x=x, y=y)),
               ('bench_click', dict(x=1147, y=252, world=False))]
    if not preplaced_hub:
        t.bench += [button, ('bench_click', dict(x=x, y=y)), ('bench_watch', dict(watch, seconds=5))]
    if reselect or grid_axis:
        t.bench.append(button)
    if grid_axis:
        # Centers on the placement grid visible with this fixed camera.
        if drag_preview:
            t.bench.append(('bench_box', dict(x0=651, y0=350, x1=endpoint[0], y1=endpoint[1], world=False)))
        t.bench += [('bench_watch', dict(watch, seconds=2)),
                    ('bench_click', dict(x=endpoint[0], y=endpoint[1], world=False))]
    else:
        t.bench.append(('bench_click', dict(x=x + 150, y=y)))
    t.bench.append(('bench_watch', dict(watch, seconds=22 if len(top_ups) > 1 else 12)))
    if kill_area:
        t.bench.append(('bench_watch', dict(watch, seconds=35, every=2)))
    return t


def connection_cells(m):
    return construction(m, grid_axis=True, middle_cells=True)


def connection_status(m):
    return construction(m, grid_axis=True, middle_cells=True, segment_status=True)


def one_cell_connection(m, count_segment_template=False, funds=10000, top_ups=(), preplaced_hub=False):
    """Reuse the same clicks for single-cell cap and connection-filter controls."""
    if count_segment_template:
        m.ext_logs = ('units880to1200',)
    if top_ups:
        m.ext_logs = ('units930to1350' if len(top_ups) > 1 else 'units930to1200',)
    return construction(m, grid_axis=True, segment_status=True, endpoint=(711, 306),
                        count_segment_template=count_segment_template, funds=funds, top_ups=top_ups,
                        preplaced_hub=preplaced_hub)


def plug_scene(name='CampWallPlug', faction='Soviet', secondary=None, secondary_status='WALL_SEGMENT'):
    from maps import festival
    from parts import Mission

    m = Mission(name=name, map=festival, ext=True)
    site = 'west field'
    segment = faction + 'WallSegmentPiece'
    middle = segment
    if secondary is not None:
        from checks.engine_modulebatch import native

        control = native(segment, 'Structures', 'CNVWallPlugMiddle')
        start = 'StartInSecondaryModel="true"'
        assert control.xml.count(start) == 1
        startup = f'StartInSecondaryModel="{str(secondary).lower()}"'
        if secondary_status != 'WALL_SEGMENT':
            startup += f' SecondaryObjectStatus="{secondary_status}"'
        control.xml = control.xml.replace(start, startup)
        m.units.append(control)
        middle = control.id
    for role, dy in [('gate_s', -45), ('gate', 0), ('gate_n', 45)]:
        m.put(segment if dy else middle, site, 0, dy, role=role, side='s1', name=role, angle=1.571)
    if secondary is None:
        for role, dy in [('gun south', -27), ('gun north', 27)]:
            m.put('AlliedAntiVehicleVehicleTech1', site, -120, dy, role=role, name=role, angle=0)
    m.put('AlliedEngineer', site, -75, 0, role='walker', name='walker', angle=0)
    m.waypoint('gate view', 'Gate view', site)
    m.waypoint('far side', 'Far side', site, 75, 0)
    return m


def retail_spawn_scene(name, faction, separation=300, far_role='segment', far_suffix='WallSegmentPiece',
                       *, spawn_separation=None, preplaced_at_spawn=False, spawn_only_far=False):
    from maps import festival
    from parts import Mission

    m = Mission(name=name, map=festival, ext=True)
    for role, suffix, dy in [('hub', 'WallPiece', -150), (far_role, far_suffix, -150 + separation)]:
        spawn_y = -150 + spawn_separation if role == far_role and spawn_separation is not None else dy
        x, y = (300, spawn_y) if preplaced_at_spawn else (0, dy)
        if role == 'hub' or not spawn_only_far:
            m.put(faction + suffix, 'west field', x, y, role=role, name='Wall ' + role)
        m.waypoint('spawn ' + role, 'Wall Spawn ' + role, 'west field', 300, spawn_y)
    return m


PLUG_SCENES = {
    'a': {}, 'b': {'delete_flanks': True}, 'c': {'delete_middle': True},
    'd': {'delete_middle': True, 'move_delay': 15}, 'e': {'delete_middle': True, 'move_delay': 1},
    'f': {'damage': 150, 'move_delay': 15},
    'g': {'delete_middle': True, 'move_delay': 15, 'rebuild': True},
    'h': {'delete_middle': True, 'move_delay': 15, 'rebuild': True, 'delete_flanks': True},
    'i': {'damage': 300, 'move_delay': 15},
    'j': {'damage': 299, 'move_delay': 15},
}


PLUG_START_SCENES = {  # build: (mod name, startup options on the middle wall)
    'wallstarton': ('CampWallStartY', {'secondary': True}),
    'wallstartoff': ('CampWallStartN', {'secondary': False}),
    'wallstartnoc': ('CampWallStartC', {'secondary': True, 'secondary_status': 'NO_COLLISIONS'}),
}


def plug(m, delete_flanks=False, delete_middle=False, move_delay=0, damage=0, rebuild=False,
         secondary=None, secondary_status='WALL_SEGMENT'):
    """Compare routes past an intact, damaged, removed, or script-rebuilt middle wall."""
    wall_health = 300  # retail wall segments in all three factions
    survives_damage = 0 < damage < wall_health
    t = Test()
    gate, south, north, walker = (m.role(r).name for r in ('gate', 'gate_s', 'gate_n', 'walker'))
    death = [('NAMED_DELETE', wall) for wall in (south, north)] if delete_flanks else []
    move = ('MOVE_NAMED_UNIT_TO', walker, m.mark('far side'))
    show = Script('Test - show gate', [], [('MAP_REVEAL_ALL_PERM', m.player('p1')), ('SET_TIMER', 'Gate fire', 90),
                                          ('MOVE_CAMERA_TO', m.mark('gate view'), 0.5, 0.0, 1.0, 1.0)])
    if secondary is not None:
        m.ext_logs = ('units75to260',)
        t.scripts = [show, Script('Test - walk past intact gate', [('TIMER_EXPIRED', 'Gate fire')], [move])]
    else:
        t.scripts = [
            show,
            Script('Test - shoot gate', [('TIMER_EXPIRED', 'Gate fire')],
                   [('NAMED_ATTACK_NAMED', m.role(r).name, gate) for r in ('gun south', 'gun north')]),
            Script('Test - gate destroyed', [('NAMED_DESTROYED', gate)],
                   (death if not delete_middle else []) +
                   [('SET_TIMER', 'Walker delay', move_delay) if move_delay else move]),
        ]
    if move_delay:
        t.scripts.append(Script('Test - move walker after delay', [('TIMER_EXPIRED', 'Walker delay')], [move]))
    if delete_middle:
        m.ext_logs = ('units75to190',)
        t.scripts[1] = Script('Test - delete gate', [('TIMER_EXPIRED', 'Gate fire')],
                              [('NAMED_DELETE', gate), *death])
    if damage:
        m.ext_logs = ('units75to260',)
        damage_actions = [('NAMED_DAMAGE', gate, damage)]
        if survives_damage:
            damage_actions.append(('SET_TIMER', 'Walker delay', move_delay))
            del t.scripts[2]
        t.scripts[1] = Script('Test - damage gate', [('TIMER_EXPIRED', 'Gate fire')], damage_actions)
    if rebuild:
        m.ext_logs = ('units75to260',)
        t.scripts[1].do.append(('SET_TIMER', 'Gate rebuild', 5))
        t.scripts.insert(3, Script('Test - rebuild gate', [('TIMER_EXPIRED', 'Gate rebuild')], [
            ('CREATE_NAMED_ON_TEAM_AT_WAYPOINT', gate, m.role('gate').template,
             m.team('s1'), m.mark('gate view'))]))
    for label, wall in [('Middle', gate), ('South', south), ('North', north)]:
        t.scripts.append(Script('Test - reset ' + label, [], [('SET_COUNTER', label, 0)], once=False))
        counted(label, label, t, health=wall)
        if wall != gate or damage or rebuild or secondary is not None:  # percentage + 1000 for the probed flag
            flag = secondary_status if wall == gate else 'WALL_SEGMENT'
            t.scripts.append(Script('Test - status ' + label, [('UNIT_HAS_OBJECT_STATUS', wall, status(flag))],
                                    [('INCREMENT_COUNTER', 1000, label)], once=False))
    t.counters.append(('Walker', 'Walker'))
    t.areas['Gate opening'] = square(*m.point('gate view'), 16)
    t.areas['Far side'] = square(*m.point('far side'), 25)
    for area, bit in [('Gate opening', 1), ('Far side', 2)]:
        t.scripts.append(Script('Test - walker at ' + area, [('NAMED_INSIDE_AREA', walker, area)],
                                [('INCREMENT_COUNTER', bit, 'Walker')]))
    flank = 0 if delete_flanks else 1100
    middle = 1000 + max(1, (wall_health - damage) * 100 // wall_health) if survives_damage or rebuild else 0
    walker_bits = 2 if survives_damage or (rebuild and not delete_flanks) or (delete_middle and not move_delay) else 3
    if secondary is not None:
        middle = 1100 if secondary else 100
        walker_bits = 2  # The XML keeps the wall geometry and kind in both variants.
    t.expect = [(label, 15, '==', value) for label, value in
                [('Middle', middle), ('South', flank), ('North', flank), ('Walker', walker_bits)]]
    if secondary_status == 'NO_COLLISIONS':
        t.expect[-1] = ('Walker', 15, '>=', 2)
    t.bench = [('bench_watch', dict(seconds=16, every=0.25, sheet=False, lines=4))]
    return t


MISSION = {'wallinitplug': plug_scene,
           **{build: (lambda name=name, options=options: plug_scene(name, 'Allied', **options))
              for build, (name, options) in PLUG_START_SCENES.items()},
           'wallallplug': lambda: plug_scene('CampWallAllGap', 'Allied'),
           'walljpnplug': lambda: plug_scene('CampWallJpnGap', 'Japan'),
           'wallspawnhubs': lambda: retail_spawn_scene('CampWallHubs', 'Allied', 135, 'far hub', 'WallPiece'),
           'wallmaphubs': lambda: retail_spawn_scene('CampWallMapHub', 'Allied', 135, 'far hub', 'WallPiece',
                                                     preplaced_at_spawn=True),
           'wallmixhubs': lambda: retail_spawn_scene('CampWallMixHub', 'Allied', 135, 'far hub', 'WallPiece',
                                                     preplaced_at_spawn=True, spawn_only_far=True),
           'wallhubadj': lambda: retail_spawn_scene('CampWallHubAdj', 'Soviet', separation=45),
           'walljpnadj': lambda: retail_spawn_scene('CampWallJpnAdj', 'Japan', separation=45),
           'wallalladj': lambda: retail_spawn_scene('CampWallAllAdj', 'Allied', separation=45),
           'wallinitsov': lambda: retail_spawn_scene('CampWallSov', 'Soviet'),
           'wallinitall': lambda: retail_spawn_scene('CampWallAll', 'Allied'),
           'wallinitnear': lambda: retail_spawn_scene('CampWallNear', 'Allied', spawn_separation=45),
           'walljpnnear': lambda: retail_spawn_scene('CampWallJNear', 'Japan', spawn_separation=45),
           'wallsovnear': lambda: retail_spawn_scene('CampWallSNear', 'Soviet', spawn_separation=45),
           'wallinitjpn': lambda: retail_spawn_scene('CampWallJpn', 'Japan')}
CHECKS = {'engine_wallinit': {'a': check, 'b': lambda m: check(m, spawn=True), 'c': unnamed, 'd': killed,
                             'e': transferred},
          'wallinitnum': {'a': check},
          **{build: {variant: (lambda m, placement=placement: wall_hubs(m, placement))
                     for variant, placement in variants.items()}
             for build, variants in HUB_SCENES.items()},
          'wallhubadj': {'a': lambda m: killed(m, kill_hub=True, roles=('hub', 'segment')),
                         'b': lambda m: killed(m, roles=('hub', 'segment')), 'c': rebuilt_segment,
                         **{v: (lambda m, v=v: adjacent_transfer(m, v)) for v in 'defghijk'}},
          'walljpnadj': {v: (lambda m, v=v: adjacent_transfer(m, v)) for v in ('e', 'f', 'g')},
          'wallalladj': {**{v: (lambda m, v=v: adjacent_transfer(m, v)) for v in SCENES if v != 'd'},
                         **{v: (lambda m, delay=delay: segment_status_override(m, delay))
                            for v, delay in STATUS_SCENES.items()}},
          'wallinitsov': {'a': lambda m: check(m, spawn=True, roles=('hub', 'segment')),
                          'b': lambda m: unnamed(m, roles=('hub', 'segment')),
                          'c': transferred},
          'wallinitall': {'a': lambda m: unnamed(m, roles=('hub', 'segment')),
                          'b': lambda m: check(m, spawn=True, roles=('hub', 'segment')),
                          'c': transferred, 'd': lambda m: transferred(m, spawn=True),
                          'e': lambda m: transferred(m, spawn=True, return_delays=(180,)),
                          **{v: (lambda m, scene=scene: adjacent_transfer(m, scene, spawn=True))
                             for v, scene in SPAWNED_TRANSFER_SCENES.items()}},
          **{build: {v: (lambda m, scene=scene: adjacent_transfer(m, scene, spawn=True))
                     for v, scene in variants.items()}
             for build, variants in {'wallinitnear': {'a': 'm', 'b': 'p', 'c': 'r', 'd': 's'},
                                     'walljpnnear': {'a': 'm', 'b': 'p', 'c': 'r', 'd': 's', 'e': 'q'},
                                     'wallsovnear': {'a': 'm', 'b': 'p', 'c': 's', 'd': 'r', 'e': 'q'}}.items()},
          'wallinitjpn': {'a': lambda m: unnamed(m, roles=('hub', 'segment')),
                          'b': lambda m: check(m, spawn=True, roles=('hub', 'segment')),
                          'c': lambda m: transferred(m, return_delays=(180,)),
                          'd': lambda m: transferred(m, kill_role='segment')},
          'wallinitalt': {'a': lambda m: check(m, secondary_status='NO_ATTACK'),
                          'b': lambda m: check(m, spawn=True, secondary_status='NO_ATTACK')},
          'wallinitplug': {v: (lambda m, options=options: plug(m, **options))
                           for v, options in PLUG_SCENES.items()},
          **{build: {'a': (lambda m, options=options: plug(m, **options))}
             for build, (_, options) in PLUG_START_SCENES.items()},
          **{build: {'a': lambda m: plug(m, **PLUG_SCENES['i'])}
             for build in ('wallallplug', 'walljpnplug')},
          'wallbuildon': {'a': construction, 'b': lambda m: construction(m, reselect=True),
                          'd': lambda m: construction(m, grid_axis=True), 'e': connection_cells,
                          'f': connection_status,
                          'g': lambda m: construction(m, grid_axis=True, middle_cells=True, segment_status=True,
                                                      kill_area='Wall first hub'),
                          'h': lambda m: construction(m, grid_axis=True, middle_cells=True, drag_preview=False),
                          'i': lambda m: construction(m, grid_axis=True, middle_cells=True, segment_status=True,
                                                      kill_area='Wall middle 1')},
          'wallbuildoff': {'e': connection_cells},
          'wallmax10': {'a': connection_status}, 'wallmax1': {'a': connection_status, 'b': one_cell_connection},
          'wallmax2': {'a': connection_status, 'b': one_cell_connection,
                       'c': lambda m: one_cell_connection(m, count_segment_template=True),
                       'd': lambda m: one_cell_connection(m, funds=20),
                       'e': lambda m: one_cell_connection(m, funds=30),
                       'f': lambda m: one_cell_connection(m, funds=20, top_ups=((1050, 10),)),
                       'g': lambda m: one_cell_connection(m, funds=30, top_ups=((1050, 10),)),
                       'h': lambda m: one_cell_connection(m, funds=20, top_ups=((1050, 5), (1170, 10))),
                       'i': lambda m: one_cell_connection(m, funds=30, top_ups=((1050, 5), (1170, 10))),
                       'j': lambda m: one_cell_connection(m, preplaced_hub=True)},
          'wallmax3': {'a': connection_status},
          'wallhubfilter': {'b': one_cell_connection}, 'wallsegfilter': {'b': one_cell_connection}}

CHECKS['wallinitmodel'] = {v: (lambda m, v=v: model_start(m, v)) for v in MODEL_START_SCENES}
CHECKS['wallinitmix'] = {v: (lambda m, variant=variant, spawn=spawn:
                             model_start(m, variant, default_model_mask=3, spawn=spawn))
                         for v, (variant, spawn) in MODEL_MIX_SCENES.items()}
CHECKS['wallinitimod'] = {'a': CHECKS['wallinitmix']['b']}
CHECKS['wallinitoffmod'] = {'a': CHECKS['wallinitmix']['b'], 'b': CHECKS['wallinitmix']['a']}

for (build, variant), flags in FLAG_SCENES.items():
    CHECKS.setdefault(build, {})[variant] = lambda m, flags=flags: check(m, secondary_status='NO_ATTACK', **flags)

for (build, variant), (roles, secondary_roles, *options) in UNNAMED_ALT_SCENES.items():
    CHECKS.setdefault(build, {})[variant] = (
        lambda m, roles=roles, secondary_roles=secondary_roles, options=options:
        unnamed(m, roles, 'NO_ATTACK', secondary_roles, *options))
