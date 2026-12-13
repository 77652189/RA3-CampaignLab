"""Collision timing for topple props (engine_topple, bench 2026-11-09): their footprints, the swept boxes a crusher
drives into them by and the knocker's speed. The rules, the fall and the removal are the ToppleUpdate module's
(engine/modules/topple.py, step M2).

The SDK's ToppleUpdate defaults supply the angular velocity, acceleration and bounce. The angular fall / settling
rule follows the reference ToppleUpdate.cpp under work/downloads/cnc_generals_src; RA3's observed removal includes
SlowDeath.DestructionDelay, with no script-visible DYING. DynamicsDraw.Lifetime only controls the visual debris.
"""
import math
import re

import engine.data.units as simunits
import engine.ports.templates as tport

_shapes, _motion = {}, {}


def _key(template, own):
    return template, (own or {}).get(template)


def shape(template, own=None):
    """First Geometry Shape's half sides and local offset; inherited (CS_Tree01's box is in BaseTree)."""
    key = _key(template, own)
    if key not in _shapes:
        def read(xml):
            geometry = next(tport.blocks(xml or '', 'Geometry'), None)
            if geometry is None:
                return None
            return _one(*next(tport.blocks(geometry[1], 'Shape'), ('', '')))
        _shapes[key] = simunits._chain(template, own, read) or (0.0, 0.0, 0.0, 0.0)
    return _shapes[key]


def _one(h, inner):
    def num(text, name):
        m = re.search(rf'\b{name}\s*=\s*"([\d.eE+-]+)"', text)
        return float(m[1]) if m else 0.0
    major = num(h, 'MajorRadius')
    minor = num(h, 'MinorRadius') if re.search(r'Type\s*=\s*"BOX"', h) else major
    offset = next(tport.blocks(inner, 'Offset'), ('', ''))[0]
    return major, minor, num(offset, 'x'), num(offset, 'y')


def shapes(template, own=None):
    """How many Shapes its Geometry has and the 2D circle round them all off its centre (each box's far corner, its
    offset added; a circle as its box); inherited as shape(). (0, 0.0): none."""
    key = ('n',) + _key(template, own)
    if key not in _shapes:
        def read(xml):
            geometry = next(tport.blocks(xml or '', 'Geometry'), None)
            if geometry is None:
                return None
            all_ = [_one(*s) for s in tport.blocks(geometry[1], 'Shape')]
            return len(all_), max((math.hypot(abs(x) + a, abs(y) + b) for a, b, x, y in all_), default=0.0)
        _shapes[key] = simunits._chain(template, own, read) or (0, 0.0)
    return _shapes[key]


def crosses(b, o, start, end, own):
    """Swept oriented boxes: whether this straight movement touches a prop, including both footprints and offsets."""
    def box(body, angle):
        a, c, x, y = shape(body.template, own)
        co, si = math.cos(angle), math.sin(angle)
        return a, c, (co, si), (-si, co), (co * x - si * y, si * x + co * y)
    dx, dy = end[0] - start[0], end[1] - start[1]
    px, py, s2 = o.x - start[0], o.y - start[1], dx * dx + dy * dy
    t = max(0.0, min(1.0, (px * dx + py * dy) / s2)) if s2 else 0.0
    reach = sum(math.hypot(a, c) + math.hypot(x, y) for a, c, x, y in (shape(b.template, own), shape(o.template, own)))
    if math.hypot(px - t * dx, py - t * dy) > reach + 1.0:     # the bounding circles miss, so do the boxes (speed)
        return False
    a, c, u, v, off = box(b, math.atan2(dy, dx) if dx or dy else b.angle)
    oa, oc, ou, ov, oo = box(o, o.angle)
    rx, ry = start[0] + off[0] - o.x - oo[0], start[1] + off[1] - o.y - oo[1]
    lo, hi = 0.0, 1.0
    for nx, ny in (u, v, ou, ov):
        extent = sum(h * abs(nx * ax + ny * ay) for h, (ax, ay) in ((a, u), (c, v), (oa, ou), (oc, ov)))
        distance, travel = nx * rx + ny * ry, nx * dx + ny * dy
        if abs(travel) < 1e-9:
            if abs(distance) > extent:
                return False
        else:
            t0, t1 = sorted(((-extent - distance) / travel, (extent - distance) / travel))
            lo, hi = max(lo, t0), min(hi, t1)
            if lo > hi:
                return False
    return True


def motion(template, own=None):
    """NORMAL speed (including CampaignOverrides) and acceleration seconds for frame-resolved prop collisions."""
    key = _key(template, own)
    if key not in _motion:
        def read(xml):
            for h, _ in tport.blocks(xml or '', 'LocomotorSet'):
                if tport.attr(h, 'Condition', 'NORMAL') == 'NORMAL' and tport.attr(h, 'Speed') is not None:
                    return float(tport.attr(h, 'Speed')), tport.attr(h, 'Locomotor')
            return None
        speed, locomotor = simunits._chain(template, own, read) or (None, None)
        text = open(simunits.LOCOMOTORS, encoding='utf-8').read()
        h = next((h for h, _ in tport.blocks(text, 'LocomotorTemplate') if tport.attr(h, 'id') == locomotor), '')
        _motion[key] = speed, tport.secs(tport.attr(h, 'AccelerationSeconds'))
    return _motion[key]
