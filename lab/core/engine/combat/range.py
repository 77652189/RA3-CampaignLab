"""L3 weapon reach (ADR 0029, docs/engine/sim-layers.md: targeting and aiming are combat's): how far a weapon reaches
and whether it reaches a target, as pure rules of the weapon and the two bodies -- no world, no state. Generals keeps
them on the Weapon (Weapon::isWithinAttackRange); here they are module functions, read by the host (Sim.reach_of /
Sim.in_range are these) and by the skirmish AI directly (R3 13f-2b: not through the host's loan)."""
import math

import engine.objects.topple as simtopple
from engine.objects.modifier import UNDERSIZE


def reach_of(w):
    """R8: how far weapon w reaches edge to edge: (AttackRange - UNDERSIZE) x the range multiplier (D162 read);
    the minimum range, the height bonus and UseCenterForRangeCheck are not modelled."""
    return max(w['range'] - w.get('undersize', UNDERSIZE), 0.0)


def in_range(a, t, w, d=None):
    """R8: a weapon reaches when the 2D gap between the two bounding circles is within its range (Generals
    Weapon::isWithinAttackRange, FROM_BOUNDINGSPHERE_2D: the centre distance less both radii); `d` the centre
    distance when known. Bench 2026-11-07 engine_acquire: a Guardian (150, radius 23.3) fires at one 180 off.
    An immobile shooter reaches a structure at its centre (A382 checks/engine_a1coil a / d: the tesla coil, 350,
    circle 14.1, fires at a power plant 355 off, not 370 -- the plant's circle 42.4 counts for 11 at most; INFERRED
    for other immobile shooters and structures, mobile ones keep both circles)."""
    if 'STRUCTURE' in t.kinds and 'IMMOBILE' in a.kinds:
        return (math.hypot(t.x - a.x, t.y - a.y) if d is None else d) - a.radius <= reach_of(w)
    if w.get('attach'):     # engine_a1gate h: Tanya's C4 (AttachNugget) on BOX structures by s6.47 (INFERRED: circles)
        return (math.hypot(t.x - a.x, t.y - a.y) if d is None else d) - a.radius - t.radius <= reach_of(w)
    return gap(a, t, a.x, a.y, d) <= reach_of(w)


def _compound(t, out=False):
    """A structure whose Geometry has more than one Shape: the circle round them all, else None; not for `out`, a
    passenger's reach out of it (its box still: engine_pkgar pkf). A572 H24 (engine_pkstop s, engine_pkplant p):
    peacekeepers / Javelins stop off AM_Apartments_01's 60.4 (body and roof stacked), an Allied power plant's 54.1, a
    Kremlin dome's 60.2, ST_Theater_02's 135.5 / CCHouse03's 140 (boxes side by side); off OD_Warehouse01's one box.
    INFERRED: 2D, about the centre."""
    if out or 'STRUCTURE' not in t.kinds:
        return None
    n, bound = simtopple.shapes(t.template)
    return bound if n > 1 else None


def _box(t, out=False, a=None):
    """A structure's BOX half sides (along its angle, across), or None (a circle: not a structure, not a box,
    _compound, or -- but `out` -- `a` no infantry: A572 engine_pktank t, Hammers stop off OD_Warehouse01's 109.8
    circle where infantry stop off its box)."""
    if 'STRUCTURE' not in t.kinds or _compound(t, out) or not out and a is not None and 'INFANTRY' not in a.kinds:
        return None
    major, minor, _, _ = simtopple.shape(t.template)
    return (major, minor) if major and minor and abs(math.hypot(major, minor) - t.radius) < 1e-3 else None


def gap(a, t, x, y, d=None, out=False):
    """The 2D gap from a standing at (x, y) to t: a BOX structure's box (A486 engine_a1stop stp: a Molotov thrower stops
    255 / 295 off a warehouse's centre on its 55 / 95 sides, a Javelin 232 -- the box, not its 109.8 circle; INFERRED:
    the shape's offset), else t's bounding circle; less a's circle. `out`: as _box."""
    box = _box(t, out, a)
    if box is None:
        return (math.hypot(t.x - x, t.y - y) if d is None else d) - a.radius - (_compound(t, out) or t.radius)
    c, s =math.cos(t.angle), math.sin(t.angle)
    lx, ly = (x - t.x) * c + (y - t.y) * s, (y - t.y) * c - (x - t.x) * s
    return math.hypot(max(abs(lx) - box[0], 0.0), max(abs(ly) - box[1], 0.0)) - a.radius


def from_house(h, a, t, r):
    """Whether a passenger `a` of structure h reaches t within reach r: by the gap from h's box (from h's centre to a
    BOX target), not from its seat (A487 engine_a1pick pri: the seat nearest a man outside shot him, the bench's
    garrison never did; a1:hold keeps P1 as on the bench). INFERRED: box to box from h's centre."""
    if _box(t) is None:
        return gap(t, h, t.x, t.y, out=True) <= r
    return gap(a, t, h.x, h.y) <= r


def centre_reach(a, t, r):
    """How far from t's centre, on the line from it to a, a stands `r` off t (gap): a circle's r + both radii."""
    if _box(t, a=a) is None:
        return r + a.radius + (_compound(t) or t.radius)
    d = math.hypot(a.x - t.x, a.y - t.y) or 1.0
    ux, uy, lo, hi = (a.x - t.x) / d, (a.y - t.y) / d, 0.0, r + a.radius + t.radius
    for _ in range(30):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if gap(a, t, t.x + ux * mid, t.y + uy * mid) < r else (lo, mid)
    return hi


def takes(w, t):
    """Sim.can_hit's anti mask test (its armour test aside): aircraft need ANTI_AIRBORNE, buildings ANTI_STRUCTURE
    or ground, the rest ground or water -- or RA3's ANTI_VEHICLE / ANTI_INFANTRY for a vehicle / infantry off the
    air (bench B 11-24 ailock2: the Rocket Angel's lockdown gun, ANTI_VEHICLE ANTI_INFANTRY alone, locks a Bullfrog;
    the infantry bit INFERRED). No RequiredAntiMask: the SDK's default, not the air."""
    anti = w['anti'] or ('ANTI_GROUND', 'ANTI_WATER', 'ANTI_STRUCTURE')
    if t.surface == 'air':
        return any(a.startswith('ANTI_AIRBORNE') for a in anti)
    if 'STRUCTURE' in t.kinds:
        return 'ANTI_STRUCTURE' in anti or 'ANTI_GROUND' in anti
    return bool({'ANTI_GROUND', 'ANTI_WATER'} & set(anti)) or any(
        f'ANTI_{k}' in anti and k in t.kinds for k in ('VEHICLE', 'INFANTRY'))


def hits(weapons):
    """The domains a body's weapons hit (ai.targets.Thing.hits) from the simulator's anti masks (R3 13f-2d:
    moved from simproxy; read by the proxy player and the skirmish AI). A weapon that writes no RequiredAntiMask has
    the SDK's default, ANTI_GROUND ANTI_WATER ANTI_STRUCTURE (AssetTypeWeaponTemplate.xsd)."""
    out = set()
    for w in weapons:
        anti = w.get('anti') or ('ANTI_GROUND', 'ANTI_WATER')
        for a in anti:
            if a.startswith('ANTI_AIRBORNE'):
                out.add('air')
            elif a == 'ANTI_WATER':
                out.add('water')
            elif a in ('ANTI_GROUND', 'ANTI_STRUCTURE'):
                out.add('ground')
    return frozenset(out)
