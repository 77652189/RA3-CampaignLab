"""Answer v2 relations against the terrain, decks and locked buildings that will be written."""

from collections import Counter
from dataclasses import dataclass
from html import escape
from itertools import combinations, pairwise
from math import ceil, cos, dist, floor, inf, isfinite, sin, sqrt
from pathlib import Path

import numpy as np
from scipy.ndimage import distance_transform_edt, label

from experimental.mapgen.buildings import FOOT_ONLY_BLOCK, NO_PATH_BLOCK, Shape
from experimental.mapgen.library import BUILDING_USES, CITY_KIT, TOWN_USES
from experimental.mapgen.campaign_writer import rules
from experimental.mapgen.design import OPEN_PURPOSES, ROAD_WIDTH, ROUTING_CELL, DesignError
from experimental.mapgen.roads import (
    CITY_STRAIGHT, CITY_WIDE, SURFACES, corridor_mask, crosses_water, parallel_overlap, unpainted_roads,
)
from experimental.mapgen.terrain import CELL, polygon_mask, strip_mask


# SDK: Peacekeeper geometry and weapon, AttributeModifier_Garrisoned, BaseCivilianStructure.
EYE = 13.
GARRISON_RANGE = 150 * 1.75
GARRISON_VISION = 600.
# SkirmishAI/AIData.xml and the Hydrofoil's regular DEEP_WATER locomotor.
SHIP_DEPTH = 35.
ROUTE_STRIDE = int(ROUTING_CELL / CELL)
UNITS = {'foot': '步兵', 'vehicle': '车辆', 'amphibian': '两栖单位', 'ship': '舰艇'}
# A7 Tokyo Harbor, Japan01: 36,200 square units of paving / 10,968 of SDK box envelope = 3.30.
BASE_PAD_LIMIT = 3.5


@dataclass(frozen=True)
class Witness:
    place: str
    at: tuple[float, float]
    reason: str


@dataclass(frozen=True)
class Answer:
    status: str
    sentence: str
    place: tuple[str, ...]
    decision: str = ''
    witness: Witness | None = None


class _Grid:
    def __init__(self, sketch, ground, roadbed, layout, border, frame, footprints, state='base'):
        self.sketch, self.border = sketch, border
        self.ground, self.roadbed = ground, roadbed
        self.z = ground.raw / rules.RAW_PER_WORLD
        self.x = (np.arange(self.z.shape[1])[None, :] - border) * CELL
        self.y = (np.arange(self.z.shape[0])[:, None] - border) * CELL
        west, south, east, north = frame.state_view(sketch, state, border)
        left, bottom, right, top = frame.bounds
        self.bounds = max(west, left), max(south, bottom), min(east, right), min(north, top)
        x0, y0, x1, y1 = (v * CELL for v in self.bounds)
        self.active = frame.mask & (x0 <= self.x) & (self.x <= x1) & (y0 <= self.y) & (self.y <= y1)
        self.buildings = dict(layout.blocks)
        buildings = tuple(b for group in self.buildings.values() for b in group)
        self.occupants = (*buildings, *footprints)
        self.named = {p.name: p for p in footprints if p.name}
        self.solids = tuple((b, s) for b in self.occupants for s in b.collision)
        self.dry = ground.raw > ground.waterline
        land = self.dry & ~ground.blocked
        deep_water = (ground.waterline - ground.raw >= SHIP_DEPTH * rules.RAW_PER_WORLD) & ~ground.blocked
        self.deck = np.zeros(self.z.shape, bool)
        for bridge in roadbed.bridges if roadbed is not None else ():
            self.deck |= bridge.mask(self.x, self.y)
        self.deck &= self.active
        # Fold the 10-unit terrain samples, then use the SDK object shapes on the routing lattice.
        land, swim, ship, deck = (self.fold(mask & self.active).all(axis=(1, 3))
                                  for mask in (land, ~ground.blocked, deep_water, self.deck))
        step = ROUTE_STRIDE
        x, y = self.x[:, :land.shape[1] * step:step], self.y[:land.shape[0] * step:step, :]
        solid = np.zeros_like(land)
        foot = solid.copy()
        for obj, shape in self.solids:
            if obj.blocking in NO_PATH_BLOCK:
                continue
            mask = shape.contains(x, y)
            foot |= mask
            if obj.blocking not in FOOT_ONLY_BLOCK:
                solid |= mask
        # The swim layer has no deck. An amphibian on land can take the separate land route.
        vehicle = (land & ~solid) | deck
        self.terrain = land | deck          # open before any object stands on it (pockets)
        self.grids = {'foot': ((land & ~foot) | deck,), 'vehicle': (vehicle,),
                      'ship': (ship & ~solid,), 'amphibian': (swim & ~solid, vehicle)}
        self.masks, self.fine_routes = {}, {}

    @staticmethod
    def fold(mask):
        step = ROUTE_STRIDE
        height, width = (n // step for n in mask.shape)
        return mask[:height * step, :width * step].reshape(height, step, width, step)

    def route_area(self, name):
        return self.fold(self.area(name)).any(axis=(1, 3))

    def area(self, name):
        if name not in self.masks:
            sketch = self.sketch
            if name in sketch.corridors:
                mask = corridor_mask(sketch.corridors[name], self.x, self.y)
            elif name in sketch.blocks:
                def face(n):
                    ring = tuple(tuple(map(float, p)) for p in sketch.rings[n][:-1])
                    x, y = np.broadcast_arrays(self.x, self.y)
                    return polygon_mask(ring, x, y)

                mask = face(name)
                for child, block in sketch.blocks.items():
                    if block.get('parent') == name and child in sketch.state_heights['base']:
                        mask &= ~face(child)
            else:
                mask = np.zeros(self.z.shape, bool)
                if name in sketch.roads:
                    for a, b in pairwise(sketch.lines[name]):
                        mask |= strip_mask(self.x, self.y, a, b, ROAD_WIDTH[sketch.roads[name]['width']] / 2)
                    if self.roadbed is not None:
                        mask &= self.deck | self.roadbed.paved
                else:
                    border = name.split('.')[0]
                    for a, b, _, _, section in sketch.border_sections(border):
                        if name in (border, section):
                            # A cell intersecting the cut can cover half a cell diagonal.
                            mask |= strip_mask(self.x, self.y, a, b, CELL / sqrt(2), CELL / 2)
            self.masks[name] = mask
        return self.masks[name]

    def point(self, name):
        return tuple(self.sketch.points.get(name, self.sketch.blocks.get(name))['at'])

    def cell(self, p):
        return tuple(round(v / CELL) + self.border for v in reversed(p))

    def inside(self, p):
        x0, y0, x1, y1 = self.bounds
        return (x0 * CELL <= p[0] <= x1 * CELL and y0 * CELL <= p[1] <= y1 * CELL
                and self.active[self.cell(p)])

    def route_cell(self, p):
        return tuple(floor((v / CELL + self.border) / ROUTE_STRIDE) for v in reversed(p))

    def route_layers(self, who, names, without=()):
        points = [self.point(name) for name in names]
        if not all(map(self.inside, points)):
            return
        cells = [self.route_cell(p) for p in points]
        for layer in self.grids[who]:
            grid = layer.copy()
            for name in without:
                grid &= ~self.route_area(name)
            h, w = grid.shape
            if all(0 <= j < h and 0 <= i < w and grid[j, i] for j, i in cells):
                yield grid, cells

    def reachable(self, who, a, b, without=()):
        for grid, (start, end) in self.route_layers(who, (a, b), without):
            regions = label(grid, structure=np.ones((3, 3), bool))[0]
            if regions[start] == regions[end]:
                return True
        return False

    def lane_length(self, rel, without):
        """A surveyed corridor uses the white-box grid and forbids diagonal corner cuts."""
        from scipy.sparse import coo_matrix
        from scipy.sparse.csgraph import dijkstra

        who, clearance = rel['who'], rel.get('clearance', 0.)
        key = who, clearance
        if key not in self.fine_routes:
            mask = self.active & ((self.dry & ~self.ground.blocked) | self.deck)
            for obj, shape in self.solids:
                if obj.blocking not in NO_PATH_BLOCK and (who == 'foot' or obj.blocking not in FOOT_ONLY_BLOCK):
                    mask &= ~shape.contains(self.x, self.y)
            if clearance:
                mask &= distance_transform_edt(mask) * CELL >= clearance + CELL / sqrt(2)
            self.fine_routes[key] = mask
        mask = self.fine_routes[key].copy()
        if rel.get('within'):
            mask &= np.logical_or.reduce([self.area(name) for name in rel['within']])
        for name in without:
            mask &= ~self.area(name)
        for name, radius in rel.get('outside_range', {}).items():
            for shape in self.named[name].collision:
                mask &= shape.distance_grid(self.x, self.y) > radius
        a, b = (self.cell(self.point(rel[k])) for k in ('from', 'to'))
        if not (mask[a] and mask[b]):
            return inf
        nodes = np.full(mask.shape, -1, dtype=np.int32)
        nodes[mask] = np.arange(mask.sum())
        starts, ends, weights = [], [], []
        for di, dj in ((1, 0), (0, 1), (1, 1), (-1, 1)):
            lo, hi = max(0, -di), mask.shape[1] - max(0, di)
            first = (slice(0, mask.shape[0] - dj), slice(lo, hi))
            last = (slice(dj, mask.shape[0]), slice(lo + di, hi + di))
            valid = mask[first] & mask[last]
            if di and dj:
                valid &= mask[first[0], last[1]] & mask[last[0], first[1]]
            starts.append(nodes[first][valid])
            ends.append(nodes[last][valid])
            weights.append(np.full(valid.sum(), CELL * (sqrt(2) if di and dj else 1)))
        edges = coo_matrix((np.concatenate(weights), (np.concatenate(starts), np.concatenate(ends))),
                           shape=(mask.sum(),) * 2)
        return float(dijkstra(edges, directed=False, indices=nodes[a])[nodes[b]])

    def bypass_witness(self, rel):
        """Locate the alternate crossing on a route that misses the required opening."""
        from skimage.graph import MCP_Geometric

        only = rel['only_via']
        without = (only, rel['without']) if 'without' in rel else (only,)
        for grid, (start, end) in self.route_layers(rel['who'], (rel['from'], rel['to']), without):
            search = MCP_Geometric(np.where(grid, ROUTING_CELL, inf))
            costs, _ = search.find_costs([start], [end])
            if not isfinite(costs[end]):
                continue
            route = search.traceback(end)
            openings = {name: self.route_area(name) for spans in self.sketch.spans.values() for name in spans
                        if name not in without}
            unit = UNITS[rel['who']]
            for cell in route:
                for name, mask in openings.items():
                    if mask[cell]:
                        return Witness(name, self.world(cell, ROUTING_CELL), f'{unit}从这里绕过 {only}')
            return Witness(f'{rel["from"]} 到 {rel["to"]}', self.world(route[len(route) // 2], ROUTING_CELL),
                           f'{unit}绕开 {only} 后仍能通行')
        return None

    def route_witness(self, rel):
        """Explain a failed positive route using the built cell, not the sketch distance."""
        who, a, b = (rel[k] for k in ('who', 'from', 'to'))
        depth = self.ground.waterline - self.ground.raw
        points = [self.point(name) for name in (a, b)]
        layer = self.grids[who][0]
        h, w = layer.shape
        for name, p in zip((a, b), points, strict=True):
            if not self.inside(p):
                return Witness(name, tuple(p), '地点在可玩区外')
            cell = self.cell(p)
            j, i = self.route_cell(p)
            if not (0 <= j < h and 0 <= i < w and any(g[j, i] for g in self.grids[who])):
                if who == 'ship' and 0 <= depth[cell] < SHIP_DEPTH * rules.RAW_PER_WORLD:
                    return self.shallows(name, cell, depth)
                return Witness(name, self.world(cell), f'{UNITS[who]}在这个格子无法通行')
        if who != 'ship':
            return None

        # Lower the depth requirement only far enough to connect the two ends.
        # This finds a bottleneck on the best available channel, even when a
        # straight line between the sites crosses a headland.
        start, end = map(self.cell, points)
        swimming = (depth >= 0) & ~self.ground.blocked & self.active
        if 'without' in rel:
            swimming &= ~self.area(rel['without'])
        thresholds = np.unique(depth[swimming & (depth < SHIP_DEPTH * rules.RAW_PER_WORLD)])
        lo, hi = -1, len(thresholds)
        while lo + 1 < hi:
            mid = (lo + hi) // 2
            regions, _ = label(swimming & (depth >= thresholds[mid]), structure=np.ones((3, 3), bool))
            if regions[start] and regions[start] == regions[end]:
                lo = mid
            else:
                hi = mid
        if lo < 0:
            return None
        from skimage.graph import MCP_Geometric

        threshold = thresholds[lo]
        search = MCP_Geometric(np.where(swimming & (depth >= threshold), CELL, inf))
        search.find_costs([start], [end])
        cell = next(c for c in search.traceback(end) if depth[c] == threshold)
        here = rel.get('only_via')
        if here is None or not self.area(here)[cell]:
            here = next((name for name, spec in self.sketch.blocks.items()
                         if spec.get('kind') == 'water' and self.area(name)[cell]), f'{a} 到 {b}')
        return self.shallows(here, cell, depth)

    def world(self, cell, spacing=CELL):
        return tuple(int(i) * spacing - self.border * CELL for i in reversed(cell))

    def shallows(self, name, cell, depth):
        return Witness(name, self.world(cell),
                       f'航道水深 {depth[cell] / rules.RAW_PER_WORLD:g}，舰艇需要 {SHIP_DEPTH:g}')

    def length(self, who, source, goal, via=None, *, without=(), keep=None):
        """Route distance using weighted diagonal grid legs."""
        from skimage.graph import MCP_Geometric

        best, path = inf, ()
        for grid, (start, end) in self.route_layers(who, (source, goal), without):
            search = MCP_Geometric(np.where(grid, ROUTING_CELL, np.inf))
            if via is None:
                value = search.find_costs([end], [start])[0][start]
                if keep is not None and value < best:
                    path = search.traceback(start)
            else:
                through = np.nonzero(self.route_area(via))
                outbound = search.find_costs([start])[0][through]
                return_search = MCP_Geometric(np.where(grid, ROUTING_CELL, np.inf))
                inbound = return_search.find_costs([end])[0][through]
                costs = outbound + inbound
                value = costs.min(initial=inf)
                if keep is not None and value < best:
                    mid = tuple(axis[costs.argmin()] for axis in through)
                    path = search.traceback(mid) + return_search.traceback(mid)
            best = min(best, value)
        if path:
            keep[tuple(zip(*path))] = True
        return best

    def height(self, x, y):
        gx, gy = np.asarray(x) / CELL + self.border, np.asarray(y) / CELL + self.border
        i = np.clip(gx.astype(int), 0, self.z.shape[1] - 2)
        j = np.clip(gy.astype(int), 0, self.z.shape[0] - 2)
        u, v = gx - i, gy - j
        return ((1 - v) * ((1 - u) * self.z[j, i] + u * self.z[j, i + 1])
                + v * ((1 - u) * self.z[j + 1, i] + u * self.z[j + 1, i + 1]))

    def sight(self, a, b, building=None, target_height=EYE):
        if not (self.inside(a) and self.inside(b)):
            return False
        # A ship observes from the water surface, not from the bed below it.
        start = max(self.height(*a), self.ground.waterline[self.cell(a)] / rules.RAW_PER_WORLD) + EYE
        if building is not None:
            z = building.foundation.z if hasattr(building, 'foundation') else self.height(*a)
            start = z + max(s.height + s.center[2] for s in building.collision)
        end = max(self.height(*b), self.ground.waterline[self.cell(b)] / rules.RAW_PER_WORLD) + target_height
        n = max(2, ceil(2 * dist(a, b) / CELL))
        t = np.arange(1, n) / n
        x, y = (p + (q - p) * t for p, q in zip(a, b))
        ray = start + (end - start) * t
        if np.any(self.height(x, y) > ray):
            return False
        for obj, shape in self.solids:
            if obj is building or shape.height <= 0:
                continue
            hits = shape.contains(x, y)
            if hits.any():
                z = obj.foundation.z if hasattr(obj, 'foundation') else self.height(*shape.center[:2])
                if np.any(ray[hits] <= z + shape.center[2] + shape.height):
                    return False
        return True

    def cover(self, point, road, by, fraction):
        at = self.point(point)
        block = self.sketch.points[point]['block']
        candidates = [b for b in self.buildings.get(block, ()) if b.garrisonable and b.collision]
        building = next((b for b in candidates if any(s.point_gap(at) <= 0 for s in b.collision)), None)
        if building is None:
            building = next((b for b in candidates if b.protagonist), None)
        if building is None:
            return False
        limit = GARRISON_RANGE if by == 'range' else GARRISON_VISION
        paved = self.area(road)
        covered = total = 0.
        for a, b in pairwise(self.sketch.lines[road]):
            length = dist(a, b)
            n = ceil(length / CELL)
            for k in range(n):
                p = tuple(float(u + (v - u) * ((k + .5) / n)) for u, v in zip(a, b))
                total += length / n
                if (self.inside(p) and paved[self.cell(p)]
                        and min(s.point_gap(p) for s in building.collision) <= limit
                        and self.sight((building.x, building.y), p, building)):
                    covered += length / n
        return covered >= fraction * total - 1e-9

    def room(self, point, side, relief=rules.BUILD_VARIATION):
        x, y = self.point(point)
        half = side / 2
        lo, hi = (x - half, y - half), (x + half, y + half)
        if not (self.inside(lo) and self.inside(hi)):
            return False
        # Include the exact footprint limits and every height sample inside them.
        xx, yy = (np.r_[a, np.arange(ceil(a / CELL) * CELL, b, CELL), b] for a, b in zip(lo, hi))
        i = slice(floor(lo[0] / CELL) + self.border, ceil(hi[0] / CELL) + self.border + 1)
        j = slice(floor(lo[1] / CELL) + self.border, ceil(hi[1] / CELL) + self.border + 1)
        square = Shape('BOX', (x, y, 0.), half, half, 0.)
        return (np.ptp(self.height(xx[None, :], yy[:, None])) <= relief
                and np.all(self.dry[j, i] & ~self.ground.blocked[j, i])
                and all(square.gap(s) >= 0 for obj in self.occupants for s in obj.placement))


def _route_values(grid, rel, *, distances=False, keep=None):
    who, goal = rel['who'], rel['to']
    if rel['type'] == '谁先到':
        return tuple(grid.length(who, rel[start], goal, keep=keep) for start in ('a', 'b'))
    start = rel['from']
    if rel['type'] == '绕多远':
        return grid.length(who, start, goal, keep=keep), grid.length(who, start, goal, rel['via'], keep=keep)
    paths = (rel['without'],) if 'without' in rel else ()
    def measure(cuts):
        if rel.keys() & {'within', 'clearance', 'outside_range'}:
            value = grid.lane_length(rel, cuts)
            return value if distances else isfinite(value)
        if distances:
            return grid.length(who, start, goal, without=cuts, keep=keep)
        return grid.reachable(who, start, goal, without=cuts)

    values = (measure(paths),)
    if 'only_via' in rel:
        values += (measure((*paths, rel['only_via'])),)
    return values


def _answer(grid, rel, held):
    kind = rel['type']
    who = rel.get('who')
    unit = UNITS.get(who)
    a, b = rel.get('from'), rel.get('to')
    point = rel.get('point')
    if kind == '通不通':
        only, avoid = rel.get('only_via'), rel.get('without')
        expected = rel.get('reachable', True)
        places = (a, b, *filter(None, (only, avoid)))
        sentence = f'{unit}从 {a} {"能" if expected else "不能"}到 {b}'
        if only:
            sentence += f'，且只能经过 {only}'
        if avoid:
            sentence += f'，避开 {avoid}'
        if guards := rel.get('outside_range'):
            sentence += f'，避开 {"、".join(guards)} 的射程'
        order = rel.get('order')
        if order:
            sentence = f'{order} 航令：{sentence}' if who == 'ship' else f'{order} 行动命令：{sentence}'
        if held:
            return not expected, sentence, places, f'在 {rel["state"]} 状态放行 {order}。'
        if grid is None:
            return False, sentence, places, ''
        connected, *bypass = _route_values(grid, rel)
        if connected != expected:
            if expected and avoid and not only:
                choice = f'在 {a} 到 {b} 之间留一条绕开 {avoid} 的{unit}路线。'
            elif expected:
                choice = f'把 {only or "两地之间的入口"} 接到两侧可走地面，移开挡路的主角或把起终点放到适合{unit}的地面。'
            elif order:
                choice = f'在 {rel["state"]} 状态扣住 {order} 命令。'
            else:
                choice = f'在 {a} 和 {b} 之间延长崖壁或岸线，封上这条{unit}能走的路。'
            return False, sentence, places, choice
        return not any(bypass), sentence, places, f'封住绕开 {only} 的口子，让{unit}只能从那里通过。'
    if kind == '谁先到':
        a, b, goal, lead = rel['a'], rel['b'], rel['to'], rel['min_lead']
        left, right = _route_values(grid, rel) if grid else (inf, inf)
        return (isfinite(left) and isfinite(right) and right - left >= lead,
                f'{unit}从 {a} 去 {goal} 比从 {b} 至少近 {lead:g}', (a, b, goal),
                f'让两边都能到 {goal}，再把 {a} 的入口移近或让 {b} 的来路绕过一段界。')
    if kind == '绕多远':
        via, extra = rel['via'], rel['max_extra']
        best, detour = _route_values(grid, rel) if grid else (inf, inf)
        return (isfinite(detour) and detour - best <= extra,
                f'{unit}从 {a} 经 {via} 到 {b} 多走不超过 {extra:g}', (a, via, b),
                f'把 {via} 的出入口移向 {a} 到 {b} 的主通路，或移开绕路上的阻挡。')
    if kind == '罩住':
        road, by, fraction = rel['road'], rel['by'], rel['fraction']
        sense = '射程' if by == 'range' else '视野'
        return (grid and grid.cover(point, road, by, fraction),
                f'{point} 的驻军楼{sense}罩住 {road} 的 {fraction:.0%}',
                (point, road), f'在 {point} 设可驻军的主角楼并朝 {road} 放近，或移开两者之间的遮挡。')
    if kind == '看得见':
        visible = rel['visible']
        start, end = (grid.point(a), grid.point(b)) if grid else (None, None)
        observer = grid.named.get(rel['observer']) if grid and 'observer' in rel else None
        return (grid and ('observer' not in rel or (observer and observer.garrisonable and observer.at == start))
                and grid.inside(start) and grid.inside(end)
                and grid.sight(start, end, observer, rel.get('target_height', EYE)) == visible,
                f'从 {a} {"看得见" if visible else "看不见"} {b}', (a, b),
                f'调整 {a} 到 {b} 之间的高度档，或{"移开" if visible else "加入"}遮挡物。')
    if kind == '驻军楼':
        points, count = rel['points'], rel['count']
        actual = sum(p.garrisonable and p.at == grid.point(p.name) for p in grid.named.values()
                     if p.name in points) if grid else 0
        return (actual == count, f'指定地点有 {actual}/{count} 座同名可驻军楼', tuple(points),
                '把缺失的驻军楼放回对应地点。')
    side = rel['side']
    purpose = OPEN_PURPOSES.get(rel.get('purpose'))
    sentence = f'{point} 有边长 {side:g} 的净平地'
    if purpose:
        sentence += f'，用于{purpose}'
    return (grid and grid.room(point, side, rel.get('relief', rules.BUILD_VARIATION)), sentence, (point,),
            f'在 {point} 留一块同高的空地，移开侵入的物件，或把位置移离岸线和坡肩。')


def _layout_dependencies(sketch, has_road_kit):
    road_edges = [edge for road in sketch.roads for edge in sketch.edges[road]]
    buildings = bool(sketch.fixed) or any('protagonist' in spec or spec['use'] in TOWN_USES
                    for spec in sketch.blocks.values() if spec.get('kind') != 'water') or bool(sketch.child_specs)
    bridges = bool(sketch.bridges) or any(crosses_water(sketch, edge) for edge in road_edges)
    model_roads = sketch.roads.keys() if has_road_kit else set(unpainted_roads(sketch))
    return buildings, bridges, model_roads


def _requires_layout(grid, rel, dependencies):
    buildings, bridges, model_roads = dependencies
    kind = rel['type']
    if kind in ('罩住', '驻军楼') or 'observer' in rel or 'outside_range' in rel:
        return '需要布局：核对驻军楼和实路。'
    if kind == '看得见':
        # Layout objects can obscure a clear ray, but cannot clear one blocked by terrain.
        if (buildings or bridges or model_roads) and grid.sight(
                grid.point(rel['from']), grid.point(rel['to'])):
            return '需要布局：核对布局物件对视线的遮挡。'
    elif kind == '放得下':
        if (buildings or bridges or model_roads) and grid.room(rel['point'], rel['side']):
            return '需要布局：核对布局物件是否占用净地。'
    elif any(rel.get(key) in model_roads for key in ('via', 'only_via', 'without')):
        return '需要布局：核对实际道路所占的通行格。'
    elif bridges or (rel['who'] != 'ship' and buildings):
        return '需要布局：核对楼房和桥面对通行的影响。'
    return ''


def _unexpanded(sketch, state):
    return any(table[state] != table['base'] for table in (sketch.state_pass, sketch.state_heights))


def dock_route_cells(sketch, ground, roadbed, layout, border, frame, footprints):
    """Keep one shortest path per land reading free when filling open dock yards."""
    reserved = np.zeros_like(ground.blocked)
    grids = {}
    for rel in sketch.relations.values():
        state = rel.get('state', 'base')
        if rel.get('who') not in ('foot', 'vehicle', 'amphibian') or _unexpanded(sketch, state):
            continue
        if sketch.order_held(state, rel.get('order')) or rel.keys() & {'within', 'clearance', 'outside_range'}:
            continue
        key = frame.state_view(sketch, state, border)
        if key not in grids:
            grids[key] = _Grid(sketch, ground, roadbed, layout, border, frame, footprints, state)
        grid = grids[key]
        height, width = grid.grids['foot'][0].shape
        stride = ROUTE_STRIDE
        _route_values(grid, rel, distances=True, keep=reserved[:height * stride:stride, :width * stride:stride])
    return reserved


def check_dressing_routes(sketch, ground, roadbed, layout, border, frame, before, after):
    if not any(p.blocking not in NO_PATH_BLOCK for p in after[len(before):]):
        return
    routes = {}
    for name, rel in sketch.relations.items():
        state = rel.get('state', 'base')
        if 'who' in rel and not _unexpanded(sketch, state) and not sketch.order_held(state, rel.get('order')):
            routes[name] = rel
    if not routes:
        return
    grids = {}
    for name, rel in routes.items():
        state = rel.get('state', 'base')
        key = frame.state_view(sketch, state, border)
        if key not in grids:
            grids[key] = tuple(_Grid(sketch, ground, roadbed, layout, border, frame, occupied, state)
                               for occupied in (before, after))
        old, new = (_route_values(grid, rel, distances=True) for grid in grids[key])
        if not np.allclose(old, new, rtol=0, atol=1e-9):
            raise DesignError(name, 'dressing', f'scenery changes lane {name}')


def parallel_road_pairs(placements):
    """Count overlapping city carriageway pieces from the actual placements."""
    widths = dict((SURFACES[CITY_KIT][:2], CITY_WIDE))
    model, pitch, width = CITY_STRAIGHT
    pieces = [((a.x, a.y), (b.x, b.y), widths[a.template]) for a, b in pairwise(placements)
              if a.template == b.template and a.template in widths and a.flags & 6 == 2 and b.flags & 6 == 4]
    for p in placements:
        if p.template == model:
            dx, dy = -sin(p.angle) * pitch / 2, cos(p.angle) * pitch / 2
            pieces.append(((p.x - dx, p.y - dy), (p.x + dx, p.y + dy), width))
    return sum(bool(parallel_overlap(a, b, p, q, max(w, v)))
               for (a, b, w), (p, q, v) in combinations(pieces, 2))


def evaluate(sketch, ground, roadbed, layout, border, frame, footprints=(), *, sketch_only=False,
             has_road_kit=False):
    """Answer named orders and check open routes on the exported geometry."""
    dependencies = _layout_dependencies(sketch, has_road_kit) if sketch_only else None
    answers, grids = {}, {}
    if roadbed is not None and roadbed.kit == CITY_KIT:
        pairs = parallel_road_pairs(roadbed.placements)
        answers['roadbed:parallel'] = Answer('fail' if pairs else 'pass', f'间距小于路宽的平行路件对：{pairs}', (),
                                             '把相邻路件合成一条路。' if pairs else '')
    for name, relation in sketch.relations.items():
        state = relation.get('state', 'base')
        held = sketch.order_held(state, relation.get('order'))
        pending, grid = '', None
        if not held:
            if _unexpanded(sketch, state):
                pending = f'先把 {state} 的过口或水位变动展开成可检查的地图。'
            else:
                key = frame.state_view(sketch, state, border)
                if key not in grids:
                    grids[key] = _Grid(sketch, ground, roadbed, layout, border, frame, footprints, state)
                grid = grids[key]
                if dependencies is not None:
                    pending = _requires_layout(grid, relation, dependencies)
        ok, sentence, places, decision = _answer(None if pending else grid, relation, held)
        if state != 'base':
            sentence = f'{state} 状态下，{sentence}'
        witness = None
        if not pending and not held and not ok and relation['type'] == '通不通' and relation.get('reachable', True):
            witness = grid.route_witness(relation)
            if witness is None and relation.get('only_via'):
                witness = grid.bypass_witness(relation)
            if witness:
                x, y = witness.at
                decision = f'{witness.place}（{x:g}, {y:g}）{witness.reason}。{decision}'
        status = 'pending' if pending else 'pass' if ok else 'fail'
        answers[name] = Answer(status, sentence, places, pending or ('' if ok else decision), witness)
    return answers


def pockets(sketch, ground, roadbed, layout, border, frame, footprints=(), designed=None):
    """designed = (layout, footprints) the design itself placed: pockets those already make are listed, not failed."""
    known = _pockets(_Grid(sketch, ground, roadbed, designed[0], border, frame, designed[1]))[1] if designed else None
    return _pockets(_Grid(sketch, ground, roadbed, layout, border, frame, footprints), known)[0]


def _pockets(grid, known=None):
    """Open cells the terrain joins to a larger open area but the objects shut off (buildings and dressing closing a
    ring, city-blocks 251): each terrain area must stay one open area for foot and for vehicles. A pocket touching
    `known[who]` (shut cells with only the design's own objects) is not the generator's doing. -> (answers, shut)."""
    eight, out, shut = np.ones((3, 3), bool), {}, {}
    terrain = label(grid.terrain, structure=eight)[0].ravel()
    step = ROUTE_STRIDE
    for who in ('foot', 'vehicle'):
        parts, n = label(grid.grids[who][0], structure=eight)
        ids, first, sizes = np.unique(parts.ravel(), return_index=True, return_counts=True)
        largest = {}
        for p, t, size in zip(ids[1:], terrain[first[1:]], sizes[1:]):
            if size > largest.get(t, (0, 0))[0]:
                largest[t] = size, p
        main = {p for _, p in largest.values()}
        shut[who] = (parts > 0) & ~np.isin(parts, list(main))
        old = set(np.unique(parts[shut[who] & known[who]])) if known else set()
        at, had = [], []
        for p, f, size in zip(ids[1:], first[1:], sizes[1:]):
            if p not in main:
                j, i = divmod(int(f), parts.shape[1])
                (had if p in old else at).append((float(grid.x[0, i * step]), float(grid.y[j * step, 0]), int(size)))
        note = f'；设计固定物件本来就围出的 {len(had)} 处不算：{had[:6]}' if had else ''
        out[f'pockets.{who}'] = Answer('fail' if at else 'pass', f'{who} 被物件围死的格子：{sum(s for *_, s in at)}'
                                       f'（{len(at)} 处，x, y, 格数：{at[:6]}）{note}', (),
                                       '别让布景和楼围成闭合圈。' if at else '')
    return out, shut


def draw_failures(sketch, answers, path):
    """Draw a named sketch followed by any failed relations and their exact cells."""
    failed = [(name, answer) for name, answer in answers.items() if answer.status == 'fail']
    all_points = [p for line in sketch.lines.values() for p in line]
    xmin, ymin = map(min, zip(*all_points))
    xmax, ymax = map(max, zip(*all_points))
    scale = min(540 / (xmax - xmin), 340 / (ymax - ymin))

    def xy(point):
        return 30 + (float(point[0]) - xmin) * scale, 122 + (ymax - float(point[1])) * scale

    def line(points, color, width):
        run = ' '.join(f'{x:.2f},{y:.2f}' for x, y in map(xy, points))
        return f'<polyline points="{run}" fill="none" stroke="{color}" stroke-width="{width}"/>'

    def text(x, y, label, color='#eee'):
        return f'<text x="{x:.2f}" y="{y:.2f}" fill="{color}">{escape(label)}</text>'

    backdrop = [line(run, '#86badd' if name in sketch.roads else '#81939b', 1)
                for name, run in sketch.lines.items()]
    height = (1 + len(failed)) * 480
    svg = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 640 {height}" '
           'font-family="sans-serif" font-size="15">',
           f'<rect width="640" height="{height}" fill="#23313a"/>']
    svg.extend([text(24, 26, '地图草图'), *backdrop])
    for border in sketch.borders:
        for a, b, _, _, section in sketch.border_sections(border):
            if sketch.base_pass.get(section):
                svg.append(line((a, b), '#f1bd69', 3))
    for name, place in (sketch.blocks | sketch.points).items():
        if 'at' in place:
            x, y = xy(place['at'])
            tooltip = f'<title>{escape(place.get("use", name))}</title>'
            svg.append(f'<g>{tooltip}{text(x + 5, y - 4, name)}</g>')
    for index, (name, answer) in enumerate(failed, 1):
        svg += [f'<g transform="translate(0 {index * 480})">',
                text(24, 26, f'{name} · {answer.sentence}'), *backdrop]
        for place in answer.place:
            if place in sketch.rings:
                svg.append(line(sketch.rings[place], '#f1bd69', 3))
            elif place in sketch.lines:
                svg.append(line(sketch.lines[place], '#f1bd69', 3))
            elif place not in sketch.points:
                border = place.split('.')[0]
                for a, b, _, _, section in sketch.border_sections(border):
                    if section == place:
                        svg.append(line((a, b), '#f1bd69', 3))
            spec = sketch.points.get(place, sketch.blocks.get(place, {}))
            if 'at' in spec:
                x, y = xy(spec['at'])
                svg += [f'<circle cx="{x:.2f}" cy="{y:.2f}" r="4" fill="#f1bd69"/>',
                        text(x + 7, y - 4, place, '#f1bd69')]
        if answer.witness:
            w = answer.witness
            x, y = xy(w.at)
            px, py = w.at
            svg += [f'<circle cx="{x:.2f}" cy="{y:.2f}" r="8" fill="none" stroke="#ff7777" stroke-width="3" '
                    f'data-world-x="{px:g}" data-world-y="{py:g}"><title>{escape(w.place)} · '
                    f'{escape(w.reason)}</title></circle>']
        message = answer.decision
        svg += [text(24, 50 + 20 * k, message[i:i + 39], '#ffc3b3')
                for k, i in enumerate(range(0, len(message), 39))]
        svg.append('</g>')
    Path(path).write_text('\n'.join([*svg, '</svg>']), encoding='utf-8')


def child_contents(plan, ground, layout, scenery, children, level, border):
    """Use actual buildings and native bay markers on the same ownership grid as paint."""
    if not children:
        return {}
    def owner(obj):
        i, j = (round(v / CELL) + border for v in (obj.x, obj.y))
        if 0 <= j < ground.owners.shape[0] and 0 <= i < ground.owners.shape[1]:
            return ground.owners[j, i]
        return -1

    buildings = Counter(owner(b) for _, group in layout.blocks for b in group)
    props = Counter(map(owner, scenery))
    bays = Counter(owner(a) for a, b in pairwise(scenery)
                   if getattr(a, 'flags', None) == 10 and getattr(b, 'flags', None) == 12
                   and a.template == b.template and 'parkinglines' in a.template.casefold() and owner(a) == owner(b))

    answers = {}
    for i, block in enumerate(plan.blocks):
        if block.surface is None:
            continue
        name, use = block.surface.id, block.surface.use
        if name not in children:
            continue
        wanted = 2 if use == 'rowhouse' else int(use in BUILDING_USES or use == 'parking')
        found = bays[i] if use == 'parking' else buildings[i] + (props[i] if use == 'reserved' else 0)
        ok = found >= wanted if use != 'reserved' else found == 0
        pending = level == 'sketch' or (use == 'parking' and level == 'layout')
        status = 'pending' if pending else 'pass' if ok else 'fail'
        answers[f'{name}.contents'] = Answer(status, f'{name}（{use}）配方内容', (name,),
                                             '' if ok else f'需要 {wanted}，实际 {found}。')
    return answers


def base_pad_areas(areas):
    return {f'{site}.base_pad': Answer('pass' if 0 < paved <= BASE_PAD_LIMIT * footprint else 'fail',
                                     f'{site} 基地铺地为占地的 {paved / footprint:.2f} 倍（上限 {BASE_PAD_LIMIT:g}）',
                                     (site,))
            for site, (paved, footprint) in areas.items()}
