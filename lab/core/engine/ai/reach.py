"""Can the skirmish AI's units get there (B 12-07, work/re/sim_split/center_split_plan.md 二 step 3): the
tactics' reach hook, the walls in the way, and the transports' carry / board / unload / riding hooks."""
import math

import engine.objects.path as simpath


def _way(g, b, partner):           # b's way, a partner's or'd in (b/b1121_transports.md: a rider's mask | its carrier's)
    a = g.walks(b)
    c = a if partner is None else g.walks(partner.body)
    return a if a == c else 'ground' if {a, c} <= {'ground', 'foot'} else 'both'


def _walks(b):                      # a unit that can walk: speed, not IMMOBILE (UseTransports' riders, review ww #2)
    return b.speed > 0 and 'IMMOBILE' not in b.status


class Reach:
    """Brain's part (a mixin, methods as they were in core.py): can its units get there."""
    def reach(self, ai, u, point, check, partner=None):
        """TacticsBlock's reach hook (PathfindingCheckType, work/re d62_b_fields.md 1): aircraft always; else
        QuickDoesPathExist = the grid its moves route on (Ground.walks: infantry 'foot') joins it to the point (its
        nearest open cell, Ground.snap); QuickDoesAttackPathExist = to some open spot within its longest weapon's
        range of the point (INFERRED: sixteen bearings at half and nine tenths of the range stand for the engine's
        search). Both on a grid without its enemies' wall pieces: bench aifbw2 (A518) teamed a hammer squad walled
        out of its target and sent it at the wall (INFERRED: the quick check takes a destructible blocker as a way);
        its units' own moves still route round them. A partner (a carrier the recruit pairs u with) ors its way in."""
        b = u.body
        if b.surface == 'air' or not b.alive or partner is not None and partner.body.surface == 'air':
            return True
        g, routes, walls = self._routes(b, point, partner)
        if routes != (False, False):
            return True
        if check != 'QuickDoesAttackPathExist':
            return False
        here, way, drop = (b.x, b.y), _way(g, b, partner), frozenset(s for _, s in walls)
        r = max((w['range'] for w in b.weapons if w.get('range')), default=0.0)
        for f in (0.5, 0.9):
            for k in range(16):
                a = 2 * math.pi * k / 16
                q = (point[0] + f * r * math.cos(a), point[1] + f * r * math.sin(a))
                if g.open(way, *q) and g.can_route(way, here, q, drop):
                    return True
        return False

    def _routes(self, b, point, partner=None):
        """(the ground, (b routes to the point, it does through its enemies' walls: None when the first does), the
        enemies' living wall pieces with their routing shapes). Kept while the world stands still (Look.still)."""
        g, memo = self.world.ground, self.still()
        here, way = (b.x, b.y), _way(g, b, partner)
        key = ('routes', way, here, point)
        if key in memo:
            return memo[key]
        if g.can_route(way, here, point):
            memo[key] = got = g, (True, None), []
            return got
        if 'walls' not in memo:
            foes = self.foes()
            memo['walls'] = [(w, s) for w in self.living() if 'WALL_PIECE' in w.kinds and w.owner in foes
                             for s in (simpath.routing_shape(w, None, False),) if s]
        walls = memo['walls']
        memo[key] = got = g, (False, bool(walls) and g.can_route(way, here, point, frozenset(s for _, s in walls))), walls
        return got

    def blocker(self, ai, u, point):
        """TacticsBlock's state-9 hook (A518): None when u has a way to the point or the enemies' walls are not what
        shuts it; else the wall piece nearest u within its radius + 20 of the line u -> point (INFERRED: which
        blocker the engine hands back is not read)."""
        b = u.body
        if b.surface == 'air' or not b.alive:
            return None
        _, routes, walls = self._routes(b, point)
        if routes != (False, True):
            return None
        here = (b.x, b.y)
        dx, dy = point[0] - b.x, point[1] - b.y
        n2 = dx * dx + dy * dy or 1.0

        def off(w):                 # w's distance from the segment here -> point
            k = min(max(((w.x - b.x) * dx + (w.y - b.y) * dy) / n2, 0.0), 1.0)
            return math.dist((w.x, w.y), (b.x + k * dx, b.y + k * dy))
        w = min((w for w, _ in walls if off(w) <= w.radius + 20), key=lambda w: math.dist((w.x, w.y), here), default=None)
        return None if w is None else self.fighters([w])[0]

    def carry(self, ai, t, u):
        """TeamMaker's carry hook: t's free slots if its TransportContain's PassengerFilter takes u, else 0
        (INFERRED: one slot a passenger, the relation not asked; the engine's own test is not read)."""
        return self.observe.room(t.body, u.body)

    def board(self, ai, u, t):
        """TacticsBlock's boarding order (UseTransports): u walks into the carrier t as into a house; one that cannot
        walk is not sent -- the engine's can-enter test before it sends a rider again (INFERRED, review ww #2)."""
        return _walks(u.body) and self.give('enter', u.body, target=t.body, args=(('via', 'garrison'),))[0]

    def unload(self, ai, t, at):
        """TacticsBlock's unload (UseTransports, INFERRED): the carrier t lets every rider out where it is; an aircraft
        only at the target (bench aitranst1: the Twinblade keeps its four in while it shoots the plant)."""
        return (at or 'AIRCRAFT' not in t.body.kinds) and self.give('exit', t.body)[0]

    def riding(self, ai, u, t=None):
        """TacticsBlock: 'in' when u is inside t (None: any), 'going' when sent into it and walking there (one standing
        is idle: the engine asks again whether it can get in, b1122_boarding), else None."""
        o, b = self.observe, u.body
        for state, g in (('in', o.inside(b)), ('going', o.heading(b) if _walks(b) and b.path else None)):
            if g is not None and (t is None or g is t.body):
                return state
        return None

    def reach_target(self, ai, u, target, check, partner=None):
        """TeamMaker's reach hook: reach() to the target id's point (a thing in view or a Waypoint target's point);
        a target not found is not judged (True)."""
        p = self.targets.points.get(target)
        if p is not None and hasattr(p, 'x'):       # an Expansion candidate's point is a Thing (aiexpse)
            p = (p.x, p.y)
        if p is None:
            t = next((t for t in self.view.things if t.id == target), None)
            p = None if t is None else (t.x, t.y)
        return True if p is None else self.reach(ai, u, (float(p[0]), float(p[1])), check, partner)
