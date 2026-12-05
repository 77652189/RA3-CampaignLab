"""SqueezeFlingUpdate settled ground-vehicle result (X141/X172)."""
from engine.testing.small import small_world


def test_singularity_gathers_only_the_near_unprotected_tank():
    tank = 'SovietAntiVehicleVehicleTech3'
    s = small_world([
        ('effect', 'MagneticSingularityEffect', 'Player_1', 1400, 1400),
        ('near', tank, 'Soviet_1', 1570, 1400),
        ('protected', tank, 'Soviet_1', 1230, 1400),
        ('far', tank, 'Soviet_1', 1640, 1400),
    ], model=False)
    s.bodies['protected'].status.add('UNDER_IRON_CURTAIN')

    s.advance(90)

    for name, expected_x in [('near', 1400), ('protected', 1230), ('far', 1640)]:
        target = s.bodies[name]
        assert (target.alive, target.x, target.y) == (True, expected_x, 1400), name
