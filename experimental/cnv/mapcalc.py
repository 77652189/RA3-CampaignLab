r"""What a map lets units do, worked out off any .map, committed or not (ADR 0047; needs and acceptance:
docs/engine/sdk-surface.md 5). Slice 1, route: can a unit (or a group) get from one point to another?

  python -X utf8 experimental/cnv/mapcalc.py route <map> <unit> <from> <to> [--count N] [--owner Player_1]

<map>: a .map path, a retail map's name, or a level / maps module (a1 -> its plan's map). <unit>: a template, or a
plan's unit name (维和步兵: glossary). <from> / <to>: a named point of the map (waypoint, named object) or x,y.
Prints JSON. Every place in it is {x, y, cell: [row, col] of the 20 routing grid, near: the nearest named point, off}.
"""
import argparse
import contextlib
import json
import math
import os
import sys
import tempfile

import numpy as np

import sim  # noqa: I001  (first: it puts experimental/cnv and campaign on the path)
import retail
import terrain_rules
from engine.ports.observe import Observe
from simsmall import order

BLOCK = 40.0            # engine/objects/path.BLOCK: an infantry block's files stand 40 apart


def map_file(src):
    """The .map `src` names: a path as it is; a level or a maps module -> its game file, else the map package.preview
    writes for it (a temporary .map); anything else is left to the reader (a retail map's name)."""
    if os.path.exists(src):
        return src
    import simsmall
    try:
        mod = simsmall.level_map(src)
    except (ModuleNotFoundError, KeyError):
        return src
    game = getattr(getattr(mod, 'MAP', None), 'game_file', None)
    if game is not None:
        return str(game)
    import package
    import plan
    out = os.path.join(tempfile.gettempdir(), 'mapcalc', mod.__name__.split('.')[-1] + '.map')
    with contextlib.redirect_stdout(sys.stderr):        # its counts: the command line's stdout is the JSON
        return package.preview(plan.Compiler.map_mission(mod, 'T'), out=out)


def open_world(src):
    """A Sim of the map, nothing run, no model: the one place that reads a map. The reading is retail.RetailMission's
    (maprender.load, retail.Terrain); D's S5 `load(src)` / `terrain(m)` (work/re/d_mapbase_plan.md 3) take their place
    there, and here at most the call below changes."""
    return sim.Sim(retail.RetailMission(map_file(src)), model=False)


def _template(unit):
    """A template as it is; a plan's unit name (glossary), a shared one (工程师) the first faction's."""
    import glossary
    for faction in ('盟军', '苏联', '帝国'):
        with contextlib.suppress(AssertionError):
            return glossary.template(unit, faction)


class Places:
    """A map's places as the JSON gives them: the routing grid's cells, the nearest named point."""

    def __init__(self, s):
        obs = Observe(s)
        _, _, _, (self.x0, self.y0), self.step = obs.ground_map()
        m = obs.mission()
        self.named = dict(m.waypoints)
        self.named.update({o.name: (o.x, o.y) for o in m.map.OBJECTS if o.name})

    def cell(self, p):
        return int(round((p[1] - self.y0) / self.step)), int(round((p[0] - self.x0) / self.step))

    def xy(self, c):
        return c[1] * self.step + self.x0, c[0] * self.step + self.y0

    def at(self, p):
        name, q = min(self.named.items(), key=lambda kv: math.dist(kv[1], p), default=('', p))
        return {'x': round(float(p[0]), 1), 'y': round(float(p[1]), 1), 'cell': list(self.cell(p)), 'near': name,
                'off': round(math.dist(q, p))}


def _decks(s, places, shape):
    """The routing cells under the map's bridge decks (its OBJECTS' flag 16 / 32 pairs, BRIDGE_DECK wide): what the
    game lays over the water, whatever the routing grid made of it."""
    objs = list(Observe(s).mission().map.OBJECTS)
    rows, cols = np.mgrid[0:shape[0], 0:shape[1]]
    x, y = places.xy((rows, cols))
    out = np.zeros(shape, bool)
    for o, q in zip(objs, objs[1:]):
        if o.flags == terrain_rules.BRIDGE_START and q.flags == terrain_rules.BRIDGE_END:
            dx, dy = q.x - o.x, q.y - o.y
            n = max(math.hypot(dx, dy), 1e-6)
            u = ((x - o.x) * dx + (y - o.y) * dy) / n
            v = (-(x - o.x) * dy + (y - o.y) * dx) / n
            out |= (u >= 0) & (u <= n) & (abs(v) <= terrain_rules.BRIDGE_DECK / 2)
    return out


def _nearest_open(cells, c):
    from scipy.ndimage import distance_transform_edt
    _, (jj, ii) = distance_transform_edt(~cells, return_indices=True)
    c = (min(max(c[0], 0), cells.shape[0] - 1), min(max(c[1], 0), cells.shape[1] - 1))
    return int(jj[c]), int(ii[c])


def _stuck(s, places, cells, start, end, reached):
    """The first place the way is cut and why: ('桥面没接上', where) when the cells under the map's bridge decks would
    join the two ends -- the first of them, along that way, the routing grid does not have; else ('没有路', the point
    the unit's own way ends nearest `end`)."""
    from skimage import graph
    decks = _decks(s, places, cells.shape)
    over = cells | decks
    a, z = _nearest_open(over, places.cell(start)), _nearest_open(over, places.cell(end))
    cost, _ = (m := graph.MCP_Geometric(np.where(over, 1.0, np.inf))).find_costs([a])
    gap = next((c for c in m.traceback(z) if not cells[c]), None) if decks.any() and np.isfinite(cost[z]) else None
    return ('没有路', reached) if gap is None else ('桥面没接上', places.xy(gap))


def _narrowest(cells, places, way):
    """(width, where) of the narrowest open stretch along `way`: the open cells across it (twice the cells to the
    nearest shut one, less the middle one counted twice)."""
    from scipy.ndimage import distance_transform_edt
    clear = (distance_transform_edt(cells) - 0.5) * 2 * places.step
    pts = [tuple(p + (q - p) * f) for p, q in zip(np.array(way), np.array(way[1:]))
           for f in np.linspace(0, 1, int(math.dist(p, q) * 2 // places.step) + 2)]
    return min(((float(clear[c]), p) for p in pts if (c := places.cell(p)) and 0 <= c[0] < cells.shape[0]
                and 0 <= c[1] < cells.shape[1]), default=(math.inf, way[0]))


def route(src, unit, start, end, count=1, owner='Player_1'):
    """Can `count` of `unit` sent from `start` to `end` as one group get there? The three asks apart:
      way        the way there (the group's first unit, the simulator's own move): ok, length, seconds (length /
                 the unit's speed: no turning or speeding up), the way's points; not ok: stuck = the first place it
                 is cut and why (没有路 / 桥面没接上)
      stand      every unit's spot of the group at `end` (the move order's own) open and reached: ok, how many of
                 `count`; not ok: the first that is not, 站不下
      formation  the narrowest stretch along the way against the group's front (an infantry block's files x 40, a
                 vehicle's footprint): ok, width, need; not ok: where, 队形宽度过不去. INFERRED: the game routes each
                 unit through any gap (engine/objects/path.RouteGrid), so a narrow way strings the group out, it
                 does not stop it.
    `src` a map (open_world's) or a Sim of one; `start` / `end` a named point or (x, y). Ground units only."""
    s = src if isinstance(src, sim.Sim) else open_world(src)
    obs, places = Observe(s), Places(s)
    start, end = (obs.point(p) if isinstance(p, str) else tuple(p) for p in (start, end))
    names = [f'calc{k}' for k in range(count)]
    for n in names:
        s.add(n, _template(unit), owner, *start)
    units = [obs.thing(n) for n in names]
    lead = units[0]
    if (cells := obs.open_cells(lead)) is None:
        raise ValueError(f'{lead.template}: an aircraft flies straight')
    ways = []
    for who in (names[:1], names):          # the way: the first unit sent alone; the spots: the group sent as one
        ok, why = order(s, 'move', who, pos=end)
        if not ok:
            raise ValueError(why)
        ways.append([start] + list(obs.state(lead)['path'] or []))
    way = ways[0]
    length = sum(math.dist(p, q) for p, q in zip(way, way[1:]))
    out = {'map': getattr(obs.mission(), 'name', ''), 'unit': lead.template, 'count': count,
           'from': places.at(start), 'to': places.at(end)}
    if math.dist(way[-1], end) <= 2 * places.step:
        out['way'] = {'ok': True, 'length': round(length), 'seconds': round(length / lead.speed, 1),
                      'points': [places.at(p) for p in way]}
    else:
        why, at = _stuck(s, places, cells, start, end, way[-1])
        out['way'] = {'ok': False, 'stuck': {'why': why, **places.at(at)}, 'reached': places.at(way[-1])}
    bad = []
    for u in units:
        st = obs.state(u)
        dest, ends = tuple(st['dest'] or end), (list(st['path'] or []) or [start])[-1]
        j, i = places.cell(dest)
        inside = 0 <= j < cells.shape[0] and 0 <= i < cells.shape[1] and cells[j, i]
        if not inside or math.dist(ends, dest) > places.step:
            bad.append(places.at(dest))
    out['stand'] = {'ok': not bad, 'standing': count - len(bad)}
    if bad:
        out['stand']['stuck'] = {'why': '站不下', **bad[0]}
    infantry = 'INFANTRY' in lead.kinds and count >= 2
    from engine.objects.path import footprint
    need = math.ceil(math.sqrt(count) - 1e-9) * BLOCK if infantry else footprint(lead.radius, places.step) * places.step
    width, at = _narrowest(cells, places, way)
    out['formation'] = {'ok': width >= need, 'width': round(width) if math.isfinite(width) else None, 'need': need}
    if width < need:
        out['formation']['stuck'] = {'why': '队形宽度过不去', **places.at(at)}
    return out


def _point(text):
    try:
        x, y = (float(v) for v in text.split(','))
        return x, y
    except ValueError:
        return text


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    sub = ap.add_subparsers(dest='verb', required=True)
    r = sub.add_parser('route', help='can a unit / group get from one point to another')
    r.add_argument('map')
    r.add_argument('unit')
    r.add_argument('start', type=_point)
    r.add_argument('end', type=_point)
    r.add_argument('--count', type=int, default=1)
    r.add_argument('--owner', default='Player_1')
    a = ap.parse_args(argv)
    json.dump(route(a.map, a.unit, a.start, a.end, a.count, a.owner), sys.stdout, ensure_ascii=False, indent=1)
    print()


if __name__ == '__main__':
    main()
