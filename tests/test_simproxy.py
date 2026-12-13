"""The proxy player on the plan simulator (lab/core/simhost/simproxy.py): A4 played from the start to its ending, a
playtest report out of it, the world's seam (what the player sees, the orders it takes, the score screen) and the
ice criterion (report.power_at: 冰在哪) on a real run."""
import importlib.util
import json
import math
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
# loaded by file: simproxy.py puts the cnv folders on the path itself (no new sys.path edit here: guard G4's ceiling)
_spec = importlib.util.spec_from_file_location('simhost.simproxy', ROOT / 'lab' / 'core' / 'simhost' / 'simproxy.py')
simproxy = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(simproxy)

FPS = simproxy.FPS


@pytest.fixture(scope='module')
def a4_run():
    return simproxy.play('a4')


def _after_scene(w, extra=0.0, demo_holds_fire=False):
    """Run the world until the opening scene hands the controls back (plus `extra` seconds).
    demo_holds_fire: the opening demo's troops (' Demo Foe ' / ' Demo Out ') get NO_ATTACK the second they are made,
    so the player's engineer comes out of the scene alive as on the bench -- in the simulator Demo Foe 2 stops 157
    from him against the ice and shoots him (test_simbench.DEMO_KILL: where the demo troops stop is not modelled)."""
    s = w.sim
    while s.flags.get('CNV_A4_Scene_1') != 1 and s.t < 200:
        w.step(FPS)
        if demo_holds_fire:
            for n, b in s.bodies.items():
                if ' Demo Foe ' in n or ' Demo Out ' in n:
                    b.status.add('NO_ATTACK')
    w.step(int(extra * FPS))


def test_a4_the_convoy_reaches_the_halt_alive_with_a_report(a4_run):
    """simpath.HOLD_SPOTS on (the game's, bench 11-09 benches/movement/pathing/checks.py#engine_spots): the proxy's army stands apart, beats the
    venue's waves, and all three trucks halt alive (the harbour phase on). Then 北营 wants a base vehicle deployed and
    its command post razed: the proxy has no deploy or build (docs/story/handoff-phase4.md, A4 待办), so the run
    goes to the clock -- judged here is the first leg only.
    Round 121 (engine A): the run now LOSES in the venue (~196 s, two trucks down short of the halt). The timeout it
    had was a tie-break: two horn troops made on one point are equally far, and fight()'s np.argsort (quicksort, not
    stable) ordered them by the array's length -- round 118's border rule (ba3a725) took 12 off-border Japanese out of
    the fight's lists and the order flipped at s116. Sorted stably the run loses with or without those 12: the first
    leg is on a knife edge for the proxy (level line's, docs/story/handoff-phase4.md A4).
    11-18 (R3, adfe8a0e path straightening from the bench's rule, 有意改行为): the edge tips back -- the convoy halts
    with all three trucks alive and the run goes to the clock (no bench reading of this run; the simulator's own
    outcome, work/logs/r3_a4_main.log).
    11-22 (B, 981e1b30 the Peacekeeper's taper, bench aigarrbld): the relief's Peacekeepers clear the ice and the
    horn troops at ~25 a shot, not 40 -- the convoy still halts, but one truck dies on the way (untapered the last
    of the three halted on 64). Judged: the leg is won, two trucks at least.
    11-23 (B, cb7c86e8 K3, bench aicrush1t: a unit under an attack order naming a target it can hit takes no other):
    the proxy's troops sent at the ice chips and a horn trooper no longer shoot the others round them, and the
    Japanese sent at the trucks keep on the trucks -- the edge tips to a loss again in the venue.
    Judged: the run is played to an end; whether the proxy should attack-move, or the leg be eased, is the level
    line's (docs/story/handoff-phase4.md A4).
    12-09 (A572): since ea19e2e6 (A546, bench engine_animalciv_e a: a named attack on a KindOf UNATTACKABLE object is
    turned down) the proxy's orders on the cracked sculptures' ice chips (rubble, KindOf UNATTACKABLE) were refused
    ~7000 times a run and the troops kept to the fight round the convoy: the leg is won and the run goes to the
    clock again. The proxy now never aims at a KindOf UNATTACKABLE thing (a human cannot click one), same outcome."""
    rep, w = a4_run
    s = w.sim
    assert rep['result'] == 'timeout'
    trucks = [b for n, b in s.bodies.items() if b.template == 'CNV_ConvoyTruck']
    assert len(trucks) == 3
    assert json.loads(json.dumps(rep, ensure_ascii=False)) == rep   # plain JSON values
    assert set(rep['goals']) == {'会场冻街口', '最后一程冻口子', '拆北营指挥所'}
    assert rep['sorties'] >= 1 and rep['peak_army'] >= 10          # it fought: the ten it starts with, the engineers
                                                                    # the level sends after them
    assert rep['losses']['enemy'] is not None and rep['losses']['enemy']['count'] >= 1
    summary = w.p['report'].summary(rep)
    assert summary.startswith('试玩 a4') and '巧解' in summary


def test_the_score_screen_is_the_simulators_deaths(a4_run):
    _, w = a4_run
    got = w.losses()
    dead = [b for b in w.sim.bodies.values() if not b.alive and not b.deleted and not b.scenery
            and b.life_end is None]
    assert len(got) == len(dead)
    assert got                                                      # (one truck among them since 981e1b30: an ally's)
    assert all(l.owner != w.me for l in got if l.template == 'CNV_ConvoyTruck')   # the convoy is an ally's
    assert all(l.kind in w.pw.KINDS for l in got)
    assert [l.frame for l in got] == sorted(l.frame for l in got)


def test_the_matchup_reads_a_fresh_units_guns_against_the_victims_armour():
    """proxy/matchup on the simulator's data: an empty IFV counts no rider gun (its upgrade lines), so it is made for
    the air alone; the Javelin's rockets score well against aircraft, vehicles and ships at campaign costs."""
    m = simproxy.matchup.Matchup()
    assert m.good_against('AlliedAntiAirVehicleTech1') == {'air'}
    # E498, engine_cranerecycleapoc:bo: the Destroyer's 1350 refund at 75% confirms its 1800 campaign cost.
    assert m.good_against('AlliedAntiVehicleInfantry') == {'air', 'vehicle', 'ship'}
    assert m.dps('AlliedAntiAirVehicleTech1', 'AlliedAntiInfantryInfantry') > 0 and m.cost('AlliedPowerPlant') > 0


def test_what_the_player_sees_at_the_start():
    w = simproxy.SimWorld('a4')
    obs = w.observe()
    assert obs.me == w.sim.human and obs.frame == 0
    assert len(obs.mine) == 10                                      # 1 engineer, 3 Guardians, 4 Peacekeepers, 2 Javelins
    assert {u.template for u in obs.mine} >= {'CNV_IceEngineer', 'AlliedAntiVehicleVehicleTech1'}
    pk = next(u for u in obs.mine if u.template == 'AlliedAntiInfantryInfantry')
    assert pk.cost > 0 and pk.good_against and pk.weapon_range > 0  # the SDK's data (Matchup), not a guess
    trucks = [w.sim.bodies[n] for n in w.escort]
    assert len(trucks) == 3
    assert obs.home == pytest.approx((sum(b.x for b in trucks) / 3, sum(b.y for b in trucks) / 3))
    assert obs.enemies and w.me not in obs.enemies
    for t in obs.seen:                                              # only what the player's sight reaches
        b = w.sim.bodies[w.names[t.id]]
        assert not b.scenery and w.sim.sees(b.x, b.y, b.surface == 'air')
    far = w.sim.bodies[w.sim.m.cast['north command'].name]
    assert w.ids.get(far.serial) not in {t.id for t in obs.seen}      # the north base is not in sight at the start
    assert len(obs.leads) == len(simproxy.LEADS['a4'])
    # frame 0: the level's first tick (A4 locks the input for its scene) has not run, so the player has no control
    # yet (round 40: orders taken here sent a unit into lane foot and set the convoy off ~85 s early)
    assert obs.cinematic and not w.issue(w.pw.Order('move', (obs.mine[0].id,), pos=(1200.0, 2680.0)))


def test_orders_move_attack_and_refusals():
    w = simproxy.SimWorld('a4')
    _after_scene(w)
    obs = w.observe()
    pw = w.pw
    u = next(m for m in obs.mine if m.template == 'AlliedAntiVehicleVehicleTech1')
    goal = (u.x + 300, u.y)
    assert w.issue(pw.Order('move', (u.id,), pos=goal))
    w.step(3 * FPS)
    b = w.sim.bodies[w.names[u.id]]
    assert math.hypot(b.x - goal[0], b.y - goal[1]) < math.hypot(u.x - goal[0], u.y - goal[1]) - 50
    assert not w.issue(pw.Order('build', template='AlliedAntiInfantryInfantry'))    # A4: the player has no factory
    assert not w.issue(pw.Order('attack', (u.id,), target=999999))
    assert not w.issue(pw.Order('move', (999999,), pos=goal))
    assert [r[2] for r in w.refused][:1] == ['no factory of mine builds it now']
    sign = w.sim.bodies[w.sim.m.cast['标志 一号'].name]
    sid = w._id(sign)
    assert w.issue(pw.Order('attack', (u.id,), target=sid))
    assert b.goal is sign and b.mode == 'attack'


def test_build_through_the_simulators_sidebar():
    """engine_production a (a barracks, 2000): the lit buttons come as Offers with the data's counters, a build order
    queues at the barracks, the money the player sees drops by the whole cost at once (the queue's debt), and the
    unit comes out as one of the player's."""
    w = simproxy.SimWorld('engine_production', check='a')
    w.step(30)
    obs = w.observe()
    pw = w.pw
    offers = {o.template: o for o in obs.offers}
    assert 'AlliedEngineer' in offers and 'AlliedInfiltrationInfantry' not in offers   # tier 2 needs the upgrade
    pk = offers['AlliedAntiInfantryInfantry']
    assert pk.cost > 0 and pk.seconds > 0 and 'infantry' in pk.good_against and pk.rates
    before = obs.money
    assert w.issue(pw.Order('build', template='AlliedEngineer'))
    assert w.observe().money == before - offers['AlliedEngineer'].cost
    had = {u.id for u in obs.mine}
    w.step(15 * 15)
    new = [u for u in w.observe().mine if u.id not in had]
    assert [u.template for u in new] == ['AlliedEngineer']
    assert w.observe().money == int(w.sim.money[w.me])                 # paid off: nothing owed
    assert not w.issue(pw.Order('build', template='AlliedInfiltrationInfantry'))


def test_the_ice_goes_where_the_player_put_it():
    """A ground power: the engineer walks to the spot and the ice core stands there (the simulator's R5), and the
    report's 冰在哪 criterion (report.power_at) holds for that place and not for another."""
    w = simproxy.SimWorld('a4')
    # 8 s: the scene's own ice (a scripted cast) starts the engineer's 40 s reload anew (bench engine_skill c); it is
    # over ~5 s after the controls come back, and the player's click heeds it (Sim.order_power)
    _after_scene(w, 8, demo_holds_fire=True)
    s, pw, rp = w.sim, w.pw, w.p['report']
    eng = next(m for m in w.observe().mine if m.template == 'CNV_IceEngineer')
    spot = s.point('lane foot')     # the nearest venue mouth: inside 1 is a 33 s walk and the first wave gets him there
    power = s.m.ability('engineer', 'freeze')
    before = set(s.bodies)
    f = w.frame
    assert w.issue(pw.Order('power', (eng.id,), pos=spot, power=power))
    # the player's click heeds the reload (Sim.order_power): a second cast at once is refused, not done
    assert not w.issue(pw.Order('power', (eng.id,), pos=s.point('inside 2'), power=power))
    assert 'reloading' in w.refused[-1][2]
    w.step(40 * FPS)
    made = [s.bodies[n] for n in set(s.bodies) - before if s.bodies[n].made_by == w.names[eng.id]]
    assert made and all(math.hypot(b.x - spot[0], b.y - spot[1]) < 1 for b in made)
    tr = rp.Trace('ice', None, [], [], [(f, pw.Order('power', (eng.id,), pos=spot, power=power))], None, 'timeout',
                  w.frame)
    venue = next(g for g in simproxy.goals(w) if g.name == '会场冻街口')
    last = next(g for g in simproxy.goals(w) if g.name == '最后一程冻口子')
    assert venue.test(tr) == f and last.test(tr) is None


def test_a4_every_way_has_a_junction_on_the_convoys_road():
    """Where a guard waits for a wave: the way's x, the convoy road's y (CHOKES 'road'), one per way, each on the road."""
    w = simproxy.SimWorld('a4')
    j = w.junctions()
    ways = [c.name for c in w.observe().chokes]
    assert set(j) == set(ways) and len(ways) == 6
    road_y = w.sim.point('convoy start')[1]
    assert all(y == road_y for _x, y in j.values())
    assert j['一号'] == (w.sim.point('inside 1')[0], road_y) and j['二号'][0] == w.sim.point('inside 2')[0]


def test_a4_the_proxy_ices_the_streets_on_its_own_and_compares(a4_run):
    """The level gives only what a human sees (simproxy.CHOKES: the horn's countdown, the ways, the ice power); the
    proxy decides when and which (player._blocks). The default play ices the venue's streets before a horn and the
    report's 冰在哪 criterion sees it; Style(block=0) (the plain play) never ices, and compare() puts the two side by
    side."""
    rep, w = a4_run
    blocks = [m for m in rep['moments'] if m['what'] == 'block']
    assert blocks and rep['goals']['会场冻街口']['met']
    assert all(m['detail'].split(' by ')[0] in {c[0] for c in simproxy.CHOKES['a4']['ways']} for m in blocks)
    plain, _ = simproxy.play('a4', style=w.p['player'].Style(block=0), label='不放冰')
    assert not [m for m in plain['moments'] if m['what'] == 'block']
    assert not plain['goals']['会场冻街口']['met'] and not plain['goals']['最后一程冻口子']['met']
    # simpath.HOLD_SPOTS on (11-09): both plays' convoys halt with no truck lost and the runs go to the clock (the proxy
    # cannot take 北营) -- the plain play no longer loses on the way (level line's to-do, handoff-phase4.md A4)
    # round 121: the default play loses in the venue (see the test above: the old timeout was a tie-break); the
    # plain play, never icing, halts and goes to the clock -- icing does the proxy no good here (level line's to read)
    # 11-18 (adfe8a0e path straightening): the default play halts too and goes to the clock (test above)
    # 11-23 (K3, named attack orders hold): the default play loses in the venue again (test above), the plain one halts
    # 12-09 (A572, the ice chips no target: test above): the default play halts and goes to the clock again
    assert (rep['result'], plain['result']) == ('timeout', 'timeout')
    # the army never goes for what cannot be aimed at (the spawn sculptures, the signal smoke) nor at the dead
    goes = [m['detail'] for m in rep['moments'] + plain['moments'] if m['what'] in ('go', 'defend')]
    assert not [d for d in goes if 'Sculpture' in d or 'Smoke' in d]
    # B r28: the opening scene holds the player's input -- the proxy only watches (no order even tried), then the
    # only refusals are attacks on a unit that died out of sight (the proxy forgets it on the refusal)
    assert min(m['frame'] for m in rep['moments'] if m['what'] in ('go', 'defend', 'block', 'post')) >= 75 * 15
    assert not [r for r in w.refused if r[2] != 'target gone']
    table = w.p['report'].compare([rep, plain])
    assert '挡路 0 次' in table and '共 2 局' in table and '会场冻街口 1/2' in table


def test_a4_show_run_reads_the_presentation_and_changes_no_rule(a4_run):
    """--compare plays with simshow.Show on the run (presentation records on the port's taps): rep['world']['show'] is the problems a
    player would see (readable lines), and the run itself is the same as the plain one (same ending, same moment)."""
    rep, w = a4_run
    shown, _ = simproxy.play('a4', label='看得见', show=True)
    assert isinstance(shown['world']['show'], list) and all(isinstance(x, str) for x in shown['world']['show'])
    assert 'show' not in rep['world']
    assert shown['world']['simulator_ending'] == rep['world']['simulator_ending']
    assert shown['result'] == rep['result']
