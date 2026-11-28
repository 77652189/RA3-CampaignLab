import numpy as np

from experimental.mapgen.edge_miner import measure


def test_edge_measure_respects_side_and_distance_band():
    segment = (0, 0, np.array([0, 0]), np.array([1, 0]), np.array([0, 1]), 100)
    objects = [(dict(template=name, x=x, y=y), 'trees') for name, x, y in (
        ('water-side', 10, -15), ('too-close', 20, 9), ('inside', 40, 17),
        ('too-far', 60, 31), ('past-end', 110, 16),
    )]
    assert measure(objects, [segment], [10, 30]) == [(0, 40, 17, 'trees', 'inside')]
