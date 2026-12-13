"""Reachability uses the same snapped, eight-connected grid as Ground.way."""
import importlib.util
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location('simhost.simbench', ROOT / 'lab/core/simhost/simbench.py')
simbench = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(simbench)
from simhost.sim import Ground  # noqa: E402
from simhost.simsmall import small_world  # noqa: E402


def terrain(cells):
    height = np.repeat(np.repeat(np.asarray(cells, bool), 2, axis=0), 2, axis=1)
    # A flat, dry heightmap with explicit impassable cells.
    return Ground(SimpleNamespace(DIMS=(*height.shape[::-1], 0), WATERLINE=320,
                                  ground=lambda: SimpleNamespace(e=np.full(height.shape, 350)),
                                  impassable=lambda: ~height))


def assert_way(ground, start, end, expected, closest=False):
    p, q = ground.world(start), ground.world(end)
    assert (ground.way('ground', p, q, closest) is not None) is expected
    assert ground.can_way('ground', p, q, closest) is expected


def test_reach_snaps_to_the_nearest_cell_across_a_wall():
    ground = terrain([[1, 0, 0, 1, 1]] * 3)
    # Column 2 is blocked and closer to column 3 than column 0.
    assert_way(ground, (1, 4), (1, 2), True)
    assert_way(ground, (1, 0), (1, 2), False)


@pytest.mark.parametrize('end, expected', [((1, 2), True), ((1, 20), False)])
def test_reach_closest_still_needs_both_snapped_endpoints(end, expected):
    ground = terrain([[1, 0, 1]] * 3)
    start = (1, 0)
    assert_way(ground, start, end, False)
    assert_way(ground, start, end, expected, closest=True)
    if expected:
        assert ground.way('ground', ground.world(start), ground.world(end), True) == []


def test_reach_rebuilds_components_when_blocks_change():
    ground = terrain([[1, 1, 1]] * 3)
    p, q = (1, 0), (1, 2)
    assert_way(ground, p, q, True)
    assert ground.set_blocks([(*ground.world((1, 1)), np.pi / 2, 60, 20)])     # not thinner than a CELL (covered)
    assert_way(ground, p, q, False)
    assert ground.set_blocks([])
    assert_way(ground, p, q, True)


def test_destroying_the_middle_soviet_wall_segment_opens_a_direct_foot_route():
    template = 'SovietWallSegmentPiece'
    s = small_world([(name, template, 'Soviet_1', 1180, 2375 + dy)
                     for name, dy in [('south', -45), ('middle', 0), ('north', 45)]], model=False)
    s.reblock()
    start, goal = (1105, 2375), (1255, 2375)
    assert s.ground.route('foot', start, goal) != [goal]
    s.world.kill(s.bodies['middle'], 'test', 'EXPLODED')
    assert s.ground.route('foot', start, goal) == [goal]


def test_only_a_measured_thin_bar_shuts_cells_by_their_centres():
    """A 6-thick bar on the cells' points: ours shuts them (review vv #2), a measured prop's (BARS, `centres`) misses
    every CELL centre and leaves the way open (bench 11-22 engine_block gr)."""
    ground = terrain([[1, 1, 1]] * 3)
    p, q = (1, 0), (1, 2)
    assert ground.set_blocks([(*ground.world((1, 1)), np.pi / 2, 60, 6, False)])
    assert_way(ground, p, q, False)
    assert ground.set_blocks([(*ground.world((1, 1)), np.pi / 2, 60, 6, True)])
    assert_way(ground, p, q, True)


def test_the_ai_reach_of_infantry_is_on_the_foot_grid_its_moves_use():
    """A fence that holds only infantry (set_blocks' foot) across the way: the AI's reach says no for a conscript and
    yes for a tank (review 1126d P2: it asked 'ground' while the move went on 'foot')."""
    from engine.ai.core import Brain
    ground = terrain([[1, 1, 1]] * 3)
    assert ground.set_blocks([], foot=[(*ground.world((1, 1)), np.pi / 2, 60, 20)])
    (x, y), q = ground.world((1, 0)), ground.world((1, 2))
    me = SimpleNamespace(world=SimpleNamespace(ground=ground), living=list, foes=tuple, still=dict)
    me._routes = lambda b, p, w=None: Brain._routes(me, b, p, w)
    for kinds, expected in ((['INFANTRY'], False), (['VEHICLE'], True)):
        u = SimpleNamespace(body=SimpleNamespace(surface='ground', kinds=kinds, alive=True, x=x, y=y, weapons=[]))
        assert Brain.reach(me, None, u, q, 'QuickDoesPathExist') is expected
    # with a carrier the recruit pairs it with, the conscript's way is or'd with the carrier's (UseTransports)
    u.body.kinds = ['INFANTRY']
    tank = SimpleNamespace(body=SimpleNamespace(surface='ground', kinds=['VEHICLE']))
    assert Brain.reach(me, None, u, q, 'QuickDoesPathExist', tank) is True


def test_the_ai_reach_goes_through_an_enemy_wall_ring_its_moves_go_round():
    """aifbw2 (A518): a ring of the player's wall pieces round the target; the AI's quick check says yes (its team is
    made and sent at the wall), the units' own route says no; the AI's own ring still shuts it."""
    from engine.ai.core import Brain
    import math
    (cx, cy), n = (1180, 2375), 46
    for owner, expected in (('Player_1', True), ('Soviet_1', False)):
        s = small_world([('w%d' % k, 'SovietWallSegmentPiece', owner, cx + 220 * math.cos(2 * math.pi * k / n),
                          cy + 220 * math.sin(2 * math.pi * k / n)) for k in range(n)], model=False)
        s.reblock()
        here = (cx + 400, cy)
        assert not s.ground.can_route('ground', here, (cx, cy))
        u = SimpleNamespace(body=SimpleNamespace(surface='ground', kinds=['VEHICLE'], alive=True, x=here[0], y=here[1],
                                                 weapons=[], owner='Soviet_1'))
        me = SimpleNamespace(world=s, living=s.world.living, foes=lambda: ('Player_1',), still=dict)
        me._routes = lambda b, p, w=None: Brain._routes(me, b, p, w)
        assert Brain.reach(me, None, u, (cx, cy), 'QuickDoesPathExist') is expected, owner


def test_reach_can_step_diagonally_between_two_blocked_cells():
    ground = terrain([[1, 0], [0, 1]])
    assert_way(ground, (0, 0), (1, 1), True)
