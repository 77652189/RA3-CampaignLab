r"""The bench checks that are wiring only -- what the scripts do with what the player did, not what the engine does
(a fight, a wall that bars, an AI that builds) -- in the plan simulator's version (sim.py): run in seconds on every
plan edit; the bench versions stay for the engine and for the last alignment.

Each: (level, check) -> what the player does (the simulator's script; the check's own test scripts run too), the
ending it must come to ('赢' / '输' / None: none within the run), and whether the check's own counter expectations
hold too (counters: only where they are wiring; mission seconds, as the bench's since 4aed60f). Checks left out
lean on the engine (sim.ALIGN lists what the simulator only assumes).

  python -I -X utf8 experimental/cnv/simchecks.py            -> one line each, PASS / FAIL
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [p for p in (HERE, os.path.join(os.path.dirname(HERE), 'campaign')) if p not in sys.path]

UNTIL = 900.0

CHECKS = {
    # A4 before the rework (missions/a4_before.md, the devices' checks): the stops, the harbour cleared, the ambushes
    # out of the sculptures on time (the check's scripts act)
    ('a4_before', 'stop'): dict(script='', ending=None, counters=True),
    # (不打: the fight model off -- these test the scripts' wiring, not who wins a fight; with it the ambush takes
    # the trucks and the level is lost before the counters are read)
    ('a4_before', 'harbour'): dict(script='不打', ending=None, counters=True),
    ('a4_before', 'placed'): dict(script='', ending=None, counters=True),
    ('a4_before', 'smash'): dict(script='不打', ending=None, counters=True),
    ('a4_before', 'ambush'): dict(script='不打', ending=None, counters=True),
    # A1, A8 as a player plays them (check '' = the level as played; plays/<level>.txt: orders only, nothing razed by the
    # script, the fight is the simulator's -- the quick `win` of the bench just razes the targets): won
    ('a1', ''): dict(script=os.path.join(HERE, 'plays', 'a1.txt'), ending='赢', counters=False),
    ('a2', ''): dict(script=os.path.join(HERE, 'plays', 'a2.txt'), ending='赢', counters=False),
    ('a8', ''): dict(script=os.path.join(HERE, 'plays', 'a8.txt'), ending='赢', counters=False),
    # A3, A6, A7, A9, J7 the same way (11-08): won in the simulator; what it does not model is in handoff-phase4
    # (a3 stasis zones, a6 Athena cannon, a7 capture order, a9 dark-orb shield, j7 jamming)
    ('a3', ''): dict(script=os.path.join(HERE, 'plays', 'a3.txt'), ending='赢', counters=False),
    ('a6', ''): dict(script=os.path.join(HERE, 'plays', 'a6.txt'), ending='赢', counters=False),
    ('a7', ''): dict(script=os.path.join(HERE, 'plays', 'a7.txt'), ending='赢', counters=False),
    # a9: with the dark balls' shield simulated (engine line B, 11-08) this play razed only 6 of the 9 balls in 15 min;
    # since the ground ways are pulled straight (engine line A round 112, Ground.pull) it razes all 9 and wins at 12:15
    ('a9', ''): dict(script=os.path.join(HERE, 'plays', 'a9.txt'), ending='赢', counters=False),
    ('j7', ''): dict(script=os.path.join(HERE, 'plays', 'j7.txt'), ending='赢', counters=False),
    # A1: the spy branch with the bribe and the capture switched straight to the player (says: the first caption with
    # that text from 1 s before the counter's first whole-second reading of the value to 5 s after)
    ('a1', 'branch'): dict(script='', ending=None, counters=True, until=200.0,
                           says=[('燃烧瓶', '收编', 9), ('兵营拿下了', '兵营', 1)]),
    # and the bench's walk with the spy's own bribe (A464; the simulator stops after it, short of the bench's
    # 1312): the Molotov line at the bribe
    ('a1', 'yard'): dict(script='', ending=None, counters=False, until=120.0, says=[('燃烧瓶', '收编', 8)]),
    # 抢电站 with the plants switched to the player one by one: waves, the tank and the bear sent, the lines on capture
    ('a1', 'grab'): dict(script='不打', ending=None, counters=True, until=180.0,
                         says=[('通电了', '占', 1), ('线圈都灭了', '占', 3), ('伦巴底街', '占', 14)]),
    # 码头两路: the west barracks attacked 10 s after the hand-back (0:45) starts both dock lines before any plant;
    # each barracks killed stops its own line; the bonus is done with both down
    ('a1', 'docks'): dict(script='不打; 55 打 sov_dock_w', ending=None, counters=True, until=310.0),
    # 里应外合: four plants switched in turn bring Tanya to the pad; the gate down and the fortress ours (not one alone)
    # start 桥头 and the convoy; the lines on arrival and on the gate
    ('a1', 'fort'): dict(script='不打', ending=None, counters=True, until=200.0,
                         says=[('谭雅已经在门里了', '谭', 1), ('门开了', '门', 1)]),
    # 桥头: the convoy stops at the toll; the escort killed while it waits -- no truck over, the bonus done; killed
    # after the countdown sent it on -- trucks over, the objective done without the bonus, the line on how many;
    # killed while they are on the bridge -- they stop where they are, none over, the bonus done; killed once the first
    # is over (they leave the toll one by one) -- just the one over
    ('a1', 'bridge'): dict(script='不打', ending='赢', counters=True, until=300.0, says=[('堵在收费站', '停', 1)]),
    ('a1', 'escape'): dict(script='不打', ending='赢', counters=True, until=300.0,
                           says=[('车流散了', '停', 10), ('过了桥', '标', 1)]),
    ('a1', 'midway'): dict(script='不打', ending='赢', counters=True, until=300.0, says=[('车流散了', '停', 10)]),
    ('a1', 'partial'): dict(script='不打', ending='赢', counters=True, until=300.0, says=[('一车过了桥', '标', 1)]),
    # A5: the gates hold the fleet till the guards are dead, then it sails and two at the sea win
    ('a5', 'hold'): dict(script='', ending=None, counters=True),
    ('a5', 'win'): dict(script='', ending='赢', counters=True),
    # A7: the nag repeats, the gate's guard is reinforced on revenge and on the pincer
    # A8: the swell's beat (节律 device) turns the three platform groups on in turn, 25 s of every 60, 20 s apart
    # (不打: nothing the player does is tested, only the timers and flags; the upgrades are not simulated; the run is
    # past the 12-minute countdown, so it ends lost -- the counters are read before)
    ('a8', 'beat'): dict(script='不打', ending='输', counters=True),
    ('a7', 'nag'): dict(script='', ending=None, counters=True),
    ('a7', 'revenge'): dict(script='', ending=None, counters=True),
    ('a7', 'pincer'): dict(script='', ending=None, counters=True),
    # J3: led round the hill and up the back way, out again -- won; Yuriko down -- lost
    ('j3', 'run'): dict(script='', ending='赢', counters=True),
    ('j3', 'lose'): dict(script='30 摧毁 yuriko', ending='输', counters=False),
    # J4: nothing done, the convoy reaches the exit -- lost
    ('j4', 'lose'): dict(script='', ending='输', counters=True),
    # J5: held to the end -- won; Yuriko down -- lost
    ('j5', 'hold'): dict(script='不打', ending='赢', counters=False),     # the check heals every frame, a tick
                                                                         # (0.5 s) of the fight is more
    ('j5', 'lose'): dict(script='60 摧毁 yuriko', ending='输', counters=False),
    # J7: the tower razed -- won at once; nothing done, the countdown out -- lost
    ('j7', 'win'): dict(script='', ending='赢', counters=False),
    ('j7', 'late'): dict(script='', ending='输', counters=False),
    # S2: the cryo train stopped at the river station -- won; nothing done, it gets away -- lost
    ('s2', 'catch'): dict(script='', ending='赢', counters=True),
    ('s2', 'escape'): dict(script='', ending='输', counters=True),
    # S5: the control room taken, the gates shut, the fleet held, the hold out -- won; nothing done -- lost
    ('s5', 'trap'): dict(script='', ending='赢', counters=True),
    ('s5', 'escape'): dict(script='', ending='输', counters=False),
    # S6: held to the launch -- won; the tower razed -- lost
    ('s6', 'hold'): dict(script='', ending='赢', counters=False),
    ('s6', 'lose'): dict(script='120 摧毁 launch tower', ending='输', counters=False),
}


def run(level, check):
    """(passed, lines) for one check's simulator version."""
    import build
    spec = CHECKS[(level, check)]
    m, t, _ = build.resolve(level, check)
    obs = play(m, t, spec['script'], spec.get('until', UNTIL))
    lines, ok = [obs.ending_line()], True
    ending = obs.ending()
    got = ending[0] if ending else None
    if got != spec['ending']:
        ok = False
        lines.append(f'FAIL 结局应该是 {spec["ending"] or "不结束"}，推演是 {got or "不结束"}')
    if spec['counters'] and t.expect:
        judged, status = build.report(t, obs.series())
        lines += judged
        ok = ok and status == 0
    for text, label, value in spec.get('says', ()):
        k = [c[1] for c in t.counters].index(label)
        at = next((sec for sec, v in obs.series() if (v[k] or 0) >= value), None)
        said = [sec for sec, kind, x in obs.log() if kind == '通报' and text in x][:1]
        if at is None or not said or not at - 1 <= said[0] <= at + 5:
            ok = False
            lines.append(f'FAIL 含“{text}”的通报应在{label}到 {value} 后 5 秒内：{label}到的时刻 {at}，通报 {said}')
    return ok, lines


def play(m, t, script, until=UNTIL):
    """The harness: the check's mission run in the simulator to `until`; the run's Observe (engine/ports/observe.py)."""
    import sim
    from engine.ports.observe import Observe
    return Observe(sim.Sim(m, t, script=script).run(until))


def main():
    bad = 0
    for level, check in CHECKS:
        ok, lines = run(level, check)
        bad += not ok
        print(f'{"PASS" if ok else "FAIL"} {level} {check or "(全程)"}: {lines[0]}')
        for x in lines[1:]:
            if x.startswith('FAIL'):
                print('   ', x)
    print(f'{len(CHECKS) - bad}/{len(CHECKS)} passed')
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
