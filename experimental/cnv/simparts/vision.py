"""视野 (a_sim_split_plan cluster 4): who sees what -- vision, the high ground, reveals, stealth, on the map."""
import math

import terrain_rules
import engine.data.units as simunits
from engine.kernel import interfaces as kernel_interfaces
from engine.world.handle import CIV, inside

FIRE_SEEN = 3.0                 # a bombarder (a weapon longer than its own vision) that fired this lately is seen


class VisionPart:
    def forget_sight(self):
        """This moment's sight cleared (side_sees' per-tick cache; fight clears it each tick too): the proxy's look."""
        self.seen = {}

    def surfaces(self, b):
        """The Locomotor Surfaces of a body's NORMAL set (TEAM_INSIDE_AREA_*'s k reads their bits, D 119); a body
        without one (a building) the ground only."""
        cache = self.__dict__.setdefault('_surfaces', {})
        if b.template not in cache:
            try:
                got = simunits.resolve(b.template, self.own, simunits._surfaces())['surf']
            except (OSError, ValueError, KeyError, TypeError):
                got = None
            # an amphibious one's NORMAL set reads GROUND only (the Bullfrog): its water INFERRED from the KindOf
            cache[b.template] = (frozenset(got) if got else frozenset({'GROUND'})) | (
                {'WATER'} if 'AMPHIBIOUS' in b.kinds else set())
        return cache[b.template]

    def all_revealed(self):
        """Whether the whole map is open to the player this frame (MAP_REVEAL_ALL_PERM, or a MAP_REVEAL_ALL not lapsed)."""
        return self.reveal_all or self.frame_now() < self.reveal_all_until

    def sees(self, x, y, air=False):
        """Whether the player sees a point (a body there, airborne or not)."""
        if self.all_revealed():
            return True
        if any(math.hypot(x - rx, y - ry) <= r for rx, ry, r in [v for k, v in self.reveals.items() if type(k) is str] + self.peeking()):   # (side, name): another side's
            return True
        if any(inside(self.areas[k], x, y) for k in self.reveal_areas.values() if k in self.areas):
            return True
        return (self.infiltrators.sees(self.human, x, y, air)
                or any(b.owner == self.human and self.looks(b, x, y, air) for b in self.living()))

    def looks(self, v, x, y, air=False):
        """Whether body v sees the point: within its vision, and (the high-ground rule, 未对齐) not on ground
        HIGH_STEP above its own -- unless one of the two flies."""
        sight = v.vision or max((w['range'] for w in v.weapons), default=0.0)     # no vision of its own: its guns'
        if not sight or math.hypot(v.x - x, v.y - y) > sight:
            return False
        if not self.high or air or v.surface == 'air':
            return True
        self.used.add('high ground')
        return self.ground.z(x, y) <= self.ground.z(v.x, v.y) + float(terrain_rules.ours(v.clear_height))

    def side_sees(self, side, t):
        """Whether a side (it or a friend of it) sees body t, this tick; the player's reveals count for the player."""
        key = (side, t.serial, len(self.reveals))      # a reveal this tick is seen at once (A467: reveal, then attack)
        if key not in self.seen:
            air = t.surface == 'air'
            if t.fired_at is not None and self.t - t.fired_at <= FIRE_SEEN:
                ok = True
            elif side == self.human:
                ok = self.sees(t.x, t.y, air)
            elif side in self.revealed_to:
                ok = True
            else:
                ok = any(not self.enemy(side, v.owner) and v.owner != CIV and self.looks(v, t.x, t.y, air)
                         for v in self.living()) or any(k[0] == side and math.hypot(t.x - x, t.y - y) <= r for k, (x, y, r) in self.reveals.items() if type(k) is tuple)
            self.seen[key] = ok
        return self.seen[key]

    def on_map(self, b):
        """Within the active border (MAP_SWITCH_BORDER). Bench 2026-11-09 engine_scripts4 border: while the border is
        the west half, a Guardian pair across its edge (ours inside, theirs 60 outside) and a pair both outside hold
        their fire, a pair inside fights; the border opened, both pairs fight at once. An object off the border is
        neither a shooter nor a target (the Generals source marks it OFF_MAP); it lives on and the area conditions
        see it. Taken by its centre (INFERRED: the pairs stood well clear of the edge)."""
        if not self.border:
            return True
        rect = list(getattr(self.m.map, 'BORDERS', {}).values())
        if self.border >= len(rect):
            return True
        x0, y0, x1, y1 = rect[self.border]
        return x0 <= b.x <= x1 and y0 <= b.y <= y1

    def cloaked(self, live, mark=True):
        """ids an InvisibilityBroadcastUpdate hides, no targets (simunits.invis_broadcast, docs/engine/stealth.md 1-2); an
        enemy detector in reach shows them with INVISIBLE_DETECTED (modules/detector.py) -- unless mark=False (a query)."""
        cache, out = self.__dict__.setdefault('_invis', {}), set()
        for e in live:
            if e.template not in cache:
                cache[e.template] = simunits.invis_broadcast(e.template, self.own)
            r = cache[e.template]
            if not r or not r['needs'] <= e.status:
                continue
            for t in live:
                if (t is e and not r['self']) or t.scenery or (r['include'] and not r['include'] & t.kinds) \
                        or r['exclude'] & t.status or self.relation(e.owner, t.owner) not in r['relation']:
                    continue
                if math.hypot(t.x - e.x, t.y - e.y) <= r['range']:
                    out.add(t.serial)
        shown = {t.serial for t in live if t.serial in out and any(d.sees(t, self.relation(e.owner, t.owner))
                                                                   for e in live for d in e.find(kernel_interfaces.Detector))}
        for t in live if mark else ():      # the scan's mark: its bit of engine_status, a script's own stays apart
            if (t.serial in shown) != ('INVISIBLE_DETECTED' in t.engine_status):
                (t.engine_status.add if t.serial in shown else t.engine_status.discard)('INVISIBLE_DETECTED')
                self.world.modify(t)
        if out:
            self.used.add('stealth')
        return out - shown

    def peeking(self):
        """The MAP_REVEAL_AT_WAYPOINT reveals still open this frame, as (x, y, r)."""
        now = self.frame_now()
        self.peeks = [q for q in self.peeks if now < q[3]]
        return [q[:3] for q in self.peeks]

    def on_the_move(self, b):
        """b physically moves this frame, as the program's own clock has it (TEAM_DISCOVERED): from the frame after
        the order that set it off from standing (its locomotor's first update) until one frame after the moment
        within the tick its way ended -- the simulator moves a whole tick at the tick's first frame, so its path is
        empty up to a tick early. Bench 11-13 engine_conds sight 发现&1 (A round 232; the bench's sN is the
        simulator's s(N+2) sample, as its hot spot / kill / sight readings line up): near off at one sample after its
        180 deg turn + 70 (order 60, off 75, on 90; 13 at the order's own frame) and at two after the turn + 120 (off
        150 and 165 -- the turn 0.5 s, 1.5 s driving: its way ends at 11.0, the frame of 165 still moving)."""
        if b.path and b.dest:
            return self.frame_now() > b.set_off
        return self.t < b.stops_at + 1.0 / self.fps - 1e-9
