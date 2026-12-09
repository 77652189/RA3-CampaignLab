"""Expand a terrain plan on the container's 10-unit grid, then write its terrain chunks.

XY and water levels use world units. Block steps are absolute; a plane is in world height.
Cliff runs face left (high ground is on the left of the directed line). A ramp starts at its
low landing and points uphill; the rise in steps determines its length. Blocks paint in order.
"""
from collections import defaultdict
from dataclasses import dataclass, replace
import math

import numpy as np
from scipy.ndimage import distance_transform_edt

from experimental.mapgen.design import LAND, STEP_WORLD, DesignError, face_rings, on_segment, point_in_ring
from experimental.mapgen.campaign_writer import RAMP_MAX, mapterrain, newmap, rules
from experimental.mapgen.library import CLIFF_STEP_RAW, STYLE_DEFAULTS, URBAN_GROUND, cliff_corners, straight_cliff

CELL = rules.CELL
RAMP_LENGTH = 180
FRAME_MARGIN = 400  # clear the visible edge at the stock camera framing
SUB_DEPTH = 70              # WorldBuilder manual, docs/research/first-party.md
SHORE_RISE = 4              # world units per cell: 6.4 writer units, below the ramp limit of 6.5
VISIBLE = rules.FIELDS.index('visible')
ON_SHORE = 2 * SHORE_RISE   # two bank cells' rise on each side of the waterline
# These meshes leave openings in the face. Keep the backing terrain visible.
_OPEN_CLIFF_FACES = {'VL_CliffWall02', 'YU_SeaCliffWall04', 'YU_SeaCliffWall12'}

@dataclass(frozen=True)
class Surface:
    id: str
    use: str
    kit: str
    seed: int = 0
    ground_texture: str | None = None


@dataclass(frozen=True)
class Block:
    points: tuple
    height: int | tuple      # whole steps, or (world Z at 0,0, rise per world X, rise per world Y)
    texture: str = 'Grass_Heidelberg01'
    surface: Surface | None = None


@dataclass(frozen=True)
class Cliff:
    start: tuple
    end: tuple
    kit: str


@dataclass(frozen=True)
class Ramp:
    low: tuple
    uphill: tuple
    steps: int
    width: float

    @property
    def half_shoulders(self):
        return self.width / 2 + CELL


@dataclass(frozen=True)
class Quay:
    start: tuple
    end: tuple
    kit: str
    steps: int


@dataclass(frozen=True)
class Water:
    points: tuple            # footprint includes the sloping banks
    level: int = 200         # all footprints on a plan use the map's global water level
    islands: tuple = ()


@dataclass(frozen=True)
class TerrainPlan:
    blocks: tuple = ()
    cliffs: tuple = ()
    ramps: tuple = ()
    water: tuple = ()
    base_steps: int = 3
    ground: str = 'Grass_Heidelberg01'
    cliff: str = 'Cliff_Gibraltar1'
    shore: str = STYLE_DEFAULTS['edges']['shore_surface']['texture']
    quays: tuple = ()
    closed_edges: tuple = ()  # closed land and shoreline cuts, each an (a, b) world segment
    sealed_shores: tuple = ()
    design_water: tuple | None = None
    design_land_count: int = 0


@dataclass(frozen=True)
class Piece:
    template: str
    x: float
    y: float
    angle: float
    z: float = 0.


@dataclass(frozen=True)
class Blend:
    backdrop: str
    road: str | None
    asphalt: str | None
    authored: frozenset[int] = frozenset()


@dataclass
class Ground:
    raw: np.ndarray
    blocked: np.ndarray
    textures: np.ndarray
    hidden: np.ndarray
    pieces: tuple
    issues: tuple
    owners: np.ndarray
    ramp: np.ndarray
    shore: np.ndarray
    waterline: np.ndarray
    ramp_edges: np.ndarray
    rank: tuple = ()
    blend: Blend | None = None
    errors: tuple = ()
    water: tuple = ()
    cliff_joints: np.ndarray | None = None

    def edge_texture(self, i, j, ni, nj, name):
        if self.hidden[j, i] or self.hidden[nj, ni]:
            return None
        blend = self.blend
        materials = (self.textures[j, i], self.textures[nj, ni])
        if blend.road in materials or blend.asphalt in materials or self.owners[j, i] == self.owners[nj, ni]:
            return name
        if (self.ramp_edges[j, i] or self.ramp_edges[nj, ni] or
                (self.cliff_joints is not None and (self.cliff_joints[j, i] or self.cliff_joints[nj, ni]))):
            return name
        if self.blocked[j, i] or self.blocked[nj, ni]:
            return None
        if ((self.ramp[j, i] and self.ramp[nj, ni]) or
                self.owners[j, i] in blend.authored or self.owners[nj, ni] in blend.authored):
            return name
        return blend.backdrop


@dataclass(frozen=True)
class DesignFrame:
    mask: np.ndarray
    bounds: tuple[int, int, int, int]  # inclusive rectangle in cells, relative to the playable corner
    exact: bool = False

    def close(self, ground):
        if self.exact:
            return ground  # The native border already bounds the complete terrain profile.
        return replace(ground, blocked=ground.blocked | ~self.mask)

    def map_borders(self, padding):
        if self.exact:
            return [self.bounds]
        height, width = self.mask.shape
        whole = (0, 0, width - 2 * padding, height - 2 * padding)
        # The active border clips the scene as well as the camera. Movement
        # still stops at the design faces via close().
        x0, y0, x1, y1 = self.bounds
        pad = int(FRAME_MARGIN / CELL)
        view = (max(0, x0 - pad), max(0, y0 - pad), min(whole[2], x1 + pad), min(whole[3], y1 + pad))
        return [whole] if view == whole else [whole, view]

    def state_view(self, sketch, state, padding):
        """The native, camera-padded rectangle for the selected faces, in cells."""
        base = self.map_borders(padding)[-1]
        selected = sketch.playable[state]
        if selected == sketch.playable['base']:
            return base
        if not selected:
            raise DesignError(state, 'playable', 'a native map border needs at least one playable block')
        x, y = zip(*(point for block in selected for point in sketch.rings[block]))
        rect = (max(base[0], math.floor((min(x) - FRAME_MARGIN) / CELL)),
                max(base[1], math.floor((min(y) - FRAME_MARGIN) / CELL)),
                min(base[2], math.ceil((max(x) + FRAME_MARGIN) / CELL)),
                min(base[3], math.ceil((max(y) + FRAME_MARGIN) / CELL)))
        if rect[0] >= rect[2] or rect[1] >= rect[3]:
            raise DesignError(state, 'playable', 'selected blocks leave no border inside the map')
        return rect


def design_frame(sketch, ground, background_count, border):
    """The union of design faces, clipped to the map's playable cells."""
    mask = ground.owners >= background_count
    for name, spec in sketch.blocks.items():
        if spec.get('kind') == 'water':
            y, x = (np.indices(mask.shape) - border) * CELL
            ring = tuple(tuple(map(float, p)) for p in sketch.rings[name][:-1])
            mask |= polygon_mask(ring, x, y)
    height, width = mask.shape
    # The east/north boundary vertices are included in the map rectangle.
    mask[:border] = mask[height - border + 1:] = False
    mask[:, :border] = mask[:, width - border + 1:] = False
    rows = np.flatnonzero(mask.any(axis=1))
    cols = np.flatnonzero(mask.any(axis=0))
    if len(rows) < 2 or len(cols) < 2:
        raise DesignError('$', 'playable', 'design has no playable rectangle inside the map')
    bounds = tuple(int(v) - border for v in (cols[0], rows[0], cols[-1], rows[-1]))
    return DesignFrame(mask, bounds, exact=sketch.terrain_profile is not None)


def _design_water(sketch):
    wet = {name for name, spec in sketch.blocks.items() if spec.get('kind') == 'water'}
    # A line inside continuous water (e.g. the mouth of a port) is a design
    # boundary only. Neither face should build a bank along it.
    edges = {(a, b) if left in wet else (b, a)
             for (a, b), (left, right) in sketch.sides.items() if (left in wet) != (right in wet)}
    outer, other = face_rings(sorted(edges))
    islands = {tuple(ring): [] for ring in outer if (ring[0], ring[1]) in edges}
    for ring in other:
        if (ring[0], ring[1]) in edges:
            parent = next(rim for rim in islands if point_in_ring(ring[0], rim) == 1)
            islands[parent].append(ring)

    def points(ring):
        return tuple(tuple(map(float, point)) for point in ring[:-1])

    return tuple(Water(points(rim), islands=tuple(map(points, holes))) for rim, holes in islands.items())


def frame_apron(sketch, plan, size):
    """Continue land grades and open water past a rectangular playable edge."""
    rim = [(a, b, left or right) for (a, b), (left, right) in sketch.sides.items()
           if bool(left) != bool(right)]
    if not rim:
        return plan
    axes = tuple(zip(*(p for a, b, _ in rim for p in (a, b))))
    lo, hi = tuple(map(min, axes)), tuple(map(max, axes))
    w, h, pad = size
    far = ((w - 2 * pad) * CELL, (h - 2 * pad) * CELL)
    outside = tuple((max(0., a - FRAME_MARGIN), min(cap, b + FRAME_MARGIN))
                    for a, b, cap in zip(lo, hi, far))
    # An open basin runs past the raster. Its adjacent dry grade must reach the
    # raster edge too, or the backdrop creates a step on the extended shore.
    raster = tuple((-pad * CELL, cap + (pad - 1) * CELL) for cap in far)
    open_shore = any(sketch.medium(face) != LAND for _, _, face in rim) and plan.design_water is None
    land_limits = raster if open_shore else outside

    def extend(p, limits=outside):
        return tuple(float(a if v == first else b if v == last else v)
                     for v, first, last, (a, b) in zip(p, lo, hi, limits))

    def rim_axis(a, b):
        return next((i for i, (u, v, bounds) in enumerate(zip(a, b, zip(lo, hi))) if u == v and u in bounds), None)

    if any(rim_axis(a, b) is None for a, b, _ in rim):
        return plan
    apron = []
    surfaces = {b.surface.id: b.surface for b in plan.blocks if b.surface is not None}
    for a, b, face in rim:
        if sketch.medium(face) != LAND:
            continue
        normal = rim_axis(a, b)
        a, b = tuple(map(float, a)), tuple(map(float, b))
        aa, bb = extend(a, land_limits), extend(b, land_limits)
        if aa[normal] != a[normal]:
            apron.append(Block((a, b, bb, aa), sketch.blocks[face]['height'], surface=surfaces[face]))
    cliffs = []
    for cliff in plan.cliffs:
        a, b = cliff.start, cliff.end
        aa, bb = extend(a), extend(b)
        # Continue a cardinal cliff where it crosses the rim perpendicular
        # to the new strips. Leave unrelated and diagonal runs as drawn.
        if any(p == q and p not in bounds for p, q, bounds in zip(a, b, zip(lo, hi))):
            cliff = Cliff(aa, bb, cliff.kit)
        cliffs.append(cliff)
    high = max(plan.base_steps, max((spec['height'] for spec in sketch.blocks.values()
                                    if spec.get('kind') != 'water'), default=0)) * STEP_WORLD

    def open_water(water):
        # Only the side banks belong in the scene. Put the polygon's closing
        # edge past the raster by a full bank run, so it cannot grow a beach
        # across an open sea lane or river mouth at the camera boundary.
        bank_run = math.ceil(max(0, high - water.level + SUB_DEPTH) / SHORE_RISE) * CELL
        seaward = tuple((-(pad * CELL + bank_run), cap + (pad - 1) * CELL + bank_run) for cap in far)
        points = []
        for i, point in enumerate(water.points):
            prev = rim_axis(water.points[i - 1], point)
            following = rim_axis(point, water.points[(i + 1) % len(water.points)])
            if prev is None and following is not None:
                points.append(point)
            points.append(extend(point, seaward) if prev is not None or following is not None else point)
            if prev is not None and following is None:
                points.append(point)
        return replace(water, points=tuple(p for i, p in enumerate(points) if p != points[i - 1]))

    # A caller-supplied footprint already controls its own camera margin.
    water = tuple(map(open_water, plan.water)) if plan.design_water is None else plan.water
    design_water = plan.water if water != plan.water else plan.design_water
    return replace(plan, blocks=(*apron, *plan.blocks), cliffs=tuple(cliffs), water=water, design_water=design_water)


def _join_cliffs(cliffs):
    """A straight cliff can be split by a street or a face name without a physical joint."""
    merged = []
    for cliff in cliffs:
        for i in reversed(range(len(merged))):
            other = merged[i]
            if cliff.kit != other.kit:
                continue
            first, second = (other, cliff) if other.end == cliff.start else (cliff, other)
            if first.end == second.start and on_segment(first.end, first.start, second.end):
                cliff = Cliff(first.start, second.end, cliff.kit)
                del merged[i]
        merged.append(cliff)
    return tuple(merged)


def from_design(sketch, plan, kit):
    """Lay out the v2 faces and explicit land openings using the measured cliff and ramp rules."""
    def depth(name):
        parent = sketch.blocks[name].get('parent')
        return 0 if parent is None else 1 + depth(parent)

    faces = {name: tuple(tuple(map(float, p)) for p in sketch.rings[name][:-1])
             for name in sorted(sketch.blocks, key=depth)}
    blocks = tuple(Block(points, spec['height'], spec.get('ground_texture', URBAN_GROUND.get(spec['use'], plan.ground)),
                         surface=Surface(name, spec['use'], spec.get('kit', kit), sketch.block_seed(name),
                                         spec.get('ground_texture')))
                   for name, points in faces.items() if (spec := sketch.blocks[name]).get('kind') != 'water')
    water = _design_water(sketch)
    cliffs, ramps, quays, closed_edges, sealed_shores = {}, [], [], [], []
    for border in sketch.borders:
        quay = border in sketch.quays
        for (a, b), _, _ in sketch.border_edges[border]:
            left, right = sketch.sides[a, b]
            if quay:
                dry, points = (left, (a, b)) if sketch.medium(left) == LAND else (right, (b, a))
                spec = sketch.blocks[dry]
                quays.append(Quay(*(tuple(map(float, p)) for p in points),
                                  spec.get('kit', kit), spec['height']))
            if not left or not right or any(sketch.medium(f) != LAND for f in (left, right)):
                continue
            diff = sketch.blocks[left]['height'] - sketch.blocks[right]['height']
            if diff:
                points = tuple(tuple(map(float, p)) for p in ((a, b) if diff > 0 else (b, a)))
                high = left if diff > 0 else right
                grades = tuple(sorted((sketch.blocks[left]['height'], sketch.blocks[right]['height'])))
                cliffs.setdefault(grades, []).append(Cliff(*points, sketch.blocks[high].get('kit', kit)))
        sections = []
        for a, b, left, right, name in sketch.border_sections(border):
            if not left or not right:
                continue
            allowed = sketch.base_pass.get(name)
            if sketch.medium(left) != sketch.medium(right):
                if allowed is not None and 'amphibian' not in allowed and not quay:
                    if allowed:
                        raise DesignError(name, 'shore', 'a land/water crossing can open only to amphibians')
                    sealed_shores.append((a, b))
                    closed_edges.append((a, b))
            elif sketch.medium(left) == LAND:
                diff = sketch.blocks[left]['height'] - sketch.blocks[right]['height']
                if allowed and allowed != LAND:
                    raise DesignError(name, 'opening', 'a land opening carries all ground units')
                if not diff and allowed == frozenset():
                    closed_edges.append((a, b))
                if diff and allowed:
                    if not sections or sections[-1][0] != name or sections[-1][1][-1][1] != a:
                        sections.append((name, []))
                    sections[-1][1].append((a, b, diff))
        for name, parts in sections:
            a, b, diff = parts[0][0], parts[-1][1], parts[0][2]
            tangent = unit_direction(np.subtract(b, a))
            if any(rise != diff or not np.allclose(unit_direction(np.subtract(q, p)), tangent)
                   for p, q, rise in parts):
                raise DesignError(name, 'ramp', 'choose an opening along one straight cliff of constant rise')
            spec = sketch.borders[border]
            opening = spec.get('segments', {}).get(name.split('.')[-1], {}) if name != border else {}
            width = opening.get('width', min(math.dist(a, b), spec.get('width', math.inf)))
            if width > math.dist(a, b) + 1e-7:
                raise DesignError(name, 'ramp', 'ramp width exceeds its opening along the cliff')
            uphill = np.array((-tangent[1], tangent[0])) * (1 if diff > 0 else -1)
            low = (np.add(a, b) / 2) - uphill * (RAMP_LENGTH * abs(diff) / 2)
            ramps.append(Ramp(tuple(low), tuple(uphill), abs(diff), width))
    inferred = [c for group in cliffs.values() for c in _join_cliffs(group)]
    for cliff in plan.cliffs:
        for i, other in enumerate(inferred):
            if (cliff.start, cliff.end) == (other.start, other.end):
                inferred[i] = cliff  # A complete design run may name a different measured wall kit.
                break
            if cliff.kit == other.kit and on_segment(other.start, cliff.start, cliff.end) and on_segment(
                    other.end, other.start, cliff.end):
                # A camera-side run can continue the same wall past either end.
                if not any(_enters_design(sketch, a, b) for a, b in
                           ((cliff.start, other.start), (other.end, cliff.end)) if a != b):
                    inferred[i] = cliff
                    break
            if cliff.kit == other.kit and on_segment(cliff.start, other.start, other.end) and on_segment(
                    cliff.end, cliff.start, other.end):
                break
        else:
            if _enters_design(sketch, cliff.start, cliff.end):
                raise DesignError('$', 'cliff', f'{cliff.start} → {cliff.end} conflicts with a design cliff')
            inferred.append(cliff)
    for ramp in plan.ramps:
        if ramp not in ramps:
            if _ramp_enters_design(sketch, ramp):
                raise DesignError('$', 'ramp', f'{ramp.low} must match a design ramp or lie outside the playable frame')
            ramps.append(ramp)
    return replace(plan, blocks=(*plan.blocks, *blocks), water=plan.water or water, quays=(*plan.quays, *quays),
                   cliffs=tuple(inferred), ramps=tuple(ramps),
                   closed_edges=(*plan.closed_edges, *closed_edges), sealed_shores=tuple(sealed_shores),
                   design_water=water if plan.water else None, design_land_count=len(blocks))


def _enters_design(sketch, a, b):
    rim = [(p, q) for (p, q), faces in sketch.sides.items() if None in faces]
    if any(sketch.face_at(p) is not None for p in (a, b, tuple((u + v) / 2 for u, v in zip(a, b)))):
        return True
    # A line with both ends outside can still pass through the playable frame.
    dx, dy = np.subtract(b, a)
    for p, q in rim:
        ux, uy = np.subtract(q, p)
        vx, vy = np.subtract(p, a)
        cross = dx * uy - dy * ux
        if cross:
            t = (vx * uy - vy * ux) / cross
            u = (vx * dy - vy * dx) / cross
            if 0 < t < 1 and 0 < u < 1:
                return True
    return False


def _ramp_enters_design(sketch, ramp):
    uphill = unit_direction(ramp.uphill)
    run = RAMP_LENGTH * ramp.steps
    center = tuple(np.add(ramp.low, uphill * (run / 2)))
    if any(point_in_ring(center, ring) >= 0 for ring in sketch.rings.values()):
        return True
    for (a, b), faces in sketch.sides.items():
        if None in faces:
            overlap = _ramp_cut(a, np.subtract(b, a), ramp, uphill, run, ends=CELL)
            if overlap is not None and overlap[0] <= 1 and overlap[1] >= 0:
                return True
    return False


def polygon_mask(points, x, y, distances=False):
    """Even-odd interior including the outline, optionally with distance to its nearest edge."""
    if len(points) < 3:
        raise ValueError('terrain polygons need at least three vertices')
    inside = np.zeros(x.shape, bool)
    distance = np.full(x.shape, np.inf)
    for (a, b), (c, d) in zip(points, (*points[1:], points[0])):
        dx, dy = c - a, d - b
        if dx == dy == 0:
            raise ValueError(f'duplicate polygon vertex {(a, b)}')
        if dy:
            inside ^= ((b > y) != (d > y)) & (x < a + (y - b) * dx / dy)
        t = np.clip(((x - a) * dx + (y - b) * dy) / (dx * dx + dy * dy), 0, 1)
        np.minimum(distance, (x - a - t * dx)**2 + (y - b - t * dy)**2, out=distance)
    inside |= distance < 1e-12
    return (inside, np.sqrt(distance)) if distances else inside


def unit_direction(vector):
    length = math.hypot(*vector)
    if not length:
        raise ValueError('terrain line has zero length')
    return np.asarray(vector, dtype=float) / length


def strip_coordinates(x, y, start, direction):
    dx, dy = x - start[0], y - start[1]
    tx, ty = direction
    return dx * tx + dy * ty, dy * tx - dx * ty


def strip_mask(x, y, a, b, half, ends=0.):
    along, across = strip_coordinates(x, y, a, unit_direction(np.subtract(b, a)))
    return (along >= -ends) & (along <= math.dist(a, b) + ends) & (abs(across) <= half)


def _step(value):
    if type(value) is not int or not 0 <= value <= 65535 // CLIFF_STEP_RAW:
        raise ValueError(f'height {value!r} is not a valid whole step')
    return value * CLIFF_STEP_RAW


def _ramp_cut(start, tangent, ramp, uphill, run, *, ends=0):
    """Interval along a line inside the ramp shoulders, with optional landing length."""
    along, cross = strip_coordinates(*start, ramp.low, uphill)
    da, dc = strip_coordinates(*tangent, (0, 0), uphill)
    half = ramp.half_shoulders
    begin, end = -math.inf, math.inf
    for pos, rate, low, high in ((along, da, -ends, run + ends), (cross, dc, -half, half)):
        if abs(rate) < 1e-10:
            if not low <= pos <= high:
                return None
        else:
            a, b = sorted(((low - pos) / rate, (high - pos) / rate))
            begin, end = max(begin, a), min(end, b)
    return (begin, end) if begin <= end else None


def _cliff_joints(cliffs, runs, library, base, at, x, y, ramps):
    """Return each vertex's turn and signed in/out trims, plus its fittings and masks."""
    pieces, issues = [], []
    cover = np.zeros(x.shape, bool)
    seams = np.zeros_like(cover)
    incoming, outgoing = defaultdict(list), defaultdict(list)
    for cliff in cliffs:
        incoming[cliff.end].append(cliff)
        outgoing[cliff.start].append(cliff)
    bounds = x.min(), x.max(), y.min(), y.max()
    # Supply grade-matched return arms even where only one side was drawn.
    arms = {}
    for cliff, (_, tangent, normal, _, _, grade, spec) in runs.items():
        if spec[0].endswith('_GRID'):
            continue
        steps = int((grade[1] - grade[0]) / CLIFF_STEP_RAW)
        fitting = next((f for f in cliff_corners(library, cliff.kit, steps, spec[0]) if f['turn'] == 90), None)
        if fitting is None:
            continue
        for point, first, links, reach in ((cliff.start, True, incoming, fitting['reach'][0]),
                                          (cliff.end, False, outgoing, fitting['reach'][1])):
            if links[point]:
                continue
            p = np.asarray(point)
            q = p + reach * normal
            if not (bounds[0] <= q[0] <= bounds[1] and bounds[2] <= q[1] <= bounds[3]):
                continue
            start, end = (q, p) if first else (p, q)
            direction = -normal if first else normal
            inside = tangent if first else -tangent
            samples = np.linspace(start, end, math.ceil(reach / CELL) + 1)[1:-1]
            if (not len(samples) or not all(np.all(base[at(samples + side * CELL * inside)] == z)
                                            for side, z in zip((-1, 1), grade)) or
                    any(cut[0] < reach and cut[1] > 0 for ramp, uphill, run in ramps
                        if (cut := _ramp_cut(start, direction, ramp, uphill, run)) is not None)):
                continue
            arm = Cliff(tuple(start), tuple(end), cliff.kit)
            arms[arm] = (start, direction, inside, reach, [(0., reach)], grade, spec)
            links[point].append(arm)

    ends, fitted = {}, set()
    runs = runs | arms
    for cliff, (a, tangent, normal, length, spans, grade, spec) in runs.items():
        neighbors = incoming[cliff.start]
        if len(neighbors) != 1 or neighbors[0] not in runs or len(outgoing[cliff.start]) != 1:
            continue
        before, = neighbors
        _, direction, _, prior_length, prior_spans, prior_grade, prior_spec = runs[before]
        turn = math.atan2(direction[0] * tangent[1] - direction[1] * tangent[0], direction @ tangent)
        if math.isclose(turn, 0, abs_tol=1e-7) or grade != prior_grade:
            continue
        if spans[0][0] != 0 or prior_spans[-1][1] != prior_length:
            continue  # A ramp has already consumed the vertex.
        template, length_piece, offset, *_ = spec
        ends[cliff.start] = abs(turn), 0, 0
        seams |= (x - a[0])**2 + (y - a[1])**2 <= (length_piece / 2)**2
        fittings = (cliff_corners(library, cliff.kit, round((grade[1] - grade[0]) / CLIFF_STEP_RAW), template)
                    if cliff.kit == before.kit and template == prior_spec[0] and not template.endswith('_GRID') else ())
        for fitting in fittings:
            reach_in, reach_out = fitting['reach']
            skew = (turn - math.radians(fitting['turn'])) / 2
            in_room = prior_length - max(prior_spans[-1][0], ends.get(before.start, (0, 0, 0))[2])
            out_room = min(spans[0][1], length - ends.get(cliff.end, (0, 0, 0))[1])
            if (abs(skew) >= math.pi / 4 or max(reach_in, reach_out) * abs(math.sin(skew)) > CELL or
                    reach_in > in_room or reach_out > out_room):
                continue
            dx, dy = fitting['origin']
            # Split the angular error between the two sockets.
            c, s = math.cos(skew), math.sin(skew)
            at_piece = a + (dx * c + dy * s) * tangent + (dy * c - dx * s) * normal
            face = math.atan2(tangent[1], tangent[0]) + math.radians(fitting['heading']) - skew
            pieces.append(Piece(fitting['template'], float(at_piece[0]), float(at_piece[1]), face))
            ends[cliff.start] = abs(turn), reach_in, reach_out
            fitted.add(cliff.start)
            if fitting['template'] in _OPEN_CLIFF_FACES:
                break
            # Hide only the one-cell ledge below the arms.
            for axis, run_start, run_end in ((direction, -reach_in, 0), (tangent, 0, reach_out)):
                along, across = strip_coordinates(x, y, a, axis)
                cover |= (along >= run_start) & (along < run_end) & (across >= -CELL) & (across < 0)
            break
        else:
            if turn < 0 and not any(name.endswith('_GRID') for name in (template, prior_spec[0])):
                # Extend inside bends to the high-side axis intersection.
                miter = math.tan(-turn / 2)
                ends[cliff.start] = (abs(turn), -min(-prior_spec[2] * miter, prior_spec[1] / 2, prior_length / 2),
                                     -min(-offset * miter, length_piece / 2, length / 2))
    joints = {}
    for cliff in cliffs:
        delta = unit_direction(np.subtract(cliff.end, cliff.start))
        for point, direction in ((cliff.start, delta), (cliff.end, -delta)):
            joints.setdefault(point, []).append(direction)
    for (px, py), legs in joints.items():
        if (px, py) not in fitted and len(legs) == 1:
            if bounds[0] < px < bounds[1] and bounds[2] < py < bounds[3]:
                issues.append(f'cliff end at {(px, py)}: no measured end fitting')
        elif (px, py) not in fitted and (len(legs) != 2 or not np.allclose(legs[0], -legs[1])):
            issues.append(f'cliff corner at {(px, py)}: straight pieces meet without a measured corner fitting')
    return ends, pieces, cover, seams, issues


def _cliffs(plan, library, base, at, x, y, ramps):
    issues, errors, runs = [], [], {}
    for cliff in plan.cliffs:
        a, b = np.asarray(cliff.start), np.asarray(cliff.end)
        length = math.dist(a, b)
        tangent = unit_direction(b - a)
        normal = np.array((-tangent[1], tangent[0]))
        label = f'{cliff.kit} {cliff.start} → {cliff.end}'
        # Sample the two sides away from the ends, on the original blocks.
        along = np.linspace(min(CELL, length / 2), max(length - CELL, length / 2),
                            math.ceil(length / CELL) + 1)
        edge = a + along[:, None] * tangent
        lo, hi = (base[at(edge + side * CELL * normal)] for side in (-1, 1))
        if not (np.ptp(lo) == np.ptp(hi) == 0 and hi[0] > lo[0]
                and lo[0] % CLIFF_STEP_RAW == hi[0] % CLIFF_STEP_RAW == 0):
            issues.append(f'{label}: expected constant whole steps, high ground on the left')
            continue
        steps = int((hi[0] - lo[0]) / CLIFF_STEP_RAW)
        grade = (lo[0], hi[0])
        # Subtract the ordered ramp openings before fitting straight pieces.
        spans = [(0., length)]
        for ramp, uphill, run in ramps:
            cut = _ramp_cut(a, tangent, ramp, uphill, run)
            if cut is None or cut[0] == cut[1]:
                continue
            lo, hi = cut
            spans = [(p, q) for start, end in spans
                     for p, q in ((start, min(end, lo)), (max(start, hi), end)) if p < q]
        if not spans:
            continue
        spec = straight_cliff(library, cliff.kit, steps)
        if spec is None:
            errors.append(f'{label}: no measured {steps}-step straight piece')
            continue
        if spec[0].endswith('_GRID') and (
                not np.isclose(tangent.prod(), 0) or np.any(np.mod([a, b], 30))):
            issues.append(f'{label}: GRID runs need cardinal edges on the 30-unit grid')
            continue
        runs[cliff] = (a, tangent, normal, length, spans, grade, spec)

    ends, pieces, cover, seams, joint_issues = _cliff_joints(plan.cliffs, runs, library, base, at, x, y, ramps)
    for cliff, (a, tangent, normal, length, spans, _, spec) in runs.items():
        template, spacing, offset, minimum, filler, short = spec
        label = f'{cliff.kit} {cliff.start} → {cliff.end}'
        along_grid, across_grid = strip_coordinates(x, y, a, tangent)
        first_turn, _, trim_start = ends.get(cliff.start, (0, 0, 0))
        last_turn, trim_end, _ = ends.get(cliff.end, (0, 0, 0))
        for start, end in spans:
            opening_at_start, opening_at_end = start > 0, end < length
            first_joint = math.pi if opening_at_start else first_turn
            last_joint = math.pi if opening_at_end else last_turn
            if not opening_at_start:
                start += trim_start
            if not opening_at_end:
                end -= trim_end
            span = end - start
            if span <= 0:
                continue
            count = math.floor((span + 1e-7) / spacing)
            unused = span - count * spacing
            pitch, tail = spacing, 0
            joint = (first_joint or last_joint) and not template.endswith('_GRID')
            minimum_pitch = min(minimum, max(spacing - CELL, spacing / 2)) if joint else minimum
            if 0 < short < spacing and short <= unused + 1e-7:
                tail = short
                unused -= short
            elif (not count and joint and first_joint and last_joint
                  and opening_at_start != opening_at_end and spacing - span <= CELL):
                # Centre the shortfall between the bend and the shoulder.
                count, unused = 1, 0
            elif count and unused > 1e-7 and (span - spacing) / count >= minimum_pitch:
                # The extra full piece reaches both ends without exceeding the measured overlap.
                pitch = (span - spacing) / count
                count += 1
                unused = 0
            if unused > 1e-7:
                issues.append(f'{label}: {unused:g} units uncovered at ends of [{start:g}, {end:g}]')
            # Leave slack at the less exposed end, with GRID phase fixed.
            center = template.endswith('_GRID') or math.isclose(first_joint, last_joint)
            covered_start = start + unused * (0.5 if center else float(last_joint > first_joint))
            first = covered_start + min(spacing, span) / 2
            if template.endswith('_GRID') and count and np.any(np.mod(a + tangent * first - normal * offset, 30)):
                issues.append(f'{label}: piece origins at [{start:g}, {end:g}] would leave the 30-unit grid')
                continue
            modules = [(template, first + k * pitch) for k in range(count)]
            if tail:
                modules.append((filler, covered_start + count * spacing + tail / 2))
            for model, center in modules:
                px, py = a + tangent * center - normal * offset
                pieces.append(Piece(model, float(px), float(py), math.atan2(tangent[1], tangent[0])))
            if modules and template not in _OPEN_CLIFF_FACES:
                cover |= ((along_grid >= covered_start) & (along_grid < covered_start + span - unused)
                          & (across_grid >= -CELL) & (across_grid < 0))
    return tuple(pieces), tuple(errors + issues + joint_issues), tuple(errors), cover, seams


# Leningrad's run is 100 units long with the front lip 7 to the right of
# its origin. The outward corner replaces 50 units of each adjacent run.
_QUAY_PIECES = {'StPetersburg_ST': ('ST_SeaWallPiece01', 'ST_SeaWallPiece02', 100, 7)}
_QUAY_BANK_SETBACK = 2 * CELL  # the model's rear shelf covers the stepped terrain join


def _quay_water(water, quays):
    """Let the wall model form the visible lip, with the cell edge behind it."""
    edges = {(q.end, q.start) for q in quays}  # water is on the left of its ring
    shifted = {}

    def inset(ring):
        for i, here in enumerate(ring):
            before, after = ring[i - 1], ring[(i + 1) % len(ring)]
            normals = []
            for a, b in ((before, here), (here, after)):
                if (a, b) in edges:
                    dx, dy = unit_direction(np.subtract(b, a))
                    normals.append(np.array((dy, -dx)))
            if len(normals) == 2:
                a, b = normals
                # Miters leave both translated edges parallel to the model.
                # Bound near-reversals to the scale of the retaining shelf.
                normal = (a + b) / max(.5, 1 + a @ b)
            elif normals:
                normal = normals[0]
            else:
                continue
            shifted[here] = tuple(here + normal * _QUAY_BANK_SETBACK)
        return tuple(shifted.get(p, p) for p in ring)

    return replace(water, points=inset(water.points), islands=tuple(map(inset, water.islands))), shifted


def _sheer_edges(plan, x, y, shifted):
    for a, b in (*plan.sealed_shores, *((q.start, q.end) for q in plan.quays)):
        a, b = shifted.get(a, a), shifted.get(b, b)
        length = math.dist(a, b)
        tangent = unit_direction(np.subtract(b, a))
        along, across = strip_coordinates(x, y, a, tangent)
        yield np.hypot(along - np.clip(along, 0, length), across)


def _quay_pieces(plan, library, raw, border):
    pieces = []
    outgoing = {(q.start, q.kit, q.steps): q for q in plan.quays}
    joins, corners = {}, set()
    for quay in plan.quays:
        template, corner, length, offset = _QUAY_PIECES.get(quay.kit, ('', '', 0, 0))
        names = {p['template'] for p in library['kits'].get(quay.kit, {}).get('props', ())}
        if template not in names:
            raise ValueError(f'quay at {quay.start}: {quay.kit} has no measured retaining piece')
        following = outgoing.get((quay.end, quay.kit, quay.steps))
        if following is None:
            continue
        before = np.subtract(quay.end, quay.start)
        after = np.subtract(following.end, following.start)
        size = min(math.hypot(*before), math.hypot(*after))
        u, v = unit_direction(before), unit_direction(after)
        turn = math.atan2(u[0] * v[1] - u[1] * v[0], u @ v)
        joint = quay.end, quay.kit, quay.steps
        # Intersect the inboard axes at the bend. Bound the miter on
        # near-reversals so the fit cannot consume either straight run.
        limit = min(size / 4, length / 2)
        joins[joint] = max(-limit, min(limit, offset * math.tan(turn / 2)))
        if corner in names and size >= length + 2 * offset and math.isclose(turn, math.pi / 2):
            corners.add(joint)

    def place(template, xy, angle, steps):
        x, y = xy
        ix, iy = np.clip(np.asarray((x, y)) / CELL + border, 0, np.asarray(raw.shape[::-1]) - 1)
        i, j = min(int(ix), raw.shape[1] - 2), min(int(iy), raw.shape[0] - 2)
        u, v = ix - i, iy - j
        z = (np.array([1 - v, v]) @ raw[j:j+2, i:i+2] @ np.array([1 - u, u])) / rules.RAW_PER_WORLD
        pieces.append(Piece(template, float(x), float(y), angle, steps * STEP_WORLD - float(z)))

    for quay in plan.quays:
        template, corner, length, offset = _QUAY_PIECES[quay.kit]
        a, b = np.asarray(quay.start), np.asarray(quay.end)
        run = math.dist(a, b)
        tangent = (b - a) / run
        normal = np.array((-tangent[1], tangent[0]))
        angle = math.atan2(tangent[1], tangent[0])
        first, last = ((p, quay.kit, quay.steps) for p in (quay.start, quay.end))
        start, end = joins.get(first, 0), run - joins.get(last, 0)
        if first in corners:
            start += length / 2
        if last in corners:
            place(corner, b + offset * (normal - tangent), angle, quay.steps)
            end -= length / 2
        if end <= start:
            continue
        count = math.ceil((end - start) / length)
        for step in range(count):
            if count == 1:
                # At a fitting the tip must meet the fitting's socket.
                if (first in corners) == (last in corners):
                    along = (start + end) / 2
                else:
                    along = start + length / 2 if first in corners else end - length / 2
            else:
                along = start + length / 2 + step * (end - start - length) / (count - 1)
            place(template, a + along * tangent + offset * normal, angle, quay.steps)
    return tuple(pieces)


def expand(plan, library, width, height, border):
    """Return raw u16 heights, field-0 bits, texture names and cliff placements. No game or file I/O."""
    y, x = (np.indices((height, width)) - border) * CELL
    raw = np.full(x.shape, _step(plan.base_steps), dtype=float)
    textures = np.full(x.shape, plan.ground, object)
    owners = np.full(x.shape, -1, dtype=np.int32)

    def at(points):
        i, j = np.rint(np.asarray(points) / CELL).astype(int).T + border
        return np.clip(j, 0, height - 1), np.clip(i, 0, width - 1)

    for owner, block in enumerate(plan.blocks):
        mask = polygon_mask(block.points, x, y)
        if isinstance(block.height, tuple):
            z, dx, dy = block.height
            if max(abs(dx), abs(dy)) * CELL / rules.WORLD_PER_OURS > RAMP_MAX:
                raise ValueError(f'block at {block.points[0]} exceeds the gentle slope limit')
            raw[mask] = (z + dx * x[mask] + dy * y[mask]) * rules.RAW_PER_WORLD
        else:
            raw[mask] = _step(block.height)
        textures[mask] = block.texture
        owners[mask] = owner

    base = raw.copy()
    ramps, ramp_mask = [], np.zeros(x.shape, bool)
    ramp_shoulders = np.zeros(x.shape, bool)
    ramp_edges = np.zeros(x.shape, bool)
    for ramp in plan.ramps:
        uphill = unit_direction(ramp.uphill)
        lo = base[at(ramp.low)]
        rise = _step(ramp.steps)
        run = RAMP_LENGTH * ramp.steps
        if not (run and ramp.width >= 2 * CELL):
            raise ValueError(f'ramp at {ramp.low}: needs a positive rise and at least two cells of width')
        along, cross = strip_coordinates(x, y, ramp.low, uphill)
        core = abs(cross) <= ramp.width / 2
        on = (along >= 0) & (along <= run)
        pad = abs(cross) <= ramp.half_shoulders
        shoulder = on & pad
        low = (along >= -CELL) & (along <= 0) & pad
        high = (along >= run) & (along <= run + CELL) & pad
        if (lo % CLIFF_STEP_RAW or not low.any() or not high.any()
                or np.any(base[low] != lo) or np.any(base[high] != lo + rise)):
            raise ValueError(f'ramp at {ramp.low}: landings do not meet the specified flat steps')
        if np.any(ramp_shoulders & shoulder):
            raise ValueError(f'ramp at {ramp.low}: overlapping ramp')
        raw[shoulder] = lo + along[shoulder] * rise / run
        ramp_mask |= on & core
        ramp_shoulders |= shoulder
        edge = abs(abs(cross) - ramp.width / 2 - CELL)
        ramp_edges |= (edge <= CELL) & (along >= -CELL) & (along <= run + CELL)
        ramps.append((ramp, uphill, run))

    def wet(water):
        area, edge = polygon_mask(water.points, x, y, distances=True)
        for island in water.islands:
            dry, distance = polygon_mask(island, x, y, distances=True)
            area &= ~dry
            np.minimum(edge, distance, out=edge)
        return water, area, edge

    basins = list(map(wet, plan.water))
    if plan.design_water is not None:
        dry = (owners >= len(plan.blocks) - plan.design_land_count
               if plan.design_land_count else np.zeros(x.shape, bool))
        intended = list(map(wet, plan.design_water))
        wet_design = np.zeros(x.shape, bool)
        for _, area, _ in intended:
            wet_design |= area
        for water, area, _ in basins:
            if np.any(area & dry & ~wet_design):
                raise DesignError('$', 'water', 'handwritten water covers playable land')
            for original, expected, _ in intended:
                if np.any(area & expected) and (water.level != original.level or np.any(expected & ~area)):
                    raise DesignError('$', 'water', 'handwritten water must preserve the entire design basin and level')
        basins.extend((water, area, edge) for water, area, edge in intended
                      if not any(np.any(area & other) for _, other, _ in basins))
    if len({water.level for water, _, _ in basins}) > 1:
        raise ValueError('terrain water footprints need one common global level')
    waters = []
    waterline = np.full(x.shape, -np.inf)
    sheer = np.zeros(x.shape, bool)
    for water, area, edge in basins:
        water, shifted = _quay_water(water, plan.quays)
        if shifted:
            _, area, edge = wet(water)
        waters.append(water)
        if type(water.level) is not int or water.level < SUB_DEPTH:
            raise ValueError('water level must be a whole world height at least 70 above zero')
        if np.any(np.isfinite(waterline[area])):
            raise ValueError('standing water footprints overlap')
        floor = math.floor((water.level - SUB_DEPTH) * rules.RAW_PER_WORLD)
        # Unowned water cells continue the grade of the adjacent bank before
        # descending. Otherwise a low beach beside a high bridge approach
        # inherits the container grade and acquires an abrupt lip at the water.
        unowned = area & (owners < 0) if plan.design_land_count else np.zeros_like(area)
        grade = base
        if unowned.any():
            nearest = distance_transform_edt(unowned, return_distances=False, return_indices=True)
            grade = base[tuple(nearest)]
        bank = np.maximum(floor, grade - edge * SHORE_RISE / CELL * rules.RAW_PER_WORLD)
        if np.any(area & ramp_shoulders):
            raise ValueError('water footprint overlaps a ramp')
        for distance in _sheer_edges(plan, x, y, shifted):
            # Only the bank whose nearest shoreline is sealed becomes vertical.
            cut = area & (distance <= edge + 1e-8) & (bank > floor)
            bank[cut] = floor
            sheer |= cut
        if not np.any(area & (bank == floor)):
            raise ValueError('water footprint is too narrow to reach submarine depth')
        raw[area] = np.minimum(raw[area], bank[area])
        raw[unowned] = bank[unowned]
        waterline[area] = water.level * rules.RAW_PER_WORLD
        textures[area & (raw < base)] = plan.shore

    if not np.all((raw >= 0) & (raw <= 65535)):
        raise ValueError('terrain height outside unsigned 16-bit range')
    raw = np.rint(raw).astype(np.uint16)
    slope = rules.slope(raw / rules.RAW_PER_OURS)
    if np.any(slope[ramp_mask] > RAMP_MAX):
        raise ValueError('written ramp has a cell steeper than the existing ramp limit')
    quay_bank = rules.edit_region(sheer)
    # Check the authored edge. Interior grade joins can form submerged
    # steps, or end where a sloping bank meets a sealed face.
    bank_edge = rules.edit_region(np.isneginf(waterline)) if plan.design_land_count else True
    if np.any((slope > RAMP_MAX) & bank_edge & np.isfinite(waterline) & ~quay_bank):
        raise ValueError('water footprint crosses ground too steep for a gentle shore')
    if waters and np.any(np.isneginf(waterline) & (raw <= waters[0].level * rules.RAW_PER_WORLD)):
        raise ValueError('ground outside the water footprints reaches the global water level')
    blocked = rules.impassable_bits(raw / rules.RAW_PER_OURS, waterline / rules.RAW_PER_OURS)
    # The field-0 lip stops amphibians from using the face as a beach.
    # Leave it visible: the blocked strip can extend past the retaining mesh.
    # Include the wet/dry join, not the deep water alongside the wall.
    lip = quay_bank & (slope > RAMP_MAX) & (raw > waterline)
    # A 20-unit routing cell straddles two 10-unit terrain samples.
    blocked |= rules.edit_region(lip) & (raw > waterline)
    textures[blocked] = plan.cliff
    for a, b in plan.closed_edges:
        along, across = strip_coordinates(x, y, a, unit_direction(np.subtract(b, a)))
        beyond_end = along - np.clip(along, 0, math.dist(a, b))
        # Cover the diagonal of a cell so a diagonal boundary cannot leak.
        blocked |= across**2 + beyond_end**2 <= CELL**2 / 2
    pieces, issues, errors, cover, seams = _cliffs(plan, library, base, at, x, y, ramps)
    pieces += _quay_pieces(plan, library, raw, border)
    if np.any(blocked & ramp_shoulders & ~ramp_mask & ~cover):
        issues += ('ramp sides: exposed steep cells outside the travel lane have no measured edge fitting',)
    shore = np.abs(raw - waterline) <= ON_SHORE * rules.RAW_PER_WORLD
    return Ground(raw, blocked, textures, cover & blocked, pieces, issues, owners, ramp_shoulders, shore,
                  waterline, ramp_edges, errors=errors, water=tuple(waters), cliff_joints=seams)


def profile_layout(profile):
    """Use the authored map-editor terrain operations with their original sampling rules."""
    import platmap

    return platmap.Layout(shapes=[platmap.Shape(**shape) for shape in profile['shapes']],
                          ramps=[platmap.Ramp(**ramp) for ramp in profile.get('ramps', ())],
                          base=profile['base'], cliff=profile['cliff'], brushes=profile.get('brushes', []), edits=profile.get('edits', []))


def profile_object_ground(ground):
    """The existing campaign lint checks relief in a 60-unit square at map objects."""
    from scipy.ndimage import maximum_filter, minimum_filter
    from platmap import FLAT

    return maximum_filter(ground.raw, size=7) - minimum_filter(ground.raw, size=7) <= FLAT * rules.RAW_PER_OURS


def apply_profile(ground, profile, width, height, border):
    import platmap

    e, issues = platmap.heights(profile_layout(profile), width, height, border)
    raw = np.rint(e * rules.RAW_PER_OURS)
    if not np.all((0 <= raw) & (raw <= 65535)):
        raise ValueError('terrain profile: height outside unsigned 16-bit range')
    lo, east, north = -border * CELL, (width - border) * CELL, (height - border) * CELL
    level = int(rules.WATER_WORLD)
    plane = Water(((lo, lo), (east, lo), (east, north), (lo, north)), level)
    waterline = np.full(e.shape, level * rules.RAW_PER_WORLD)
    return replace(ground, raw=raw.astype(np.uint16), water=(plane,), waterline=waterline,
                   shore=np.abs(raw - waterline) <= ON_SHORE * rules.RAW_PER_WORLD,
                   blocked=rules.impassable_bits(e, newmap.WATERLINE), errors=(*ground.errors, *issues))


def apply(m, plan, ground):
    """Write the expanded ground into the existing map, returning the normal preview TGAs."""
    hm = mapterrain.HeightMap(m)
    if ground.raw.shape != (hm.height, hm.width):
        raise ValueError('terrain ground and map container dimensions differ')
    hm.elev = ground.raw.ravel().tolist()
    hm.store()
    tiles = mapterrain.Tiles(m, hm.width)
    if tiles.counts[2] != 1:
        raise ValueError('terrain container has custom cliff UVs')
    # Every cell is repainted. A template's old textures and blends would still
    # be sent to the SDK atlas even though no cell can use them.
    original_textures, tiles.textures = tiles.textures, {}
    tiles.tex_at = tiles.tex_end
    tiles.counts[0] = tiles.counts[3] = 0
    tiles.descs.clear()
    tiles._known.clear()
    for field in range(8):
        tiles.fill_field(field, field == VISIBLE)
    for field, mask, value in ((rules.IMPASSABLE, ground.blocked, True), (VISIBLE, ground.hidden, False)):
        for j, i in zip(*np.nonzero(mask)):
            tiles.set_bit(field, int(i), int(j), value)
    for name in sorted(set(ground.textures.ravel()).union(ground.rank)):
        size = original_textures[name][1:] if name in original_textures else ()
        tiles.add_texture(name, *size)
    tiles.arrays[3] = [0] * tiles.n
    rank = ground.rank or [plan.cliff, plan.shore, *dict.fromkeys(b.texture for b in plan.blocks), plan.ground]
    newmap.paint_grid(tiles, {(i, j): texture for (j, i), texture in np.ndenumerate(ground.textures)},
                      rank, ground.edge_texture if ground.blend is not None else None)
    tiles.store()
    points, level = (), 0
    if ground.water:
        points, level = ground.water[0].points, ground.water[0].level
    if len(ground.water) > 1:
        # A common plane covers the basins. The dry grid between them clips the surface.
        x, y = zip(*(point for water in ground.water for point in water.points))
        points = ((min(x), min(y)), (max(x), min(y)), (max(x), max(y)), (min(x), max(y)))
    mapterrain.set_water_area(m, points, level)
    return {key: newmap.preview_tga(hm, tiles, size, depth)
            for key, size, depth in (('art', 512, 24), ('small', 128, 32))}
