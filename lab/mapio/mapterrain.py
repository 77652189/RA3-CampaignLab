"""Terrain height of a .map (HeightMapData, via mapscript).

HeightMapData v6 (Heidelberg: 627316 bytes): u32 width, height, border width (cells), u32 border count, borders
of 4 x u32, u32 cell count (= width * height), then u16 elevation per cell, row by row. A cell is 10 world units,
world (0, 0) is cell (border, border). Our height unit is elevation / 16 (SCALE; Heidelberg 114..629); the game's world
height is elevation * 0.0390625 (code-read), so one of ours is 0.625 world (terrain_rules.world / ours). Water at 200
world (GlobalWaterSettings, StandingWaterAreas) is 320 ours, and the bench's water edge for units lies there (315..330,
engine_bits). On make_campnew14's CNV_BANDS picture cells showed above ~285 ours: newmap.WATERLINE still uses that
(item I1 of work/re/d/d_mapbase_plan.md).
"""
import math
import os
import struct
import types

import numpy as np

import terrain_rules

CELL = 10.0
MAGIC = b'\xff\xff\xff\xff\x00\x00\xda\x7a'      # the end of every blend description
SCALE = 16.0
WORLD_PER_E = 0.7               # world per height-field unit for WATERLINE: the old 0.7, not terrain_rules' 0.625 (I1)


class HeightMap:
    def __init__(self, m):
        self.node = next(n for _, n in m.walk() if n.name == 'HeightMapData')
        d = self.node.head
        self.width, self.height, self.border, nb = struct.unpack_from('<4I', d, 0)
        self.at = 20 + 16 * nb
        assert struct.unpack_from('<I', d, self.at - 4)[0] == self.width * self.height
        self.head = d[:self.at]
        self.elev = list(struct.unpack_from(f'<{self.width * self.height}H', d, self.at))

    def cell(self, x, y):
        return int(round(x / CELL)) + self.border, int(round(y / CELL)) + self.border

    def get(self, i, j):
        return self.elev[j * self.width + i] / SCALE

    def set(self, i, j, h):
        self.elev[j * self.width + i] = max(0, min(65535, int(round(h * SCALE))))

    def raise_hill(self, x, y, top, radius):
        """A smooth round hill at world (x, y): cells within `radius` world units rise towards height `top`
        (cosine falloff); terrain already higher stays. Returns the cells changed."""
        ci, cj = self.cell(x, y)
        r = int(math.ceil(radius / CELL))
        changed = 0
        for j in range(cj - r, cj + r + 1):
            for i in range(ci - r, ci + r + 1):
                if not (0 <= i < self.width and 0 <= j < self.height):
                    continue
                dist = math.hypot(i - ci, j - cj) * CELL
                if dist > radius:
                    continue
                base = self.get(i, j)
                h = base + (top - base) * 0.5 * (1 + math.cos(math.pi * dist / radius))
                if h > base:
                    self.set(i, j, h)
                    changed += 1
        return changed

    def borders(self):
        """The map's borders, each (x0, y0, x1, y1) in cells from the playable corner (cell (border, border)); the
        script action MAP_SWITCH_BORDER(k) makes the k-th the playable area (retail: 0 the whole map, s06 Iceland
        lists 5, ep01 Osaka 7)."""
        nb = struct.unpack_from('<I', self.head, 12)[0]
        return [struct.unpack_from('<4I', self.head, 16 + 16 * k) for k in range(nb)]

    def set_borders(self, rects):
        """Replace the borders (call store() after)."""
        rects = [tuple(int(v) for v in r) for r in rects]
        w, h, b, _ = struct.unpack_from('<4I', self.head, 0)
        self.head = (struct.pack('<4I', w, h, b, len(rects)) + b''.join(struct.pack('<4I', *r) for r in rects) +
                     struct.pack('<I', w * h))
        self.at = len(self.head)

    def store(self):
        self.node.head = self.head + struct.pack(f'<{len(self.elev)}H', *self.elev)


class Tiles:
    """Ground textures (BlendTileData v27, Heidelberg 3.4 MB): u32 N (= width * height), then four u16 arrays of N
    (tile, blend, three-way blend, cliff texture), more per-cell data, then u32 texture cells, u32 blended tiles,
    u32 cliff infos, u32 texture count and textures (u32 cell start, cell count, cell size, magic, name). A
    texture tiles in size x size cells of 2 x 2 tiles; tile value = 4 * cell + quadrant, cell = start +
    (x // 2) % size + ((y // 2) % size) * size, quadrant = x % 2 + 2 * (y % 2) (reads 0 1 4 5 8 9 12 13 ...
    along the first row)."""

    def __init__(self, m, width):
        self.node = next(n for _, n in m.walk() if n.name == 'BlendTileData')
        d = self.node.head
        self.n = struct.unpack_from('<I', d, 0)[0]
        self.width = width
        self.arrays = [list(struct.unpack_from(f'<{self.n}H', d, 4 + 2 * self.n * k)) for k in range(4)]
        self.rest_at = 4 + 8 * self.n
        self.tex_at, self.textures, tex_end = self._textures(d, self.rest_at)
        # between the u16 arrays and the counts: 8 bit fields of ceil(width / 8) bytes per row, then one byte per
        # cell (length height * (width + width rounded up to 8) on all 27 campaign maps). Field 0 is set on steep
        # dry cells (impassability), field 4 on ~94 % of Heidelberg, field 5 on ~2 %; the byte array is all zero.
        self.extra = bytearray(d[self.rest_at:self.tex_at - 16])
        self.height = self.n // width
        self.row_bytes = (width + 7) // 8
        assert len(self.extra) == self.height * (width + 8 * self.row_bytes), 'per-cell data layout'
        # counts before the texture list: texture cells, blends (descriptions + 1), cliff infos, textures
        self.counts = list(struct.unpack_from('<4I', d, self.tex_at - 16))
        # after it 8 bytes, then the blend descriptions: u32 secondary tile, 4 direction bytes, u8 flags,
        # u8 two-sided, u32 (0xFFFFFFFF nearly always), u32 0x7ADA0000; a cell's blend value is 1 + description index
        self.desc_at = tex_end + 8
        self.tex_end = tex_end
        self.added = b''                    # texture entries appended by add_texture
        self.descs = [d[self.desc_at + 18 * k:self.desc_at + 18 * (k + 1)] for k in range(self.counts[1] - 1)]
        assert all(x[14:] == MAGIC[4:] for x in self.descs), 'blend description layout'     # Havana: 2 with another u32 before it
        self.after_descs = self.desc_at + 18 * len(self.descs)
        self._known = {x: k + 1 for k, x in enumerate(self.descs)}

    @staticmethod
    def _textures(d, start_at):
        """(offset of the first texture entry, {name: (cell start, cell count, cell size)}, end of the list).
        Found by scanning after the per-cell arrays for counts (cells, blends, cliffs, textures) followed by
        entries that start at cell 0, follow on from each other and add up to the cell count."""
        for x in range(start_at, len(d) - 40):        # bit arrays before it: not 4-aligned
            cells, _, _, count = struct.unpack_from('<4I', d, x)
            if not 0 < count < 256 or not 0 < cells < 65536 or struct.unpack_from('<I', d, x + 16)[0] != 0:
                continue
            out, q, nxt = {}, x + 16, 0
            try:
                for _ in range(count):
                    start, n, size, _ = struct.unpack_from('<4I', d, q)
                    ln = struct.unpack_from('<H', d, q + 16)[0]
                    name = d[q + 18:q + 18 + ln]
                    if start != nxt or not 0 < size <= 16 or not 0 < ln < 80 or not name.isascii():
                        raise ValueError
                    out[name.decode('ascii')] = (start, n, size)
                    nxt, q = start + n, q + 18 + ln
            except (ValueError, struct.error):
                continue
            if nxt == cells:
                return x + 16, out, q
        raise ValueError('BlendTileData: texture list not found')

    def tile_of(self, texture, i, j):
        start, _, size = self.textures[texture]
        return 4 * (start + (i // 2) % size + ((j // 2) % size) * size) + i % 2 + 2 * (j % 2)

    def blend(self, i, j, texture, direction, flags=0, two_sided=0):
        """Blend `texture` over cell (i, j) (whose own tile stays) with a description of that direction
        (4 bytes) and flags; returns the blend value set."""
        x = (struct.pack('<I', self.tile_of(texture, i, j)) + bytes(direction) + bytes([flags, two_sided])
             + MAGIC)
        if x not in self._known:
            self.descs.append(x)
            self._known[x] = len(self.descs)
        self.arrays[1][j * self.width + i] = self._known[x]
        return self._known[x]

    def paint(self, cells, texture):
        tile, blend, three, _ = self.arrays
        for i, j in cells:
            k = j * self.width + i
            tile[k] = self.tile_of(texture, i, j)
            blend[k] = three[k] = 0
        return len(cells)

    def set_bit(self, field, i, j, on):
        k = field * self.row_bytes * self.height + j * self.row_bytes + i // 8
        if on:
            self.extra[k] |= 1 << (i % 8)
        else:
            self.extra[k] &= ~(1 << (i % 8)) & 0xFF

    def fill_field(self, field, on):
        size = self.row_bytes * self.height
        self.extra[field * size:(field + 1) * size] = bytes([0xFF if on else 0]) * size

    def add_texture(self, name, cells=16, size=4):
        """Append a ground texture to the map's list (after the existing cells; 256 x 256 sources such as
        Grass_Heidelberg01 and Snow_Solvang01 use 16 cells of size 4). It must exist in SDK v3's Terrain.xml and
        needs our own atlas (make_campnew7 CNV_OWN_ATLAS) -- a retail atlas has no such tile."""
        if name in self.textures:
            return
        start = self.counts[0]
        raw = name.encode('ascii')
        self.added += struct.pack('<4I', start, cells, size, 0) + struct.pack('<H', len(raw)) + raw
        self.textures[name] = (start, cells, size)
        self.counts[0] += cells
        self.counts[3] += 1

    def texture_at(self, i, j):
        c = self.arrays[0][j * self.width + i] // 4
        return next((n for n, (s, cnt, _) in self.textures.items() if s <= c < s + cnt), None)

    # blend direction (byte set, flags, two-sided) by where the blended-in texture lies, j growing = north;
    # inferred from retail maps (for each blended cell, which neighbour has the secondary texture): byte 0 =
    # east (flag 1: west), byte 1 = north (south), byte 2 = north-east corner (south-east), byte 3 = north-west
    # (south-west); two-sided byte 2 / 3 = the inner corner of both sides (N+E, S+E, N+W, S+W)
    SIDES = [(('N', 'E'), (2, 0, 1)), (('S', 'E'), (2, 1, 1)), (('N', 'W'), (3, 0, 1)), (('S', 'W'), (3, 1, 1)),
             (('E',), (0, 0, 0)), (('W',), (0, 1, 0)), (('N',), (1, 0, 0)), (('S',), (1, 1, 0)),
             (('NE',), (2, 0, 0)), (('SE',), (2, 1, 0)), (('NW',), (3, 0, 0)), (('SW',), (3, 1, 0))]
    STEP = {'E': (1, 0), 'W': (-1, 0), 'N': (0, 1), 'S': (0, -1),
            'NE': (1, 1), 'SE': (1, -1), 'NW': (-1, 1), 'SW': (-1, -1)}

    def autoblend(self, texture, cells):
        """Soften the edge of `texture` around the given cells: each of them that is not `texture` but touches
        it gets `texture` blended in from that side, the way retail maps do. Returns the cells blended."""
        done = 0
        for i, j in cells:
            if self.texture_at(i, j) == texture:
                continue
            near = {d for d, (di, dj) in self.STEP.items() if self.texture_at(i + di, j + dj) == texture}
            for need, (byte, flags, two) in self.SIDES:
                if set(need) <= near:
                    direction = [0, 0, 0, 0]
                    direction[byte] = 1
                    self.blend(i, j, texture, direction, flags, two)
                    done += 1
                    break
        return done

    def store(self):
        d = self.node.head
        self.counts[1] = len(self.descs) + 1
        self.node.head = (d[:4] + b''.join(struct.pack(f'<{self.n}H', *a) for a in self.arrays)
                          + bytes(self.extra) + struct.pack('<4I', *self.counts)
                          + d[self.tex_at:self.tex_end] + self.added + d[self.tex_end:self.desc_at]
                          + b''.join(self.descs) + d[self.after_descs:])


def set_water(m, x0, y0, x1, y1):
    """The (single) standing water area becomes the rectangle (x0, y0)-(x1, y1); its other settings stay."""
    pts = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    node = next(n for _, n in m.walk() if n.name == 'StandingWaterAreas')
    p, tail = _water_style(node.head)
    node.head = node.head[:p] + _water_points(pts) + tail


def _water_style(d):
    p = 8
    for _ in range(2):
        p += 2 + struct.unpack_from('<H', d, p)[0]
    p += 5
    for _ in range(2):
        p += 2 + struct.unpack_from('<H', d, p)[0]
    k = struct.unpack_from('<I', d, p)[0]
    return p, d[p + 4 + 8 * k:]


def _water_points(points):
    return struct.pack('<I', len(points)) + b''.join(struct.pack('<ff', *q) for q in points)


def set_water_area(m, points, level):
    """Write the global plane and its standing-water polygon, using the container's water style."""
    standing = next(n for _, n in m.walk() if n.name == 'StandingWaterAreas')
    if points:
        if struct.unpack_from('<I', standing.head)[0] != 1:
            raise ValueError('standing water needs a container with one water style')
        p, tail = _water_style(standing.head)
        standing.head = standing.head[:p] + _water_points(points) + struct.pack('<I', level) + tail[4:]
    else:
        standing.head = struct.pack('<I', 0)
    for _, node in m.walk():
        if node.name == 'GlobalWaterSettings':
            node.head = struct.pack('<If', bool(points), level)
        elif node.name in ('RiverAreas', 'StandingWaveAreas'):
            node.head = struct.pack('<I', 0)


def water_height(m):
    """The map's water height (world; GlobalWaterSettings), None when it has no water."""
    node = next((x for _, x in m.walk() if x.name == 'GlobalWaterSettings'), None)
    if node is None or len(node.head) < 8:
        return None
    on, h = struct.unpack_from('<If', node.head, 0)
    return h if on else None


def impassable(m, hm):
    """The engine's own impassable cells (BlendTileData bit field 0), border included; None when unreadable."""
    try:
        tiles = Tiles(m, hm.width)
    except (AssertionError, ValueError, StopIteration):
        return None
    bits = np.unpackbits(np.frombuffer(bytes(tiles.extra[:tiles.row_bytes * tiles.height]), np.uint8),
                         bitorder='little').reshape(tiles.height, 8 * tiles.row_bytes)[:, :hm.width]
    return bits.astype(bool)


def terrain(m):
    """Any .map's ground facts (a MapFile, or a .map's path: committed or not), as the engine's Ground takes them:
    DIMS (cells: width, height, border), e (the whole height field in our units, border included), WATERLINE (ours,
    the routing's shore), DRY (ours, the water's logic edge: 测 engine_bits shore), BORDERS, ground() (itself) and
    impassable() (field 0)."""
    if isinstance(m, (str, os.PathLike)):
        import mapscript
        with open(m, 'rb') as f:
            m = mapscript.MapFile(f.read())
    hm = HeightMap(m)
    e = np.array(hm.elev, np.float32).reshape(hm.height, hm.width) / SCALE
    water = water_height(m)
    blocked = impassable(m, hm)
    t = types.SimpleNamespace(
        DIMS=(hm.width, hm.height, hm.border), e=e,
        WATERLINE=water / WORLD_PER_E if water is not None else -1e9,
        DRY=water / terrain_rules.WORLD_PER_OURS if water is not None else -1e9,
        BORDERS={str(k): tuple(v * CELL for v in r) for k, r in enumerate(hm.borders()) if r[2] > r[0] and r[3] > r[1]})
    t.ground = lambda: t
    t.impassable = lambda: np.zeros_like(e, bool) if blocked is None else blocked
    return t
