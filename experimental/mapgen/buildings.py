"""Lock civilian buildings against v2 design faces and the written height grid."""

from dataclasses import asdict, dataclass, replace
from itertools import pairwise
import json
import math
import random

import numpy as np
from scipy.ndimage import label

from experimental.mapgen.campaign_writer import rules
from experimental.mapgen.design import ROUTING_CELL, DesignError, point_in_ring
from experimental.mapgen.library import (BUILDING_USES, CITY_KIT, CITY_LOTS, RECIPE_USES, child_recipe, sdk_xml,
                                         style_section)
from experimental.mapgen.roads import frontages
from experimental.mapgen.terrain import CELL

EPS = 1e-7
SETBACK = 6
# Retail neighbours touch (gap <= 5) or leave a way: H 740 / S 96 pairs >= 25 apart, 40 / 24 between 5 and 25
# (city-blocks 251, work/logs/cb251_retail_pockets.log). A generated building keeps such a way out of any yard.
OPENING = 25.
SEAL_REACH = 400.


def _rotate(x, y, c, s):
    return x * c - y * s, x * s + y * c


def _point_segment(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    x, y = p[0] - a[0], p[1] - a[1]
    t = min(1., max(0., (x * dx + y * dy) / (dx * dx + dy * dy)))
    return math.hypot(x - t * dx, y - t * dy)


@dataclass(frozen=True)
class Shape:
    kind: str
    center: tuple
    half_x: float
    half_y: float
    height: float
    angle: float = 0.

    def posed(self, x, y, angle):
        ox, oy, z = self.center
        dx, dy = _rotate(ox, oy, math.cos(angle), math.sin(angle))
        return replace(self, center=(x + dx, y + dy, z), angle=angle)

    def support(self, nx, ny):
        if self.kind != 'BOX':
            return self.half_x
        a, b = _rotate(nx, ny, math.cos(self.angle), -math.sin(self.angle))
        return abs(a) * self.half_x + abs(b) * self.half_y

    def point_gap(self, p):
        x, y = self.center[:2]
        if self.kind != 'BOX':
            return math.dist((x, y), p) - self.half_x
        u, v = _rotate(p[0] - x, p[1] - y, math.cos(self.angle), -math.sin(self.angle))
        dx, dy = abs(u) - self.half_x, abs(v) - self.half_y
        return math.hypot(max(0., dx), max(0., dy)) + min(0., max(dx, dy))

    def distance_grid(self, x, y):
        dx, dy = x - self.center[0], y - self.center[1]
        if self.kind != 'BOX':
            return np.maximum(0., np.hypot(dx, dy) - self.half_x)
        u, v = _rotate(dx, dy, math.cos(self.angle), -math.sin(self.angle))
        return np.hypot(np.maximum(0., abs(u) - self.half_x), np.maximum(0., abs(v) - self.half_y))

    def contains(self, x, y, pad=0.):
        dx, dy = x - self.center[0], y - self.center[1]
        if self.kind != 'BOX':
            return np.hypot(dx, dy) <= self.half_x + pad
        u, v = _rotate(dx, dy, math.cos(self.angle), -math.sin(self.angle))
        return (abs(u) <= self.half_x + pad) & (abs(v) <= self.half_y + pad)

    def edges(self):
        x, y = self.center[:2]
        c, s = math.cos(self.angle), math.sin(self.angle)
        corners = [(x + u, y + v) for u, v in (
            _rotate(i * self.half_x, j * self.half_y, c, s)
            for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1)))]
        return pairwise((*corners, corners[0]))

    def segment_gap(self, a, b):
        x, y = self.center[:2]
        if self.kind != 'BOX':
            return _point_segment((x, y), a, b) - self.half_x
        c, s = math.cos(self.angle), math.sin(self.angle)
        u, v = _rotate(a[0] - x, a[1] - y, c, -s)
        p, q = _rotate(b[0] - x, b[1] - y, c, -s)
        # Separating axes for a rectangle and a segment, including the segment normal.
        nx, ny = q - v, u - p
        separation = max(min(u, p) - self.half_x, -max(u, p) - self.half_x,
                         min(v, q) - self.half_y, -max(v, q) - self.half_y,
                         (abs(u * nx + v * ny) - self.half_x * abs(nx)
                          - self.half_y * abs(ny)) / math.hypot(nx, ny))
        if separation <= 0:
            return separation
        return min(self.point_gap(a), self.point_gap(b),
                   *(_point_segment(corner, a, b) for corner, _ in self.edges()))

    def gap(self, other):
        if other.kind != 'BOX':
            return self.point_gap(other.center[:2]) - other.half_x
        if self.kind != 'BOX':
            return other.gap(self)
        return min(min(other.segment_gap(a, b) for a, b in self.edges()),
                   min(self.segment_gap(a, b) for a, b in other.edges()))


def geometry_shapes(entries):
    shapes = []
    for entry in entries:
        kind, radius = entry['Type'], entry['MajorRadius']
        if kind not in {'BOX', 'CYLINDER', 'SPHERE'}:
            raise ValueError(f'unsupported SDK shape {kind}')
        offset = tuple(entry.get('Offset', {}).get(axis, 0.) for axis in 'xyz')
        minor = entry['MinorRadius'] if kind == 'BOX' else radius
        shapes.append(Shape(kind, offset, radius, minor, entry.get('Height', 0.)))
    return tuple(shapes)


def base_footprint(shapes):
    """Enclose the posed SDK footprints in map axes."""
    centers = np.array([shape.center[:2] for shape in shapes])
    radii = np.array([(shape.support(1, 0), shape.support(0, 1)) for shape in shapes])
    lo, hi = (centers - radii).min(axis=0), (centers + radii).max(axis=0)
    return Shape('BOX', (*((lo + hi) / 2), 0.), *((hi - lo) / 2), 0.)


NO_PATH_BLOCK = {'none', 'none?', 'topple', 'foot_topple_noshape'}
FOOT_ONLY_BLOCK = {'foot', 'foot_topple'}


@dataclass(frozen=True)
class Footprint:
    blocking: str
    placement: tuple[Shape, ...]
    collision: tuple[Shape, ...]
    name: str = ''
    at: tuple | None = None
    garrisonable: bool = False


@dataclass(frozen=True)
class Foundation:
    z: float
    low: float
    high: float


@dataclass(frozen=True)
class Building:
    template: str
    x: float
    y: float
    angle: float
    street: str
    protagonist: bool
    placement: tuple[Shape, ...]
    collision: tuple[Shape, ...]
    foundation: Foundation
    garrisonable: bool
    blocking: str


@dataclass(frozen=True)
class Layout:
    blocks: tuple[tuple[str, tuple[Building, ...]], ...]

    def to_bytes(self):
        data = {block: [asdict(b) for b in buildings] for block, buildings in self.blocks}
        return (json.dumps(data, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()


@dataclass(frozen=True)
class _Template:
    name: str
    source: str
    front: float
    placement: tuple[Shape, ...]
    collision: tuple[Shape, ...]

class BuildingPlanner:
    """Expand with a kit per block and measured local front bearings (template to radians).

    A protagonist names a kit template, or asks for any building or any garrisonable
    building. A template with no measured front takes long_side_front (INFERRED). The origin
    and rotation published here are the ones to give to the map writer (zero Z offset).
    """

    def __init__(self, design, ground, library, kits, fronts, sage, border, obstacles=(), *, flat=None):
        self.design, self.ground, self.library = design, ground, library
        self.kits = kits
        self.fronts = {name.casefold(): angle for name, angle in fronts.items()}
        self.sage, self.border, self.obstacles = sage, border, obstacles
        self.flat = flat
        self.unlisted = {}  # block -> why no kit building was a candidate
        self.ungarrisoned = set()
        self._sdk = {}
        self._garrisons = {}
        self.rings = {name: tuple((float(x), float(y)) for x, y in ring)
                      for name, ring in design.rings.items()}
        self.frontages = {name: [] for name in design.blocks}
        self.roads = set()
        for block, front in frontages(design):
            self.frontages[block].append(front)
            if front.a < front.b:
                self.roads.add(front)
        self.roads = sorted(self.roads, key=lambda f: (f.name, f.a, f.b))

    def _document(self, path):
        if path not in self._sdk:
            root = sdk_xml(path)
            objects = {obj.attrib['id'].casefold(): obj for obj in root.iter('GameObject')}
            includes = [node.attrib['source'][5:] for node in root.findall('Includes/Include')
                        if node.get('source', '').startswith('DATA:')]
            self._sdk[path] = objects, includes
        return self._sdk[path]

    def _read_garrison(self, template, source):
        path = self.sage / source.removeprefix('sdk/SageXML/')
        obj = self._document(path)[0][template.casefold()]
        seen = set()
        while obj.attrib['id'] not in seen:
            seen.add(obj.attrib['id'])
            for behavior in obj.findall('Behaviors/*'):
                if behavior.tag in {'ContestableGarrisonContain', 'GarrisonContain'}:
                    return behavior.get('{uri:ea.com:eala:asset:instance}joinAction') != 'Remove'
                if behavior.get('id') == 'ModuleTag_Garrison':
                    return False
            parent = obj.get('inheritFrom')
            if not parent:
                return False
            included = self._document(path)[1]
            paths = (path, *(self.sage / p for p in included if p.casefold().endswith('/' + parent.casefold() + '.xml')),
                     self.sage / 'BaseObjects' / (parent + '.xml'))
            for candidate in paths:
                if candidate.is_file() and parent.casefold() in self._document(candidate)[0]:
                    path, obj = candidate, self._document(candidate)[0][parent.casefold()]
                    break
            else:
                raise ValueError(f'{template}: SDK inheritance cannot resolve {parent}')
        raise ValueError(f'{template}: SDK inheritance cycle')

    def _garrisonable(self, block, template):
        if template.name not in self._garrisons:
            try:
                self._garrisons[template.name] = self._read_garrison(template.name, template.source)
            except (KeyError, ValueError, OSError) as exc:
                raise DesignError(block, 'buildings', f'{template.name}: {exc}') from exc
        return self._garrisons[template.name]

    def _palette(self, block, kit=None):
        kit = kit or self.kits.get(block)
        if kit not in self.library['kits']:
            raise DesignError(block, 'buildings', f'no civilian kit {kit!r}')
        entries = self.library['kits'][kit]['buildings']
        choices = []
        for entry in sorted(entries, key=lambda e: e['template']):
            name, g = entry['template'], entry['geometry']
            if g and g['footprint']:
                placement = geometry_shapes(g['footprint'])
                front = self.fronts.get(name.casefold())
                choices.append(_Template(name, entry['source'], long_side_front(placement) if front is None else front,
                                         placement, geometry_shapes(g['shapes'])))
        random.Random(self.design.block_seed(block)).shuffle(choices)
        return choices

    def _foundation(self, shapes, x, y):
        raw = self.ground.raw
        gx, gy = x / CELL + self.border, y / CELL + self.border
        i, j = math.floor(gx), math.floor(gy)
        vertices = raw[j:j + 2, i:i + 2].astype(float)
        if i < 0 or j < 0 or vertices.shape != (2, 2):
            return None, (CELL, 'foundation outside terrain grid')
        # The map object sits at ground level at its origin. Bound terrain relief by
        # the vertices of every cell touched by a shape, including thin/off-grid pieces.
        low, high = vertices.min(), vertices.max()
        z = np.array([1 - (gy - j), gy - j]) @ vertices @ np.array([1 - (gx - i), gx - i])
        for shape in shapes:
            px, py = shape.center[:2]
            rx, ry = shape.support(1, 0), shape.support(0, 1)
            a, b = (math.floor(v / CELL) + self.border for v in (px - rx, py - ry))
            c, d = (math.ceil(v / CELL) + self.border for v in (px + rx, py + ry))
            if min(a, b) < 0 or c >= raw.shape[1] or d >= raw.shape[0]:
                return None, (CELL, 'foundation outside terrain grid')
            patch = raw[b:d + 1, a:c + 1]
            if np.ptp(patch):
                yy, xx = np.ogrid[b:d, a:c]
                dx, dy = (xx + .5 - self.border) * CELL - px, (yy + .5 - self.border) * CELL - py
                half = CELL / 2
                if shape.kind == 'BOX':
                    co, si = math.cos(shape.angle), math.sin(shape.angle)
                    margin = half * (abs(co) + abs(si))
                    cells = ((abs(co * dx + si * dy) <= shape.half_x + margin)
                             & (abs(-si * dx + co * dy) <= shape.half_y + margin)
                             & (abs(dx) <= rx + half) & (abs(dy) <= ry + half))
                else:
                    cells = np.hypot(np.maximum(abs(dx) - half, 0.),
                                     np.maximum(abs(dy) - half, 0.)) <= rx
                for view in (patch[:-1, :-1], patch[1:, :-1], patch[:-1, 1:], patch[1:, 1:]):
                    if cells.any():
                        values = view[cells]
                        low, high = min(low, values.min()), max(high, values.max())
            else:
                low, high = min(low, patch.min()), max(high, patch.max())
        low, high, z = (float(h) / rules.RAW_PER_WORLD for h in (low, high, z))
        spread = high - low
        return Foundation(z, low, high), (spread - rules.BUILD_VARIATION, f'foundation relief {spread:.3f}')

    def _fit(self, block, rings, template, frontage, kerb, inward, depth, mask=None):
        nx, ny = inward
        angle = (math.atan2(-ny, -nx) - template.front) % math.tau
        angle = round(angle, 12) % math.tau
        placement, collision = (tuple(shape.posed(0., 0., angle) for shape in group)
                                for group in (template.placement, template.collision))
        setback = frontage.half_width + SETBACK
        reach = max(s.support(nx, ny) - s.center[0] * nx - s.center[1] * ny
                    for s in placement + collision)
        offset = setback + reach + depth
        x, y = (round(p + n * offset, 9) for p, n in zip(kerb, inward))
        return self._place(block, rings, template, frontage.name, x, y, angle, placement, collision, mask)

    def _place(self, block, rings, template, street, x, y, angle, placement, collision, mask=None):
        if self.flat is not None:
            i, j = (round(v / CELL) + self.border for v in (x, y))
            height, width = self.flat.shape
            if not (0 <= i < width and 0 <= j < height and self.flat[j, i]):
                return None, (CELL, 'surveyed foundation relief')
        placement, collision = (tuple(replace(s, center=(s.center[0] + x, s.center[1] + y, s.center[2]))
                                      for s in group) for group in (placement, collision))
        shapes = tuple(dict.fromkeys(placement + collision))
        if mask is not None and not fits(mask, self.border, (x, y), shapes):
            return None, (CELL, 'outside child block')
        worst = (0., '')
        for s in shapes:
            for index, ring in enumerate(rings):
                gap = min(s.segment_gap(a, b) for a, b in pairwise(ring))
                if (point_in_ring(s.center[:2], ring) == 1) != (index == 0) and gap > 0:
                    gap = -gap
                worst = max(worst, (SETBACK - gap, 'face setback'))
            for road in self.roads if rings else ():
                gap = s.segment_gap(road.a, road.b)
                worst = max(worst, (road.half_width + SETBACK - gap, f'road {road.name} setback'))
            for other in self.obstacles:
                worst = max(worst, (-s.gap(other), 'fixed object footprint'))
        if worst[0] > EPS:
            return None, worst
        foundation, miss = self._foundation(shapes, x, y)
        if miss[0] > EPS:
            return None, miss
        if mask is not None and self._seals(shapes):
            return None, (OPENING, 'rings off open ground')
        garrisonable = self._garrisonable(block, template)
        if garrisonable and self.design.commitments.get('garrisons') == 'fixed':
            self.ungarrisoned.add(template.name)
            garrisonable = False
        blocking = self.library['blocking'].get(template.name.casefold(), {}).get('cls', 'unknown')
        return Building(template.name, x, y, angle, street, mask is None, placement,
                        collision, foundation, garrisonable, blocking), None

    def _seals(self, shapes):
        return seals(self.ground, self.border, self.obstacles, shapes)

    def protagonist(self, block):
        spec = self.design.blocks[block]
        request = spec.get('protagonist')
        if request is None:
            return None
        key = request.strip().casefold()
        garrison = key in {'garrison', 'garrisonable', '驻军楼'}
        if garrison and self.design.commitments.get('garrisons') == 'fixed':
            raise DesignError(block, 'buildings', f'{request!r}: garrisons are fixed')
        frontage = self.frontages[block]
        if spec.get('kind') == 'water':
            raise DesignError(block, 'buildings', f'{request!r}: choose a dry block')
        ring = self.rings[block]
        rings = (ring, *(self.rings[k] for k, v in self.design.blocks.items() if v.get('parent') == block))
        palette = self._palette(block)
        candidates = [t for t in palette if t.name.casefold() == key]
        if key in {'building', '楼'}:
            candidates = palette
        elif garrison:
            candidates = [t for t in palette if self._garrisonable(block, t)]
        if not candidates:
            raise DesignError(block, 'buildings', f'{request!r}: no kit candidate with a footprint')
        anchor = spec['at']
        tightest = (math.inf, '', '')
        if not frontage:
            for t in candidates:
                b, miss = self._place(block, rings, t, '', *anchor, 0., t.placement, t.collision)
                if b is not None:
                    return b
                tightest = min(tightest, (*miss, t.name))
        else:
            slots = [(kerb, normal, f) for f in frontage for kerb, normal in f.slots(anchor)]
            slots.sort(key=lambda slot: math.dist(anchor, slot[0]))
            xs, ys = zip(*ring)
            depth_count = math.ceil(math.hypot(max(xs) - min(xs), max(ys) - min(ys)) / CELL)
            for step in range(depth_count + 1):
                for kerb, normal, f in slots:
                    for t in candidates:
                        b, miss = self._fit(block, rings, t, f, kerb, normal, step * CELL)
                        if b is not None:
                            return b
                        tightest = min(tightest, (*miss, t.name))
        amount, reason, template = tightest
        raise DesignError(block, 'buildings',
                          f'{request!r}: tightest miss {template}, {reason}, {amount:.3f} world units')

    def contents(self, block, mask, frontage):
        use = self.design.blocks[block]['use']
        if use not in BUILDING_USES:
            return ()
        kind = RECIPE_USES.get(use, use)
        # A kit that borrows another's lot table lists its own buildings by lot kind, mined from its retail maps.
        listed = style_section(self.library, self.kits[block], 'lot_buildings').get(kind)
        names = {name.casefold(): count for name, count in
                 (listed or child_recipe(self.library, self.kits[block], use)['contents']['buildings']).items()}
        candidates = [t for t in self._palette(block) if t.name.casefold() in names]
        if not candidates:
            # Left open as a yard; the build counts it (never a random pick from the whole kit).
            kit = {e['template'].casefold() for e in self.library['kits'][self.kits[block]]['buildings']}
            self.unlisted[block] = 'no listed footprint' if names.keys() & kit else 'no listed building'
            return ()
        rng = random.Random(self.design.block_seed(block))
        candidates.sort(key=lambda t: rng.random() ** (1 / names.get(t.name.casefold(), 1)), reverse=True)
        if use == 'rowhouse':
            candidates = [t for t in candidates if self._garrisonable(block, t)]
        if not candidates or not mask.any():
            return ()

        if use == 'rowhouse' and frontage:
            placed = []
            fixed = self.obstacles
            for front in frontage:
                previous = None
                for kerb, normal in front.slots():
                    for template in sorted(candidates, key=lambda t: t.name == previous):
                        b, _ = self._fit(block, (), template, front, kerb, normal, 0., mask)
                        if b:
                            placed.append(b)
                            previous = template.name
                            self.obstacles += tuple(replace(s, half_x=s.half_x + SETBACK,
                                                            half_y=s.half_y + SETBACK)
                                                    for s in dict.fromkeys(b.placement + b.collision))
                            break
            self.obstacles = fixed
            return tuple(placed)

        positions = closest_cells(mask, self.border)
        front = frontage[0] if frontage else None
        heading = math.atan2(-front.tangent[0], front.tangent[1]) if front else 0.
        for template in candidates:
            angle = (heading - template.front) % math.tau
            placement, collision = (tuple(s.posed(0., 0., angle) for s in group)
                                    for group in (template.placement, template.collision))
            for x, y in positions:
                b, _ = self._place(block, (), template, front.name if front else '', x, y, angle,
                                   placement, collision, mask)
                if b:
                    return (b,)
        return ()

    def city_infill(self, block, mask, front, anchor, gap):
        """Fit a surveyed building without adding a garrison slot."""
        counts = CITY_LOTS['buildings']
        candidates = [t for t in self._palette(block, kit=CITY_KIT)
                      if t.name in counts and not self._garrisonable(block, t)]
        rng = random.Random(self.design.block_seed(block))
        candidates.sort(key=lambda t: rng.random() ** (1 / counts[t.name]), reverse=True)
        for kerb, inward in front.slots(anchor):
            for template in candidates:
                b, _ = self._fit(block, (), template, front, kerb, inward, max(0., gap - SETBACK), mask)
                if b:
                    return (b,)
        return ()


def long_side_front(shapes):
    """INFERRED front of an unmeasured template: a long side, the same one for every copy (+y if wider in x, else +x).

    Heidelberg's measured fronts all lie on a long side, but on either of the two (fronts.json).
    """
    width = max(s.center[0] + s.support(1, 0) for s in shapes) - min(s.center[0] - s.support(1, 0) for s in shapes)
    depth = max(s.center[1] + s.support(0, 1) for s in shapes) - min(s.center[1] - s.support(0, 1) for s in shapes)
    return math.pi / 2 if width >= depth else 0.


_LAND = {}


def seals(ground, border, obstacles, shapes):
    """Whether `shapes` cut open ground near them off from the rest (checks.pockets on the routing lattice, within
    SEAL_REACH): cells that reached the window's edge before and do not after, on ground that itself reaches it.
    Obstacles grow by half of OPENING less a lattice step, so a way left must be OPENING wide."""
    step = int(ROUTING_CELL // CELL)
    if _LAND.get('of') is not ground:
        land = (ground.raw > ground.waterline) & ~ground.blocked
        h, w = (n // step for n in land.shape)
        _LAND.update(of=ground, land=land[:h * step, :w * step].reshape(h, step, w, step).all(axis=(1, 3)))
    lo, hi = ([f(s.center[k] + sign * s.support(k == 0, k == 1) for s in shapes) for k in (0, 1)]
              for f, sign in ((min, -1), (max, 1)))
    (i0, j0), (i1, j1) = ([max(0, min(n, int((v + sign * SEAL_REACH) / ROUTING_CELL + border / step)))
                           for v, n in zip(edge, _LAND['land'].shape[::-1])] for edge, sign in ((lo, -1), (hi, 1)))
    land = _LAND['land'][j0:j1 + 1, i0:i1 + 1]
    y, x = (np.indices(land.shape) * step + np.array([[[j0 * step]], [[i0 * step]]]) - border) * CELL
    pad = (OPENING - ROUTING_CELL) / 2
    near = (x.min() - pad, y.min() - pad, x.max() + pad, y.max() + pad)
    free = land.copy()
    for s in obstacles:
        r = math.hypot(s.half_x, s.half_y)
        if near[0] - r <= s.center[0] <= near[2] + r and near[1] - r <= s.center[1] <= near[3] + r:
            free &= ~s.contains(x, y, pad)
    after = free.copy()
    for s in shapes:
        after &= ~s.contains(x, y, pad)

    def outside(mask):
        parts = label(mask, structure=np.ones((3, 3), bool))[0]
        edge = np.unique(np.concatenate((parts[0], parts[-1], parts[:, 0], parts[:, -1])))
        return np.isin(parts, edge[edge > 0])
    return bool((after & ~outside(after) & outside(free) & outside(land)).any())


def closest_cells(mask, border):
    """World positions of the owned cells, nearest the centroid first."""
    cells = np.argwhere(mask)
    center = cells.mean(axis=0)
    return [((i - border) * CELL, (j - border) * CELL)
            for j, i in sorted(cells.tolist(), key=lambda p: math.dist(center, p))]


def fits(mask, border, at, shapes):
    """Require the block to own every terrain cell touched by an SDK footprint."""
    i, j = (round(v / CELL) + border for v in at)
    if not (0 <= j < mask.shape[0] and 0 <= i < mask.shape[1] and mask[j, i]):
        return False
    for shape in shapes:
        x, y = shape.center[:2]
        rx, ry = shape.support(1, 0), shape.support(0, 1)
        a, b = (math.ceil((p - r) / CELL - .5) + border for p, r in ((x, rx), (y, ry)))
        c, d = (math.floor((p + r) / CELL + .5) + border + 1 for p, r in ((x, rx), (y, ry)))
        if min(a, b) < 0 or c > mask.shape[1] or d > mask.shape[0]:
            return False
        yy, xx = np.ogrid[b:d, a:c]
        if np.any(~mask[b:d, a:c] & shape.contains((xx - border) * CELL, (yy - border) * CELL,
                                                    pad=CELL / math.sqrt(2))):
            return False
    return True
