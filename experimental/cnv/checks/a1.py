"""The player replay and one live read of A1's street mechanics."""
import playcheck
from parts import NOT, Script, Test, square, status


CONSCRIPT = 'SovietAntiInfantryInfantry'
SPY = 'AlliedInfiltrationInfantry'
HAND_BACK = 'CNV_A1_Scene_1'
ALLEY = ('spy_bend', 'spy_alley', 'spy_hill', 'spy_corner', 'spy_return', 'forward_mouth')


def lost_counter(t):
    """Shared by the A2, A8 and A9 checks."""
    t.counters.append(('Test Lost', '输了'))
    t.scripts += [Script('Test - lost zero', [], [('SET_COUNTER', 'Test Lost', 0)], once=False),
                  Script('Test - lost on', [('FLAG', 'Mission Lost', 1)], [('SET_COUNTER', 'Test Lost', 1)], once=False)]


def play(m):
    test = Test()
    playcheck.Compiler(m, test).play('a1')
    return test


def branch(m):
    """The spy branch's wiring in the simulator (simchecks; `yard` plays the bribe and the capture out on the bench):
    the muster switched to the player at the bribe moment, the forward barracks at the
    capture one; read the forward yard's waves, the Molotov and barracks lines (simchecks 'says') and a conscript
    trained there. 收编 recruits owned, 再出 a wave sent after the bribe, 出过 waves sent before it, 兵营 owned / trained
    (1 / 2)."""
    p1, sent = m.player('p1'), 'CNV_A1_Wave_1_Sent'
    barracks, trained = m.role('sov_forward').name, 'UNITRef - A1 Trained Conscript'
    muster = [r.name for key, r in m.cast.items() if key.startswith('muster_')]
    t = Test(counters=[('YardTaken', '收编'), ('YardAfter', '再出'), ('YardBefore', '出过'), ('YardBarracks', '兵营')])
    at = lambda what: ('TIMER_EXPIRED', what)  # noqa: E731
    t.scripts = [
        # a minute in: a wave or two is standing at the mouth; the capture a minute later (a wave's 50 s between)
        Script('Test - arm yard', [('FLAG', HAND_BACK, 1)], [('SET_MILLISECOND_TIMER', 'Yard Bribe', 60.0),
                                                              ('SET_MILLISECOND_TIMER', 'Yard Capture', 120.0)]),
        Script('Test - bribe', [at('Yard Bribe')], [*[('NAMED_TRANSFER_OWNERSHIP_PLAYER', n, p1) for n in muster],
                                                    ('SET_COUNTER_TO_COUNTER', 'YardBefore', sent)]),
        Script('Test - capture', [at('Yard Capture')], [('NAMED_TRANSFER_OWNERSHIP_PLAYER', barracks, p1)]),
        Script('Test - captured barracks', [('NAMED_OWNED_BY_PLAYER', p1, barracks)], [
            ('SET_COUNTER', 'YardBarracks', 1), ('SET_MILLISECOND_TIMER', 'Yard Train', 1.0)]),
        Script('Test - train', [at('Yard Train')], [
            ('NAMED_USE_COMMANDBUTTON_ABILITY', barracks, 'Command_Construct' + CONSCRIPT),
            ('SET_FLAG', 'Yard Training Ordered', 1)]),
        # the recruits all have names: the factory's product is the unnamed one
        Script('Test - find trained', [('FLAG', 'Yard Training Ordered', 1), ('COUNTER', 'YardBarracks', 2, 1)],
               [('SET_REF_TO_NEREST_TEAM_OF_UNNAMED_TYPE_OWNED_BY_PLAYER', CONSCRIPT, p1, m.team('s1'), trained)],
               once=False),
        Script('Test - trained', [('NAMED_NOT_DESTROYED', trained)], [('SET_COUNTER', 'YardBarracks', 2)]),
        *[Script(f'Test - recruited {n}', [('NAMED_OWNED_BY_PLAYER', p1, n)], [('INCREMENT_COUNTER', 1, 'YardTaken')])
          for n in muster],
        # the plan's 直到: no wave of the forward yard after the first recruit is the player's
        *[Script(f'Test - wave {i} after', [('COUNTER', 'YardTaken', 3, 1), ('COUNTER', 'YardBefore', 2, i - 1),
                                            ('COUNTER', sent, 3, i)], [('SET_COUNTER', 'YardAfter', 1)])
          for i in range(1, 13)],
    ]
    t.expect = [('收编', 0, 'ever==', len(muster)), ('出过', 0, 'ever>=', 1), ('再出', 0, '==', 0),
                ('兵营', 0, 'ever==', 2)]
    return t


def grab(m):
    """抢电站's wiring in the simulator (simchecks, fight off): at the hand-back P1 is switched to the player, P5 40 s
    later, P4 at 60 s, P6 at 80 s (the fourth: the segment ends); the dog walks into P2. 占 = plants owned + 10 Tanya
    by the teleporter (里应外合 begun); 出动 = 1 the coast tank left home + 10 the woods bear left its post; 东波 /
    西波 = dock waves sent."""
    p1, unit = m.player('p1'), (lambda part: m.role(part).name)  # noqa: E731
    plants = [unit(f'st_p{k}') for k in (1, 5, 4, 6)]
    dock_x, dock_y = m.site('sov_dock_e')
    bear = m.find(unit('woods_bear'))
    t = Test(counters=[('GrabHeld', '占'), ('GrabOut', '出动'), ('GrabEast', '东波'), ('GrabWest', '西波')])
    t.areas['A1 Test Tank Home'] = square(dock_x + 187, dock_y - 250, 150)
    t.areas['A1 Test Bear Post'] = square(bear.x, bear.y, 100)
    t.areas['A1 Test Pad'] = square(*m.site('tele_pad'), 300)
    t.waypoints['A1 Test P2'] = m.site('st_p2')
    at = lambda what: ('TIMER_EXPIRED', what)  # noqa: E731
    t.scripts = [
        Script('Test - grab go', [('FLAG', HAND_BACK, 1)], [
            ('NAMED_TRANSFER_OWNERSHIP_PLAYER', plants[0], p1), ('MOVE_NAMED_UNIT_TO', unit('dog'), 'A1 Test P2'),
            *[('SET_MILLISECOND_TIMER', f'Grab {k}', s) for k, s in ((1, 40.0), (2, 60.0), (3, 80.0))]]),
        *[Script(f'Test - grab {k}', [at(f'Grab {k}')], [('NAMED_TRANSFER_OWNERSHIP_PLAYER', plants[k], p1)])
          for k in (1, 2, 3)],
        Script('Test - grab read', [], [('SET_COUNTER', 'GrabHeld', 0), ('SET_COUNTER', 'GrabOut', 0),
                                        ('SET_COUNTER_TO_COUNTER', 'GrabEast', 'CNV_A1_Wave_2_Sent'),
                                        ('SET_COUNTER_TO_COUNTER', 'GrabWest', 'CNV_A1_Wave_3_Sent')], once=False),
        *[Script(f'Test - grab held {k}', [('NAMED_OWNED_BY_PLAYER', p1, n)], [('INCREMENT_COUNTER', 1, 'GrabHeld')],
                 once=False) for k, n in enumerate(plants)],
        *[Script(f'Test - grab {label}', [cond], [('INCREMENT_COUNTER', step, counter)], once=False)
          for label, cond, step, counter in (
              ('tanya', ('PLAYER_HAS_COMPARISON_UNIT_TYPE_IN_TRIGGER_AREA', p1, 3, 1, 'AlliedCommandoTech1',
                         'A1 Test Pad'), 10, 'GrabHeld'),
              ('tank', ('NAMED_OUTSIDE_AREA', unit('coast_tank'), 'A1 Test Tank Home'), 1, 'GrabOut'),
              ('bear', ('NAMED_OUTSIDE_AREA', unit('woods_bear'), 'A1 Test Bear Post'), 10, 'GrabOut'))],
    ]
    t.expect = [('占', 0, 'ever==', 14), ('出动', 0, 'ever==', 11), ('东波', 0, 'ever>=', 2), ('西波', 0, 'ever>=', 2)]
    return t


def docks(m):
    """码头两路's wiring in the simulator (simchecks, fight off; the attack on the west barracks is the run script's
    '打', 10 s after the hand-back): P1 switched to the player at +40 (the segment begins), the east barracks killed at
    +100, the west at +170. 东波 / 西波 = dock waves sent; 码头 = 1 east down + 10 west down + 100 the bonus done +
    1000 done with the west still up; 查 = 100 an east wave was out before P1 was ours (the attack started them) + 1 an
    east wave after its barracks fell + 10 a west one."""
    p1, unit = m.player('p1'), (lambda part: m.role(part).name)  # noqa: E731
    east, west, plant = unit('sov_dock_e'), unit('sov_dock_w'), unit('st_p1')
    done = next(f'CNV_A1_{g.name.split()[0]}_Done' for g in m.objectives if g.title_text == '摧毁码头兵营')
    t = Test(counters=[('DockEast', '东波'), ('DockWest', '西波'), ('DockDown', '码头'), ('DockAfter', '查')])
    at = lambda what: ('TIMER_EXPIRED', what)  # noqa: E731
    sent = {'East': 'CNV_A1_Wave_2_Sent', 'West': 'CNV_A1_Wave_3_Sent'}
    t.scripts = [
        Script('Test - docks go', [('FLAG', HAND_BACK, 1)], [
            *[('SET_MILLISECOND_TIMER', f'Docks {k}', s) for k, s in (('P1', 40.0), ('East', 100.0), ('West', 170.0))]]),
        Script('Test - docks P1', [at('Docks P1')], [('NAMED_TRANSFER_OWNERSHIP_PLAYER', plant, p1),
                                                     ('SET_COUNTER_TO_COUNTER', 'DockEarly', sent['East'])]),
        *[Script(f'Test - docks kill {k}', [at(f'Docks {k}')], [('SET_COUNTER_TO_COUNTER', f'Dock{k}At', sent[k]),
                                                                 ('NAMED_KILL', n)]) for k, n in (('East', east), ('West', west))],
        Script('Test - docks read', [], [('SET_COUNTER', 'DockDown', 0),
                                         ('SET_COUNTER_TO_COUNTER', 'DockEast', sent['East']),
                                         ('SET_COUNTER_TO_COUNTER', 'DockWest', sent['West'])], once=False),
        *[Script(f'Test - docks down {k}', cond, [('INCREMENT_COUNTER', step, 'DockDown')], once=False)
          for k, (cond, step) in enumerate(((([('NAMED_DESTROYED', east)]), 1), ([('NAMED_DESTROYED', west)], 10),
                                            ([('FLAG', done, 1)], 100),
                                            ([('FLAG', done, 1), ('NAMED_NOT_DESTROYED', west)], 1000)))],
        # a wave sent after its barracks fell: the count at the kill is i - 1, the count now i
        *[Script(f'Test - docks after {k} {i}', [('NAMED_DESTROYED', n), ('COUNTER', f'Dock{k}At', 2, i - 1),
                                                 ('COUNTER', sent[k], 3, i)], [('INCREMENT_COUNTER', step, 'DockAfter')])
          for k, n, step in (('East', east, 1), ('West', west, 10)) for i in range(1, 14)],
        Script('Test - docks early', [('COUNTER', 'DockEarly', 3, 1)], [('INCREMENT_COUNTER', 100, 'DockAfter')]),
    ]
    t.expect = [('码头', 0, 'ever==', 111), ('码头', 0, '<', 1000), ('查', 0, 'ever==', 100), ('查', 0, '<=', 100)]
    return t


def fort(m):
    """里应外合's wiring in the simulator (simchecks, fight off): at the hand-back P1, P5, P4, P6 go to the player 5 s
    apart (the fourth starts the segment), the gate is killed at +60, fort_base switched to the player at +90.
    段 = 1 里应外合 begun + 10 桥头 begun + 100 桥头 begun with the fortress not ours or the gate up; 谭 = Tanya by the
    teleporter (+ 10 a conscript within the pad's 300, + 100 a hammer tank there: the pressure, read with the fight on,
    --script "0 旗标 x 0"); 门 = the gate down; 车 = the first truck left the convoy yard."""
    p1, unit = m.player('p1'), (lambda part: m.role(part).name)  # noqa: E731
    plants, gate, base = [unit(f'st_p{k}') for k in (1, 5, 4, 6)], unit('gate'), unit('fort_base')
    t = Test(counters=[('FortStage', '段'), ('FortTanya', '谭'), ('FortGate', '门'), ('FortTruck', '车')])
    t.areas['A1 Test Pad'] = square(*m.site('tele_pad'), 300)
    t.areas['A1 Test Yard'] = square(*m.site('convoy_yard'), 200)
    at = lambda what: ('TIMER_EXPIRED', what)  # noqa: E731
    t.scripts = [
        Script('Test - fort go', [('FLAG', HAND_BACK, 1)], [
            *[('SET_MILLISECOND_TIMER', f'Fort {k}', s) for k, s in (('0', 5.0), ('1', 10.0), ('2', 15.0), ('3', 20.0),
                                                                    ('gate', 60.0), ('base', 90.0))]]),
        *[Script(f'Test - fort {k}', [at(f'Fort {k}')], [('NAMED_TRANSFER_OWNERSHIP_PLAYER', n, p1)])
          for k, n in enumerate(plants)],
        Script('Test - fort gate', [at('Fort gate')], [('NAMED_KILL', gate)]),
        Script('Test - fort base', [at('Fort base')], [('NAMED_TRANSFER_OWNERSHIP_PLAYER', base, p1)]),
        Script('Test - fort read', [], [('SET_COUNTER', c, 0) for c in ('FortStage', 'FortTanya', 'FortGate', 'FortTruck')],
               once=False),
        *[Script(f'Test - fort foes {tpl} {n}', [('PLAYER_HAS_COMPARISON_UNIT_TYPE_IN_TRIGGER_AREA', m.player('s1'), 3, n,
                                                  tpl, 'A1 Test Pad')], [('INCREMENT_COUNTER', step, 'FortTanya')],
                 once=False) for tpl, step in ((CONSCRIPT, 10), ('SovietAntiVehicleVehicleTech1', 100)) for n in range(1, 6)],
        *[Script(f'Test - fort count {k}', cond, [('INCREMENT_COUNTER', step, counter)], once=False)
          for k, (cond, step, counter) in enumerate((
              ([('FLAG', 'CNV_A1_Phase_4', 1)], 1, 'FortStage'), ([('FLAG', 'CNV_A1_Phase_5', 1)], 10, 'FortStage'),
              ([('FLAG', 'CNV_A1_Phase_5', 1), ('NAMED_OWNED_BY_PLAYER', p1, base, NOT)], 100, 'FortStage'),
              ([('FLAG', 'CNV_A1_Phase_5', 1), ('NAMED_NOT_DESTROYED', gate)], 100, 'FortStage'),
              ([('PLAYER_HAS_COMPARISON_UNIT_TYPE_IN_TRIGGER_AREA', p1, 3, 1, 'AlliedCommandoTech1', 'A1 Test Pad')],
               1, 'FortTanya'),
              ([('NAMED_DESTROYED', gate)], 1, 'FortGate'),
              ([('NAMED_OUTSIDE_AREA', unit('truck 1'), 'A1 Test Yard')], 1, 'FortTruck')))],
    ]
    t.expect = [('段', 0, 'ever==', 11), ('段', 0, '<', 100), ('谭', 0, 'ever==', 1), ('谭', 0, 'ever>=', 121),
                ('门', 0, 'ever==', 1),
                ('车', 0, 'ever==', 1)]
    return t


def bridge(m, late=0.0, over=0):
    """桥头's wiring in the simulator (simchecks, fight off): fort's run into 桥头, then both escorts at the toll killed
    20 s after the convoy stopped there (early) or `late` s after it was sent on, the trucks leaving the toll one by
    one (escape: all `over` by then; partial: one over, the next on the road, the last not gone; midway: the first
    still on the road to convoy_escape, so it stops where it is). 桥 = 1 桥头 begun + 10 收尾 begun;
    到 = trucks at convoy_escape; 停 = 1 the convoy stopped + 10 sent on; 标 = 1 the objective done + 10 the bonus."""
    t = fort(m)
    unit = lambda part: m.role(part).name  # noqa: E731
    done = {g.title_text: f'CNV_A1_{g.name.split()[0]}_Done' for g in m.objectives}
    t.counters = [('BridgeStage', '桥'), ('BridgeArrived', '到'), ('BridgeHalt', '停'), ('BridgeGoal', '标')]
    t.scripts += [
        Script('Test - bridge kill at', [('FLAG', 'CNV_A1_Resumed' if late else 'CNV_A1_Halted', 1)],
               [('SET_MILLISECOND_TIMER', 'Bridge kill', late or 20.0)]),
        Script('Test - bridge kill', [('TIMER_EXPIRED', 'Bridge kill')], [('NAMED_KILL', unit(r)) for r in ('toll_tank', 'toll_troop')]),
        Script('Test - bridge read', [], [('SET_COUNTER', c, 0) for c in ('BridgeStage', 'BridgeHalt', 'BridgeGoal')] +
               [('SET_COUNTER_TO_COUNTER', 'BridgeArrived', 'CNV_A1_Arrived')], once=False),
        *[Script(f'Test - bridge {k}', [('FLAG', flag, 1)], [('INCREMENT_COUNTER', step, counter)], once=False)
          for k, (flag, step, counter) in enumerate((
              ('CNV_A1_Phase_5', 1, 'BridgeStage'), ('CNV_A1_Phase_6', 10, 'BridgeStage'),
              ('CNV_A1_Halted', 1, 'BridgeHalt'), ('CNV_A1_Resumed', 10, 'BridgeHalt'),
              (done['清除收费站护卫'], 1, 'BridgeGoal'), (done['完整截获三辆货车'], 10, 'BridgeGoal')))],
    ]
    # On the late runs, allow through s245 (all three can arrive in escape) plus 5 s, before the win hides the counters.
    late_arrivals_until = 250
    # The new opening hands back earlier. Once the game ends its HUD returns None, not a zero reading.
    early_until = 200
    t.expect = [('桥', 0, 'ever==', 11), ('标', 0, 'ever==', 1 if over else 11)] + (
        [('到', 0, 'ever==', over), ('到', 0, '<', over + 1, late_arrivals_until),
         ('停', 0, 'ever>=', 10), ('标', 0, '<', 10, 240)]
        if over else
        [('到', 0, '<', 1, late_arrivals_until), ('停', 0, 'ever==', 11)] if late else
        [('到', 0, '<', 1, early_until), ('停', 0, 'ever==', 1), ('停', 0, '<', 10, early_until)])
    return t


MIDWAY = 5.0


def escape(m):
    return bridge(m, late=40.0, over=3)


def partial(m):
    return bridge(m, late=14.0, over=1)


def midway(m):
    return bridge(m, late=MIDWAY)


TARGETS = ('gate_test', 'lombard_test')
GATE_REVEAL = 'p6_gate_reveal'
MUSTER = (-80 / 3, 0, 80 / 3)


def probe_put(m, template, site, role, side='p1', dx=0, dy=0):
    return m.put(template, site, dx, dy, role=role, side=side, name='A1 Probe ' + role).name


def probe_mark(m, site):
    m.waypoint(site, 'A1 Probe ' + site, site)
    return m.mark(site)


def probe_quiet(who):
    return ('UNIT_CHANGE_OBJECT_STATUS', who, status('NO_ATTACK'), 1)


def probe_watch(t, seconds, every=1):
    t.bench.append(('bench_watch', dict(seconds=seconds, every=every, sheet=False, lines=len(t.counters))))


def probe_view(m, site):
    return ('MOVE_CAMERA_TO', probe_mark(m, site), 0.5, 0.0, 1.0, 1.0)


def sight_214(m):
    """The empty-building reading comes first because NAMED_DISCOVERED is sticky."""
    p1 = m.player('p1')
    p6 = m.strongpoint('st_p6')
    held = ('NAMED_OWNED_BY_PLAYER', p1, p6)
    m.areas[GATE_REVEAL] = list(m.map.REGIONS[GATE_REVEAL])
    m.scripts.append(Script('Reveal the main gate when the player holds P6', [held],
                            [('MAP_REVEAL_PERMANENTLY_IN_TRIGGER', GATE_REVEAL, p1, GATE_REVEAL)]))
    viewer = probe_put(m, 'AlliedAntiInfantryInfantry', 'start', 'viewer')
    targets = {site: probe_put(m, CONSCRIPT, site, site, 's1') for site in TARGETS}
    t = Test(counters=[('SightPhase', '阶段'), ('SightEmpty', '空楼'), ('SightHeld', '驻军')])
    t.scripts = [
        Script('Test - sight start', [], [probe_view(m, 'gate_test'), *map(probe_quiet, targets.values()),
                                          ('SET_COUNTER', 'SightEmpty', 0), ('SET_COUNTER', 'SightHeld', 0),
                                          ('SET_COUNTER', 'SightPhase', 1),
                                          ('SET_MILLISECOND_TIMER', 'SightGarrison', 6.0),
                                          ('SET_MILLISECOND_TIMER', 'SightLombard', 11.0)]),
        Script('Test - garrison P6', [('TIMER_EXPIRED', 'SightGarrison')],
               [('NAMED_GARRISON_SPECIFIC_BUILDING_INSTANTLY', viewer, m.strongpoint('st_p6'))]),
        Script('Test - viewer enclosed', [('UNIT_HAS_OBJECT_STATUS', viewer, status('ENCLOSED')),
                                          held],
               [('SET_COUNTER', 'SightPhase', 2)]),
        Script('Test - view Lombard', [('TIMER_EXPIRED', 'SightLombard'), ('COUNTER', 'SightPhase', 2, 2)],
               [probe_view(m, 'lombard_test'), ('SET_COUNTER', 'SightPhase', 3)]),
    ]
    for bit, (site, target) in enumerate(targets.items()):
        seen = ('NAMED_DISCOVERED', p1, target)
        for count, phase in (('SightEmpty', ('COUNTER', 'SightPhase', 2, 1)),
                             ('SightHeld', ('COUNTER', 'SightPhase', 3, 2))):
            t.scripts.append(Script(f'Test - {count} {site}', [phase, seen], [('INCREMENT_COUNTER', 1 << bit, count)]))
    # Empty discoveries only accumulate before garrisoning. Read the latch once the HUD has settled;
    # during the camera cut OCR can put the held row's 3 on the empty row.
    t.expect = [('阶段', 0, 'ever==', 1), ('阶段', 0, 'ever==', 3),
                ('空楼', 15, '==', 0), ('驻军', 0, 'ever==', 3)]
    probe_watch(t, 42, 0.5)
    return t


def probe_route(m, t, unit, sites, counter, first, radius, end_radius=6):
    """Issue each leg normally, then require the unit to reach its checkpoint before ordering another."""
    for index, site in enumerate(sites, first):
        reached = probe_mark(m, site)
        t.areas[reached] = square(*m.point(site), radius if index < first + len(sites) - 1 else end_radius)
        done = [('SET_COUNTER', counter, index + 1)]
        if index < first + len(sites) - 1:
            done.append(('MOVE_NAMED_UNIT_TO', unit, probe_mark(m, sites[index - first + 1])))
        t.scripts.append(Script(f'Test - {counter} {site}',
                                [('COUNTER', counter, 2, index), ('NAMED_INSIDE_AREA', unit, reached)], done))


def yard_214(m):
    p1, s1 = m.player('p1'), m.player('s1')
    spy = probe_put(m, SPY, 'spy_start', 'spy')
    donor = probe_put(m, CONSCRIPT, 'spy_start', 'disguise donor', 's1', -60)
    engineer = probe_put(m, 'AlliedEngineer', 'start', 'engineer')
    probe_put(m, 'SovietBarracks', 'sov_forward', 'barracks', 's1')
    group = [probe_put(m, CONSCRIPT, 'forward_rally', f'muster {i}', 's1', dx, dy)
             for i, (dx, dy) in enumerate((x, y) for y in MUSTER for x in MUSTER)]
    guards = {m.strongpoint(site): probe_put(m, CONSCRIPT, site, 'guard ' + site, 's1')
              for site in ('fwd_n_2', 'fwd_n_3')}
    disguise = ('UNIT_HAS_MODELCONDITION', spy, 'DISGUISED')
    at_mouth = len(ALLEY) + 1
    t = Test(counters=[('SpyRoute', '巷段'), ('SpyAlarm', '暴露'), ('SpyTaken', '收编'),
                       ('Engineer', '工兵')])
    t.scripts = [
        Script('Test - yard setup', [], [probe_view(m, 'spy_start'), probe_quiet(donor), *map(probe_quiet, group),
                                         ('PLAYER_SET_MONEY', p1, 4000), ('PLAYER_SET_MONEY', s1, 0),
                                         ('SET_MILLISECOND_TIMER', 'YardSetup', 3.0),
                                         *[('NAMED_GARRISON_SPECIFIC_BUILDING_INSTANTLY', guard, house)
                                           for house, guard in guards.items()]]),
        Script('Test - get disguise', [('TIMER_EXPIRED', 'YardSetup'), ('COUNTER', 'YardGuards', 2, len(guards))],
               [('NAMED_ATTACK_NAMED', spy, donor)]),
        Script('Test - start alley', [disguise, ('COUNTER', 'YardGuards', 2, len(guards))],
               [('NAMED_DELETE', donor), ('SET_COUNTER', 'SpyRoute', 1),
                ('CAMERA_FOLLOW_NAMED', spy, 0, 300.0),
                ('MOVE_NAMED_UNIT_TO', spy, probe_mark(m, ALLEY[0]))]),
    ]
    for house, guard in guards.items():
        t.scripts.append(Script('Test - occupied ' + house, [('NAMED_OWNED_BY_PLAYER', s1, house),
                               ('UNIT_HAS_OBJECT_STATUS', guard, status('ENCLOSED'))],
                                [('INCREMENT_COUNTER', 1, 'YardGuards')]))
    for value, condition in ((1, ('NAMED_ATTACKED_BY_PLAYER', spy, s1)),
                             (10, (*disguise, 'NOT')), (100, ('NAMED_DESTROYED', spy))):
        t.scripts.append(Script(f'Test - spy alarm {value}', [('COUNTER', 'SpyRoute', 3, 1),
                                ('FLAG', 'BribeCast', 0), condition],
                                [('INCREMENT_COUNTER', value, 'SpyAlarm')]))
    # Stop at the yard-side lip of the mouth. The engine's move can continue into the muster past this checkpoint.
    probe_route(m, t, spy, ALLEY, 'SpyRoute', 1, 18, 15)
    mouth = m.mark('forward_mouth')
    x, y = m.point('forward_mouth')
    t.areas[mouth] = [(x - 15, y), (x + 15, y), (x + 15, y + 15), (x - 15, y + 15)]
    t.scripts += [
        Script('Test - bribe at mouth', [('COUNTER', 'SpyRoute', 2, at_mouth), ('NAMED_NOT_DESTROYED', spy),
                                        ('NAMED_INSIDE_AREA', spy, mouth)],
               [('NAMED_STOP', spy), ('SET_COUNTER', 'SpyRoute', at_mouth + 1),
                ('CAMERA_STOP_FOLLOW',), probe_view(m, 'forward_rally'),
                ('NAMED_USE_COMMANDBUTTON_ABILITY', spy, 'Command_ActivateBribeSpecialPower'),
                ('SET_FLAG', 'BribeCast', 1), ('SET_MILLISECOND_TIMER', 'AfterBribe', 2.0)]),
    ]
    for unit in group:
        t.scripts.append(Script('Test - taken ' + unit, [('FLAG', 'BribeCast', 1),
                                 ('NAMED_OWNED_BY_PLAYER', p1, unit)], [('INCREMENT_COUNTER', 1, 'SpyTaken')]))
    # The engineer starts at the last alley bend. Leave all nine men in play after the bribe.
    t.areas['Probe Barracks Door'] = square(*m.site('barracks_door'), 8)
    t.scripts += [
        Script('Test - restore muster weapons', [('TIMER_EXPIRED', 'AfterBribe')],
               [*(('UNIT_CHANGE_OBJECT_STATUS', unit, status('NO_ATTACK'), 0) for unit in group),
                ('UNIT_TELEPORT_TO_WAYPOINT', engineer, m.mark('spy_return')),
                ('SET_MILLISECOND_TIMER', 'EngineerGo', 0.5)]),
        Script('Test - engineer from the alley', [('TIMER_EXPIRED', 'EngineerGo')],
               [('SET_COUNTER', 'Engineer', 1), ('MOVE_NAMED_UNIT_TO', engineer, probe_mark(m, 'barracks_door'))]),
        Script('Test - engineer at door', [('COUNTER', 'Engineer', 2, 1),
                                          ('NAMED_INSIDE_AREA', engineer, 'Probe Barracks Door'),
                                          ('NAMED_NOT_DESTROYED', engineer)],
               [('SET_COUNTER', 'Engineer', 2)]),
        Script('Test - engineer killed', [('COUNTER', 'Engineer', 2, 1), ('NAMED_DESTROYED', engineer)],
               [('SET_COUNTER', 'Engineer', 3)]),
    ]
    # The alarm latches. Check from s3 to skip startup HUD OCR noise without dropping an alley event.
    t.expect = [('巷段', 0, 'ever==', at_mouth + 1), ('暴露', 3, '==', 0),
                ('收编', 0, 'ever>=', 6), ('工兵', 0, 'ever==', 2)]
    probe_watch(t, 45, 0.5)
    return t


def opening(m):
    """The opening scene (user 11-29): a frame a second for the camera and the captions, the hand-back, and how many of
    the two houses behind the forward barracks the conscripts ran into on camera (the house is the first passenger's)."""
    t = Test(counters=[('OpenBack', '交还'), ('OpenIn', '进楼')])
    s1 = m.player('s1')
    t.scripts = [Script('Test - open zero', [], [('SET_COUNTER', 'OpenIn', 0), ('SET_COUNTER', 'OpenBack', 0)],
                        once=False),
                 Script('Test - open back', [('FLAG', HAND_BACK, 1)], [('SET_COUNTER', 'OpenBack', 1)], once=False)]
    t.scripts += [Script(f'Test - open in {h}', [('NAMED_OWNED_BY_PLAYER', s1, m.role(h).name)],
                         [('INCREMENT_COUNTER', 1, 'OpenIn')], once=False) for h in ('fwd_n_2', 'fwd_n_3')]
    t.expect = [('交还', 0, 'ever==', 1), ('进楼', 0, 'ever==', 2)]
    # menu_frames: the scene itself is archived (the watch starts only once the HUD is up)
    t.bench = [('bench_start', dict(menu_frames=1)), ('bench_watch', dict(seconds=20, every=1, sheet=True, lines=2))]
    return t


CHECKS = {'a1': {'play': play, 'branch': branch, 'opening': opening, 'grab': grab, 'docks': docks, 'fort': fort, 'bridge': bridge, 'escape': escape, 'partial': partial, 'midway': midway}, 'a1old': {'play': play, 'open': opening},
          'a1old214': {'sight': sight_214, 'yard': yard_214}}
