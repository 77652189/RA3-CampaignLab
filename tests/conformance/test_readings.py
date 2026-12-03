"""The conformance runner (ADR 0035 2): every bench's readings (experimental/cnv/checks/<bench>.readings.toml, format in
experimental/cnv/readings.py) against the plan simulator. One test per group of scenes: each scene runs once, every
reading of it is checked in that run; a reading marked mismatch is checked too (it must still not hold). Where the
engine model is not on this computer the runner runs on the plan simulator's own path: a group whose scene hands a
player to the skirmish AI is skipped (simai.NoModel), a reading marked mismatch_nomodel is checked as a mismatch."""
import importlib.util
import math
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / 'experimental' / 'cnv' / f'{name}.py')
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


readings = _load('readings')
simai_run = _load('simai_run')
simai = simai_run.simai    # one copy of simai, the run's (R3 13f-2d)

GROUPS = readings.groups(readings.load_all())

MODEL = simai.available()
READING_XFAILS = {
    'both_liberty_lanes_clear_with_parking_and_different_containment_lists':
        'E728: changed-list lane counts 300 late frames in the sim, 0 on the bench; see work/re/handoff-e.md and e728_liberty_contain_filter.md',
    'immediate_move_after_wall_deletion_reaches_the_far_side_without_entering_the_gap':
        'E687: the sim crosses the centre after deletion, the bench walks around; see work/re/e687_wall_plug_delete.md',
    'short_wall_budget_consumes_the_later_top_up':
        'E711: simulator omits the wall connection and later spending; see work/re/handoff-e.md and work/re/e711_wall_topup.md',
    'one_cell_wall_collects_only_the_remaining_cost_after_the_second_grant':
        'E712: simulator omits the wall connection and both later debits; see work/re/handoff-e.md and work/re/e712_wall_split_topup.md',
    'only_the_stock_singularity_kills_infantry_and_moves_the_living_tank':
        'X70: simulator omits the singularity kill, gather and expiration; see work/re/handoff-x.md and work/re/x70_squeezefling.md',
}


@pytest.fixture(scope='module')
def lib():
    return simai.model()['xmldata'].Library() if MODEL else None


def _rows_of(w):
    import build                                   # on the path once simai is loaded
    labels = [lab for _, lab in w.sim.test.counters]
    counters = {name: 0 for name, _ in w.sim.test.counters} | dict(w.sim.counters)   # never set reads 0, as in game
    headings = {role: math.degrees(body.angle) for role, cast in w.sim.m.cast.items()
                if cast.name and (body := w.sim.body(cast.name)) is not None and body.alive}
    return ([t for t, _ in w.sim.series], [dict(zip(labels, v)) for _, v in w.sim.series], counters,
            build.judge(w.sim.test, w.sim.series), [r for b in w.brains.values() for r in b.rec['frames']],
            [o for b in w.brains.values() for o in b.rec['orders']], headings)


def _start(lib, build, check, script='', shot_clock=False, blocks=simai.BLOCKS, teams=False):
    """A scene's run at frame 0 (readings.RUN_OPTS): the player's script given to the Sim, its clock set before a frame,
    the AI brains given the blocks and (teams) keeping their team trail."""
    try:
        w = simai_run.run(build, check, 0, lib=lib, script=script, blocks=blocks, record=teams)
    except simai.NoModel as e:
        pytest.skip(f'needs ra3model.ai: {e}')
    w.sim.shot_clock = shot_clock
    return w


def _advance(w, frames):
    try:
        w.advance(frames)
    except simai.NoModel as e:                    # the mission hands a player to the AI later
        pytest.skip(f'needs ra3model.ai: {e}')


def test_the_runner_gives_a_scene_its_run_options(lib):
    """script reaches the Sim (不打: the player's units hold fire, Sim.combat), shot_clock is set before a frame and
    the brains get the blocks."""
    build, check = GROUPS[0][0][0][:2]              # any scene of the data: the options are the runner's, not a bench's
    plain, opted = _start(lib, build, check), _start(lib, build, check, '不打', True, ())
    assert (plain.sim.combat, plain.sim.shot_clock, plain.sim.t, plain.blocks) == (True, False, 0.0, simai.BLOCKS)
    assert (opted.sim.combat, opted.sim.shot_clock, opted.sim.t, opted.blocks) == (False, True, 0.0, ())


@pytest.mark.parametrize('keys, group', [
    pytest.param(ks, g, id=f'{g[0]["bench_file"]}:' + '+'.join(readings.label(k) for k in ks),
                 marks=pytest.mark.xfail(
                     strict=True, raises=AssertionError,
                     reason=READING_XFAILS[g[0]['id']],
                 ) if g[0]['id'] in READING_XFAILS else
                 pytest.mark.xfail(
                     strict=True, raises=AssertionError,
                     reason={
                         'engine_autospeed': 'X59: all three cars cross at f40 in the sim; see work/re/x59_autospeed.md',
                         'engine_shipslowdeath': 'X60: the sim misses both crash hits; see work/re/handoff-x.md and x60_shipslowdeath.md',
                         'engine_suckup': 'X61: both beams spawn in the sim, but the stock tank stays grounded and alive; see work/re/handoff-x.md and x61_suckup.md',
                         'engine_heightdie': 'X67: balloon drops and height-triggered damage are absent in the sim; see work/re/handoff-x.md and x67_heightdie.md',
                         'engine_gathereject': 'X69: both simulator lanes take splash damage in place; see work/re/handoff-x.md and x69_gathereject.md',
                     }[ks[0][0]],
                 ) if ks in ([('engine_autospeed', 'a', ())], [('engine_shipslowdeath', 'a', ())],
                             [('engine_suckup', 'a', ())],
                             [('engine_gathereject', 'late', ())],
                             [('engine_heightdie', 'a', ()), ('engine_heightdie_roof', 'a', ())]) else ())
    for ks, g in GROUPS
])
def test_the_bench_readings_hold_on_the_simulator(lib, keys, group):
    problems = readings.run_group(keys, group, lambda b, c, **opts: _start(lib, b, c, **opts),
                                  _advance, _rows_of, MODEL)
    assert not problems, '\n'.join(problems)
