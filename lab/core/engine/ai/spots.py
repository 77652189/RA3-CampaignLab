"""Where the skirmish AI puts a structure (B 12-07, work/re/sim_split/center_split_plan.md 二 step 2): the
yard's rings, the refinery search beside an ore node, the open nodes, the cells a structure may stand on."""
import math
import types
import xml.etree.ElementTree as ET

import engine.data.units as simunits
from engine.ai.consts import model

RING = (260.0, 400.0, 540.0, 680.0)     # INFERRED: the rings a yard puts its structures on
GAP = 20.0                          # INFERRED: room left between two structures' rounds
# the refinery placement search (work/re d125_refinery_units.md 1 / d121 3): the personality's fields and
# their XSD defaults; ResourceNodeSearchRadius orders the ore nodes, RefineryPlacement* sizes the rings round one
REFINERY_FIELDS = (('ResourceNodeSearchRadius', 500.0), ('RefineryPlacementStartDistanceDelta', 0.0),
                   ('RefineryPlacementIncreaseTickAmount', 60.0),
                   ('RefineryPlacementNumberOfIncreaseTicksBeforeGivingUp', 3))
REFINERY_NEAR = 200.0               # an own refinery within this of a node: the node's "has a refinery" key
# the search's pre-check (D138, work/re d138_refinery_answers.md 1, read): every ore node has a default spot S (its
# AssistedPlacementInfoBehavior SuggestedOffset ahead, facing the node); a spot c fails when (a) it is within the two
# rounds of S and the refinery's shape at c (facing its node) meets the one at S (facing S's node), or (b) it is within
# PASSAGE_CLEAR of the passage point P = S + (R + PASSAGE_GAP) toward the node (R the refinery's round). Every node's
# S is in the table, its own too (read). 300 instead of 150 under an unread condition (read); bench rpx's ring 5 at
# k -3 (~183 from P) stands, so the rings' is 150. A default spot (INFERRED, B 12-10): not failed by its own entry,
# and kept 300 off the others' P -- bench feasel1 puts both refineries on one (~490 off every other P); aiskin0 /
# aiskin0r / aiskirm's fail theirs (107 / 227 off the other east node's P).
PASSAGE_GAP = 20.0
PASSAGE_CLEAR = 150.0
PASSAGE_CLEAR_DEFAULT = 300.0
# when the AI wants a refinery (D138 2, read): some node not yet served has, R + its own radius ahead of it, a point
# within an own build-radius structure's ProjectedBuildabilityInfo Radius + R. Served (INFERRED: the node wrapper's
# state is unread): an own refinery within SERVED of the node, the node its nearest. aiskirm: both east nodes served
# -> no third; aiskin0 / aiskin1: the yard-placed ones stand 366+ from the west east node -> more keep coming;
# aiskind: the far fields (>= ~1280 from the yard) are beyond 600 + 75 of it -> never wanted.
SERVED = 300.0
NODE_REACH = 75.0                   # D138 2 / B208 (read): the constant both terms of that scan add
NODE_WALLS = {'WALL_PIECE', 'WALL_HUB', 'WALL_SEGMENT'}     # OpenNode's enemy search leaves these out (read)
NODE_MINERS = 3                     # B210 (bench ainf2 / ainf4 / ainf3: 1 / 2 / 3 own collectors a refinery, its own
                                    # included -> full only at 3): INFERRED the node wrapper's capacity, unread
ALLY_OVERLAP_OK = True              # B213 allied_ok: an own radius over a friend's lets the spot through (H2, INFERRED:
                                    # the cell passes if any of its records does, read); bench acbr0 = acbr1 refutes H1
# every placement but a refinery's (B 12-12, work/re/b/b1212_base_facing.md, read): the same node table, a spot within
# ORE_CLEAR of a passage point fails, PASSAGE_CLEAR once the opening is done (read, B 12-12 b1212_open: 300 while the
# opening mover is on and not complete; bench aipg feasel1's blocked cells are those < 300 off P = node + 85 along its
# facing, the search's 75 + PASSAGE_GAP back from S)
ORE_CLEAR = 300.0
ORE_BACK = 95.0
GRID = 30.0                         # the placement grid's cell (read); turned 45 degrees (bench aipg, see grid_snap)
LEVEL = 5.0                         # a cell's centre and the 8 round it within this height (read; the bound unread --
                                    # bench aipg feasel1: the passing cells differ by <= 4.7, the height code's >= 5.1)
PLACE_FRAMES = 4                    # a base's frames before the next (read: n = 0..3, N = 4)
OTHER_FACING = -math.pi / 4         # a non-FRONT structure's own fixed angle (read from a table, value unread; INFERRED
                                    # from bench feasel1: both AIs' plants at -45 deg)
WAIT = 'wait'                       # general_spot: this frame's tries failed, the next frame tries again


class Spots:
    """Brain's part (a mixin, methods as they were in core.py): where its structures go."""
    # ---- the yard (Sim.production.due's rule, for structures)
    def taken(self, bodies=None, nodes=True):
        """What a new structure's spot keeps off: every standing structure's placement round (Sim.blocks place; the
        ore nodes' too unless nodes=False) and, as (x, y, angle, half major, half minor), the reserved box of each
        with a StructurePlacementBehavior (A415 read, work/re/a/a415_for_b.md: the RestrictedAreaShape is drawn into
        the placement grid at the host's position and facing when it enters the world, and the AI's placement
        check reads that grid as the player's does; retail refineries: 30 x 45, 90 ahead). Placement only (walking
        through it INFERRED free); any Type taken as BOX (retail has only BOX)."""
        out = []
        for b in self.world.living() if bodies is None else bodies:
            if 'STRUCTURE' not in b.kinds or not nodes and 'orenode' in b.template.lower():
                continue
            t = self.world.blocks(b, place=True)
            if t and len(t) == 3:
                out.append(t)
            q = self._reserved(b.template)
            if q:
                hx, hy, ox, oy = q
                c, s = math.cos(b.angle), math.sin(b.angle)
                out.append((b.x + ox * c - oy * s, b.y + ox * s + oy * c, b.angle, hx, hy))
        return out

    @staticmethod
    def clear(x, y, r, taken):
        """A footprint round r at (x, y) is GAP off every round of `taken` (INFERRED) and out of every box."""
        for t in taken:
            if len(t) == 3:
                if math.hypot(x - t[0], y - t[1]) < r + t[2] + GAP:
                    return False
                continue
            dx, dy, c, s = x - t[0], y - t[1], math.cos(t[2]), math.sin(t[2])
            if math.hypot(max(abs(dx * c + dy * s) - t[3], 0.0), max(abs(dy * c - dx * s) - t[4], 0.0)) < r:
                return False
        return True

    def _reserved(self, template):
        """A template's StructurePlacementBehavior RestrictedAreaShape: (half major, half minor, Offset x, Offset y),
        None = no such module. Read off the merged template (simunits: the include resolved, the mission's own
        copies known), not the model's library, which has neither."""
        memo = self.__dict__.setdefault('_reserved_boxes', {})
        if template not in memo:
            blocks = simunits.module_blocks(template, 'StructurePlacementBehavior', self.world.own)
            s = ET.fromstring(f'<m>{blocks[0][1]}</m>').find('RestrictedAreaShape') if blocks else None
            off = s.find('Offset') if s is not None else None
            off = off.attrib if off is not None else {}
            memo[template] = None if s is None else (float(s.get('MajorRadius', 0)), float(s.get('MinorRadius', 0)),
                                                     float(off.get('x', 0)), float(off.get('y', 0)))
        return memo[template]

    def spot(self, yard, template):
        """Where a structure goes: the first free point on the rings round the yard (INFERRED)."""
        from engine.data.source import terrain_rules
        world = self.world
        r = terrain_rules.footprint(template)
        alive = world.living()
        xs = [b.x for b in alive] or [yard.x]
        ys = [b.y for b in alive] or [yard.y]
        away = math.atan2(yard.y - (min(ys) + max(ys)) / 2, yard.x - (min(xs) + max(xs)) / 2)
        taken = self.taken()
        for ring in RING:
            n = max(8, int(2 * math.pi * ring / (2 * r + GAP)))
            for k in range(n):
                a = away + 2 * math.pi * k / n
                x, y = yard.x + ring * math.cos(a), yard.y + ring * math.sin(a)
                if self.open_at(x, y, template) and self.clear(x, y, r, taken) and self.allied_ok(x, y):
                    return x, y
        return yard.x + RING[-1], yard.y

    def placer(self, df):
        """The defence block whose tower_spots place a structure: the brain's own, or (blocks without 'defense', the
        opening tests' blocks=()) a bare one -- its tactics a placeholder, since the block registers itself there."""
        if self.defense is not None:
            return self.defense
        return df.DefenseBlock(types.SimpleNamespace(kinds={}), lambda ai, f: None)

    def _map_rect(self):
        """The map's rectangle (the largest border; none: the living's extent): its middle is where a base faces
        (read: the terrain's map rectangle), its corners set the placement grid (snap)."""
        rects = self.settings.borders
        if rects:
            return max(rects, key=lambda q: (q[2] - q[0]) * (q[3] - q[1]))
        alive = self.world.living()
        xs, ys = [b.x for b in alive] or [0.0], [b.y for b in alive] or [0.0]
        return min(xs), min(ys), max(xs), max(ys)

    def _half(self, template):
        """A template's first Geometry shape: (half major, half minor); a round one both its radius; none: footprint."""
        from engine.data.source import terrain_rules
        g = self.host.lib.template(template)
        g = g.first('Geometry') if g is not None else None
        s = next((c.attrs for c in (g.children if g else ()) if c.tag == 'Shape'), None)
        if s is None:
            r = terrain_rules.footprint(template)
            return r, r
        major = float(s.get('MajorRadius', 0))
        return (major, float(s.get('MinorRadius', major))) if s.get('Type', '').upper() == 'BOX' else (major, major)

    def _grid(self):
        """The placement grid's origin (u0, v0) in u = (x + y)/sqrt2, v = (y - x)/sqrt2: cell (a, b)'s corner is
        u0 + 30 b, v0 - 30 a. Bench aipg (feasel1, B 12-12): the cells' corners, both yards, both barracks and a plant
        all sit on it; the origin INFERRED (the matrix is runtime data) from the map rectangle's corners -- b = 0
        through (x0, y0), a = 0 through (x0, y1) -- which gives feasel1's (0, 3394.1)."""
        x0, y0, x1, y1 = self._map_rect()
        return (x0 + y0) / math.sqrt(2), (y1 - x0) / math.sqrt(2)

    def grid_snap(self, x, y, face, template):
        """The placement check's own nudge (request slot 0, read): the facing to the nearest diagonal 45 + k x 90 deg,
        then the shape's (+half major, +half minor) corner to the nearest grid point (x 1/30 + 0.5 floored, read; in
        the turned grid's own axes, which run along -u / -v: bench feasel1's 3 x 3 barracks land half a cell down in
        both) and the centre moved with it. (x, y, face)."""
        face = math.pi / 4 + round((face - math.pi / 4) / (math.pi / 2)) * math.pi / 2
        hx, hy = self._half(template)
        u0, v0 = self._grid()
        c, s, k = math.cos(face), math.sin(face), math.sqrt(2)
        cx, cy = x + hx * c - hy * s, y + hx * s + hy * c
        p, q = (u0 - (cx + cy) / k) / GRID, (v0 - (cy - cx) / k) / GRID
        du, dv = (p - math.floor(p + 0.5 + 1e-6)) * GRID, (q - math.floor(q + 0.5 + 1e-6)) * GRID
        return x + (du - dv) / k, y + (du + dv) / k, face

    def ore_clear(self, x, y):
        """Off every ore node's passage point by ORE_CLEAR (the node table's check every non-refinery spot passes)."""
        clear = PASSAGE_CLEAR if self.ai.opening_done() else ORE_CLEAR
        for n in (b for b in self.world.living() if 'orenode' in b.template.lower()):
            back = self._node_offset(n) - ORE_BACK
            if math.hypot(x - n.x - back * math.cos(n.angle), y - n.y - back * math.sin(n.angle)) < clear:
                return False
        return True

    def level(self, x, y):
        """The grid cell (x, y) is in is level: its centre and the 8 cells round it within LEVEL (the fallback's cell
        test, read; INFERRED the same for the other tries' terrain test)."""
        u0, v0 = self._grid()
        k = math.sqrt(2)
        a = math.floor((v0 - (y - x) / k) / GRID + 1e-6)
        b = math.floor(((x + y) / k - u0) / GRID + 1e-6)

        def z(p, q):
            u, v = u0 + GRID * (b + 0.5 + q), v0 - GRID * (a + 0.5 + p)
            return self.ground.z((u - v) / k, (u + v) / k)
        h = z(0, 0)
        return all(abs(z(p, q) - h) <= LEVEL for p in (-1, 0, 1) for q in (-1, 0, 1))

    def fit(self, x, y, face, template, taken):
        """One general try (the general placement's / the fallback's, read): the node table and level at the point, then snap, then
        the cell checks at the snapped point (open_at, clear, allied_ok). (x, y, face) or None."""
        if not self.ore_clear(x, y) or not self.level(x, y):
            return None
        from engine.data.source import terrain_rules
        x, y, face = self.grid_snap(x, y, face, template)
        r = terrain_rules.footprint(template)
        if self.open_at(x, y, template) and self.clear(x, y, r, taken) and self.allied_ok(x, y):
            return x, y, face
        return None

    def grid_fallback(self, yard, template, where, taken):
        """What places a structure once every base's frames failed (read, work/re b/b1212_base_facing.md; bench aipg feasel1 both AIs'
        barracks): the grid's cells inside an own build radius (INFERRED for the cell's buildable-area record),
        only (a + b) even unless the structure's round x 2 <= 33, nearest the yard's cell (x 1/30 + 0.51 floored) by
        squared cell distance (ties unstable on the bench: here by index); a cell's corner faces the map's middle for
        FRONT (OTHER_FACING else), +0 then +180, through fit. (x, y, face) or None."""
        x0, y0, x1, y1 = self._map_rect()
        u0, v0 = self._grid()
        k = math.sqrt(2)
        ya = math.floor((v0 - (yard.y - yard.x) / k) / GRID + 0.51)
        yb = math.floor(((yard.x + yard.y) / k - u0) / GRID + 0.51)
        radii = [(b, br) for b, br in self._radii() if b.owner == self.player]
        reach = int(max((math.hypot(b.x - yard.x, b.y - yard.y) + br for b, br in radii), default=0.0) / GRID) + 2
        r = math.hypot(*self._half(template))
        cells = sorted(((a - ya) ** 2 + (b - yb) ** 2, a, b) for a in range(ya - reach, ya + reach + 1)
                       for b in range(yb - reach, yb + reach + 1) if (a + b) % 2 == 0 or 2 * r <= 33)
        for _, a, b in cells:
            u, v = u0 + GRID * b, v0 - GRID * a
            x, y = (u - v) / k, (u + v) / k
            if not (x0 + r <= x <= x1 - r and y0 + r <= y <= y1 - r
                    and any(math.hypot(o.x - x, o.y - y) < br for o, br in radii)):
                continue
            face = math.atan2((y0 + y1) / 2 - y, (x0 + x1) / 2 - x) if where == 'FRONT' else OTHER_FACING
            for turn in (0.0, math.pi):
                got = self.fit(x, y, face + turn, template, taken)
                if got:
                    return got
        return None

    def general_spot(self, yard, template, t=0):
        """Where a structure with a SkirmishAIInformation BaseBuildingLocation FRONT / SIDE / BACK / SPREAD / CENTER
        goes (the build slot's general placement, work/re l4_queue.md 2, l4_defense.md 3, l4_defense2.md 2.2, read):
        the angle by the location -- FRONT the base's facing A, SIDE A + 90 deg + {0, 180}, BACK A + 180, SPREAD /
        CENTER A + 0..9 x 36 deg -- round the own structure nearest the yard (try i = 0: the yard) by the model's
        tower_spots (angles +0, +36, -36, +72, -72; r = (BaseCompactness + rand(-0.05, 0.05)) x R, x 0.5 for CENTER);
        tries i = 1..4 move the probe out along the angle (as tower_centre). A (read, B 12-12): the base towards the
        map rectangle's middle. The base (B 12-11, INFERRED adapter of the model's
        pick_base, l4_defense.md 3): the yard MAIN_BASE, the outposts EXPANSION, ids by age, ordered by the template's
        ConstructionBaseSelectionCriteria. Frame by frame (B 12-12, read; bench aipl feasel1: f301-304 n = 0..3, f305
        the fallback): try t = the frames already tried, base t // 4 with n = t % 4 -- the angle + n x U(-1, 1) x 45 deg
        (drawn every i), r x (4 - n) / 4 held >= lo = the centre's round + the structure's (bench 148.5); all fail:
        WAIT. Every base done: grid_fallback. Each spot through fit (the node table, snap); the structure's facing
        FRONT A, else OTHER_FACING (read), snapped. (x, y, face).
        R INFERRED: the base's build radius (the yards' 600 = the towers' TOWER_LIST_R). bench n1 (rao1, 12-11): the
        Soviet naval yard (no preference: the newest base) 250 at 37 deg off its outpost (here 225 at 33), the Allied
        one (MAIN_BASE preferred, no water there) 142 at 63 deg off its outpost (here ~290 at -151 +- k x 36: unread).
        bench 2026-11-14 engine_aiskirm rpb (aiskin0 / aiskin0r, B190): the barracks (FRONT) at strips x11 y17 in both
        = A ~213.7 deg, r ~285; the war factory (FRONT) A + 36 (aiskin0) / A - 36 (aiskin0r, where A + 36 had a
        plant); every plant (SPREAD) at A + k x 36. None = no such location (refinery, tower, a modded template) or
        nothing placeable: the yard's rings (spot)."""
        df = (model() or {}).get('defense')
        tp = self.host.lib.template(template)
        info = tp.first('SkirmishAIInformation') if tp is not None else None
        where = (info.attrs.get('BaseBuildingLocation') or '').upper() if info is not None else ''
        if df is None or where not in ('FRONT', 'SIDE', 'BACK', 'SPREAD', 'CENTER'):
            return None
        world = self.world
        x0, y0, x1, y1 = self._map_rect()
        mine = [b for b in world.living() if b.owner == self.player and 'STRUCTURE' in b.kinds]
        taken = self.taken()
        crit = df.Criteria.of(next((c.attrs for c in info.children if c.tag == 'ConstructionBaseSelectionCriteria'), None))
        bases = {b.serial: (b, df.Base(b.serial, (b.x, b.y), (), frozenset({'EXPANSION' if 'OUTPOST' in b.kinds
                 else 'MAIN_BASE'}))) for b in [yard] + mine if b is yard or 'OUTPOST' in b.kinds}
        order = []
        while (pick := df.pick_base([q for _, q in bases.values()], crit)) is not None:
            order.append(bases.pop(pick.id)[0])
        if t >= PLACE_FRAMES * len(order):
            return self.grid_fallback(yard, template, where, taken)
        base, n = order[t // PLACE_FRAMES], t % PLACE_FRAMES
        block = self.placer(df)
        rng = self.place_rng
        comp = float(df.personality_attr(self.ai, 'BaseCompactness', df.COMPACTNESS))
        R = self._build_radius(base.template) or df.TOWER_LIST_R
        facing = math.atan2((y0 + y1) / 2 - base.y, (x0 + x1) / 2 - base.x)
        own = math.hypot(*self._half(template))
        for i in range(df.TOWER_TRIES):
            if where == 'FRONT':
                angle = facing
            elif where == 'SIDE':
                angle = facing + math.pi / 2 + math.pi * rng.randint(0, 1)
            elif where == 'BACK':
                angle = facing + math.pi
            else:
                angle = facing + df.SPREAD_STEP * rng.randint(0, 9)
            angle += n * (2 * rng.random() - 1) * math.pi / 4
            cx, cy = base.x, base.y
            if i > 0:
                far = df.PROBE_FAR if i >= df.TOWER_TRIES - 1 else comp * df.PROBE_STEP * i
                cx, cy = cx + far * math.cos(angle), cy + far * math.sin(angle)
            c = min(mine, key=lambda b: math.hypot(b.x - cx, b.y - cy), default=base)
            lo = math.hypot(*self._half(c.template)) + own
            for x, y in block.tower_spots(self.ai, (c.x, c.y), angle, n=n, N=PLACE_FRAMES, R=R, lo=lo,
                                          centre_location=where == 'CENTER', rng=rng):
                got = self.fit(x, y, facing if where == 'FRONT' else OTHER_FACING, template, taken)
                if got:
                    return got
        return WAIT

    def tower_spot(self, yard, template):
        """Where a base defence (KindOf FS_BASE_DEFENSE) goes: the model's tower_spots (BaseCompactness x ~600 with a
        +-0.05 jitter, five tries 36 deg apart) round the own structure nearest the yard (the yard itself), the
        first angle k x 36 deg (bench engine_aitower 11-07: round the yard, not toward the enemy -- the model's
        "no enemy found" branch); the first try clear of every structure, None = the yard's rings."""
        from engine.data.source import terrain_rules
        world = self.world
        df = (model() or {}).get('defense')
        if df is None:
            return None
        r = terrain_rules.footprint(template)
        taken = self.taken()
        angle = df.SPREAD_STEP * self.tower_rng.randint(0, 9)
        block = self.placer(df)
        for x, y in block.tower_spots(self.ai, (yard.x, yard.y), angle, rng=self.tower_rng):
            if self.clear(x, y, r, taken) and self.allied_ok(x, y) and self.ore_clear(x, y):
                return x, y
        return None

    def refinery_spot(self, template):
        """Where the AI's next refinery goes, None = it wants none now. Wanted (D138 2, read; 'served' INFERRED): a node
        no own refinery serves has its point R + its radius ahead within an own structure's build radius + R. The
        search (d125 1 + D136 5 + D138, read): the nodes in order -- within ResourceNodeSearchRadius of the nearest own
        yard first, a node's default spot before any ring, no own refinery within REFINERY_NEAR first, nearer first. A
        node's default spot: SuggestedOffset ahead (read), pre-checked against every node's entry but its own, the
        passage at 300 (INFERRED, see PASSAGE_CLEAR_DEFAULT; D138 1 read its own in the table; bench B 12-10 feasel1, work/playtest/20261210-120349: both refineries stand on a
        default spot, 1111,1604 / 1535,1583 = 180 ahead of nodes at 45 / 135 degrees); its rings: ring i < Ticks
        (Ticks <= 0: none) at StartDistanceDelta + i x IncreaseTickAmount + the node's + the refinery's radius R
        (R INFERRED: the first shape's round, 75), in the node's facing + k x pi/16, k 0, -1, +1, -2, +2, -3, +3
        (read). A spot: open_at, clear of every structure (spot()'s rounds) and passing the pre-check (PASSAGE_*,
        read). Every node fails: the general placement by the yard (D138 4 read that it falls through to it; the
        simulator's yard rings are INFERRED, F1: aiskin0 / aiskin1's stand 430-630 from the yard).
        bench 2026-11-14 CampaignLab engine_aiskirm rpx (B188, work/bench_results/<build>__rpx.json): aiskirm's two at
        strips x26 y9 / x28 y11 (k -3, r ~250 of the east nodes 4173,2987 / 4279,3093, facing 0), no third; aiskin0
        (Ticks 0) = aiskin1 (StartDistanceDelta 1000): x27 y18, x16 y8, x27 y25, then two more by the yard."""
        from engine.data.source import terrain_rules
        world = self.world
        a = self.ai.personality.attrs
        near, start, inc, ticks = (float(a.get(k)) if a.get(k) is not None else d for k, d in REFINERY_FIELDS)
        r = terrain_rules.footprint(template)
        yards = self.yards()
        if not yards:
            return None
        g = self.host.lib.template(template)
        g = g.first('Geometry') if g is not None else None
        shape = next((c.attrs for c in (g.children if g else ()) if c.tag == 'Shape'), None)
        # the ring's template term (D136 5): INFERRED the first shape's bounding circle (AlliedRefinery 60 x 45: 75)
        reach = (math.hypot(float(shape.get('MajorRadius', 0)), float(shape.get('MinorRadius', 0)))
                 if shape and shape.get('Type', '').upper() == 'BOX' else float(shape.get('MajorRadius', r)) if shape
                 else r)
        bodies = world.living()
        nodes = [b for b in bodies if 'orenode' in b.template.lower()]
        mine = [b for b in bodies if b.owner == self.player and 'REFINERY' in b.kinds]
        if not self.open_nodes(reach, bodies):
            return None
        taken = self.taken(bodies, nodes=False)
        memo = self.__dict__.setdefault('_refinery_spots', {})
        mk = (template, tuple(taken), tuple((y.x, y.y) for y in yards))
        if mk not in memo:
            memo.clear()
            yard = min(yards, key=lambda y: min((math.hypot(n.x - y.x, n.y - y.y) for n in nodes), default=0.0))
            # the nearest-base distance also from its outposts (INFERRED, bench n1 B 12-11: the Allied third refinery
            # stands on the default spot of the sea node 105 from its outpost, 1002 from the yard, while two served
            # nodes 581 / 613 from the yard are within its 700 and would be tried first, rings and all)
            bases = yards + [b for b in bodies if b.owner == self.player and 'OUTPOST' in b.kinds]
            memo[mk] = (self._refinery_search(template, r, reach, near, start, inc, int(ticks), bases, nodes, mine, taken,
                                              shape, [n for n in nodes if self._near_builder(n, reach, bodies)])
                        or self.node_side_spot(yard, template, nodes)
                        or self.spot(yard, template))
        return memo[mk]

    def node_side_spot(self, yard, template, nodes):
        """Where a refinery goes when the node search finds nothing: the general placement's NEAR_RESOURCE_NODE
        branch (work/re l4_defense2.md 2.2, l4_defense.md 3, read): round the base's anchor (the yard), the angle A
        toward a resource node (the pick unread; INFERRED the node nearest the yard), r = R x (N - n) / N with no
        BaseCompactness and no draw, five tries A, +36, -36, +72, -72 deg (read). R INFERRED the towers' TOWER_LIST_R
        (600) and N = 1 (the radius list unread); a try must be open ground clear of every structure and ore node
        (GAP as spot). bench 2026-11-14 engine_aiskirm rpx aiskin0 / aiskin1 / aiskinp (B188, the search fails every
        node): x27 y18 / x16 y8 / x27 y25 = 588 at -12 / 625 at -88 / 617 at +21 deg from the yard; the nearest
        node is -52 deg (its try stands on the node) -- the tries A + 36, A - 36, A + 72 (B204; the first one strip
        off, A ~ -50 would fit). None = all five fail (the engine's nudges and area scan not modelled: the yard's
        rings)."""
        df = (model() or {}).get('defense')
        if df is None or not nodes:
            return None
        from engine.data.source import terrain_rules
        world = self.world
        r = terrain_rules.footprint(template)
        taken = self.taken()
        n = min(nodes, key=lambda n: math.hypot(n.x - yard.x, n.y - yard.y))
        a, step = math.atan2(n.y - yard.y, n.x - yard.x), df.SPREAD_STEP
        rr = df.TOWER_LIST_R
        for k in (0, 1, -1, 2, -2):
            x, y = yard.x + rr * math.cos(a + k * step), yard.y + rr * math.sin(a + k * step)
            if self.open_at(x, y, template) and self.clear(x, y, r, taken):
                return x, y
        return None

    def _near_builder(self, n, reach, bodies):
        """D138 2 (read): the point (the node's radius + reach) ahead of the node is within an own build-radius
        structure's radius + reach."""
        qx = n.x + ((n.radius or 0.0) + reach) * math.cos(n.angle)
        qy = n.y + ((n.radius or 0.0) + reach) * math.sin(n.angle)
        return any(math.hypot(b.x - qx, b.y - qy) < br + reach for b, br in
                   ((b, self._build_radius(b.template)) for b in bodies
                    if b.owner == self.player and 'STRUCTURE' in b.kinds) if br > 0)

    def open_nodes(self, reach=None, bodies=None, miners=False, near=True, clear=0.0):
        """The ore nodes the AI could still use (D138 2 / B208, read): not served, and near one of its build-radius
        structures (_near_builder; reach: the scan's constant NODE_REACH, read). Served (INFERRED: the engine skips
        a node whose wrapper's taken count reached its capacity, the wrapper unread): an own refinery within SERVED
        of it, the node that refinery's nearest. Empty = AllNearbyNodesFull true (the same scan answers 'wants a
        refinery' and the heuristic). miners (the heuristic, B210): a node a built refinery serves is taken (rao1: two
        built, a collector each, the bench expands), a placed one's only while the AI's own collectors cover
        NODE_MINERS for it, pooled over the served nodes (INFERRED: ainf3's placed collectors stand
        nearer the other refinery; which node a collector counts at is unread). The refinery search keeps miners
        off: its 'no third' runs (aiskirm) are benched with one collector a refinery. B214 (bench aiskuc7 / aiskuc
        uc: the AI's collectors stay 2 from s73 to s218 with aiskirm's build times; aiskirm rp no third refinery to
        s252, while aiskin* order one at s148): counted at NODE_MINERS the refinery decision would want a third from
        s73 -- forced on, the simulator builds aiskirm's third at s152 and aiskuc7's collectors reach 4 with 14
        structures (bench 2 / 11; off: 2 / 11) -- so it does not count collectors (INFERRED: the wrapper's state 2 =
        'a refinery registered' skips it)."""
        reach = NODE_REACH if reach is None else reach
        bodies = self.world.living() if bodies is None else bodies
        nodes = [b for b in bodies if 'orenode' in b.template.lower()]
        served, built = set(), set()
        for b in bodies:
            if b.owner == self.player and 'REFINERY' in b.kinds:
                n = min(nodes, key=lambda n: math.hypot(n.x - b.x, n.y - b.y), default=None)
                if n is not None and math.hypot(n.x - b.x, n.y - b.y) <= SERVED:
                    served.add(n.name)
                    built |= {n.name} if b.made_by else set()
        if miners:      # B 12-11 (INFERRED): a built refinery's node is taken outright, a placed one's at NODE_MINERS
            have = sum(b.owner == self.player and 'HARVESTER' in b.kinds for b in bodies)
            served = built | set(sorted(served - built)[:have // NODE_MINERS])
        foes = [b for b in bodies if clear > 0 and b.owner in self.view.enemies and not NODE_WALLS & set(b.kinds)]
        return [n for n in nodes if n.name not in served and (not near or self._near_builder(n, reach, bodies))
                and all(math.hypot(f.x - n.x, f.y - n.y) >= clear for f in foes)]

    def open_node(self, distance):
        """facts' 'open node' (OpenNodeHeuristic, B 11-24 read, work/re l4_states.md 10): the same node table as
        open_nodes, without the near-a-builder test -- any node not full with no enemy object but a wall within
        `distance` of it (distance <= 0: no search). Bench aiopn1900 / aiopn2250: every node on the map counts, the
        distance from the node (open_nodes' clear). The search's edge (< or <=) INFERRED."""
        return bool(self.open_nodes(miners=True, near=False, clear=distance))

    def placeable_cells(self, surfaces):
        """ctx 'placeable cells' (CanBuildBuildingsOnSurface, B 11-27 read, work/re/b/b1127_cbbos.md): the engine counts
        the pathfinding cells (CELL) whose buildable-area record passes the Surfaces mask, on the map and level with
        their neighbours, and nothing standing on them. Here: the CELL cells within an own build-radius structure's
        radius, of the surface's routing mask (LAND 'ground', WATER / DEEP_WATER 'water', INFERRED the same), and
        off what a placement sees as taken."""
        import numpy as np
        from engine.data.source import terrain_rules
        g = self.ground
        want = {s.upper() for s in str(surfaces).split()}
        keys = ['ground'] * ('LAND' in want) + ['water'] * bool(want & {'WATER', 'DEEP_WATER'})
        if not keys:
            return 0
        fine = np.logical_or.reduce([g.fine[k] for k in keys])
        fine = fine & ~g.placed.repeat(g.d, 0).repeat(g.d, 1)[:fine.shape[0], :fine.shape[1]]
        jj, ii = np.mgrid[0:fine.shape[0], 0:fine.shape[1]]
        x, y = (ii - g.b) * terrain_rules.CELL, (jj - g.b) * terrain_rules.CELL
        area = np.zeros(fine.shape, bool)
        for b, r in self._radii():
            if b.owner == self.player:
                area |= (x - b.x) ** 2 + (y - b.y) ** 2 < r * r
        return int((fine & area).sum())

    @property
    def ground(self):
        """The world's ground: the one access point of the cell tests (open_at, placeable_cells)."""
        return self.world.ground

    def open_at(self, x, y, template):
        """A footprint's centre on a cell the template may stand on (the placement searches' cell test): open ground
        unless its KindOf has CAN_NOT_BUILD_ON_LAND, open water with CAN_BUILD_ON_WATER / CAN_BUILD_ON_DEEP_WATER
        (retail: the bases' default, the barracks takes both off; bench n1, B 12-11: both AIs' refineries stand on
        their sea nodes' default spots, 868,871 / 4390,2908)."""
        g, kinds = self.ground, self.host.kinds(template)
        return ('CAN_NOT_BUILD_ON_LAND' not in kinds and g.open('ground', x, y, place=True)
                or bool(kinds & {'CAN_BUILD_ON_WATER', 'CAN_BUILD_ON_DEEP_WATER'}) and g.open('water', x, y, place=True))

    def _radii(self):
        """(structure, its build radius) for every living structure that has one (any owner)."""
        return [(b, br) for b in self.world.living() if 'STRUCTURE' in b.kinds and (br := self._build_radius(b.template)) > 0]

    def allied_ok(self, x, y):
        """CanBuildInAlliedBuildRadii (B212 read, work/re l4_allied_radii.md): unless the personality says true, the
        AI's placement search carries a flag that makes the cell check refuse a friend's buildable-area record. So
        false (the default; every retail personality) = a spot inside the build radius of another player whom the AI
        calls Friend is not buildable, unless an own build-radius structure covers it too and ALLY_OVERLAP_OK. True =
        any spot (the simulator before B213)."""
        memo = self.__dict__.setdefault('_allied_radii', {})
        if 'on' not in memo:
            df = (model() or {}).get('defense')
            v = df.personality_attr(self.ai, 'CanBuildInAlliedBuildRadii', 'false') if df is not None else 'true'
            memo['on'] = str(v).lower() != 'true'
        if not memo['on']:
            return True
        near = [(b, br) for b, br in self._radii() if math.hypot(b.x - x, b.y - y) < br]
        if not any(b.owner != self.player and self.stance(b.owner) == 'Friend' for b, _ in near):
            return True
        return ALLY_OVERLAP_OK and any(b.owner == self.player for b, _ in near)

    def _build_radius(self, template):
        """A structure's build radius: its ProjectedBuildabilityInfo Radius (the largest), 0 = none (retail Allied:
        the yard and the outpost, 600; D138 2 reads the AI's 'wants a refinery' scan over these)."""
        memo = self.__dict__.setdefault('_build_radii', {})
        if template not in memo:
            t = self.host.lib.template(template)
            memo[template] = max((float(m.attrs.get('Radius', 0)) for m in (t.find('ProjectedBuildabilityInfo')
                                                                           if t is not None else ())), default=0.0)
        return memo[template]

    def _node_offset(self, n):
        """The node's default refinery spot distance: its AssistedPlacementInfoBehavior SuggestedOffset x (OreNode 180)."""
        memo = self.__dict__.setdefault('_node_offsets', {})
        if n.template not in memo:
            t = self.host.lib.template(n.template)
            m = t.first('AssistedPlacementInfoBehavior') if t is not None else None
            off = next((c.attrs for c in (m.children if m else ()) if c.tag == 'SuggestedOffset'), {})
            memo[n.template] = float(off.get('x', 180.0))
        return memo[n.template]

    def _refinery_search(self, template, r, reach, near, start, inc, ticks, yards, nodes, mine, taken, shape, tried):
        rects = self.settings.borders
        x0, y0, x1, y1 = rects[self.settings.border] if self.settings.border < len(rects) else (-1e9, -1e9, 1e9, 1e9)
        hx, hy = ((float(shape.get('MajorRadius', reach)), float(shape.get('MinorRadius', reach)))
                  if shape else (reach, reach))
        # every node's default spot S, facing its node, and its passage point P (D138 1, read)
        table = []
        for n in nodes:
            off, c, d = self._node_offset(n), math.cos(n.angle), math.sin(n.angle)
            sx, sy = n.x + off * c, n.y + off * d
            table.append((sx, sy, n.angle + math.pi, sx - (reach + PASSAGE_GAP) * c, sy - (reach + PASSAGE_GAP) * d))

        def meet(ax, ay, aa, bx, by, ba):          # two hx x hy boxes overlap (separating axes)
            dx, dy = bx - ax, by - ay
            for t in (aa, aa + math.pi / 2, ba, ba + math.pi / 2):
                span = sum(hx * abs(math.cos(t - q)) + hy * abs(math.sin(t - q)) for q in (aa, ba))
                if abs(dx * math.cos(t) + dy * math.sin(t)) >= span:
                    return False
            return True

        def fits(x, y, n, own=None):                # the footprint inside the active border (INFERRED)
            if not (x0 + reach <= x <= x1 - reach and y0 + reach <= y <= y1 - reach
                    and self.open_at(x, y, template)
                    and self.clear(x, y, r, taken)
                    and self.allied_ok(x, y)):
                return False
            face = math.atan2(n.y - y, n.x - x)     # the candidate faces its node (FACING_TOWARDS; INFERRED)
            for sx, sy, sa, px, py in (e for i, e in enumerate(table) if i != own):   # the pre-check (D138 1, read;
                if math.hypot(x - sx, y - sy) < 2 * reach and meet(x, y, face, sx, sy, sa):   # the shape test INFERRED)
                    return False
                if math.hypot(x - px, y - py) < (PASSAGE_CLEAR if own is None else PASSAGE_CLEAR_DEFAULT):
                    return False
            return True

        def key(n):
            d = min(math.hypot(n.x - y.x, n.y - y.y) for y in yards)
            has = any(math.hypot(n.x - b.x, n.y - b.y) < REFINERY_NEAR for b in mine)
            return d >= near, has, d
        # D138 2 reads no distance gate in the sort; INFERRED: only the nodes the 'wants a refinery' scan passes are
        # tried (aiskin1 = aiskin0 on the bench: without a limit its 1100+ rings round far nodes would stand far off)
        order = sorted(tried, key=key)
        for outside in (False, True):
            group = [n for n in order if key(n)[0] == outside]
            for n in group:                         # the default spots (tried first, not against their own entry)
                off = self._node_offset(n)
                x, y = n.x + off * math.cos(n.angle), n.y + off * math.sin(n.angle)
                if fits(x, y, n, own=nodes.index(n)):
                    return x, y
            for n in group:                         # the rings (after every default spot)
                for i in range(max(0, ticks)):
                    ring = start + i * inc + (n.radius or 0.0) + reach
                    for k in (0, -1, 1, -2, 2, -3, 3):   # D138 3, read: 0 (twice), -1, +1, -2, +2, -3, +3
                        t = n.angle + k * math.pi / 16
                        x, y = n.x + ring * math.cos(t), n.y + ring * math.sin(t)
                        if fits(x, y, n):
                            return x, y
        return None
