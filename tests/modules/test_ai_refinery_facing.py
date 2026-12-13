"""node_facing: the AI sets a refinery down facing its nearest ore node, in 45-degree steps (the bench's six, B 11-27:
work/bench_results aiskirm / aiskin0c / aiskirmrc rpx, the team trail's tstate hd)."""
import math
from types import SimpleNamespace as NS

from test_plans import small  # noqa: F401,I001  (puts experimental/cnv on the path)
import engine.ai.core as simai  # noqa: E402

YARD = NS(template='AlliedConstructionYard', x=3850.0, y=3400.0)
EAST = [NS(template='OreNode', x=4173.0, y=2987.0), NS(template='OreNode', x=4279.0, y=3093.0)]


def test_a_refinery_faces_its_nearest_node_to_the_step():
    bodies = [YARD] + EAST
    got = [round(math.degrees(simai.node_facing(bodies, x, y))) for x, y in
           ((4362, 2829), (4426, 3253), (3875, 2786), (3938, 3126))]
    assert got == [135, -135, 45, -45]
    assert simai.node_facing([YARD], 4362, 2829) is None


def test_a_default_spot_is_not_failed_by_its_own_entry_only_by_others():
    """Spots._refinery_search's default spot, 180 ahead of the node (bench B 12-10 feasel1: a node at 45 degrees gets
    its refinery at 1111,1604); the others' passage points hold it 300 off: aiskirm's node A (106 off node B's) and,
    the nodes facing pi, aiskin0r's (227 off) still fail (bench: ring 5 / the yard's fallback)."""
    from engine.ai.spots import Spots
    me = NS(settings=NS(borders=[], border=0), open_at=lambda x, y, t=None: True, clear=Spots.clear,
            allied_ok=lambda x, y: True, _node_offset=lambda n: 180.0)

    def search(nodes, tried, yard):
        return Spots._refinery_search(me, None, 40.0, 75.0, 500.0, 0.0, 60.0, 3, [yard], nodes, [], [], box, tried)
    box = {'MajorRadius': '60', 'MinorRadius': '45'}       # AlliedRefinery's first shape
    node = NS(x=984.0, y=1477.0, angle=math.pi / 4, radius=52.6)
    assert [round(v) for v in search([node], [node], NS(x=1315.0, y=1278.0))] == [1111, 1604]
    for facing in (0.0, math.pi):
        a, b = (NS(x=e.x, y=e.y, angle=facing, radius=52.6) for e in EAST)
        got = search([a, b], [a], YARD)
        assert got is None or [round(v) for v in got] != [round(a.x + 180.0 * math.cos(facing)), a.y]


def test_a_built_refinery_takes_its_node_a_placed_one_at_three_collectors():
    """open_nodes(miners=True) (AllNearbyNodesFull, B 12-11, INFERRED): bench rao1's two AI-built refineries with a
    collector each read full (the AI expands); ainf2 / ainf4 / ainf3's placed ones only at 3 collectors a refinery."""
    from engine.ai.spots import Spots
    node = NS(name='n', template='OreNode', owner='', kinds=set(), x=0.0, y=0.0)

    def open_(made_by, collectors):
        ref = NS(template='AlliedRefinery', owner='p', kinds={'REFINERY'}, x=100.0, y=0.0, made_by=made_by)
        cars = [NS(template='AlliedMiner', owner='p', kinds={'HARVESTER'}, x=0.0, y=0.0)] * collectors
        return Spots.open_nodes(NS(player='p'), bodies=[node, ref, *cars], miners=True, near=False)
    assert open_('yard', 1) == [] and open_('', 2) == [node] and open_('', 3) == []


def test_a_general_spot_snaps_to_the_turned_grid_and_keeps_off_the_passage_points():
    """Spots.grid_snap / ore_clear (B 12-12, bench aipg feasel1): the fallback's cells 202:166 east / 105:72 west, facing the map's middle, come down where both AIs' barracks stood -- 135 / 45 deg, half a
    cell down; a non-refinery spot fails within 300 of a node's passage point, node + 85 along its facing."""
    from engine.ai.spots import Spots
    node = NS(template='OreNode', x=5077.7, y=1413.6, angle=math.pi / 4)
    me = NS(settings=NS(borders=[(0.0, 0.0, 6800.0, 4800.0)]), _half=lambda t: (45.0, 45.0), _node_offset=lambda n: 180.0,
            world=NS(living=lambda: [node]), ai=NS(opening_done=lambda: done))
    done = False
    me._map_rect = lambda: Spots._map_rect(me)
    me._grid = lambda: Spots._grid(me)
    u0, v0 = me._grid()
    for (a, b), want in (((202, 166), (5406.5, 1615.1, 135)), ((105, 72), (1354.7, 1678.8, 45))):
        u, v = u0 + 30 * b, v0 - 30 * a                     # the cell's corner (aipg cell=a:b)
        x, y = (u - v) / math.sqrt(2), (u + v) / math.sqrt(2)
        sx, sy, f = Spots.grid_snap(me, x, y, math.atan2(2400 - y, 3400 - x), 'AlliedBarracks')
        assert (round(sx, 1), round(sy, 1), round(math.degrees(f))) == want
    px, py = node.x + 85 * math.cos(node.angle), node.y + 85 * math.sin(node.angle)
    assert not Spots.ore_clear(me, px + 299.0, py) and Spots.ore_clear(me, px + 301.0, py)
    done = True                                             # the opening done: 150 (b1212_open)
    assert not Spots.ore_clear(me, px + 149.0, py) and Spots.ore_clear(me, px + 151.0, py)
