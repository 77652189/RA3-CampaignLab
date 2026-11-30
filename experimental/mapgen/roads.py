"""Lay a base-state v2 road network on expanded terrain, using retail fittings."""

from collections import defaultdict
from dataclasses import dataclass, replace
from itertools import pairwise
import math
from random import Random

import numpy as np
from scipy import ndimage as nd
from scipy.spatial import cKDTree
from skimage.measure import approximate_polygon, find_contours

from experimental.mapgen import design, terrain
from experimental.mapgen.campaign_writer import BRIDGE_DECK, bridge as bridge_ends, rules
from experimental.mapgen.library import BIG_PLACE_AREA, CITY_KIT, TOWN_USES, child_recipe, child_style, weighted


PORT_TOLERANCE = 1.0  # Probe 5: matching retail socket centres, in world units.
CELL_MARGIN = terrain.CELL / math.sqrt(2)
ROAD_WIDTH = design.ROAD_WIDTH
STRAIGHTS = {'alley': ('HB_StreetSegment30', 50, None),
             'street': ('HV_StreetSegment09', 100, 'HV_StreetSegment17'),
             'avenue': ('HV_StreetSegment01', 100, None)}

# Heights and lengths are from HB_Bridge_02's BridgeBuilder, mesh and geometry.
# The 190-wide structure has a 120-wide walkable corridor (platmap).
BRIDGE_TEMPLATE, BRIDGE_WIDTH = 'HB_Bridge_02', 190
END_CAP, CENTER = 75, 150
UNDERSIDE = 27.46
BOAT_BEAM, BOAT_HEIGHT = 36, 20  # Hydrofoil's geometry in AlliedAntiAirShip.xml.


@dataclass(frozen=True)
class Port:
    xy: tuple
    heading: float  # outward, in radians


@dataclass(frozen=True)
class Placement:
    template: str
    x: float
    y: float
    angle: float
    ports: tuple = ()
    flags: int | None = 0
    side: str = 'civ'
    z: float = 0.
    name: str = ''


@dataclass(frozen=True)
class Bridge:
    road: str
    landings: tuple
    span: float
    deck_width: float
    deck_pass: frozenset
    water_pass: frozenset
    channel_width: float
    clearance: float

    def mask(self, x, y):
        return terrain.strip_mask(x, y, *self.landings, self.deck_width / 2)

@dataclass(frozen=True)
class Roadbed:
    kit: str
    placements: tuple
    bridges: tuple
    paved: np.ndarray
    hidden: np.ndarray
    infill: np.ndarray
    carriageway: np.ndarray


@dataclass(frozen=True)
class Fitting:
    template: str
    ports: tuple       # (x, y, outward angle in degrees) in model coordinates
    hub: tuple = (0, 0)
    path: tuple = ()   # intermediate centreline samples, in port order


def hv(number, ports, hub=(0, 0), path=()):
    return Fitting(f'HV_StreetSegment{number:02}', ports, hub, path)


WEST, EAST, NORTH, SOUTH = (-50, 0, 180), (50, 0, 0), (0, 50, 90), (0, -50, -90)
ARC = math.degrees(math.atan2(59.57 - 48.37, 37.22 + 48.26))
BENDS = {
    'alley': (Fitting('HB_StreetSegment25', ((-33.11, 0, 180), (0, 33.11, 90)),
                     path=((-9.70, 9.70),)),),
    'street': (
        hv(10, (WEST, NORTH), path=((-26.51, 5.88), (-14.60, 14.70), (-6.13, 26.01))),
        # End sections measured across the mesh. The longitudinal paint line
        # has a circle fit of R=267.90, but its final edges define the sockets.
        hv(19, ((-54.34, -5.52, 180 + ARC), (54.34, -5.52, -ARC)),
           (0, -5.52 + 54.34 * math.tan(math.radians(ARC))),
           ((-26.83, -1.60), (0, 0), (26.83, -1.60))),
    ),
    'avenue': (hv(6, ((0, -100, -90), (100, 0, 0)),
                  path=((7.61, -61.73), (29.29, -29.29), (61.73, -7.61))),),
}
JUNCTIONS = {
    ('alley', 3): Fitting('HB_StreetSegment24', ((0, -50, -90), (0, 50, 90), (-33.11, 0, 180)),
                          (-0.77, 0)),
    ('alley', 4): Fitting('HB_StreetSegment23', ((0, -50, -90), (0, 50, 90),
                                               (-33.11, 0, 180), (33.11, 0, 0)), (-0.77, 0)),
    ('street', 3): hv(15, (WEST, EAST, NORTH)),
    ('street', 4): Fitting('HB_StreetSegment19', (WEST, EAST, NORTH, SOUTH)),
    ('avenue', 3): hv(7, ((-100, 0, 180), (0, 100, 90), (0, -100, -90))),
    ('avenue', 4): hv(5, ((-100, 0, 180), (100, 0, 0), (0, 100, 90), (0, -100, -90))),
}
OFFSETS = (
    hv(13, ((-75, 25, 180), (75, -25, 0)),
       path=((-50.16, 22.55), (-26.28, 15.31), (0, 0), (26.28, -15.31), (50.16, -22.55))),
    hv(14, ((-75, -25, 180), (75, 25, 0)),
       path=((-50.16, -22.55), (-26.28, -15.31), (0, 0), (26.28, 15.31), (50.16, 22.55))),
)

# Tool profiles from Roads.xml. Sidewalks meet the outside of the model curb.
VERGES = {'Heidelberg_HB': ('StPetersburgSidewalk05', 15, ('HeidelbergBricksTrim01', 20)),
          'Havana_HV': ('HavanaSidewalk03', 15, ('HavanaSidewalk04', 5)),
          CITY_KIT: ('HawaiiSidewalk01', 15, ('StalingradBricksTrim01', 20))}
SURFACES = {'alley': ('MtRushmoreRoad02', 40, (0,)),
            'street': ('MtRushmoreRoad01', 55, (0,)),
            # HV01 asphalt runs between offsets about 16.9 and 70.35.
            'avenue': ('MtRushmoreRoad01', 55, (-43.6, 43.6)),
            CITY_KIT: ('TokyoHarborRoad02', 46, (0,))}
# S9 New York: ST05 mesh spans 100 along local Y and stays within 34 of its axis.
# HavanaWhiteLine01 has a 5-unit tool width and a 150-unit median stroke.
CITY_STRAIGHT = ('ST_StreetSegment05', 100, 68)
CITY_WIDE = ('TokyoHarborRoad01', 57)  # Roads.xml
CITY_LINE = ('HavanaWhiteLine01', 5, 150)


def _verge_tools(kit):
    name, width, trim = VERGES[kit]
    layers = ((name, width), trim)
    return layers[::-1] if kit == CITY_KIT else layers


def _add(a, b):
    return a[0] + b[0], a[1] + b[1]


def _scale(a, s):
    return a[0] * s, a[1] * s


def _unit(angle):
    return math.cos(angle), math.sin(angle)


def _heading(a, b):
    x, y = design.subtract(b, a)
    return math.atan2(y, x)


def _turn(a, b):
    return math.remainder(b - a, math.tau)


def _rotate(p, angle):
    x, y = p
    c, s = _unit(angle)
    return x * c - y * s, x * s + y * c


def _move(p, angle, distance):
    return _add(p, _scale(_unit(angle), distance))


def _place(fit, at, angle):
    origin = design.subtract(at, _rotate(fit.hub, angle))
    ports = tuple(Port(_add(origin, _rotate((x, y), angle)), math.radians(h) + angle)
                  for x, y, h in fit.ports)
    middle = tuple(_add(origin, _rotate(p, angle)) for p in fit.path)
    return Placement(fit.template, *origin, angle, ports), middle


def _error(road, point, detail):
    x, y = point
    raise design.DesignError(road, 'road_join', f'at ({float(x):g}, {float(y):g}): {detail}')


def _port_on_ray(port, a, b, width):
    heading = _heading(a, b)
    along, cross = _rotate(design.subtract(port.xy, a), -heading)
    return (-PORT_TOLERANCE <= along <= math.dist(a, b) + PORT_TOLERANCE
            and abs(cross) <= PORT_TOLERANCE
            and abs(math.sin(_turn(heading, port.heading) / 2)) * width <= PORT_TOLERANCE
            and math.cos(_turn(heading, port.heading)) > 0)


def _fit_node(fit, point, neighbors, width):
    if fit is None:
        return None
    for _, _, heading in fit.ports:
        angle = _heading(point, neighbors[0]) - math.radians(heading)
        piece, path = _place(fit, point, angle)
        matches = [tuple(b for b in neighbors if _port_on_ray(p, point, b, width)) for p in piece.ports]
        if all(len(row) == 1 for row in matches) and len({r[0] for r in matches}) == len(neighbors):
            return piece, path, tuple(r[0] for r in matches)
    return None


def _section(path, offset, headings=None):
    """Offset a polyline by intersecting the adjoining parallel lines."""
    angles = [_heading(a, b) for a, b in pairwise(path)]
    first, last = headings or (angles[0], angles[-1])
    for point, a, b in zip(path, [first, *angles], [*angles, last]):
        turn = _turn(a, b)
        yield _move(point, a + math.pi / 2 + turn / 2, offset / math.cos(turn / 2))


def _ribbon(path, width, headings=None):
    return (*_section(path, width / 2, headings), *reversed(tuple(_section(path, -width / 2, headings))))


def tool_segment(template, a, b, *, hard):
    flags = 8 if hard else 0
    return tuple(Placement(template, *p, 0., flags=flag | flags, side='road') for p, flag in ((a, 2), (b, 4)))


class _Layout:
    def __init__(self, ground, border, kit):
        y, x = (np.indices(ground.raw.shape) - border) * terrain.CELL
        self.x, self.y = x, y
        self.ground = ground
        self.kit = kit
        self.objects = []
        self.bridges = []
        self.paved = np.zeros(x.shape, bool)
        self.verges = np.zeros(x.shape, bool)
        self.models = np.zeros(x.shape, bool)
        self.infill = np.zeros(x.shape, bool)
        self.model_gaps = np.zeros(x.shape, bool)

    def region(self, points, mask):
        px, py = zip(*points)
        i = np.searchsorted(self.x[0], (min(px) - terrain.CELL, max(px) + terrain.CELL))
        j = np.searchsorted(self.y[:, 0], (min(py) - terrain.CELL, max(py) + terrain.CELL))
        window = np.s_[j[0]:j[1], i[0]:i[1]]
        local = terrain.polygon_mask(np.asarray(points, dtype=float), self.x[window], self.y[window])
        mask[window] |= local

    def covered(self, points):
        mask = np.zeros(self.x.shape, bool)
        self.region(points, mask)
        return mask

    def paint(self, points):
        self.region(points, self.paved)

    def dry_flat(self, points):
        mask = self.covered(points)
        g = self.ground
        z = g.raw[mask]
        return z.size and z.min() == z.max() and np.all(z > g.waterline[mask]) and not g.blocked[mask].any()

    def model(self, piece, polygon):
        self.objects.append(piece)
        self.region(polygon, self.models)

    def tool(self, template, path, width, *, hard=False):
        # Keep each pair consecutive in ObjectsList; common XY forms the bend.
        for a, b in pairwise(path):
            length = math.dist(a, b)
            if length < 1e-6:
                continue
            self.region(_ribbon((a, b), width), self.verges if hard else self.paved)
            # Short hard-ended verges can render wedges far beyond their sockets.
            # Use the existing terrain paving alone when the strip is shorter than it is wide.
            if not hard or length >= width:
                self.objects.extend(tool_segment(template, a, b, hard=hard))

    def verge(self, path, width, headings=None):
        for sign in (-1, 1):
            edge = width / 2
            for template, breadth in _verge_tools(self.kit):
                self.tool(template, tuple(_section(path, sign * (edge + breadth / 2), headings)),
                          breadth, hard=True)
                edge += breadth

    def finish(self):
        # A terrain quad can be hidden only if its four corners are covered.
        # Compute this after union so an internal model seam never leaves a band.
        model = np.pad(self.models, ((0, 1), (0, 1)))
        hidden = model[:-1, :-1] & model[1:, :-1] & model[:-1, 1:] & model[1:, 1:]
        hidden &= ~self.model_gaps  # a gap smaller than a quad can have four model-covered corners
        g = self.ground
        dry = ~g.blocked & (g.raw > g.waterline)
        carriageway = (self.paved | self.models) & dry
        paved = carriageway | (self.verges & dry)
        return Roadbed(self.kit, tuple(self.objects), tuple(self.bridges), paved, hidden,
                       self.infill & paved, carriageway)


def _junction_verges(layout, ports, width):
    ordered = sorted(ports, key=lambda p: _turn(0, p.heading))
    for a, b in pairwise([*ordered, ordered[0]]):
        edge = width / 2
        for template, size in _verge_tools(layout.kit):
            offset = edge + size / 2
            p = _move(a.xy, a.heading + math.pi / 2, offset)
            q = _move(b.xy, b.heading - math.pi / 2, offset)
            # Outer corners of the model are square, including the closed side of a T.
            axis = _unit(a.heading)
            gap = design.subtract(q, p)
            corner = _add(p, _scale(axis, sum(u * v for u, v in zip(axis, gap))))
            if abs(math.cos(_turn(a.heading, b.heading))) < PORT_TOLERANCE / width:
                layout.tool(template, (p, corner, q), size, hard=True)
            else:
                layout.tool(template, (p, q), size, hard=True)
            edge += size


def _fitting_shape(piece, path, width):
    if path:
        a, b = piece.ports
        headings = (a.heading + math.pi, b.heading)
        path = (a.xy, *path, b.xy)
        return _ribbon(path, width, headings), path, headings
    # All the selected junctions fill an axis-aligned rectangle in model space.
    # Their closed side and the sides of the port openings give its extents.
    ports = piece.ports
    corners = [_rotate(design.subtract(_move(p.xy, p.heading + sign * math.pi / 2, width / 2),
                                       (piece.x, piece.y)), -piece.angle)
               for p in ports for sign in (-1, 1)]
    lo, hi = (tuple(f(axis) for axis in zip(*corners)) for f in (min, max))
    box = ((lo[0], lo[1]), (hi[0], lo[1]), hi, (lo[0], hi[1]))
    return tuple(_add((piece.x, piece.y), _rotate(p, piece.angle)) for p in box), (), None


def _offset_fit(a, b, links, claimed):
    if any(len(links[p]) != 2 or p in claimed for p in (a, b)):
        return None
    u, = set(links[a]) - {b}
    v, = set(links[b]) - {a}
    angle = _heading(u, a)
    along, lateral = _rotate(design.subtract(b, a), -angle)
    if not 0 < along < 150:
        return None
    for fit in OFFSETS:
        delta = fit.ports[1][1] - fit.ports[0][1]
        if abs(lateral - delta) > PORT_TOLERANCE:
            continue
        pose = _add(design.midpoint(a, b), _rotate((0, (delta - lateral) / 2), angle))
        piece, path = _place(fit, pose, angle)
        if (_port_on_ray(piece.ports[0], a, u, ROAD_WIDTH['street']) and
                _port_on_ray(piece.ports[1], b, v, ROAD_WIDTH['street'])):
            return piece, path, ((a, u), (b, v))
    return None


def _bridge(layout, sketch, road, run, links, ends):
    a, b = run[0][0], run[-1][1]
    entry = [p for p in links[a] if p != run[0][1]]
    exit_ = [p for p in links[b] if p != run[-1][0]]
    if (len(entry) != 1 or len(exit_) != 1 or
            any(len(links[p]) != 2 for _, p in run[:-1]) or
            any(not design.on_segment(p, a, b) for edge in run for p in edge)):
        _error(road, a, 'bridge needs a straight crossing and one approach at each bank')
    u, = entry
    v, = exit_
    if not (design.on_segment(a, u, b) and design.on_segment(b, a, v)):
        _error(road, a, 'bridge approaches must continue the deck heading')
    passes = sketch.state_pass['base']
    declared = passes[road]
    for p in (a, b):
        for _, opening, left, right in sketch.contacts[p]:
            if left and right and sketch.medium(left) != sketch.medium(right):
                declared &= passes.get(opening, design.LAND)
    if declared != design.LAND:
        _error(road, a, f'{BRIDGE_TEMPLATE} carries {sorted(design.LAND)}; opening declares {sorted(declared)}')
    width = ROAD_WIDTH[sketch.roads[road]['width']]
    if width > BRIDGE_DECK:
        _error(road, a, f'road width {width:g} exceeds the {BRIDGE_DECK:g}-unit walkable bridge deck')
    wet_span = math.dist(a, b)
    span = 2 * END_CAP + max(1, math.ceil(wet_span / CENTER)) * CENTER
    inset = (span - wet_span) / 2
    angle = _heading(a, b)
    start, end = _move(a, angle, -inset), _move(b, angle, inset)
    for bank, approach, landing, heading in ((a, u, start, angle + math.pi), (b, v, end, angle)):
        port = Port(landing, heading)
        if not _port_on_ray(port, bank, approach, width):
            _error(road, bank, f'needs {inset:g} units of straight dry landing for a span of {span:g}')
        ends[bank, approach] = port
    g = layout.ground
    samples = []
    for landing in (start, end):
        pad = _ribbon((_move(landing, angle, -terrain.CELL), _move(landing, angle, terrain.CELL)), BRIDGE_WIDTH)
        if not layout.dry_flat(pad):
            _error(road, landing, 'bridge landing must be dry and flat across the structure')
        i = int(np.abs(layout.x[0] - landing[0]).argmin())
        j = int(np.abs(layout.y[:, 0] - landing[1]).argmin())
        samples.append(float(g.raw[j, i]))
    if samples[0] != samples[1]:
        _error(road, a, 'bridge landings must have the same height')
    c, s = _unit(angle)
    dx, dy = layout.x - start[0], layout.y - start[1]
    along, across = dx * c + dy * s, dy * c - dx * s
    deck = (along >= 0) & (along <= span) & (abs(across) <= BRIDGE_DECK / 2)
    wet = g.raw < g.waterline
    middle = deck & (abs(along - span / 2) <= BOAT_BEAM / 2 + CELL_MARGIN)
    # Use a strip through the whole deck plus a hull length at either end; the
    # recorded channel is the largest such centred clear-water band.
    boat_run = abs(across) <= BRIDGE_WIDTH / 2 + 30
    dry_offsets = abs(along[boat_run & ~wet] - span / 2)
    channel_width = 2 * max(0, float(dry_offsets.min(initial=wet_span / 2)) - CELL_MARGIN)
    if not middle.any() or not wet[middle].all() or channel_width < BOAT_BEAM:
        _error(road, a, 'river has no continuous boat channel below the centre span')
    surface = g.waterline[middle].max() / rules.RAW_PER_WORLD
    clearance = samples[0] / rules.RAW_PER_WORLD - surface - UNDERSIDE
    if clearance < BOAT_HEIGHT:
        _error(road, a, f'only {clearance:g} units of clearance below the deck; a Hydrofoil needs {BOAT_HEIGHT}')
    if (g.blocked[deck & ~wet]).any():
        _error(road, a, 'blocked dry cells on deck approaches')
    layout.bridges.append(Bridge(road, (start, end), span, BRIDGE_DECK,
                                 declared, design.WATER, channel_width, clearance))
    layout.objects.extend(Placement(BRIDGE_TEMPLATE, x, y, heading, flags=flag, side='neutral')
                          for x, y, heading, flag in bridge_ends(start, end))


def _straight_run(layout, road, a, b, start, end, tier, bends):
    p, q = start.xy, end.xy
    width = ROAD_WIDTH[tier]
    direction = _heading(a, b)
    length, skew = _rotate(design.subtract(q, p), -direction)
    if length < -PORT_TOLERANCE:
        _error(road, a, 'adjacent fittings overlap')
    if abs(length) <= PORT_TOLERANCE and abs(skew) <= PORT_TOLERANCE:
        if (math.dist(p, q) <= PORT_TOLERANCE
                and abs(math.sin(_turn(start.heading + math.pi, end.heading) / 2)) * width <= PORT_TOLERANCE):
            return
        _error(road, a, 'adjacent fittings miss each other outside port tolerance')
    heading = _heading(p, q)
    if not (_port_on_ray(start, p, q, width) and _port_on_ray(end, q, p, width)):
        _error(road, a, f'ports face away from straight run ending at {tuple(map(float, b))}')
    length = math.dist(p, q)
    polygon = _ribbon((p, q), width)
    core = layout.covered(_ribbon((p, q), terrain.CELL))
    g = layout.ground
    if np.any(core & (g.blocked | (g.raw <= g.waterline))):
        _error(road, a, f'run to {tuple(map(float, b))} meets blocked or submerged ground')
    layout.paint(polygon)

    def offset_end(point, offset, bend, other, starts):
        if bend not in bends:
            return _move(point, heading + math.pi / 2, offset)
        forward, bisector, miter = bends[bend]
        sign = 1 if (forward == other) == starts else -1
        return _move(bend, bisector + math.pi / 2, sign * miter * offset)

    def tool_line(template, size, offset, start, hard=False):
        layout.tool(template, (offset_end(start, offset, a, b, True),
                               offset_end(q, offset, b, a, False)), size, hard=hard)

    for sign in (-1, 1):
        edge = width / 2
        for template, breadth in _verge_tools(layout.kit):
            tool_line(template, breadth, sign * (edge + breadth / 2), p, hard=True)
            edge += breadth
    if layout.kit == CITY_KIT:
        name, breadth = _city_surface(width)
        if width >= breadth:
            tool_line(name, breadth, 0, p)
            _city_line(layout, p, q)
        return
    straight, pitch, crosswalk = STRAIGHTS[tier]
    cursor = p
    while a not in bends and b not in bends:
        remaining = math.dist(cursor, q)
        if remaining < 50 - PORT_TOLERANCE:
            break
        size = pitch if remaining >= pitch - PORT_TOLERANCE else 50
        if size == 50 and pitch != 50 and not crosswalk:
            break
        other = _move(cursor, heading, size)
        shape = _ribbon((cursor, other), width)
        if not layout.dry_flat(shape):
            break
        template = straight if size == pitch else crosswalk
        # HV17 uses the western seam as origin. HV01 runs along local +y.
        origin = cursor if template == 'HV_StreetSegment17' else _move(cursor, heading, size / 2)
        angle = heading - (math.pi / 2 if tier == 'avenue' or template == CITY_STRAIGHT[0] else 0)
        ports = (Port(cursor, heading + math.pi), Port(other, heading))
        layout.model(Placement(template, *origin, angle, ports), shape)
        cursor = other
        if remaining <= size + PORT_TOLERANCE:
            break
    if math.dist(cursor, q) > PORT_TOLERANCE:
        if layout.kit == 'Heidelberg_HB':
            # Continue the carriageway material under the end of each mesh.
            # Terrain interpolates between vertices, so a sub-cell seam still
            # needs a sample on both sides of the gap.
            _, breadth, offsets = SURFACES[tier]
            for offset in offsets:
                a1 = offset_end(cursor, offset, a, b, True)
                b1 = offset_end(q, offset, b, a, False)
                layout.region(_ribbon((_move(a1, heading, -CELL_MARGIN),
                                       _move(b1, heading, CELL_MARGIN)), breadth), layout.infill)
            # Field 4 addresses the quad at (i,j), not the sample vertex.
            # Unhide only quads whose footprint crosses the exposed span.
            half = terrain.CELL / 2
            pad = half * sum(map(abs, _unit(heading))) - 1e-5  # exclude boundary-only contact
            at = (_move(cursor, heading, -pad), _move(q, heading, pad))
            quad_origins = tuple(design.subtract(p, (half, half)) for p in _ribbon(at, width))
            layout.region(quad_origins, layout.model_gaps)
        else:
            name, size, offsets = SURFACES[tier]
            for offset in offsets:
                tool_line(name, size, offset, cursor)


def _frame_streets(sketch, links, layout, border):
    rim = {p for edge, sides in sketch.sides.items() if None in sides for p in edge}
    limit = tuple(axis[-1 - border] for axis in (layout.x[0], layout.y[:, 0]))
    for point in sorted(rim & links.keys()):
        adjacent = links[point]
        if len(adjacent) != 1:
            continue
        other, road = next(iter(adjacent.items()))
        heading = _heading(other, point)
        tier = sketch.roads[road]['width']
        end = point
        for distance in range(50, terrain.FRAME_MARGIN, 50):
            ahead = _move(point, heading, distance)
            if not all(0 <= p <= cap for p, cap in zip(ahead, limit)):
                break
            polygon = _ribbon((point, ahead), ROAD_WIDTH[tier])
            cells = layout.covered(polygon)
            if (layout.ground.owners[cells] < 0).any() or not layout.dry_flat(polygon):
                break
            end = ahead
        if end != point:
            _straight_run(layout, road, point, end, Port(point, heading), Port(end, heading + math.pi), tier, {})


def crosses_water(sketch, edge):
    """Whether this split road edge needs the bridge fitting pass."""
    sides = set(filter(None, sketch.sides[edge]))
    return bool(sides) and all(sketch.medium(block) == design.WATER for block in sides)


def unpainted_roads(sketch):
    """Yield roads with a segment that cannot be delivered as a dry painted road."""
    for road, faces in sketch.pieces:
        if any(sketch.medium(face) != design.LAND or 'ground_texture' not in sketch.blocks[face]
               for face in faces):
            yield road


def _city_surface(width):
    return CITY_WIDE if width >= CITY_WIDE[1] else SURFACES[CITY_KIT][:2]


def parallel_overlap(a, b, p, q, width):
    """Interval along a–b where a neighbouring centreline draws a parallel road."""
    angle = _heading(a, b)
    # A neighbour that drifts by more than half a narrow road per city tile
    # meets the road as a junction, rather than running beside it.
    if abs(math.sin(_turn(angle, _heading(p, q)))) * CITY_STRAIGHT[1] > SURFACES[CITY_KIT][1] / 2:
        return None
    (start, near), (end, far) = sorted(_rotate(design.subtract(r, a), -angle) for r in (p, q))
    if abs(far - near) > 1e-6:
        limits = sorted(start + (side - near) * (end - start) / (far - near) for side in (-width, width))
        start, end = max(start, limits[0]), min(end, limits[1])
    elif abs(near) >= width - 1e-6:
        return None
    start, end = max(0., start), min(math.dist(a, b), end)
    return (start, end) if end - start > 1e-6 else None


def _city_line(layout, a, b):
    name, width, stroke = CITY_LINE
    length = math.dist(a, b)
    angle = _heading(a, b)
    path = [_move(a, angle, d) for d in range(0, math.ceil(length), stroke)]
    layout.tool(name, (*path, b), width, hard=True)


def _city_corridors(sketch, ground, border, mask, flat):
    """Dress surveyed street ribbons without changing their gameplay masks."""
    layout = _Layout(ground, border, CITY_KIT)
    segments = [(tuple(a), tuple(b), spec['width']) for spec in sketch.corridors.values() if 'texture' in spec
                for a, b in pairwise(spec['line'])]
    dry = (ground.raw > ground.waterline) & ~ground.blocked
    supported = dry if flat is None else flat & dry & (ground.raw > ground.waterline + 10 * rules.RAW_PER_OURS)
    segments.sort(key=lambda run: (-run[2], -math.dist(*run[:2])))
    axes = []
    for i, (a, b, width) in enumerate(segments):
        length, angle = math.dist(a, b), _heading(a, b)
        stations = np.linspace(0, length, math.ceil(2 * length / terrain.CELL) + 1)
        tx, ty = _unit(angle)
        visible = np.ones(stations.shape, bool)
        for p, q, other_width in axes:
            overlap = parallel_overlap(a, b, p, q, max(width, other_width))
            if overlap:
                lo, hi = overlap
                visible &= (stations < lo) | (stations > hi)

        def intervals(inside):
            return np.flatnonzero(np.diff(np.r_[False, inside, False])).reshape(-1, 2)

        axes.extend((_move(a, angle, stations[first]), _move(a, angle, stations[end - 1]), width)
                    for first, end in intervals(visible) if end - first > 1)

        def runs(offset, breadth, clip):
            x, y = a[0] + tx * stations - ty * offset, a[1] + ty * stations + tx * offset
            cols, rows = (np.rint(values / terrain.CELL).astype(int) + border for values in (x, y))
            inside = (cols >= 0) & (cols < dry.shape[1]) & (rows >= 0) & (rows < dry.shape[0])
            inside &= visible
            inside[inside] &= supported[rows[inside], cols[inside]]
            if clip:
                for j, (p, q, other_width) in enumerate(segments):
                    if j != i:
                        along, across = terrain.strip_coordinates(x, y, p, terrain.unit_direction(np.subtract(q, p)))
                        beyond = along - np.clip(along, 0, math.dist(p, q))
                        inside &= np.hypot(across, beyond) > (other_width + breadth) / 2
            for first, end in intervals(inside):
                yield (x[first], y[first]), (x[end - 1], y[end - 1])

        surface, surface_width = _city_surface(width)
        if width >= surface_width:
            for p, q in runs(0, surface_width, False):
                layout.tool(surface, (p, q), surface_width)
            for p, q in runs(0, CITY_LINE[1], True):
                _city_line(layout, p, q)
        for sign in (-1, 1):
            edge = width / 2
            for template, breadth in _verge_tools(CITY_KIT):
                for p, q in runs(sign * (edge + breadth / 2), breadth, True):
                    layout.tool(template, (p, q), breadth, hard=True)
                edge += breadth
    pieces = []
    objects = iter(layout.objects)
    for p in objects:
        if p.flags & 2:
            pair = (p, next(objects))
            if all(supported[round(q.y / terrain.CELL) + border, round(q.x / terrain.CELL) + border] for q in pair):
                pieces.extend(pair)
        else:
            pieces.append(p)
    return tuple(pieces), (mask | layout.verges) & dry


def corridors(sketch, ground, border, kit, roadbed, *, flat=None):
    """Add surveyed streets and native bridge pairs."""
    if not (sketch.corridors or sketch.bridges):
        return roadbed
    empty = np.zeros_like(ground.blocked)
    bed = roadbed or Roadbed(kit, (), (), empty, empty, empty, empty)
    y, x = (np.indices(empty.shape) - border) * terrain.CELL
    placements, bridges = [], []
    for name, spec in sketch.bridges.items():
        a, b = tuple(spec['from']), tuple(spec['to'])
        bridges.append(Bridge(name, (a, b), math.dist(a, b), BRIDGE_DECK, design.LAND,
                              design.WATER, 0., 0.))
        placements.extend(Placement(spec['template'], px, py, angle, flags=f, side='neutral')
                          for px, py, angle, f in bridge_ends(a, b, spec['template']))
    mask = empty.copy()
    for spec in sketch.corridors.values():
        if 'texture' in spec:
            mask |= corridor_mask(spec, x, y)
    mask &= (ground.raw > ground.waterline) & ~ground.blocked
    if bed.kit == CITY_KIT and mask.any():
        pieces, paved = _city_corridors(sketch, ground, border, mask, flat)
        bed = replace(bed, placements=bed.placements + pieces, paved=bed.paved | paved)
    return replace(bed, placements=bed.placements + tuple(placements), bridges=bed.bridges + tuple(bridges),
                   carriageway=bed.carriageway | mask)


def corridor_mask(spec, x, y):
    mask = np.zeros(np.broadcast_shapes(x.shape, y.shape), dtype=bool)
    for a, b in pairwise(spec['line']):
        along, across = terrain.strip_coordinates(x, y, a, terrain.unit_direction(np.subtract(b, a)))
        beyond = along - np.clip(along, 0, math.dist(a, b))
        mask |= np.hypot(across, beyond) <= spec['width'] / 2
    return mask


def expand(sketch, ground, border, kit):
    """Return native object placements and two ground masks for a validated v2 design."""
    if not sketch.roads:
        return Roadbed(kit, (), (), *(np.zeros_like(ground.blocked) for _ in range(4)))
    if kit not in VERGES:
        first = next(iter(sketch.roads))
        _error(first, sketch.lines[first][0], f'no measured street kit for {kit}')
    layout = _Layout(ground, border, kit)
    links = defaultdict(dict)
    for name in sketch.roads:
        for x, y in sketch.lines[name]:
            if not (layout.x[0, 0] <= x <= layout.x[0, -1] and layout.y[0, 0] <= y <= layout.y[-1, 0]):
                _error(name, (x, y), 'road lies outside expanded terrain')
        for a, b in sketch.edges[name]:
            links[a][b] = links[b][a] = name
    ends, used = {}, set()
    bridge_nodes = set()
    # Replace each consecutive wet run by one retail bridge, before fitting its land approaches.
    for name in sketch.roads:
        run = []
        for edge in [*sketch.edges[name], None]:
            if edge is not None and crosses_water(sketch, edge):
                run.append(edge)
                continue
            if run:
                _bridge(layout, sketch, name, run, links, ends)
                bridge_nodes.update(p for edge in run for p in edge)
                used.update(run)
                run = []

    fits = []
    claimed = set(bridge_nodes)
    tool_nodes = {}
    for name, spec in sketch.roads.items():
        if spec['width'] != 'street':
            continue
        for a, b in sketch.edges[name]:
            adjacent = (links[a], links[b])
            if any(sketch.roads[road]['width'] != 'street' for row in adjacent for road in row.values()):
                continue
            match = _offset_fit(a, b, links, claimed)
            if match:
                piece, middle, sockets = match
                polygon, path, headings = _fitting_shape(piece, middle, ROAD_WIDTH['street'])
                if layout.dry_flat(polygon):
                    fits.append((piece, sockets, polygon, path, headings, 'street', (a, b)))
                    claimed.update((a, b))

    for point, adjacent in links.items():
        if point in claimed or len(adjacent) == 1:
            continue
        road = min(adjacent.values())
        tier = sketch.roads[road]['width']
        neighbors = tuple(sorted(adjacent))
        degree = len(neighbors)
        if any(sketch.roads[name]['width'] != tier for name in adjacent.values()):
            _error(road, point, 'no measured fitting relates these different width tiers')
        if degree == 2:
            a, b = neighbors
            if design.on_segment(point, a, b):
                continue
            options = BENDS[tier]
        else:
            options = (JUNCTIONS.get((tier, degree)),)
        for fit in options:
            match = _fit_node(fit, point, neighbors, ROAD_WIDTH[tier])
            if match:
                piece, middle, tracks = match
                polygon, path, headings = _fitting_shape(piece, middle, ROAD_WIDTH[tier])
                if layout.dry_flat(polygon):
                    sockets = tuple((point, p) for p in tracks)
                    fits.append((piece, sockets, polygon, path, headings, tier, None))
                    break
        else:
            if degree != 2:
                _error(road, point, f'no flat {tier} fitting for these {degree} junction arms')
            a, b = neighbors
            turn = abs(_turn(_heading(a, point), _heading(point, b)))
            _, sidewalk, (_, trim) = VERGES[kit]
            setback = (ROAD_WIDTH[tier] / 2 + sidewalk + trim) * math.tan(turn / 2)
            if setback >= min(math.dist(a, point), math.dist(point, b)):
                _error(road, point, 'bend is too tight for the road and verges')
            tool_nodes[point] = (a, b)

    for piece, sockets, polygon, path, headings, tier, internal in fits:
        ends.update(zip(sockets, piece.ports))
        if internal:
            used.add(internal)
        layout.model(piece, polygon)
        if path:
            layout.verge(path, ROAD_WIDTH[tier], headings)
        else:
            _junction_verges(layout, piece.ports, ROAD_WIDTH[tier])

    # Each verge of a tool-only bend follows the same miter on both adjacent runs.
    for p, (a, b) in tool_nodes.items():
        heading, outgoing = _heading(a, p), _heading(p, b)
        half_turn = _turn(heading, outgoing) / 2
        bend_heading = heading + half_turn
        tool_nodes[p] = (b, bend_heading, 1 / math.cos(half_turn))

    for name, spec in sketch.roads.items():
        for a, b in sketch.edges[name]:
            if (a, b) not in used:
                heading = _heading(a, b)
                start = ends.get((a, b), Port(a, heading))
                end = ends.get((b, a), Port(b, heading + math.pi))
                _straight_run(layout, name, a, b, start, end, spec['width'], tool_nodes)
    _frame_streets(sketch, links, layout, border)
    return layout.finish()


@dataclass(frozen=True)
class Frontage:
    name: str
    a: tuple
    b: tuple
    half_width: float

    @property
    def tangent(self):
        return terrain.unit_direction(np.subtract(self.b, self.a))

    def slots(self, anchor=None):
        length = math.dist(self.a, self.b)
        tx, ty = self.tangent
        count = math.ceil(length / terrain.CELL)
        along = [(i + .5) * length / count for i in range(count)]
        if anchor is not None:
            projection, _ = terrain.strip_coordinates(*anchor, self.a, (tx, ty))
            near = np.clip(projection, 0, length)
            along = sorted({near, *along}, key=lambda t: (abs(t - near), t))
        for t in along:
            yield (self.a[0] + t * tx, self.a[1] + t * ty), (-ty, tx)


def street_edges(sketch):
    for road, spec in sketch.roads.items():
        for edge in sketch.edges[road]:
            yield road, edge, ROAD_WIDTH[spec['width']] / 2


def frontages(sketch):
    for road, edge, half in street_edges(sketch):
        a, b = (tuple(map(float, p)) for p in edge)
        for block, start, end in zip(sketch.sides[edge], (a, b), (b, a)):
            if block is not None:
                yield block, Frontage(road, start, end, half)


def city_frontages(sketch):
    for name, edge, half in street_edges(sketch):
        yield Frontage(name, *(tuple(map(float, p)) for p in edge), half)
    for name, spec in sketch.corridors.items():
        if 'texture' in spec:
            for a, b in pairwise(spec['line']):
                yield Frontage(name, tuple(a), tuple(b), spec['width'] / 2)


def city_frontage(fronts, xy, setback):
    """Find the closest street edge actually reached by the vacant lot."""
    nearest = None
    for front in fronts:
        along, across = terrain.strip_coordinates(*xy.T, front.a, front.tangent)
        length = math.dist(front.a, front.b)
        visible = (along > 0) & (along < length) & (abs(across) >= front.half_width)
        if visible.any():
            cells = np.flatnonzero(visible)
            i = cells[abs(across[cells]).argmin()]
            gap = abs(across[i]) - front.half_width
            if gap <= setback + terrain.CELL and (nearest is None or gap < nearest[0]):
                oriented = front if across[i] > 0 else replace(front, a=front.b, b=front.a)
                nearest = gap, oriented, tuple(xy[i])
    return nearest


def _frontage_ring(sketch, parent, spec):
    road = spec['frontage']['road']
    line = sketch.lines[road]
    length = sum(math.dist(a, b) for a, b in pairwise(line))
    start, end = spec['frontage'].get('from', 0), spec['frontage'].get('to', length)
    if not 0 <= start < end <= length:
        raise design.DesignError(parent, 'frontage', f'{road}: expected 0 <= from < to <= {length:g}')
    path = []
    offset, side = 0., 0
    for a, b in sketch.edges[road]:
        span = math.dist(a, b)
        low, high = max(start - offset, 0), min(end - offset, span)
        offset += span
        if low >= high:
            continue
        left, right = sketch.sides[a, b]
        orientation = 1 if left == parent else -1 if right == parent else 0
        if not orientation:
            continue
        points = [tuple(p + (q - p) * t / span for p, q in zip(a, b)) for t in (low, high)]
        if path and (side != orientation or path[-1] != points[0]):
            break
        side = orientation
        path.extend(points[-1:] if path else points)
    else:
        if path:
            path = path[::side]
            half = ROAD_WIDTH[sketch.roads[road]['width']] / 2
            ring = (*_section(path, half), *tuple(_section(path, half + spec['depth']))[::-1])
            return ring, [Frontage(road, a, b, half) for a, b in pairwise(path)]
    raise design.DesignError(parent, 'frontage', f'{road}: select a continuous frontage of the parent')


def _outlines(mask, x, y):
    """Trace cell outlines without smoothing across another child's cells."""
    groups, count = nd.label(mask)
    for k in range(1, count + 1):
        part = groups == k
        j, i = np.nonzero(part)
        row, col = j.min(), i.min()
        loops = find_contours(np.pad(part[row:j.max() + 1, col:i.max() + 1], 1), .5)
        if len(loops) > 1:
            # A generated ring has no holes. Split across one and trace each side.
            top = np.arange(len(mask))[:, None] < int(loops[1][:, 0].mean() + row)
            yield from _outlines(part & top, x, y)
            yield from _outlines(part & ~top, x, y)
        else:
            ring = approximate_polygon(loops[0], .01)[:, ::-1]
            origin = x[row, col], y[row, col]
            yield part, tuple(tuple(map(int, p)) for p in (ring - 1) * terrain.CELL + origin)


def _draw_area(rng, fit):
    median, sigma, _ = fit
    return math.exp(rng.gauss(math.log(median), sigma))


def _grow(available, seed, count):
    region = np.zeros_like(available)
    region[seed] = True
    while (need := count - region.sum()) > 0:
        rim = nd.binary_dilation(region, np.ones((3, 3), bool)) & available & ~region
        j, i = np.nonzero(rim)
        if not len(j):
            break
        if len(j) > need:
            keep = np.argsort((j - seed[0])**2 + (i - seed[1])**2, kind='stable')[:need]
            j, i = j[keep], i[keep]
        region[j, i] = True
    return region


def _big_places(available, block, depth, shore, rng, table):
    cell_area = terrain.CELL**2
    limit = math.exp(-table['rate'] * block.sum() * cell_area / 1e6)
    count, draw = 0, rng.random()
    while draw > limit:
        count += 1
        draw *= rng.random()
    for _ in range(count):
        if available.sum() * cell_area <= BIG_PLACE_AREA:
            break
        areas = (_draw_area(rng, table['area']) for _ in range(50))
        target = next((a for a in areas if a > BIG_PLACE_AREA), BIG_PLACE_AREA * 1.05)
        wet = available & shore
        pool = wet if wet.any() and rng.random() < table['shore'] else available
        seed = np.unravel_index(np.where(pool, depth, -1).argmax(), pool.shape)
        place = _grow(available, seed, max(BIG_PLACE_AREA // cell_area + 1, int(target / cell_area)))
        available[place] = False
        yield place, weighted(rng, table['kinds'])


def _outline_coords(block, roadside, origin):
    """Measure one arc per continuous street run, keeping a street-bound loop whole."""
    cell = terrain.CELL
    points, distances, runs, fronts = [], [], [], []
    offset = 0.
    for contour in find_contours(np.pad(block, 1), .5):
        path = contour[:-1] - 1
        ji = np.clip(np.rint(path).astype(int), 0, np.array(block.shape) - 1)
        street = roadside[tuple(ji.T)]
        if not street.any():
            continue
        start = int(np.argmin(street))
        path, street = np.roll(path, -start, axis=0), np.roll(street, -start)
        closed = np.vstack((path, path[0]))
        arc = offset + np.r_[0, np.cumsum(np.linalg.norm(np.diff(closed, axis=0), axis=1)) * cell]
        points.extend(path[street])
        distances.extend(arc[:-1][street])
        edges = np.flatnonzero(np.diff(np.r_[False, street, False]))
        for a, b in zip(edges[::2], edges[1::2]):
            runs.append((arc[a], arc[b]))
            kerb = approximate_polygon(closed[a:b + 1], 2.5)[:, ::-1] * cell + origin
            fronts.extend(Frontage('', tuple(p), tuple(q), 0.) for p, q in pairwise(kerb) if np.any(p != q))
        offset = arc[-1] + cell
    along = np.full(block.shape, np.inf)
    if points:
        along[block] = np.asarray(distances)[cKDTree(points).query(np.argwhere(block))[1]]
    return along, runs, fronts


def _court(mask, xx, yy, rng, fit):
    cell_area = terrain.CELL**2
    total, drawn, areas = mask.sum() * cell_area, 0., []
    if fit is not None:
        while drawn < total:
            areas.append(_draw_area(rng, fit))
            drawn += areas[-1]
        if len(areas) > 1 and drawn - total > areas[-1] / 2:
            areas.pop()

    def split(part, run):
        if len(run) <= 1 or part.sum() < 2:
            yield part
            return
        k = len(run) // 2
        points = np.array([xx[part], yy[part]])
        axis = np.linalg.eigh(np.cov(points))[1][:, -1]
        proj = xx * axis[0] + yy * axis[1]
        low = proj < np.quantile(proj[part], sum(run[:k]) / sum(run))
        for side, sub in ((low, run[:k]), (~low, run[k:])):
            groups, count = nd.label(part & side)
            if count:
                largest = np.bincount(groups.ravel())[1:].argmax() + 1
                yield from split(groups == largest, sub)
                yield from (groups == i for i in range(1, count + 1) if i != largest)

    yield from split(mask, areas)


def _merge_crumbs(lots, minimum, xx, yy):
    # Merge edge neighbours only. The traced rings cannot enclose unowned cells.
    pieces = [(part, kind) for mask, kind in lots for part, _ in _outlines(mask, xx, yy)]
    lots = dict(enumerate(pieces))
    for i in sorted(lots, key=lambda i: lots[i][0].sum()):
        part, _ = lots[i]
        if part.sum() >= minimum:
            continue
        del lots[i]
        rim = nd.binary_dilation(part) & ~part
        neighbours = sorted(lots, key=lambda j: -np.count_nonzero(lots[j][0] & rim))
        for j in neighbours:
            other, kind = lots[j]
            if not (other & rim).any():
                break
            merged = other | part
            if np.array_equal(merged, nd.binary_fill_holes(merged, np.ones((3, 3), bool))):
                lots[j] = merged, kind
                break
    return lots.values()


def _nearest_front(fronts, xy):
    def gap(front):
        along, across = terrain.strip_coordinates(*xy.T, front.a, front.tangent)
        beyond = along - np.clip(along, 0, math.dist(front.a, front.b))
        return np.hypot(beyond, across).min() - front.half_width

    return min(((gap(front), front) for front in fronts), key=lambda entry: entry[0], default=(math.inf, None))


def shore_cells(ground):
    return nd.binary_dilation(ground.raw <= ground.waterline, iterations=4)


def lot_kind(rng, mix, wet):
    """Draw a lot use; a quay only goes on a lot by the water."""
    dry = {kind: count for kind, count in mix.items() if kind != 'quay'}
    return weighted(rng, mix if wet or not dry else dry)


def _city_lots(block, available, roadside, depth, shore, xx, yy, rng, grain, mix, minimum):
    lots = list(_big_places(available, block, depth, shore, rng, grain['big']))
    along, runs, fronts = _outline_coords(block, roadside, (xx[0, 0], yy[0, 0]))
    cell, pairs = terrain.CELL, grain['frontage']
    for pos, end in runs if pairs else ():
        while pos < end:
            near = available & (along >= pos) & (along < end)
            if not near.any():
                break
            gap = depth[near].min()
            pos = max(pos, along[near & (depth <= gap + cell)].min() - cell / 2)
            width, reach = rng.choice(pairs)
            if end - pos - width < width / 2:
                width = end - pos
            patch = near & (along < pos + width) & (depth < gap + reach)
            if patch.sum() >= minimum:
                lots.append((patch, weighted(rng, mix)))
                available[patch] = False
            pos += width
    groups, count = nd.label(available)
    for i in range(1, count + 1):
        lots.extend((part, weighted(rng, mix)) for part in _court(groups == i, xx, yy, rng, grain['court']))
    for part, kind in _merge_crumbs(lots, minimum, xx, yy):
        rim = part & roadside
        _, front = _nearest_front(fronts, np.column_stack((xx[rim], yy[rim]))) if rim.any() else (0., None)
        yield part, kind, front


def cut_blocks(sketch, ground, roadbed, plan, library, kits, border, occupied, clear=None):
    """Resolve authored child blocks, then give unclaimed town cells to generated children."""
    owners = ground.owners.copy()
    blocks = list(plan.blocks)
    water = ground.raw <= ground.waterline
    free = ~water & ~ground.blocked & ~ground.hidden & ~ground.ramp
    street = np.zeros_like(free)
    if roadbed is not None:
        street |= roadbed.carriageway
        free &= ~roadbed.hidden
    y, x = (np.indices(owners.shape) - border) * terrain.CELL
    fronts = defaultdict(list)
    for parent, front in frontages(sketch):
        fronts[parent].append(front)
        street |= terrain.strip_mask(x, y, front.a, front.b, front.half_width)
    free &= ~street
    if occupied is not None:
        roadside = nd.binary_dilation(street)
        depth = nd.distance_transform_edt(~street) * terrain.CELL if street.any() else np.zeros_like(x)
        shore = shore_cells(ground)
    by_name = {b.surface.id: i for i, b in enumerate(blocks) if b.surface is not None}
    children, generated = {}, {}
    open_parents = {sketch.points[r['point']]['block'] for r in sketch.relations.values() if r.get('purpose')}
    for parent, own in sorted(by_name.items()):
        authored_specs = {name: spec for name, spec in sketch.child_specs.items() if spec['parent'] == parent}
        use = sketch.blocks.get(parent, {}).get('use')
        if not authored_specs and (occupied is None or (use not in TOWN_USES and parent not in open_parents)):
            continue
        style = child_style(library, kits[parent])
        mix = style.get('mix_by_use', {}).get(TOWN_USES.get(use), {})
        jj, ii = np.nonzero((owners == own) & free)
        if not len(jj):
            if authored_specs:
                raise design.DesignError(parent, 'child', 'parent has no buildable cells')
            continue
        window = np.s_[jj.min():jj.max() + 1, ii.min():ii.max() + 1]
        xx, yy, local = x[window], y[window], owners[window]
        block = free[window] & (local == own)
        available = block.copy()
        claimed = np.zeros_like(available)

        def add(name, use, mask, ring, frontage=(), seed=None):
            j, i = np.argwhere(mask)[0]
            parent_block = blocks[own]
            surface = parent_block.surface
            spec = dict(parent=parent, use=use, at=(int(xx[j, i]), int(yy[j, i])),
                        height=parent_block.height, kit=surface.kit)
            if seed is not None:
                spec['seed'] = seed
            sketch.blocks[name], sketch.rings[name], kits[name] = spec, ring, surface.kit
            owner = len(blocks)
            children[name], local[mask] = (owner, frontage), owner
            available[mask] = False
            surface = replace(surface, id=name, use=use, seed=sketch.block_seed(name))
            blocks.append(terrain.Block(ring[:-1], parent_block.height, surface=surface))

        for name, spec in authored_specs.items():
            ring, front = (spec['ring'], []) if 'ring' in spec else _frontage_ring(sketch, parent, spec)
            mask, distance = terrain.polygon_mask(ring, xx, yy, distances=True)
            interior = mask & (distance > 1e-7)
            if np.any(interior & claimed):
                raise design.DesignError(name, 'child', 'overlaps a designed child')
            mask &= available
            claimed[:] |= interior & mask
            if not mask.any():
                raise design.DesignError(name, 'child', 'no buildable cells in the parent')
            if spec['use'] != 'reserved' and not child_recipe(library, kits[parent], spec['use']):
                raise design.DesignError(name, 'use', f"no measured recipe for {spec['use']}")
            closed = (*ring, ring[0])
            if not front and spec['use'] == 'rowhouse':
                if design.signed_area_twice(closed) < 0:
                    closed = closed[::-1]
                a, b = max(pairwise(closed), key=lambda edge: math.dist(*edge))
                front = [Frontage('', a, b, 0.)]
            add(name, spec['use'], mask, closed, front, spec.get('seed'))

        def cut(mask, kind, front=()):
            for part, ring in _outlines(mask, xx, yy):
                name = f'{parent}-cut-{len(generated) + 1}'
                while name in sketch.ids:
                    name += '-next'
                add(name, kind, part, ring, front)
                generated[name] = dict(parent=parent, use=kind, ring=ring[:-1])

        if clear is not None and parent in open_parents:
            cut(clear[window] & available, 'reserved')
        if occupied is None or not mix or use not in TOWN_USES:
            continue
        available &= ~occupied[window]
        rng = Random(sketch.block_seed(parent))
        grain = style['grain_by_use'][TOWN_USES[use]]
        for part, kind, front in _city_lots(block, available, roadside[window], depth[window], shore[window],
                                            xx, yy, rng, grain, mix, style['min_cells']):
            if front is not None:
                mid = (np.array(front.a) + front.b) / 2
                gap, road = _nearest_front(fronts[parent], mid[None, :])
                if gap <= terrain.CELL:
                    front = replace(front, name=road.name)
            if kind == 'quay' and not (part & shore[window]).any():
                kind = lot_kind(rng, mix, False)
            cut(part, kind, (front,) if front is not None else ())
    return replace(plan, blocks=tuple(blocks)), replace(ground, owners=owners), children, generated
