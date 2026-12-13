"""A2 on the generated dam: timed victory, loss, route crossings, sale and station reveal."""
from checks.a1 import lost_counter
from modkit.parts import Obj, Script, Test

SCALE = 20.0
PHASE = 180.0 / SCALE                      # one phase of the plan: 3:00
RAZE_AT = 3 * PHASE + 4.0                  # the last phase has begun (the bench's seconds start a little after the mission's)
WON_AT = 4 * PHASE                         # the last phase's 3:00
WIN_BY = WON_AT + 14.0
FIRST, SECOND = 8.0, 18.0
LOSE_BY = SECOND + 14.0
PROBE_AT = 20.0                            # let the bench see the live baseline before it acts


def after(t, name, at, *actions):
    timer = f'A2 Test {name}'
    t.scripts += [Script(f'Test - arm {name}', [], [('SET_MILLISECOND_TIMER', timer, at)]),
                  Script(f'Test - {name}', [('TIMER_EXPIRED', timer)], list(actions))]


def raze(t, name, k, at):
    timer = f'Test Raze {k}'
    t.scripts += [Script(f'Test - raze set {k}', [], [('SET_MILLISECOND_TIMER', timer, at)]),
                  Script(f'Test - raze {k}', [('TIMER_EXPIRED', timer)], [('NAMED_KILL', name)])]


def accelerate(m):
    for s in m.scripts:
        s.do = [(a[0], a[1], a[2] / SCALE) if a[0] == 'SET_MILLISECOND_TIMER' else a for a in s.do]


def watch(t, seconds, every=2):
    t.bench = [('bench_watch', dict(seconds=seconds, every=every, sheet=False, lines=len(t.counters)))]
    return t


def look(t, m, site, at):
    after(t, f'look {site}', at, ('MOVE_CAMERA_TO', m.mark(site), 0.5, 0.0, 1.0, 1.0))


def win(m):
    accelerate(m)
    t = Test()
    for k, r in enumerate(m.roles('rocket')):
        raze(t, r.name, k, RAZE_AT + 0.5 * k)
    lost_counter(t)
    # the counters vanish when the mission ends: the lost flag can only be read before the end
    t.expect += [('输了', 0, '==', 0, WON_AT - 2), ('ENDED', WIN_BY, '', None)]
    return watch(t, WIN_BY, every=3)


def lose(m):
    t = Test(counters=[('CNV_A2_Lost_1', '坝段损失'), ('Test Lost', '输了')])
    after(t, 'west dam', FIRST, ('NAMED_KILL', m.role('dam w').name))
    after(t, 'foot dam', SECOND, ('NAMED_KILL', m.role('dam f').name))
    # Record the loss at its source, before the mission library can consume the flag.
    for script in m.scripts:
        if ('SET_FLAG', 'Mission Lost', 1) in script.do:
            script.do.append(('SET_COUNTER', 'Test Lost', 1))
    t.expect += [('坝段损失', 0, 'ever==', 1), ('输了', 0, '==', 0, SECOND - 1),
                 ('输了', SECOND, 'ever==', 1), ('ENDED', LOSE_BY, '', None)]
    return watch(t, LOSE_BY, every=0.5)


def mask(t, name, label, groups):
    """Latch one bit if any witness in that group satisfies its condition."""
    t.counters.append((name, label))
    for k, group in enumerate(groups):
        flag = f'{name} {k}'
        for j, cond in enumerate(group):
            t.scripts.append(Script(f'Test - {flag} {j}', [('FLAG', flag, 0), cond],
                                    [('SET_FLAG', flag, 1), ('INCREMENT_COUNTER', 1 << k, name)]))


def routes(m):
    """Read the first real wave of each line. Accelerate the clock, leaving movement at normal speed."""
    accelerate(m)
    t = Test()
    checkpoints = (('bridgeCrossing', 1, 'SovietAntiInfantryInfantry'),
                   ('highwayCrossing', 2, 'SovietAntiVehicleVehicleTech3'),
                   ('riverCrossing', 3, 'SovietAntiNavyShipTech1'),
                   ('beachCrossing', 4, 'SovietAntiNavyShipTech1'),
                   ('beachInland', 4, 'SovietAntiNavyShipTech1'))
    groups = []
    for area, wave, template in checkpoints:
        prefix = f'UNIT - CNV A2 W{wave}-1 {template} '
        names = sorted({act[1] for script in m.scripts for act in script.do
                        if act[0] == 'CREATE_NAMED_ON_TEAM_AT_WAYPOINT' and act[1].startswith(prefix)})
        assert names, (wave, template)
        groups.append([('NAMED_INSIDE_AREA', name, area) for name in names])
    groups.append([('NAMED_INSIDE_AREA', r.name, 'overlookZone') for r in m.roles('rocket')])
    mask(t, 'A2 Routes', '路线', groups)
    t.scripts.append(Script('Test - see routes', [], [('MAP_REVEAL_ALL_PERM', m.player('p1'))]))
    for at, site in ((5, 'highwayIn'), (19, 'bridgeMid'), (35, 'riverBend'),
                     (46, 'beachHold'), (65, 'overlook')):
        look(t, m, site, at)
    # Endings can hide the counters before the travelling waves reach each checkpoint.
    m.scripts = [s for s in m.scripts if s.name not in m.endings]
    m.endings.clear()
    t.expect += [('路线', 0, 'ever==', 63)]
    return watch(t, 120, every=3)


def lock(m):
    t = Test(counters=[('A2 Plants', '电厂')])
    kept = m.role('dam w').name
    control = 'A2 Test Plain Plant'
    t.objects.append(Obj('AlliedPowerPlant', *m.site('camp', 0, -230), name=control, site='camp'))
    t.scripts += [Script('Test - reset plants', [], [('SET_COUNTER', 'A2 Plants', 0)], once=False)]
    for k, plant in enumerate((kept, control)):
        t.scripts.append(Script(f'Test - plant {k}', [('NAMED_NOT_DESTROYED', plant)],
                                [('INCREMENT_COUNTER', 1 << k, 'A2 Plants')], once=False))
    after(t, 'sell plants', PROBE_AT, ('SELL_OBJECT', kept), ('SELL_OBJECT', control))
    look(t, m, 'campAirfield', 9)
    look(t, m, 'damWest', 28)
    t.expect += [('电厂', 1, '==', 3, 10), ('电厂', PROBE_AT + 6, '==', 1)]
    return watch(t, PROBE_AT + 16, every=1)


def reveal(m):
    t = Test()
    sentries = []
    for site, template in (('riverLook', 'SovietAntiInfantryInfantry'), ('lakeMouth', 'SovietAntiAirShip')):
        name = f'A2 Test Witness {site}'
        t.objects.append(Obj(template, *m.site(site), side='s1', name=name, site=site))
        sentries.append([('NAMED_DISCOVERED', m.player('p1'), name)])
    mask(t, 'A2 Vision', '视野', sentries)
    after(t, 'station down', PROBE_AT, ('NAMED_KILL', m.role('station').name))
    look(t, m, 'stationView', 9)
    t.expect += [('视野', 1, '==', 0, 11), ('视野', PROBE_AT + 10, '==', 3)]
    return watch(t, PROBE_AT + 18, every=1)


# the checks per build (core/modkit/registry.py): build name -> {check name: check(mission) -> Test}
CHECKS = {'a2': {'win': win, 'lose': lose, 'routes': routes, 'lock': lock, 'reveal': reveal}}
