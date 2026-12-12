"""The skirmish AI's targets and hunts (B 12-07, work/re/sim_split/center_split_plan.md 二 step 6): the Point
heuristic's own search, the expansion candidates and SimpleExpansion's formation slots, the target recorded
for a unit, the crush hook, and the bounded Hunt bridge (hunt_arrived, hunt_threats)."""
import math

# SimpleExpansion's go is one formation move (0x22c) to the node itself, faced at the nearest enemy object a member
# can hit (D167/D168: bench aiexpb50/200/400 f473 facing -2.248 = node -> the player's barracks, -128.9 deg, 754
# away); the game splits it one destination a member: the escorts one row through the node, EXPANSION_ROW apart,
# the miner a row behind (bench: four Guardians at side +-33 / +-100, the miner 67 straight back). INFERRED: the row
# step for other templates (other benches: Guardians 67, infantry 35, the formation shape a random pick -- line,
# column, box, wedge; the line is the common one), the search radius (>= 754), no enemy -> facing the way walked.
EXPANSION_ROW = 67.0


class Hunt:
    """Brain's part (a mixin, methods as they were in core.py, its runs one after the other): targets, hunts."""
    def point_search(self, h):
        """D166 (work/re/d/d166_point.md): a Point heuristic's own random search around its base -- up to 40 points
        uniform in the SearchRange disc, stopping at 10 that qualify; one qualifies inside the playable map (aipointwater:
        the 2 of 40 left out were past x 5000) on the Location's surface. No threat sample is taken (None: the model
        falls back to the nearest). INFERRED: the base = the first yard (the bench's MAIN_BASE / PREFER_OLDEST);
        the draws are our own (the engine's random order is not reproduced)."""
        if not self.yards():
            return None
        tg, g = self.host.mod['targets'], self.world.ground
        from engine.data.source import terrain_rules
        size = [(n - 2 * g.b) * terrain_rules.CELL for n in g.e.shape]
        rng, (ox, oy), out = self.point_rng, self.home, []
        for _ in range(40):
            if sum(c.ok for c in out) == 10:
                break
            a, r = rng.uniform(0, 2 * math.pi), h.search_range * math.sqrt(rng.random())
            x, y = ox + r * math.cos(a), oy + r * math.sin(a)
            if 0 <= x <= size[1] and 0 <= y <= size[0]:
                out.append(tg.PointCandidate((x, y), ('Water' if self.view.water_at(x, y) else 'Land') in h.location))
        return tg.PointSearch((ox, oy), tuple(out))

    def expansion_candidates(self, heuristic, origin):
        """D104: select a base before choosing its nearest eligible ore.

        INFERRED adapter: initial yards supply base centres, map OreNodes are
        state-2 entries (observed only for the aiexp fixtures), state 1 when
        AllNearbyNodesFull's open_nodes counts them taken (rao1: the bench
        expands to a far node, not a home one). Death/capture remain gaps.
        """
        selection = heuristic.base_selection
        if (selection is None or selection.preferred - {'MAIN_BASE', 'OLDEST_OF_TYPE',
                                                       'MOST_RECENT_OF_TYPE'}
                or selection.preferred_not - {'CAPTURED', 'MAIN_BASE', 'OLDEST_OF_TYPE',
                                               'MOST_RECENT_OF_TYPE'}
                or selection.sort_order not in ('PREFER_OLDEST', 'PREFER_NEWEST')):
            return []
        # CAPTURED cannot be resolved from current ownership. Do not claim this
        # provider tests that flag; this hypothesis covers ordinary own yards.
        tg = self.host.mod['targets']
        nodes = [b for b in self.world.living() if b.template == 'OreNode']
        anchor = self.expansion_anchor
        registered = self.expansion_initial_yards or ((anchor,) if anchor is not None else ())
        yards = [(bid, yard) for bid, yard in enumerate(registered)
                 if (yard in self.yards()
                     and not yard.scenery
                     and (getattr(yard, 'unpack_end', None) or 0) <= self.world.frame_now())]
        candidates = []
        for bid, yard in yards:
            base_types = {'MAIN_BASE'}
            # Intact initial-dual table: first/last MAIN_BASE carries its age
            # flag. Registration and reassignment after death remain INFERRED.
            # See work/re/c/c_bn2_report.md for the same-frame preference contrast.
            if bid == min(i for i, _ in yards):
                base_types.add('OLDEST_OF_TYPE')
            if bid == max(i for i, _ in yards):
                base_types.add('MOST_RECENT_OF_TYPE')
            candidates.append(tg.ExpansionCandidate(
                ('base', bid), yard.x, yard.y, base_id=bid,
                base_types=frozenset(base_types)))
        selected = tg.select_expansion_base(selection, candidates)
        base = next((c for c in candidates if c.base_id == selected), None)
        if base is None:
            return []
        free = {n.name for n in self.open_nodes(miners=True, near=False)}   # the nodes-full table (B 12-11, INFERRED)
        ores = [tg.ExpansionOre(('ore', n.name), n.x, n.y, state=2 if n.name in free else 1,
                               occupied=False, blocked=False,
                               water=self.view.water_at(n.x, n.y)) for n in nodes]
        node = tg.select_expansion_ore(heuristic, self.view, (base.x, base.y), ores)
        return ([tg.ExpansionCandidate(node.id, node.x, node.y, base_id=selected,
                                       base_types=base.base_types, water=node.water)]
                if node is not None else [])

    def hunt_target(self, serial):
        """The target the AI recorded for its unit `serial` (the hunt state's, set by a team's attack order), or None:
        Unit.in_combat's last resort when the unit holds no target of its own."""
        state = self.__dict__.get('_hunt_goals', {}).get(serial)
        return state.target if state is not None else None

    def hunt_arrived(self, b, state):
        """INFERRED arrival radius; D113 establishes arrival, not its tolerance."""
        t = state.pursuit
        return t is not None and math.hypot(b.x - t.x, b.y - t.y) <= b.radius

    def _crush_hook(self, simcrush):
        """TacticsBlock's crush(ai, member, foe): it can crush him; the point a crush move would go to is kept for
        the member's next order (order: a 'move' to it is that crush move, its goal not moved off the mates' spots)."""
        def crush(ai, f, foe):
            ok = simcrush.eligible(self.world, f, foe, self.observe.attachments())
            if ok:
                self.__dict__.setdefault('_crush_to', {})[f.body.serial] = tuple(map(float, foe.pos[:2]))
            return ok
        return crush

    def expansion_slots(self, team, p):
        """SimpleExpansion's formation move to node p (EXPANSION_ROW): {member name: (p, slot, facing)}, every living
        member ordered to its slot once."""
        live = [u.body for u in team.members if u.body.alive]
        if not live:
            return {}
        foes = [t for t in self.living() if not t.scenery and t.owner != self.player and t.owner in self.view.enemies
                and any(self.observe.can_hit(w, t) for b in live for w in b.weapons)]
        o = min(foes, key=lambda t: math.hypot(t.x - p[0], t.y - p[1]), default=None)
        if o is not None:
            a = math.atan2(o.y - p[1], o.x - p[0])
        else:
            cx, cy = sum(b.x for b in live) / len(live), sum(b.y for b in live) / len(live)
            a = math.atan2(p[1] - cy, p[0] - cx)
        fx, fy = math.cos(a), math.sin(a)
        back = [b for b in live if not b.weapons]           # the miner: the row behind
        row = [b for b in live if b.weapons] or back
        back = [b for b in back if b not in row]
        slots = {}
        for i, b in enumerate(row):
            s = (i - (len(row) - 1) / 2) * EXPANSION_ROW
            slots[b.name] = (p, (p[0] - s * fy, p[1] + s * fx), a)
        for i, b in enumerate(back):
            s = (i - (len(back) - 1) / 2) * EXPANSION_ROW
            slots[b.name] = (p, (p[0] - EXPANSION_ROW * fx - s * fy, p[1] - EXPANSION_ROW * fy + s * fx), a)
        return slots

    def hunt_threats(self, frame):
        """D110/D112 bounded Hunt bridge. No observed frames or IDs drive it.

        INFERRED: inclusive grid boundary, stable world order within cells,
        health-based death exclusion and current weapon grid reach. These are
        provisional until the named natural replay agrees; see work/re/e/e135_engage_host.md.
        """
        states = self.__dict__.get('_hunt_goals', {})
        cells = self.__dict__.setdefault('_hunt_cells', {})
        cell = lambda b: (int(b.x * .05), int(b.y * .05))
        for serial, state in states.items():
            # the member the state is of, by serial: a reference of its name or an object made again under it is
            # not that member (same-name sweep S6b), nor is it once another object holds its name (s P3)
            b = self.present(serial)
            if b is None:
                continue
            arrived = self.hunt_arrived(b, state)
            state.expire(lambda t: t is not None and t.alive, arrived=arrived)
            if (state.state == 33 and state.pursuit is not None
                    and not state.pursuit.alive and not arrived and not b.path):
                # INFERRED bridge: a dead combat goal can have cancelled the path.
                # Continue toward the pursuit's last position, without a new
                # team command or a fabricated current target.
                self.give('attack_move', b, pos=(state.pursuit.x, state.pursuit.y), args=(('drop_target', True),))
            here = cell(b)
            previous = cells.get(serial)
            cells[serial] = here
            if state.state != 33 or here == previous or frame <= 3:
                continue
            reach = max((w.get('range') or 0. for w in b.weapons), default=0.)
            radius = b.radius * 2
            if 20 < radius < 40:
                radius = 40
            span = max(1, int(radius * .05 + .3))
            weapon_cells = max(1, int(reach * .05 + .1))
            candidates = []
            for t in self.living():
                if t.scenery or t.owner not in self.view.enemies:
                    continue
                offset = max(abs(a - c) for a, c in zip(cell(t), here))
                if offset > span:
                    continue
                candidates.append(self.host.mod['micro'].ThreatCandidate(
                    t, True, requires_current_target='STRUCTURE' in t.kinds,
                    in_range=offset <= weapon_cells))
            selected = self.host.mod['micro'].select_threat([], candidates, state.pursuit)
            if selected is not None:
                state.target = selected
                # Direct object-goal write, not a fresh team attack order.
                self.give('attack', b, target=selected, args=(('goal_only', True),))
