"""The player replay and one live read of A1's street mechanics."""
import playcheck
from parts import NOT, Script, Test, square, status


BRIBE = 'Command_ActivateBribeSpecialPower'
MOLOTOV = 'Command_ToggleMolotovCocktailSpecialPower'
CAPTURE = 'Command_CaptureBuilding'
CONSCRIPT = 'SovietAntiInfantryInfantry'
SPY = 'AlliedInfiltrationInfantry'
HAND_BACK = 'CNV_A1_Scene_1'
ALLEY = ('spy_bend', 'spy_alley', 'spy_hill', 'spy_corner', 'spy_return', 'forward_mouth')


def lost_counter(t):
    """Shared by the A2, A8 and A9 checks."""
    t.counters.append(('Test Lost', '输了'))
    t.scripts += [Script('Test - lost zero', [], [('SET_COUNTER', 'Test Lost', 0)], once=False),
                  Script('Test - lost on', [('FLAG', 'Mission Lost', 1)], [('SET_COUNTER', 'Test Lost', 1)], once=False)]


class A1Play(playcheck.Compiler):
    def actions(self, event, now):
        _, verb, *args = event
        if verb == '占领' and len(args) == 2 and args[1].startswith('st_p'):
            return [('NAMED_GARRISON_SPECIFIC_BUILDING', man, self.m.role(args[1]).name)
                    for man in self.who(args[0], now)]
        return super().actions(event, now)


def play(m):
    test = Test()
    A1Play(m, test).play('a1')
    return test


def yard(m):
    """The spy branch's wiring in the simulator (simchecks; the bench version, the bribe and the capture played out,
    PASSed 11-29 at 23a4ea8b): the muster switched to the player at the bribe moment, the forward barracks at the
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


def hold(m):
    """A457's play, scripted: six peacekeepers garrison P1 and the dog walks there at the hand-back, then nobody moves.
    A second a reading of who holds P1 and what stands around it (A458: live, P1 empties ~30 s after it is taken)."""
    held = next(g.held_counter for g in m.objectives if g.title_text == '占领电站')
    m.scripts = [s for s in m.scripts if not any(a[:2] == ('DISPLAY_COUNTER', held) for a in s.do)]
    p1, s1 = m.player('p1'), m.player('s1')
    unit = lambda part: m.role(part).name  # noqa: E731
    plant, peace = unit('st_p1'), [unit(f'peace {i}') for i in range(1, 7)]
    near, door = 'A1 Test P1 Reach', 'A1 Test P1'
    t = Test(counters=[('HoldP1', '占活'), ('HoldHp', 'P1血'), ('HoldFoes', '兵熊'), ('HoldSide', '四面')])
    t.waypoints[door] = m.site('st_p1')
    t.areas[near] = square(*t.waypoints[door], 250)
    # 四面 (A459): peacekeepers standing by each side of P1, digits +x / +y / -x / -y (80 off the centre, 45 square)
    x0, y0 = t.waypoints[door]
    sides = [(f'A1 Test P1 side {k}', 10 ** (3 - k), dx, dy) for k, (dx, dy) in enumerate(((80, 0), (0, 80), (-80, 0), (0, -80)))]
    for area, _, dx, dy in sides:
        t.areas[area] = square(x0 + dx, y0 + dy, 45)
    ladder = lambda tpl, n: ('PLAYER_HAS_COMPARISON_UNIT_TYPE_IN_TRIGGER_AREA', s1, 3, n, tpl, near)  # noqa: E731
    # 占活: ones = peacekeepers alive, tens = P1 is the player's. 兵熊: conscripts in reach + 100 a bear.
    t.scripts = [
        Script('Test - hold P1', [('FLAG', HAND_BACK, 1)], [
            *[('NAMED_GARRISON_SPECIFIC_BUILDING', man, plant) for man in peace],
            ('MOVE_NAMED_UNIT_TO', unit('dog'), door), ('MOVE_NAMED_UNIT_TO', unit('spy'), m.mark('spy_start')),
            ('MOVE_CAMERA_TO', door, 0.5, 0., 1., 1.)]),
        Script('Test - read', [], [
            ('SET_COUNTER', 'HoldP1', 0), ('SET_COUNTER', 'HoldFoes', 0), ('SET_COUNTER', 'HoldSide', 0),
            ('SET_UNIT_HEALTH_PERCENTAGE_TO_COUNTER', plant, 'HoldHp')], once=False),
        Script('Test - P1 held', [('NAMED_OWNED_BY_PLAYER', p1, plant)], [('INCREMENT_COUNTER', 10, 'HoldP1')],
               once=False),
        *[Script(f'Test - alive {man}', [('NAMED_NOT_DESTROYED', man)], [('INCREMENT_COUNTER', 1, 'HoldP1')],
                 once=False) for man in peace],
        *[Script(f'Test - foes {tpl} {n}', [ladder(tpl, n)], [('INCREMENT_COUNTER', step, 'HoldFoes')], once=False)
          for tpl, step, top in ((CONSCRIPT, 1, 20), ('SovietScoutInfantry', 100, 4)) for n in range(1, top + 1)],
        *[Script(f'Test - side {area[-1]} {n}', [('PLAYER_HAS_COMPARISON_UNIT_TYPE_IN_TRIGGER_AREA', p1, 3, n,
                                                   'AlliedAntiInfantryInfantry', area)],
                 [('INCREMENT_COUNTER', step, 'HoldSide')], once=False) for area, step, _, _ in sides for n in range(1, 6)],
    ]
    t.expect = [('占活', 0, 'ever==', 16)]
    t.bench = [('bench_watch', dict(seconds=s, every=e, sheet=False, lines=4)) for s, e in ((40, 1), (60, .5), (100, 1))]
    return t


def fall(m):
    """A461: do the plant houses fall? One peacekeeper into P1 and one into P5 at the hand-back (P1 holds one), the rest
    stay home: the plan's coast tank shoots P5 (抢电站 + 10 s), the Molotov men burn P1 empty and on.
    血 = P1 / P5 health; 在 = 1000 P1 stands, 100 P5 stands, 10 P1 ours, 1 P5 ours; 敌 = conscripts in reach of P1
    + 100 the coast tank alive."""
    held = next(g.held_counter for g in m.objectives if g.title_text == '占领电站')
    m.scripts = [s for s in m.scripts if not any(a[:2] == ('DISPLAY_COUNTER', held) for a in s.do)]
    p1, s1 = m.player('p1'), m.player('s1')
    unit = lambda part: m.role(part).name  # noqa: E731
    one, five, tank = unit('st_p1'), unit('st_p5'), unit('coast_tank')
    near = 'A1 Test P1 Reach'
    t = Test(counters=[('FallHp1', 'P1血'), ('FallHp5', 'P5血'), ('FallUp', '在'), ('FallFoes', '敌')])
    t.areas[near] = square(*m.site('st_p1'), 250)
    t.scripts = [
        Script('Test - fall go', [('FLAG', HAND_BACK, 1)], [
            ('NAMED_GARRISON_SPECIFIC_BUILDING', unit('peace 1'), one),
            ('NAMED_GARRISON_SPECIFIC_BUILDING', unit('peace 2'), five)]),
        Script('Test - fall read', [], [
            ('SET_COUNTER', 'FallUp', 0), ('SET_COUNTER', 'FallFoes', 0),
            ('SET_UNIT_HEALTH_PERCENTAGE_TO_COUNTER', one, 'FallHp1'),
            ('SET_UNIT_HEALTH_PERCENTAGE_TO_COUNTER', five, 'FallHp5')], once=False),
        *[Script(f'Test - fall up {k}', [cond], [('INCREMENT_COUNTER', step, 'FallUp')], once=False)
          for k, (cond, step) in enumerate(((('NAMED_NOT_DESTROYED', one), 1000), (('NAMED_NOT_DESTROYED', five), 100),
                                            (('NAMED_OWNED_BY_PLAYER', p1, one), 10),
                                            (('NAMED_OWNED_BY_PLAYER', p1, five), 1)))],
        Script('Test - fall tank', [('NAMED_NOT_DESTROYED', tank)], [('INCREMENT_COUNTER', 100, 'FallFoes')],
               once=False),
        *[Script(f'Test - fall foes {n}', [('PLAYER_HAS_COMPARISON_UNIT_TYPE_IN_TRIGGER_AREA', s1, 3, n, CONSCRIPT,
                                            near)], [('INCREMENT_COUNTER', 1, 'FallFoes')], once=False)
          for n in range(1, 21)],
    ]
    t.expect = [('在', 0, 'ever==', 1111)]
    t.bench = [('bench_watch', dict(seconds=300, every=2, sheet=False, lines=4))]
    return t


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


CHECKS = {'a1': {'play': play, 'yard': yard, 'opening': opening, 'hold': hold, 'fall': fall}, 'a1old': {'play': play, 'open': opening, 'hold': hold, 'fall': fall},
          'a1old214': {'sight': sight_214, 'yard': yard_214}}
