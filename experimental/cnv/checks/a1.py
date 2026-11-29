"""The player replay and one live read of A1's street mechanics."""
import playcheck
from parts import NOT, Script, Test, square, status


BRIBE = 'Command_ActivateBribeSpecialPower'
CAPTURE = 'Command_CaptureBuilding'
CONSCRIPT = 'SovietAntiInfantryInfantry'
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
    """Read the live mission's ownership and visibility after real bribe, capture and training commands."""
    held = next(g.held_counter for g in m.objectives if g.title_text == '占领电站')
    t = Test(counters=[(held, '电站'), ('YardTaken', '收编'), ('YardEvidence', '进度')])
    m.scripts = [s for s in m.scripts if not any(a[:2] == ('DISPLAY_COUNTER', held) for a in s.do)]
    p1 = m.player('p1')
    unit = lambda part: m.role(part).name  # noqa: E731
    spy, engineer, barracks = map(unit, ('spy', 'engineer', 'sov_forward'))
    hands = [('FLAG', HAND_BACK, 1)]
    muster = [r.name for key, r in m.cast.items() if key.startswith('muster_')]
    donor, sentry = 'A1 Test Disguise Donor', 'A1 Test Gate Target'
    trained = 'UNITRef - A1 Trained Conscript'
    t.waypoints[donor] = m.site('spy_start', -60, 0)
    t.waypoints[sentry] = m.site('gate_main', -60, 0)
    mouth = 'A1 Test Bribe Point'
    # Inside the west lip: the ninth conscript (the north-east corner) is outside the stock 65 radius.
    t.waypoints[mouth] = m.site('forward_mouth', -13, 6)
    t.areas[mouth] = square(*t.waypoints[mouth], 5)
    start = 'Yard Start'
    at = lambda what: ('TIMER_EXPIRED', what)  # noqa: E731
    quiet = lambda who, on=1: ('UNIT_CHANGE_OBJECT_STATUS', who, status('NO_ATTACK'), on)  # noqa: E731
    t.scripts = [
        Script('Test - arm yard', hands, [
            ('SET_MILLISECOND_TIMER', start, 2.0),
            ('SET_MILLISECOND_TIMER', 'Yard P6', 29.0),
            ('UNIT_TELEPORT_TO_WAYPOINT', spy, m.mark('spy_start')),
            ('CREATE_NAMED_ON_TEAM_AT_WAYPOINT', donor, CONSCRIPT, m.team('s1'), donor),
            ('CREATE_NAMED_ON_TEAM_AT_WAYPOINT', sentry, CONSCRIPT, m.team('s1'), sentry),
            *map(quiet, [donor, sentry, *muster]),
            ('MOVE_CAMERA_TO', m.mark('forward_rally'), 0.5, 0., 1., 1.),
        ]),
        Script('Test - get disguise', [at(start)], [
            ('NAMED_ATTACK_NAMED', spy, donor),
            ('NAMED_GARRISON_SPECIFIC_BUILDING_INSTANTLY', unit('peace 1'), unit('st_p1')),
        ]),
        Script('Test - start alley', [('UNIT_HAS_MODELCONDITION', spy, 'DISGUISED')], [
            ('SET_COUNTER', 'YardApproach', 100), ('MOVE_NAMED_UNIT_TO', spy, m.mark(ALLEY[0])),
            ('UNIT_CHANGE_OBJECT_STATUS', spy, 'UNATTACKABLE', 1),
        ]),
    ]
    for site, following in zip(ALLEY, ALLEY[1:]):
        point = m.mark(site)
        t.areas[point] = square(*m.point(site), 18)
        # Isolate the bribe from combat on the last stretch out of the alley.
        order = ('UNIT_TELEPORT_TO_WAYPOINT', spy, mouth) if following == 'forward_mouth' else (
            'MOVE_NAMED_UNIT_TO', spy, m.mark(following))
        t.scripts.append(Script(f'Test - spy past {site}', [('NAMED_INSIDE_AREA', spy, point)], [order]))
    t.scripts += [
        Script('Test - spy at the mouth', [('NAMED_INSIDE_AREA', spy, mouth)], [
            ('SET_COUNTER', 'YardApproach', 200), ('NAMED_STOP', spy),
            ('SET_MILLISECOND_TIMER', 'Yard Bribe', 0.2),
        ]),
        Script('Test - bribe once', [at('Yard Bribe'), ('NAMED_NOT_DESTROYED', spy)], [
            ('SET_COUNTER', 'YardApproach', 300), ('NAMED_USE_COMMANDBUTTON_ABILITY', spy, BRIBE),
            ('SET_FLAG', 'Yard Bribed', 1),
        ]),
        Script('Test - engineer approaches', [('COUNTER', 'YardTaken', 3, 8)], [
            ('UNIT_CHANGE_OBJECT_STATUS', spy, 'UNATTACKABLE', 0),
            ('UNIT_CHANGE_OBJECT_STATUS', engineer, 'UNATTACKABLE', 1),
            ('UNIT_TELEPORT_TO_WAYPOINT', engineer, m.mark('spy_return')),
            ('SET_MILLISECOND_TIMER', 'Yard Capture', 0.5),
        ]),
        Script('Test - engineer captures', [at('Yard Capture')],
               [('NAMED_USE_COMMANDBUTTON_ABILITY_ON_NAMED', engineer, CAPTURE, barracks)]),
        Script('Test - captured barracks', [('NAMED_OWNED_BY_PLAYER', p1, barracks)], [
            ('SET_COUNTER', 'YardBarracks', 1), ('SET_MILLISECOND_TIMER', 'Yard Train', 1.0),
        ]),
        Script('Test - train from captured barracks', [at('Yard Train')], [
            ('NAMED_USE_COMMANDBUTTON_ABILITY', barracks, 'Command_Construct' + CONSCRIPT),
            ('SET_FLAG', 'Yard Training Ordered', 1),
        ]),
        # The recruits all have names. Find the factory's unnamed product even if recruits die around it.
        Script('Test - find trained conscript', [('FLAG', 'Yard Training Ordered', 1), ('COUNTER', 'YardBarracks', 2, 1)],
               [('SET_REF_TO_NEREST_TEAM_OF_UNNAMED_TYPE_OWNED_BY_PLAYER', CONSCRIPT, p1, m.team('s1'), trained)],
               once=False),
        Script('Test - trained conscript', [('NAMED_NOT_DESTROYED', trained)],
               [('SET_COUNTER', 'YardBarracks', 2), *[quiet(n, 0) for n in muster]]),
        Script('Test - take P6', [at('Yard P6')], [
            ('NAMED_EXIT_BUILDING', unit('garrison_p6')), ('NAMED_DELETE', unit('garrison_p6')),
            ('NAMED_GARRISON_SPECIFIC_BUILDING_INSTANTLY', unit('peace 2'), unit('st_p6')),
        ]),
        Script('Test - gate found too early', [('NAMED_DISCOVERED', p1, sentry),
                ('NAMED_OWNED_BY_PLAYER', p1, unit('st_p6'), NOT)], [('SET_COUNTER', 'YardGate', 20)]),
        Script('Test - gate discovered', [('NAMED_DISCOVERED', p1, sentry),
                ('NAMED_OWNED_BY_PLAYER', p1, unit('st_p6')), ('COUNTER', 'YardGate', 2, 0)],
               [('SET_COUNTER', 'YardGate', 10)]),
        # Ones: barracks owned / trained (1 / 2). Tens: gate found after P6 / too soon (1 / 2).
        # Hundreds: disguise acquired / at the mouth / bribe ordered (1 / 2 / 3).
        Script('Test - evidence', [], [('SET_COUNTER_TO_COUNTER', 'YardEvidence', 'YardBarracks'),
               ('COUNTER_MATH_COUNTER', 'YardEvidence', 0, 'YardGate'),
               ('COUNTER_MATH_COUNTER', 'YardEvidence', 0, 'YardApproach')], once=False),
    ]
    for man in muster:
        t.scripts.append(Script(f'Test - recruited {man}', [('FLAG', 'Yard Bribed', 1),
                                ('NAMED_OWNED_BY_PLAYER', p1, man)], [('INCREMENT_COUNTER', 1, 'YardTaken')]))
    t.expect = [('电站', 0, 'ever==', 1), ('电站', 0, 'ever==', 2), ('收编', 0, 'ever>=', 8),
                ('进度', 0, 'ever==', 312)]
    t.bench = [('bench_watch', dict(seconds=78, every=0.5, sheet=False, lines=3))]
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


CHECKS = {'a1': {'play': play, 'yard': yard, 'opening': opening}}
