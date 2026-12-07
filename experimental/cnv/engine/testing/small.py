"""The minimal world for rule tests (ADR 0029 "测试分两层"): an island with no scripts and only the objects given, so a
rule test builds its world in a second or two and runs only the subsystem it asks about, instead of a whole mission."""
import sim  # noqa: I001  (first: it puts experimental/cnv and campaign on the path)
import parts
from engine.data.units import weapon_table
from engine.kernel import interfaces
from engine.ports.command import Command
from engine.ports.observe import Observe
from maps import island


def small_world(objects=(), model=True, map=island):
    """A Sim on the island map (or `map`, a maps module) with no scripts and only `objects`: (name, template, owner,
    x, y) each. Players are the map's (on the island Player_1 the human). model=False: without the private engine
    model (the frame loop's scripts cell runs the Python scripts)."""
    s = sim.Sim(parts.Mission(name='T', map=map, scripts=[]), model=model)
    for name in list(s.bodies):
        s.world.drop(s.bodies.pop(name))
    for name, template, owner, x, y in objects:
        s.add(name, template, owner, x, y)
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
