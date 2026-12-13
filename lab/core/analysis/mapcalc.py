r"""What a map lets units do, worked out off any .map, committed or not (ADR 0047; needs and acceptance:
docs/engine/sdk-surface.md 5). route: can a unit (or a group) get from one point to another? arrive: when does a
force sent there get there, and first fire? battle: a fight cut out on the map -- losses, how long, a building held?

  python -X utf8 lab/core/analysis/mapcalc.py route <map> <unit> <from> <to> [--count N] [--owner Player_1]
  python -X utf8 lab/core/analysis/mapcalc.py arrive <map> <from> <move|attack_move|attack> <to> --unit 灰熊坦克:3
      [--unit ...] [--foe 动员兵:5@<point> ...] [--max-s 180] [--owner Player_1]
  python -X utf8 lab/core/analysis/mapcalc.py battle <map> --ours 维和步兵:6@<point>/attack/<building> [--ours ...]
      --theirs 动员兵:5@<building> [--theirs ...] [--hold <building>] [--max-s 180] [--owner Player_1]
      (a row's toggle first: 维和步兵:6@<point>/toggle:Command_ToggleRiotShieldSpecialPower/enter/<building>)
  python -X utf8 lab/core/analysis/mapcalc.py names <map>       (the named things and waypoints the others take)

<map>: a .map path, a retail map's name, or a level / maps module (a1 -> its plan's map). <unit>: a template, or a
plan's unit name (维和步兵: glossary). <from> / <to>: a named point of the map (waypoint, named object), name,dx,dy (off it),
or x,y; attack's <to> an object's name (the foes are foe0, foe1, ... in --foe order). Prints JSON. Every place in it is {x, y, cell: [row, col] of the 20 routing grid, near: the nearest named point, off}.
"""
import argparse
import contextlib
import json
import math
import os
import sys
import tempfile

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # run as a script: lab/core on the path
from simhost import sim  # noqa: I001,E402  (first: it puts lab/core and campaign on the path)
from simhost import retail
import terrain_rules
from engine.ports.observe import Observe
from engine.ports.command import Command
from simhost.simsmall import order

BLOCK = 40.0            # engine/objects/path.BLOCK: an infantry block's files stand 40 apart
FOE = 'CalcFoe'         # the side open_world makes the human's enemy: arrive's foes
KINDS = {'走': 'move', '攻击移动': 'attack_move', '攻击': 'attack'}


def map_file(src):
    """The .map `src` names: a path as it is; a level or a maps module -> its game file, else the map package.preview
    writes for it (a temporary .map); anything else is left to the reader (a retail map's name)."""
    if os.path.exists(src):
        return src
    from simhost import simsmall
    try:
        mod = simsmall.level_map(src)
    except (ModuleNotFoundError, KeyError):
        return src
    game = getattr(getattr(mod, 'MAP', None), 'game_file', None)
    if game is not None:
        return str(game)
    from modkit import package
    from plans import plan
    out = os.path.join(tempfile.gettempdir(), 'mapcalc', mod.__name__.split('.')[-1] + '.map')
    with contextlib.redirect_stdout(sys.stderr):        # its counts: the command line's stdout is the JSON
        return package.preview(plan.Compiler.map_mission(mod, 'T'), out=out)


def open_world(src):
    """A Sim of the map, nothing run, no model: the one place that reads a map. The reading is retail.RetailMission's
    (mapscript.load, mapterrain.terrain: the map reader's two entrances, docs/engine/sdk-surface.md 5). The human and FOE take each other as enemies (a draft map
    names no enemy side)."""
    m = retail.RetailMission(map_file(src))
    for pair in ((m.map.PLAYERS['p1'], FOE), (FOE, m.map.PLAYERS['p1'])):
        m.relations.setdefault(pair, 'Enemy')
    return sim.Sim(m, model=False)


def _template(unit):
    """A template as it is; a plan's unit name (glossary), a shared one (工程师) the first faction's."""
    from plans import glossary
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


def _put(s, rows, owner, prefix):
    """Put down `rows` ([(unit, count, (x, y))]) for `owner`: their names, prefix0, prefix1, ..."""
    names = []
    for unit, count, at in rows:
        for _ in range(count):
            names.append(f'{prefix}{len(names)}')
            s.add(names[-1], _template(unit), owner, *at)
    return names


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
    start, end = _xy(obs, start), _xy(obs, end)
    names = _put(s, [(unit, count, start)], owner, 'calc')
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


def _shots(obs):
    """This tick's shots, aimed and volleys, at a thing: [(shooter, target)]."""
    return [(by, at) for at, _, by in [*obs.firing(), *obs.volleys()] if obs.is_thing(by) and obs.is_thing(at)]


def arrive(src, force, start, kind, to, foes=(), owner='Player_1', max_s=180.0):
    """Send `force` ([(unit, count)], put down at `start`) on one order -- move / attack_move to a point, attack an
    object -- and run until all of it is there (and, with `foes`, has fired), it is all dead, or `max_s` seconds:
      first, half  the first unit there, and the one that makes more than half: t (seconds from the order), who,
                   unit, where. There = a move's own spot (the group order gives each unit one) within two routing
                   cells; attack's: firing at its target. None: not in the run
      fire         the force's first shot (aimed or a volley): t, who, unit, where, target and where that stood
      fired_on     the first shot at the force, the same fields
      arrived, alive, seconds: how many got there, are alive, how long it ran
    `foes` [(unit, count, point)] go down for FOE (foe0, foe1, ...) and do what they do unordered. `src` a map
    (open_world's) or a Sim of one; points named or (x, y)."""
    s = src if isinstance(src, sim.Sim) else open_world(src)
    obs, places = Observe(s), Places(s)
    kind = KINDS.get(kind, kind)
    start, goal = _xy(obs, start), to if kind == 'attack' else _xy(obs, to)
    _put(s, [(u, c, _xy(obs, p)) for u, c, p in foes], FOE, 'foe')
    names = _put(s, [(u, c, start) for u, c in force], owner, 'calc')
    ok, why = order(s, kind, names, target=to) if kind == 'attack' else order(s, kind, names, pos=goal)
    if not ok:
        raise ValueError(why)
    things = {n: obs.thing(n) for n in names}
    spots = {} if kind == 'attack' else {n: tuple(obs.state(u)['dest'] or goal) for n, u in things.items()}
    t0, there, out = obs.t, {}, {'fire': None, 'fired_on': None}

    def shot(by, at):
        return {'t': round(obs.t - t0, 2), 'who': by.name, 'unit': by.template, **places.at((by.x, by.y)),
                'target': at.name, 'target_at': places.at((at.x, at.y))}
    while obs.t - t0 < max_s - 1e-9 and obs.ending() is None:
        s.advance(1)
        for by, at in _shots(obs):
            if out['fire'] is None and by.name in things:
                out['fire'] = shot(by, at)
            if out['fired_on'] is None and at.name in things:
                out['fired_on'] = shot(by, at)
            if by.name in things and at.name == goal:
                there.setdefault(by.name, (obs.t, (by.x, by.y)))
        for n, p in spots.items():
            if n not in there and (u := things[n]).alive and math.dist((u.x, u.y), p) <= 2 * places.step:
                there[n] = (obs.t, (u.x, u.y))
        alive = [n for n, u in things.items() if u.alive]
        if not alive or all(n in there for n in alive) and (out['fire'] or not foes):
            break
    firsts = sorted(there.items(), key=lambda kv: kv[1][0])

    def nth(k):
        if len(firsts) < k:
            return None
        n, (t, p) = firsts[k - 1]
        return {'t': round(t - t0, 2), 'who': n, 'unit': things[n].template, **places.at(p)}
    return {'map': getattr(obs.mission(), 'name', ''), 'kind': kind, 'force': [list(f) for f in force],
            'from': places.at(start), 'to': goal if kind == 'attack' else places.at(goal), 'first': nth(1),
            'half': nth(len(names) // 2 + 1), **out, 'arrived': len(there),
            'alive': sum(u.alive for u in things.values()), 'seconds': round(obs.t - t0, 2)}


def battle(src, ours, theirs, hold='', owner='Player_1', max_s=180.0):
    """A fight cut out on the map as it stands: `ours` (for `owner`) and `theirs` (for FOE) are rows (unit, count,
    at[, 'toggle:<button>' ...][, kind, to]); `at` a point, or a building's name: the row goes in it (an enter order,
    run up to 30 s before the fight); a toggle button is pressed at the start (the peacekeeper's riot shield,
    Command_ToggleRiotShieldSpecialPower: on that frame), then kind / to: the order given (move / attack_move / attack
    / enter ... as arrive's), none: they do what they do unordered. Runs until a side is all dead or `max_s`:
      first_shot   seconds from the start; seconds: how long it ran; fight: from the first shot to the end
      ours, theirs {unit: [lost, of]}, and left: how many are alive
      hold         `hold` (a building's name): held_by / inside at the start and the end, lost (whoever held it at the
                   start no longer does), alive, regarrison (one of `owner`'s infantry may be sent into it now)"""
    s = src if isinstance(src, sim.Sim) else open_world(src)
    obs, places = Observe(s), Places(s)
    sides, orders, setup = {}, [], []
    for side, rows, who in (('ours', ours, owner), ('theirs', theirs, FOE)):
        sides[side] = []
        for k, (unit, count, at, *act) in enumerate(rows):
            if isinstance(at, str) and (b := obs.thing(at)) is not None:
                specimen = obs.specimen(f'{side}{k}_probe', _template(unit), who)
                p = places.xy(_nearest_open(obs.open_cells(specimen), places.cell((b.x, b.y))))
                names = _put(s, [(unit, count, p)], who, f'{side}{k}_')
                setup.append((names, b))
            else:
                names = _put(s, [(unit, count, _xy(obs, at))], who, f'{side}{k}_')
            sides[side] += names
            if act:
                orders.append((names, *act))
    for names, b in setup:
        order(s, 'enter', names, target=b.name)
    hall = obs.thing(hold) if hold else None
    things = {n: obs.thing(n) for side in sides.values() for n in side}
    end = obs.t + 30
    while setup and obs.t < end and any(obs.boarding(things[n]) and things[n].name not in obs.contents(b)
                                        for names, b in setup for n in names):
        s.advance(1)
    for names, *act in orders:
        for press in [a for a in act if str(a).startswith('toggle:')]:     # a toggle button first: a shield up
            ok, why = s.commands.do(Command('toggle', 'test', units=tuple(names), args=(('button', press[7:]),)))
            if not ok:
                raise ValueError(f'{press}: {why}')
        if not (act := [a for a in act if not str(a).startswith('toggle:')]):
            continue
        kind, *to = act
        kind = KINDS.get(kind, kind)
        ok, why = order(s, kind, names, target=to[0]) if kind in ('attack', 'enter') else \
            order(s, kind, names, pos=_xy(obs, to[0]) if to else None)
        if not ok:
            raise ValueError(why)
    keep = (hall.owner, len(obs.contents(hall))) if hall else None
    t0, first = obs.t, None
    while obs.t - t0 < max_s - 1e-9 and obs.ending() is None and all(
            any(things[n].alive for n in side) for side in sides.values()):
        s.advance(1)
        if first is None and _shots(obs):
            first = obs.t
    out = {'map': getattr(obs.mission(), 'name', ''), 'first_shot': first and round(first - t0, 2),
           'seconds': round(obs.t - t0, 2), 'fight': first and round(obs.t - first, 2)}
    for side, names in sides.items():
        count = {}
        for n in names:
            lost = count.setdefault(things[n].template, [0, 0])
            lost[0] += not things[n].alive
            lost[1] += 1
        out[side] = count
        out[side + '_left'] = sum(things[n].alive for n in names)
    if hall:
        probe = obs.thing(_put(s, [('维和步兵', 1, (hall.x, hall.y))], owner, 'hold_probe')[0])   # the run is over
        out['hold'] = {'name': hold, 'start': {'held_by': keep[0], 'inside': keep[1]},
                       'end': {'held_by': hall.owner, 'inside': len(obs.contents(hall))}, 'alive': hall.alive,
                       'lost': hall.owner != keep[0] or not obs.contents(hall) and keep[1] > 0,
                       'regarrison': hall.alive and hall in obs.garrisons(probe, False), **places.at((hall.x, hall.y))}
    return out


def names(src, owner='Player_1'):
    """What the other verbs take as places: the map's named things (template, owner, where; enterable: one of
    `owner`'s infantry may be sent in now) and its waypoints, by name."""
    s = open_world(src)
    obs = Observe(s)
    probe = obs.thing(_put(s, [('维和步兵', 1, (0.0, 0.0))], owner, 'names_probe')[0])
    rooms = {b.name for b in obs.garrisons(probe, False)}
    things = [obs.thing(o.name) for o in obs.mission().map.OBJECTS if o.name]
    return {'things': [{'name': b.name, 'template': b.template, 'owner': b.owner, 'x': round(b.x), 'y': round(b.y),
                        'enterable': b.name in rooms} for b in things if b is not None],
            'points': [{'name': n, 'x': round(p[0]), 'y': round(p[1])} for n, p in obs.mission().waypoints.items()]}


def _xy(obs, p):
    """A place as the verbs take it -> (x, y): (x, y); a name (waypoint, named thing); (name, dx, dy): off it."""
    if not isinstance(p, str) and not isinstance(p[0], str):
        return tuple(p)
    name, dx, dy = (p, 0.0, 0.0) if isinstance(p, str) else p
    if (q := obs.point(name)) is None:
        raise ValueError(f'{name}: no such waypoint or named thing (mapcalc.py names <map>)')
    return q[0] + dx, q[1] + dy


def _point(text):
    """x,y -> (x, y); name,dx,dy -> (name, dx, dy); a name as it is."""
    head, *off = text.split(',')
    with contextlib.suppress(ValueError):
        return (float(head), float(*off)) if len(off) == 1 else (head, *map(float, off)) if len(off) == 2 else text
    return text


def _unit(text):
    unit, _, count = text.partition(':')
    return unit, int(count or 1)


def _row(text):
    """unit:count@at[/toggle:button ...][/kind[/to]] -> (unit, count, at, 'toggle:button' ..., kind, to): battle's
    row."""
    head, _, at = text.partition('@')
    at, *act = at.split('/')
    press = [a for a in act if a.startswith('toggle:')]
    act = [a for a in act if not a.startswith('toggle:')]
    return (*_unit(head), _point(at), *press, *act[:1], *(_point(t) for t in act[1:2]))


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
    v = sub.add_parser('arrive', help='when a force sent on one order gets there and first fires')
    v.add_argument('map')
    v.add_argument('start', type=_point)
    v.add_argument('kind', choices=[*KINDS.values(), *KINDS])
    v.add_argument('to', type=_point)
    v.add_argument('--unit', action='append', required=True, type=_unit, help='unit:count')
    v.add_argument('--foe', action='append', default=[], type=lambda t: (*_unit(t.split('@')[0]), _point(
        t.split('@', 1)[1])), help='unit:count@point')
    v.add_argument('--max-s', type=float, default=180.0)
    v.add_argument('--owner', default='Player_1')
    b = sub.add_parser('battle', help='a fight cut out on the map: losses, how long, whether a building held')
    b.add_argument('map')
    for side in ('--ours', '--theirs'):
        b.add_argument(side, action='append', required=True, type=_row,
                       help='unit:count@at[/toggle:button][/kind[/to]]; at: x,y / name / name,dx,dy')
    b.add_argument('--hold', default='')
    b.add_argument('--max-s', type=float, default=180.0)
    b.add_argument('--owner', default='Player_1')
    n = sub.add_parser('names', help="the map's named things (enterable buildings) and waypoints: the places to write")
    n.add_argument('map')
    n.add_argument('--owner', default='Player_1')
    a = ap.parse_args(argv)
    got = names(a.map, a.owner) if a.verb == 'names' else \
        route(a.map, a.unit, a.start, a.end, a.count, a.owner) if a.verb == 'route' else \
        arrive(a.map, a.unit, a.start, a.kind, a.to, a.foe, a.owner, a.max_s) if a.verb == 'arrive' else \
        battle(a.map, a.ours, a.theirs, a.hold, a.owner, a.max_s)
    json.dump(got, sys.stdout, ensure_ascii=False, indent=1)
    print()


if __name__ == '__main__':
    main()
