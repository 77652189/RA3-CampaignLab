"""MagneticSingularity's real identity/status controls and measured replay."""
import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location('filter_simbench', ROOT / 'lab/core/simhost/simbench.py')
_module = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_module)
from engine.combat.host import Peers  # noqa: E402


@pytest.mark.parametrize('check', ['a', 'b'])
@pytest.mark.parametrize('lane,frame,centre,velocities', [
    ('yuri', 173, (810.60938, 3730.99951, 218.18311),
     {'man': (3.1486, -5.6388, 0), 'normal': (-3.7567, 2.8401, 0),
      'drone': (.1581, -1.2516, 0), 'tesla': (1.7641, -.4433, 0)}),
    ('rocket', 174, (2301.78516, 3730.99951, 218.44537),
     {'man': (.6237, -6.6383, 0), 'normal': (-3.5144, 2.1144, 0),
      'drone': (.0279, -1.3137, 0), 'tesla': (2.4289, -.6910, 0)}),
])
def test_meta_filter_replays_native_ground_dispatch(check, lane, frame, centre, velocities, monkeypatch):
    """CampKFilterA_mcp_1116_003750 / CampKFilterB_mcp_1116_004009.

    Actual status-counter values were 3/3. Their input into this collision
    snapshot is explicit; script/native Iron Curtain lifecycle is not covered.
    Arrival frame/centre are native inputs, same-frame dispatch INFERRED.
    Aircraft exclusion remains unproved, so it is excluded from this assertion.
    """
    from modkit import build
    from simhost import sim
    import engine.data.units as simunits
    import engine.objects.knock as simknock
    from benches.weapon.impact.checks import engine_knock_probe
    name = engine_knock_probe()["shared"].name

    velocities = dict(velocities)
    if check == 'b':
        velocities.update({'near': (-2.2369, -.6125, 0), 'teslaic': (2.8938, 1.3530, 0),
                           'infantry': (.9822, 4.2585, 0)} if lane == 'yuri' else
                          {'near': (-1.5622, -.3795, 0), 'teslaic': (3.3600, 1.8672, 0),
                           'infantry': (.1731, 4.4616, 0)})
    m, t, _ = build.resolve('engine_knock_filter', check)
    e = sim.Sim(m, t)
    e.eng.frame = frame
    for part in ('near', 'teslaic'):
        e.bodies[name(lane, part)].status.add('UNDER_IRON_CURTAIN')
    # The spy records the actual dispatch consumer, before landing generation.
    original = simknock.meta_impact_velocity
    called = {}
    positions = {(b.x, b.y): b.name for b in e.bodies.values()}

    def observe(effect, position, centre, height, **kwargs):
        velocity = original(effect, position, centre, height, **kwargs)
        called[positions[position[:2]]] = velocity
        return velocity

    monkeypatch.setattr(simknock, 'meta_impact_velocity', observe)
    gun = e.bodies[name(lane, 'gun')]
    weapon, = gun.weapons
    e._harm().meta_impact_detonate(e, weapon, centre, gun, Peers(e))
    ground = ('man', 'normal', 'drone', 'tesla', 'near', 'teslaic', 'infantry')
    assert {part for part in ground if name(lane, part) in called} == set(velocities)
    assert {part for part in ground if e.bodies[name(lane, part)].serial in e.impact_flights} == set(velocities)
    for part, velocity in velocities.items():
        assert called[name(lane, part)] == pytest.approx(velocity, abs=.00006)
    for tick in range(frame + 1, 211):
        e.eng.frame = tick
        e._harm().meta_impact_tick(e, Peers(e))
    normal = e.bodies[name(lane, 'normal')]
    near = e.bodies[name(lane, 'near')]
    assert (normal.x, normal.y) == pytest.approx((810, 3730) if lane == 'yuri' else (2330, 3710), abs=.051)
    start_x = 880 if lane == 'yuri' else 2380
    assert (near.x, near.y) == pytest.approx((start_x - (10 if check == 'b' else 0), 3750), abs=.051)
