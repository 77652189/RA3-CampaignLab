"""The minimal world for rule tests (ADR 0029 "测试分两层"): an island with no scripts and only the objects given, so a
rule test builds its world in a second or two and runs only the subsystem it asks about, instead of a whole mission."""
import sim  # noqa: I001  (first: it puts experimental/cnv and campaign on the path)
import parts
from engine.data.units import weapon_table
from engine.kernel import interfaces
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


def preload_clips(*shooters):
    """Set up frame-zero retail shooters with their first clips already loaded."""
    table = weapon_table()
    for body in shooters:
        frames = max((table.get(w.get('weapon_key'), {}).get('first_clip_frames', 0) for w in body.weapons), default=0)
        body.find(interfaces.WeaponSet).created_frame = -frames - 1
