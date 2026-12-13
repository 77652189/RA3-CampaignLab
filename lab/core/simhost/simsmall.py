"""The minimal world for rule tests (ADR 0029 "测试分两层"): an island with no scripts and only the objects given, so a
rule test builds its world in a second or two and runs only the subsystem it asks about, instead of a whole mission."""
from simhost import sim  # noqa: I001  (first: it puts lab/core and campaign on the path)
import importlib
from engine.data.units import weapon_table
from engine.kernel import interfaces
from engine.ports.command import Command
from engine.ports.observe import Observe
from maps import island


def level_map(level):
    """The maps module a level's plan names (docs/story/plans/<level>.md 地图: 'a1' -> maps.a1old), or maps.<level>
    for a map with no plan (ADR 0046 2: the one mission description)."""
    from plans import plan
    return importlib.import_module('maps.' + (plan.load(level)['地图'] if level in plan.levels() else level))


def small_world(objects=(), model=True, map=None):
    """A Sim with no scripts and only `objects`: (name, template, owner, x, y) each, or (name, template, owner,
    'level:site'[, dx, dy]) -- at a named point of that level's map (its SITES), dx / dy off it. The map: `map` (a
    maps module or a level), else the one level the objects name (its ground too), else the island. Players are the
    map's (Player_1 the human). model=False: without the private engine model (the frame loop's scripts cell runs
    the Python scripts)."""
    from plans import plan
    named = {o[3].split(':')[0] for o in objects if isinstance(o[3], str)}
    if map is None and len(named) > 1:
        raise ValueError(f'objects name the points of {sorted(named)}: one map per world')
    map = level_map(map) if isinstance(map, str) else map or (level_map(named.pop()) if named else island)
    m = plan.Compiler.map_mission(map, 'T')     # a generated map: with its ground (plan.generated_mission)
    m.scripts = []
    s = sim.Sim(m, model=model)
    for name in list(s.bodies):
        s.world.drop(s.bodies.pop(name))
    for name, template, owner, where, *rest in objects:
        if isinstance(where, str):
            level, site = where.split(':')
            if level_map(level) is not map:
                raise ValueError(f'{where}: not a point of the map of this world ({map.__name__})')
            p, (dx, dy) = map.SITES[site], (list(rest) + [0, 0])[:2]
            where, rest = p.x + dx, [p.y + dy]
        s.add(name, template, owner, where, *rest)
    return s


def order(s, kind, units, target='', pos=None, force=False):
    """Order `units` (a name, or names; any side's) now through the command port, as a test: (ok, why). `target` an
    object's name (attack, capture, enter: a garrison or transport); `pos` (x, y) or a place's name (move,
    attack_move, attack_ground, face); exit / stop / sell / hunt take neither. docs/engine/sim-quickstart.md."""
    place, pos = (pos, None) if isinstance(pos, str) else ('', pos)
    args = (('via', 'garrison'),) if kind == 'enter' else ()
    return s.commands.do(Command(kind, 'test', units=(units,) if isinstance(units, str) else tuple(units),
                                 pos=pos and tuple(pos), place=place, target=target, force=force, args=args))


def run_until(s, cond, max_s=60.0):
    """Advance `s` a frame at a time until cond() holds, `max_s` mission seconds pass or the mission ends: whether
    cond() held."""
    obs = Observe(s)                    # the clock and the end read through the port (SIM_SURFACE)
    end = obs.t + max_s
    while not cond():
        if obs.t >= end - 1e-9 or obs.ending() is not None:
            return False
        s.advance(1)
    return True


def preload_clips(*shooters):
    """Set up frame-zero retail shooters with their first clips already loaded."""
    table = weapon_table()
    for body in shooters:
        frames = max((table.get(w.get('weapon_key'), {}).get('first_clip_frames', 0) for w in body.weapons), default=0)
        body.find(interfaces.WeaponSet).created_frame = -frames - 1
