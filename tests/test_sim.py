"""The plan simulator (lab/core/simhost/sim.py, simstatic.py): the game's script semantics on small missions of our
own (timers, flags, NOT, moving along the map, the player's script of events, stuck), the known traps it carries
(the S5 fleet past the open lock loses at once), every level running with nothing it does not know, and the static
half finding what can never happen."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'lab' / 'core'))
sys.path.insert(0, str(ROOT / 'lab' / 'campaign'))
from modkit import parts  # noqa: E402
from simhost import sim  # noqa: E402
from simhost import simchecks  # noqa: E402
from analysis import simstatic  # noqa: E402
import engine.objects.locomotion as simlocomotion  # noqa: E402
from engine.orders import order as simorder  # noqa: E402
from maps import festival  # noqa: E402
from modkit.parts import NOT, Mission, Script, square  # noqa: E402

WON = ('SET_FLAG', sim.WON, 1)
LOST = ('SET_FLAG', sim.LOST, 1)


def mission(scripts, endings=()):
    m = Mission(name='T', map=festival, scripts=list(scripts))
    m.endings = list(endings)
    return m


def test_a_timer_then_a_flag_then_the_win():
    m = mission([Script('go', [], [('SET_MILLISECOND_TIMER', 'T go', 10.0)]),
                 Script('half', [('TIMER_EXPIRED', 'T go')], [('SET_FLAG', 'F', 1)]),
                 Script('win', [('FLAG', 'F', 1)], [WON])], ['win'])
    s = sim.Sim(m).run()
    assert s.ending[0] == '赢' and abs(s.ending[1] - 10.0) <= sim.DT


def test_not_and_a_once_script_fire_once():
    m = mission([Script('count', [('FLAG', 'F', 1, NOT)], [('INCREMENT_COUNTER', 1, 'C')]),
                 Script('again', [('COUNTER', 'C', 3, 1)], [('INCREMENT_COUNTER', 1, 'D')], once=False),
                 Script('win', [('COUNTER', 'D', 3, 4)], [WON])], ['win'])
    s = sim.Sim(m).run()
    assert s.counters['C'] == 1 and s.ending[0] == '赢'            # the once-script one time, the other each tick


def test_a_unit_walks_the_map_at_its_speed():
    """A warrior (speed 50) from the start to the west field along the ground; the area there sees it come."""
    m = mission([Script('make', [], [('CREATE_NAMED_ON_TEAM_AT_WAYPOINT', 'W', 'JapanAntiInfantryInfantry',
                                      'Soviet_1/teamSoviet_1', 'A'), ('MOVE_NAMED_UNIT_TO', 'W', 'B')]),
                 Script('win', [('NAMED_INSIDE_AREA', 'W', 'Goal')], [WON])], ['win'])
    a, b = festival.SITES['start'], festival.SITES['west field']
    m.waypoints = {'A': (a.x, a.y), 'B': (b.x, b.y)}
    m.areas = {'Goal': square(b.x, b.y, 100)}
    s = sim.Sim(m).run()
    straight = ((a.x - b.x) ** 2 + (a.y - b.y) ** 2) ** 0.5
    assert s.ending[0] == '赢' and straight / 50 - 3 <= s.ending[1] <= 1.6 * straight / 50


def test_a_cryo_beam_slows_by_steps_then_freezes_and_a_frozen_unit_breaks_at_a_touch():
    """ALIGN 'freeze' (INFERRED from the SDK data): the cryocopter's beam (75 a second) against a Hammer tank (550,
    BaseVehicle's tracker melting 25 a second): speed 80 % from 110 cold, ... frozen at 550 -- stopped, silent,
    CryoBeamFrozenArmor (90000 %): a peacekeeper's shotgun (26.7 a second, 20 s for 550) kills it within a second."""
    m = mission([])
    s = sim.Sim(m)
    a = festival.SITES['west field']
    s.add('cop', 'AlliedSupportAircraft', s.foe, a.x, a.y)
    tank = s.add('tank', 'SovietAntiVehicleVehicleTech1', s.human, a.x + 100, a.y)
    s.run(3)
    # the Hammer's campaign speed (CampaignOverrides: 60, not its base 75 -- engine_topple; the unit table reads
    # the override since round 139)
    assert tank.cold_step == 0 and abs(tank.speed - 0.8 * 60.0) < 1e-6
    s.run(13)
    assert 'UNDER_FROZEN' in tank.status and tank.speed == 0 and tank.alive and tank.hp == tank.max_hp
    s.add('gi', 'AlliedAntiInfantryInfantry', s.foe, a.x + 130, a.y)
    s.run(14)
    assert not tank.alive


def test_an_unnamed_create_makes_a_new_object_each_time_on_the_team():
    """CREATE_UNNAMED_ON_TEAM_AT_WAYPOINT (was ignored): each action one more object, no name, on that team at the
    waypoint; an unnamed-type reference finds it (it is unnamed: '#'). On Soviet_4: Soviet_1's would be taken off the
    team after the first frame (the container's Lib_Skirmish_Setup: test_the_containers_ai_players_lose_their_teams)."""
    team = 'Soviet_4/teamSoviet_4'
    m = mission([Script('make', [], [('CREATE_UNNAMED_ON_TEAM_AT_WAYPOINT', 'JapanAntiInfantryInfantry', team, 'A'),
                                     ('CREATE_UNNAMED_ON_TEAM_AT_WAYPOINT_WITH_ORIENTATION', 'JapanAntiInfantryInfantry',
                                      team, 'A', 90.0),
                                     ('SET_REF_TO_NEREST_TEAM_OF_UNNAMED_TYPE_OWNED_BY_PLAYER',
                                      'JapanAntiInfantryInfantry', 'Soviet_4', team, 'R')])])
    a = festival.SITES['start']
    m.waypoints = {'A': (a.x, a.y)}
    s = sim.Sim(m).run(1)
    made = [b for b in s.bodies.values() if b.template == 'JapanAntiInfantryInfantry']
    assert len(made) == 2 and all(b.name.startswith('#') and b.team == team and b.owner == 'Soviet_4' for b in made)
    assert all(abs(b.x - a.x) < 1 and abs(b.y - a.y) < 1 for b in made)
    assert sorted(b.angle for b in made) == [0.0, 90.0]
    assert s.refs.get('R') in made


def test_the_containers_ai_players_lose_their_teams():
    """The container hands Soviet_1 to the skirmish AI (model.handed_to_ai): after the first frame's scripts its units
    are on no team (bench 11-09 engine_scripts9 memb2 / memb3; a unit made in that frame: INFERRED alike); one made
    later joins its team as ever."""
    team = 'Soviet_1/teamSoviet_1'
    m = mission([Script('make', [], [('CREATE_UNNAMED_ON_TEAM_AT_WAYPOINT', 'JapanAntiInfantryInfantry', team, 'A'),
                                     ('SET_MILLISECOND_TIMER', 'later', 1.0)]),
                 Script('later', [('TIMER_EXPIRED', 'later')],
                        [('CREATE_UNNAMED_ON_TEAM_AT_WAYPOINT', 'JapanAntiInfantryInfantry', team, 'A')])])
    a = festival.SITES['start']
    m.waypoints = {'A': (a.x, a.y)}
    s = sim.Sim(m).run(3)
    made = sorted(b.team for b in s.bodies.values() if b.template == 'JapanAntiInfantryInfantry')
    assert made == ['', team]
    assert 'CREATE_UNNAMED_ON_TEAM_AT_WAYPOINT' not in s.unknown


def test_a_route_runs_from_where_the_unit_stands():
    """The route from the start to the west field begins at the start and is not much longer than the straight line
    (the first simulator reversed it twice: a unit went straight at its goal, walked the route back to where it set
    out, then went straight at the goal again -- A4's harbour guard 2026-10-28; the walk test above wins on the first
    leg)."""
    a, b = festival.SITES['start'], festival.SITES['west field']
    path = sim.Ground(festival).route('ground', (a.x, a.y), (b.x, b.y))
    d = lambda p, q: ((p[0] - q[0]) ** 2 + (p[1] - q[1]) ** 2) ** 0.5           # noqa: E731
    walk = sum(d(p, q) for p, q in zip([(a.x, a.y)] + path, path))
    # its first leg heads for the goal (since 11-09 a straight way is pulled to one leg: Ground.pull)
    assert d(path[0], (b.x, b.y)) < d((a.x, a.y), (b.x, b.y)) and path[-1] == (b.x, b.y)
    assert walk <= 1.6 * d((a.x, a.y), (b.x, b.y))


def test_the_players_script_destroys_and_the_level_is_lost():
    m = mission([Script('lose', [('NAMED_DESTROYED', 'UNIT - T Truck')], [LOST])], ['lose'])
    m.put('AlliedAntiVehicleVehicleTech1', 'start', role='truck', name='UNIT - T Truck')
    s = sim.Sim(m, script='45 摧毁 truck').run()
    assert s.ending[:2] == ('输', 45.0)


def test_nothing_pending_is_stuck():
    m = mission([Script('win', [('FLAG', 'Never', 1)], [WON])], ['win'])
    s = sim.Sim(m).run()
    assert s.ending is None and '卡住' in s.ending_line() and 'FLAG(Never, 1)' in s.ending_line()


def test_the_fleet_through_the_open_lock_loses_at_once():
    """S5's known trap: nothing done, the fleet sails off and the lock is not shut -- lost the moment it passes."""
    s = sim.simulate('s5', until=600)
    assert s.ending and s.ending[0] == '输' and s.ending[1] < 300


def test_every_level_runs_with_nothing_unknown():
    from modkit import build
    for lv in build.LEVELS:
        s = sim.simulate(lv, until=120)
        assert not s.unknown, f'{lv}: {s.unknown}'


def test_static_finds_a_phase_never_reached_and_a_flag_nobody_sets():
    m = mission([Script('CNV T - Phase 1', [], [('SET_FLAG', 'CNV_T_Phase_1', 1)]),
                 Script('CNV T - Phase 2', [('FLAG', 'CNV_T_Ready', 1)], [('SET_FLAG', 'CNV_T_Phase_2', 1)]),
                 Script('CNV T - Win', [('FLAG', 'CNV_T_Phase_2', 1)], [WON])], ['CNV T - Win'])
    out = '\n'.join(simstatic.report(m))
    assert '赢不了' in out and 'CNV_T_Phase_2' in out and 'CNV_T_Ready' in out


def test_static_takes_what_the_player_makes_as_possible():
    """The player's engineer makes ice no script makes: a count of it in an area could still be met."""
    m = mission([Script('CNV T - Win', [('PLAYER_HAS_OBJECT_COMPARISON', 'Player_1', 3, 1, 'CNV_IceWall')], [WON])],
                ['CNV T - Win'])
    assert '能赢' in simstatic.report(m)[0]


@pytest.mark.parametrize('level,check', list(simchecks.CHECKS))
def test_the_wiring_checks_in_the_simulator(level, check):
    """lab/core/simhost/simchecks.py: each bench check that is wiring only, run in the simulator -- its ending
    and, where they are wiring, its counters. One case a check: as one test the 39 took ~1040 s, past the 900 s
    limit, and pytest-timeout's os._exit read as a crashed xdist worker (12-03, 12-04)."""
    ok, lines = simchecks.run(level, check)
    assert ok, ' | '.join(x for x in lines if x.startswith('FAIL'))[:300]


def test_the_engines_semantics_for_the_dead_and_the_gone():
    """docs/engine/script-semantics.md 4.2 / 7, as the bench has them (2026-10-28, probe death): a killed unit is gone
    from the next reading, outside every area, no health left to read; a script's kill clears who hit it last."""
    m = mission([Script('hurt', [('UNIT_HEALTH', 'UNIT - T Tank', 0, 10)], [('SET_FLAG', 'Low', 1)]),
                 Script('out', [('NAMED_OUTSIDE_AREA', 'UNIT - T Tank', 'Here')], [('SET_FLAG', 'Out', 1)]),
                 Script('hit', [('NAMED_ATTACKED_BY_PLAYER', 'UNIT - T Tank', 'Player_1')], [('SET_FLAG', 'Hit', 1)]),
                 Script('kill', [('FLAG', 'Hit', 1)], [('NAMED_KILL', 'UNIT - T Tank')]),
                 Script('win', [('FLAG', 'Out', 1)], [WON])], ['win'])
    m.put('AlliedAntiVehicleVehicleTech1', 'start', role='tank', name='UNIT - T Tank')
    s0 = festival.SITES['start']
    m.areas = {'Here': square(s0.x, s0.y, 200)}
    s = sim.Sim(m, script='20 打 tank').run(120)
    assert s.flags.get('Hit') == 1 and s.flags.get('Low') is None     # no dying moment with 0 % to read
    tank = s.bodies['UNIT - T Tank']
    assert tank.last_hit is None                                      # the script's kill came from nobody
    assert s.ending[0] == '赢' and s.ending[1] > 20                    # outside only once it is gone


def test_won_and_lost_in_one_frame_is_a_warning_and_enable_rearms():
    m = mission([Script('again', [('FLAG', 'Go', 1)], [('INCREMENT_COUNTER', 1, 'N'), ('SET_FLAG', 'Go', 0)]),
                 Script('arm', [('COUNTER', 'N', 0, 3)], [('ENABLE_SCRIPT', 'again'), ('SET_FLAG', 'Go', 1)],
                        once=False),
                 Script('start', [], [('SET_FLAG', 'Go', 1)]),
                 Script('win', [('COUNTER', 'N', 3, 3)], [WON]),
                 Script('lose', [('COUNTER', 'N', 3, 3)], [LOST])], ['win', 'lose'])
    s = sim.Sim(m).run(60)
    assert s.counters['N'] == 3                                       # the once-script armed again, three times
    assert s.ending[0] == '赢' and s.both and any('同一帧' in x for _, k, x in s.log if k == '警告')


def test_no_level_has_a_static_problem():
    """Every level as built: it can be won, each phase can be reached, each main objective gets its tick (a hold-out
    objective with no 完成 of its own is ticked by the win: plan.py compile_endings)."""
    from modkit import build
    from test_landings import LEFT, found
    bad = []
    for lv in build.LEVELS:
        m, t, _ = build.resolve(lv, '')
        # the landing finding is test_landings' (one list, ADR 0016): a level whose only unlanded amphibian is listed
        # there (A4's Ghost King transport, R7) is not reported twice
        listed = found(lv) and all(x.startswith(LEFT) for x in found(lv))
        bad += [f'{lv}: {x.strip()}' for x in simstatic.report(m) if '问题' in x and not (listed and '上岸' in x)]
    assert not bad, '\n'.join(bad)


def test_the_win_ticks_a_hold_out_objective():
    s = sim.simulate('j5', script='不打', until=700)       # the wiring: held to the end (the fight loses it)
    held =[g.name for g in s.m.objectives if not g.bonus and not g.spec.get('完成')]
    assert held and s.ending[0] == '赢' and all(s.objectives.get(g) == 2 for g in held)


def test_a_fight_by_the_games_numbers():
    """The fight model: a guardian (480 hp, cannon 30/s) against an imperial warrior (160 hp, gun 14.3/s; a tank
    takes GUN at 50 %, infantry CANNON at 20 %): side by side, the warrior falls at 160 / (30 x 0.2) ~ 27 s, the
    guardian loses 27 x 14.3 x 0.5 ~ 190 hp."""
    m = mission([Script('lose', [('NAMED_DESTROYED', 'UNIT - T W')], [WON])], ['lose'])
    m.put('AlliedAntiVehicleVehicleTech1', 'start', role='tank', name='UNIT - T G')
    m.put('JapanAntiInfantryInfantry', 'start', 100, 0, role='w', side='s1', name='UNIT - T W')
    s = sim.Sim(m).run(120)
    g = s.bodies['UNIT - T G']
    assert s.ending[0] == '赢' and 24 <= s.ending[1] <= 30 and 270 <= g.hp <= 310
    assert s.first_death[1].name == 'UNIT - T W'


def test_a_defence_left_alone_is_lost():
    """J5 done nothing: the head-hunters reach Yuriko and the level is lost (before the fight model it held to a
    win); 不打 turns the fight off again."""
    assert sim.simulate('j5', until=600).ending[0] == '输'
    assert sim.simulate('j5', script='不打', until=600).ending[0] == '赢'


# A4 before the rework (missions/a4_before.md) played through, its wiring: plaza 1 cleared, plaza 2 and 3 frozen, the
# harbour cleared, both of the north camp's buildings razed at once -- its win, its length and the rework's notes
# (plans/a4.md). The fight off, what the player meets fought off (自动打掉), the buildings razed by the script: with the
# fight on it won only while routes ran backwards; with them right the untuned fight loses it (4:33)
A4_WALKTHROUGH = '''不打; 自动打掉 5
0 派 guardian 去 plaza 1; 0 派 riptide 去 plaza 1; 50 造 CNV_A4IceWall 在 inside 2
85 派 guardian 去 harbour; 85 派 riptide 去 harbour
165 派 guardian 去 north factory; 165 派 riptide 去 north barracks; 180 摧毁 north factory; 180 摧毁 north barracks
200 造 CNV_A4IceWall 在 inside 3; 210 派 guardian 去 halt; 210 派 riptide 去 halt
80 造 CNV_A4IceWall 在 inside 2; 110 造 CNV_A4IceWall 在 inside 2; 140 造 CNV_A4IceWall 在 inside 2
170 造 CNV_A4IceWall 在 inside 2; 200 造 CNV_A4IceWall 在 inside 2'''
# the walls melt after their 30 s (R1, sim.Sim.expire): the player freezes plaza 2 again as each goes


def test_a4_before_the_rework_can_be_won():
    s = sim.simulate('a4_before', script=A4_WALKTHROUGH, until=600)
    assert s.ending[0] == '赢' and s.ending[1] < 300
    assert sim.simulate('a4_before', script='0 派 guardian 去 plaza 1; 0 派 riptide 去 plaza 1', until=600).ending[0] == '输'


def test_low_ground_does_not_see_high_ground():
    """The high-ground rule (未对齐): a guardian below plaza 1's cliff (340 high) does not see the warrior on its edge
    (455), 120 off and in both guns' range -- the warrior shoots, the guardian cannot; 高地不挡, they trade."""
    def run(script):
        m = mission([])
        m.put('AlliedAntiVehicleVehicleTech1', 'inside 1', -200, 40, role='tank', name='UNIT - T G')   # (2100, 2900)
        m.put('JapanAntiInfantryInfantry', 'inside 1', -80, 40, role='w', side='s1', name='UNIT - T W')  # (2220, 2900)
        s = sim.Sim(m, script=script).run(20)
        return s.bodies['UNIT - T G'].hp, s.bodies['UNIT - T W'].hp
    g, w = run('')
    assert w == 160 and g < 480
    g, w = run('高地不挡')
    assert w < 160 and g < 480


def test_a_placed_objects_starting_health():
    """objectInitialHealth (the map's starting health, in percent) is the unit's health from the start: A7's `win`
    check places the carrier at 1 %, so its forced landing (at 10 %) starts at once and the mission is won when it is
    down at the base edge with our tanks there (bench 2026-11-04 PASS within LAND_BY). Before, the simulator placed it
    at 100 % and the run lost at 8:44."""
    from modkit import build
    from checks import a7
    m, t, _ = build.resolve('a7', 'win')
    s = sim.Sim(m, t, script='').run(a7.LAND_BY)
    assert 1.0 <= s.bodies[m.role('carrier').name].health < 10.0    # still under the forced landing's 10 % (its AutoHeal mends a little: round 7)
    assert s.ending and s.ending[0] == '赢' and s.ending[1] <= a7.LAND_BY, s.ending


# ---- Sim.unmodeled: what a run met and the simulator does not act on, recorded in one place (Sim.gap)

def test_acted_status_is_what_the_source_tests():
    """sim.ACTED_STATUS (what a status-bit gap is measured against) holds every `'X' in b.status` test in the
    simulator's files (simcoverage.status_modelled reads them: simcoverage.sim_files) (IN_STASIS, UNDER_FROZEN: tested
    on the modifiers' bits in simmodifier.modify; SOLD: set by Life.sell; GENERIC_TOGGLE_STATE:
    the mirage aura's ObjectStatusValidation, Sim.cloaked, tested through the module's own set;
    NO_COLLISIONS: the MetaImpact XML status_exclude list, consumed through a variable;
    native keep/remove-exclusion replays live in tests/test_meta_statusgate.py)."""
    from audit import simcoverage
    assert simcoverage.status_modelled() | {'UNDER_FROZEN', 'SOLD', 'GENERIC_TOGGLE_STATE', 'NO_COLLISIONS'} == \
        sim.ACTED_STATUS


def test_a_run_records_what_it_does_not_model():
    """An unknown action and condition, a status bit nothing acts on, a button with no effect: each one entry under its
    kind (the refined name simcoverage reports), counted, with the first time; a bit the fight acts on is no gap."""
    m = mission([Script('make', [], [('CREATE_NAMED_ON_TEAM_AT_WAYPOINT', 'W', 'JapanAntiInfantryInfantry',
                                      'Soviet_1/teamSoviet_1', 'A')]),
                 Script('do', [('TIMER_EXPIRED', 'T')], [('UNIT_CHANGE_OBJECT_STATUS', 'W', 'DISGUISED', 1),
                                                          ('UNIT_CHANGE_OBJECT_STATUS', 'W', 'NO_ATTACK', 1),
                                                          ('NAMED_USE_COMMANDBUTTON_ABILITY', 'W', 'Command_Nothing'),
                                                          ('MADE_UP_ACTION', 1)]),
                 Script('timer', [], [('SET_MILLISECOND_TIMER', 'T', 2.0)]),
                 Script('ask', [('MADE_UP_CONDITION', 1)], [WON])])
    a = festival.SITES['start']
    m.waypoints = {'A': (a.x, a.y)}
    s = sim.Sim(m).run(5)
    got = {k: g['n'] for k, g in s.unmodeled.items()}
    assert got[(sim.GAP_ACTION, 'UNIT_CHANGE_OBJECT_STATUS:DISGUISED')] == 1
    assert (sim.GAP_ACTION, 'UNIT_CHANGE_OBJECT_STATUS:NO_ATTACK') not in got
    assert got[(sim.GAP_ACTION, 'NAMED_USE_COMMANDBUTTON_ABILITY:Command_Nothing')] == 1
    assert got[(sim.GAP_ACTION, 'MADE_UP_ACTION')] == 1 and s.unknown['MADE_UP_ACTION'] == 1
    assert got[(sim.GAP_CONDITION, 'MADE_UP_CONDITION')] > 1             # asked every tick
    assert 1.9 <= s.unmodeled[(sim.GAP_ACTION, 'MADE_UP_ACTION')]['t'] <= 2.2
    assert s.unmodeled[(sim.GAP_CONDITION, 'MADE_UP_CONDITION')]['t'] < 0.2
    assert any('Sim.unmodeled' in line for line in s.report())


def test_a_unit_whose_guns_are_not_read_is_a_gap(monkeypatch):
    """A unit whose XML names weapons and the fight reads none is recorded under 武器 (once a template, counted)."""
    monkeypatch.setattr(sim.simunits, 'fight', lambda t, own=None: dict(hp=None, armor={}, weapons=[]))
    m = mission([Script('make', [], [('CREATE_NAMED_ON_TEAM_AT_WAYPOINT', w, 'JapanAntiInfantryInfantry',
                                      'Soviet_1/teamSoviet_1', 'A') for w in ('W', 'V')])])
    a = festival.SITES['start']
    m.waypoints = {'A': (a.x, a.y)}
    s = sim.Sim(m).run(1)
    g = s.unmodeled[(sim.GAP_WEAPON, 'JapanAntiInfantryInfantry')]
    assert g['n'] == 2 and g['what'].startswith('XML 有 JapanAntiInfantryInfantryWeapon')


def test_a_build_line_queues_at_the_factory_and_pays():
    """`2 生产 AlliedEngineer 在 barracks 1`: queued at that barracks (order_build), 500 paid as it builds, out
    10 s + the door later (bench engine_production a / e: 帧数 160)."""
    from modkit import build
    m, t, _ = build.resolve('engine_production', 'a')
    s = sim.Sim(m, t, script='2 生产 AlliedEngineer 在 barracks 1')
    s.advance(15)
    start = s.money.get(s.human)
    s.advance(14 * 15)
    out = [e for e in s.log if e[1] == '生产' and '出 AlliedEngineer' in e[2]]
    assert start - s.money.get(s.human) == 500 and out and abs(out[0][0] - (2 + 160 / 15)) < 0.1


def test_a_mission_unit_whose_file_opens_with_a_long_preamble_still_inherits_its_base():
    """CNV_IceEngineer's file opens with its includes and defines; its GameObject (inheritFrom BaseInfantry) sat past
    the first 2000 characters, so every _inherited reading (the freeze among them) lost the chain."""
    su = sim.simunits
    xml = ('<?xml version="1.0"?>\n<AssetDeclaration>\n<!--' + ' preamble ' * 400 + '-->\n'
           '<GameObject id="CNV_Probe" inheritFrom="BaseInfantry" KindOf="INFANTRY">\n'
           '<ArmorSet Armor="AlliedEngineerArmor" />\n</GameObject>\n</AssetDeclaration>')
    assert xml.index('<GameObject') > 2000
    assert su.parent(xml, 'CNV_Probe') == 'BaseInfantry'
    own = {'CNV_Probe': xml}
    (block,) = su.module_blocks('CNV_Probe', 'SecondaryDamageTracker', own)     # engine/modules/freeze.py (M11)
    from engine.modules import freeze
    assert freeze.FreezeData.parse(*block).tracker['steps'] and su.frozen_armor('CNV_Probe', own) is not None


def _road(loop=False):
    """A three-waypoint path 'Road' along festival's road (R1 -> R2 -> R3, or round again), and a Sim on it."""
    m = mission([])
    pts = {'R1': festival.SITES['approach 1'], 'R2': festival.SITES['approach 2'], 'R3': festival.SITES['halt']}
    m.waypoints = {n: (p.x, p.y) for n, p in pts.items()}
    m.path('Road', 'R1', 'R2', 'R3', loop=loop)
    return sim.Sim(m)


def _legs(s, bodies, until):
    """The waypoints each body was sent to on its path, in order, stepping the Sim to `until`."""
    seen = {b.name: [] for b in bodies}
    while s.t < until:
        t = s.t
        s.run(s.t)                                  # one tick (Sim.run steps while t <= until, then moves t on)
        if s.t == t:                                # all quiet: Sim.run stops without a tick
            break
        for b in bodies:
            at = b.follow and b.follow['at']
            if at and (not seen[b.name] or seen[b.name][-1] != at):
                seen[b.name].append(at)
    return seen


def test_a_unit_follows_a_waypoint_path_from_the_nearest_waypoint_to_its_end():
    """NAMED_FOLLOW_WAYPOINTS (Sim.order_follow): joins the path at its waypoint nearest the unit (Generals'
    getClosestWaypointOnPath), goes on by the links, off the path at its end; one made by R2 starts there;
    _STARTING_AT_WAYPOINT starts where it is told."""
    s = _road()
    a = s.add('a', 'JapanAntiInfantryInfantry', s.foe, s.waypoints['R1'][0] - 300, s.waypoints['R1'][1])
    b = s.add('b', 'JapanAntiInfantryInfantry', s.foe, s.waypoints['R2'][0] - 40, s.waypoints['R2'][1])
    c = s.add('c', 'JapanAntiInfantryInfantry', s.foe, s.waypoints['R2'][0] + 40, s.waypoints['R2'][1])
    s.act('NAMED_FOLLOW_WAYPOINTS', ['a', 'Road'], None)
    s.act('NAMED_FOLLOW_WAYPOINTS_EXACT', ['b', 'Road'], None)
    s.act('NAMED_FOLLOW_WAYPOINTS_STARTING_AT_WAYPOINT', ['c', 'Road', 'R1'], None)
    seen = _legs(s, [a, b, c], 120)
    assert seen == {'a': ['R1', 'R2', 'R3'], 'b': ['R2', 'R3'], 'c': ['R1', 'R2', 'R3']}
    end = s.waypoints['R3']
    for u in (a, b, c):
        assert u.follow is None and not u.path and ((u.x - end[0]) ** 2 + (u.y - end[1]) ** 2) ** 0.5 < 60


def test_a_loop_goes_round_and_a_new_order_takes_the_unit_off_the_path():
    """A path that links back to its first waypoint goes round (bench 11-10 engine_waypath loop); MOVE_NAMED_UNIT_TO
    drops the path."""
    s = _road(loop=True)
    a = s.add('a', 'JapanAntiInfantryInfantry', s.foe, s.waypoints['R1'][0] - 300, s.waypoints['R1'][1])
    s.act('NAMED_FOLLOW_WAYPOINTS', ['a', 'Road'], None)
    seen = _legs(s, [a], 100)
    assert seen['a'][:5] == ['R1', 'R2', 'R3', 'R1', 'R2'] and a.follow is not None
    s.act('MOVE_NAMED_UNIT_TO', ['a', 'R3'], None)
    assert a.follow is None
    s.run(s.t + 60)
    assert a.follow is None


def test_a_team_follows_a_path_as_one_with_group_moves():
    """TEAM_FOLLOW_WAYPOINTS with asTeam: the team joins at the waypoint nearest its middle, one shared leg, each
    member to the waypoint plus its offset from the team's middle, the next once the first is there (Generals
    m_moveAsGroup; bench 11-10 engine_waypath team); asTeam off: each its own. An unused team: nothing (E3)."""
    s = _road()
    team = 'Soviet_4/teamSoviet_4'          # Soviet_1's loses its members after the first frame (Lib_Skirmish_Setup)
    x, y = s.waypoints['R1']
    crew = [s.add(f'u{i}', 'JapanAntiInfantryInfantry', 'Soviet_4', x - 300 - 30 * i, y) for i in range(3)]
    for u in crew:
        s.act('UNIT_SET_TEAM', [u.name, team], None)
    s.act('TEAM_FOLLOW_WAYPOINTS', [team, 'Road', 1, 0], None)
    assert 'team path' in s.used and crew[0].follow is crew[1].follow is crew[2].follow
    seen = _legs(s, crew, 150)
    assert all(v == ['R1', 'R2', 'R3'] for v in seen.values())
    assert all(u.follow is None and abs(u.x - s.waypoints['R3'][0]) < 150 for u in crew)
    s.act('TEAM_FOLLOW_WAYPOINTS', [team, 'Road', 0, 0], None)
    assert len({id(u.follow) for u in crew}) == 3
    s.act('TEAM_FOLLOW_WAYPOINTS', ['Nobody/teamNobody', 'Road', 1, 0], Script('go', [], []))
    assert s.lost_orders[-1][2] == 'TEAM_FOLLOW_WAYPOINTS'


def test_a_team_path_moves_on_when_its_first_member_is_there():
    """asTeam: the first member at the leg's end sends the whole team, one still walking too, on to the next."""
    s = _road()
    x, y = s.waypoints['R1']
    crew = [s.add(f'u{i}', 'JapanAntiInfantryInfantry', s.foe, x - 40 * i, y) for i in range(3)]
    simorder.order_follow(s, simorder.Peers(s), crew, 'Road', False, start='R1', as_team=True)
    crew[0].path = crew[1].path = []
    assert crew[2].path and simorder.follow_due(s, simorder.Peers(s)) is None and crew[0].follow is crew[2].follow and crew[2].follow['at'] == 'R2'


def test_a_path_follower_loses_no_time_at_its_waypoints():
    """Sim.move / Body.carry (A round 228): a leg ending mid-tick hands the rest of that tick to the next leg (follow_due
    gives it only after the tick) -- along the path the unit is speed x time from where it started, every tick but the
    one ending on the waypoint, until the end; before, each waypoint cost up to a tick (bench engine_waypath near / start went red once turning added a
    frame)."""
    import math
    s = _road()
    x, y = s.waypoints['R1']
    a = s.add('a', 'JapanAntiInfantryInfantry', s.foe, x - 10, y)    # 610 to R2: the leg ends mid-tick (25 a tick)
    s.act('NAMED_FOLLOW_WAYPOINTS_STARTING_AT_WAYPOINT', ['a', 'Road', 'R2'], None)
    pts = [(x - 10, y), s.waypoints['R2'], s.waypoints['R3']]
    legs = [math.dist(p, q) for p, q in zip(pts, pts[1:])]

    def along():
        for k, (p, q) in enumerate(zip(pts, pts[1:])):
            if abs(math.dist(p, (a.x, a.y)) + math.dist((a.x, a.y), q) - legs[k]) < 1e-6 and \
                    (k == len(legs) - 1 or math.dist((a.x, a.y), q) > 1e-9):
                return sum(legs[:k]) + math.dist(p, (a.x, a.y))
        raise AssertionError((a.x, a.y))
    t0, ticks = s.t, 0
    while a.follow is not None or a.path:
        s.run(s.t)
        ticks += 1
        if math.dist((a.x, a.y), pts[1]) > 1e-9:      # at R2 the tick's rest waits for the next leg (carry)
            assert abs(along() - min(sum(legs), a.speed * sim.DT * ticks)) < 1e-6, (ticks, along())
    assert math.dist((a.x, a.y), pts[-1]) < 1e-6 and ticks == math.ceil(sum(legs) / (a.speed * sim.DT))


def _hammer_facing_south():
    import math
    s = sim.Sim(mission([]))
    a = festival.SITES['west field']
    tank = s.add('tank', 'SovietAntiVehicleVehicleTech1', s.human, a.x, a.y)
    tank.angle = -math.pi / 2
    return s, tank, (a.x, a.y)


def test_a_unit_ordered_from_standing_turns_in_place_then_drives_and_turns_to_its_facing():
    """Sim.move / locomotion.turn (A round 228; the rates and the bench: tests/test_turn_rate.py): a Hammer facing south sent
    300 north turns 180 deg in place at 19.2 a frame -- 9 frames to within DRIVE_WITHIN, more than the first 0.5 s tick
    (7.5 frames): it stands that tick, then drives the rest of the second (60 a second); at the end it turns to the
    facing it was sent with (east, 90 deg: 5 frames) and only then has stopped moving (simai's Unit.moving, the AI
    form-up's gate)."""
    import math
    import engine.ai.core as simai
    s, tank, (x, y) = _hammer_facing_south()
    assert sim.simlocomotion.DRIVE_WITHIN == 9.0 and tank.turn_rate == 288.0
    simlocomotion.go_to(s, tank, (x, y + 300), face=0.0)
    s.run(0.0)
    assert (tank.x, tank.y) == (x, y) and abs(math.degrees(tank.angle) - (-90 + 7.5 * 19.2)) < 1e-6
    s.run(0.5)
    assert tank.x == x and 15 < tank.y - y < 30 and abs(tank.angle - math.pi / 2) < 1e-9
    unit = simai.Unit.__new__(simai.Unit)
    unit.body = tank
    while tank.path:
        s.run(s.t)
        assert unit.moving
    assert tank.face is not None and unit.moving        # arrived, not yet turned to its facing
    s.run(s.t)
    assert tank.face is None and tank.angle == 0.0 and not unit.moving


def test_infantry_ordered_from_standing_walk_off_at_once():
    """Bench airevit (A round 231, tests/test_turn_rate.py test_infantry_walk_off_turning): a Conscript (its
    Locomotor has no TurnThresholdHS) facing south sent 300 north walks the whole first tick, no turn in place."""
    import math
    s = sim.Sim(mission([]))
    a = festival.SITES['west field']
    man = s.add('man', 'SovietAntiInfantryInfantry', s.human, a.x, a.y)
    man.angle = -math.pi / 2
    assert man.turn_rate == 720.0 and not man.turn_first
    simlocomotion.go_to(s, man, (a.x, a.y + 300))
    s.run(0.0)
    assert man.x == a.x and abs(man.y - a.y - man.speed * sim.DT) < 1e-6


def test_a_driving_unit_takes_a_new_way_without_stopping_to_turn():
    """Bench airevgt f170 (the attack order given while the Guardians drove): turned on moving frames, no stop."""
    s, tank, (x, y) = _hammer_facing_south()
    simlocomotion.go_to(s, tank, (x, y - 300))                          # the way it faces: drives at once
    s.run(0.0)
    assert tank.rolling and abs(tank.y - (y - 30)) < 1e-6
    simlocomotion.go_to(s, tank, (x + 300, y - 30))
    s.run(0.5)
    assert abs(tank.x - (x + 30)) < 1e-6
