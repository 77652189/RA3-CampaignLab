"""A2's generated-map contract and the optional station reward."""
from test_plans import small  # noqa: F401, I001
from modkit import build  # noqa: E402
from simhost import sim  # noqa: E402


def test_a2_publishes_the_generated_routes_and_guards_its_only_bonus():
    m, _, _ = build.resolve('a2', '')
    assert m.map.__name__ == 'a2dam'
    assert all(m.labels[m.mark(route[0])] and (route[0], route[1]) in m.links
               for route in m.map.PATHS.values())
    assert set(m.map.REGIONS) <= set(m.areas)
    plants = [m.role(role) for role in ('dam w', 'dam e', 'dam f')]
    assert [plant.site for plant in plants] == ['damWest', 'damEast', 'damFoot']
    assert all(plant.side == 'p1' and plant.template == 'CNV_NoSell_AlliedPowerPlant' for plant in plants)

    bonus, = [goal for goal in m.objectives if goal.bonus]
    assert bonus.show == ('station',)
    s = sim.Sim(m, script='不打')
    s.advance(10 * 15)
    assert not s.reveal_all
    assert sum(1 for body in s.living() if body.template == 'AlliedAntiVehicleVehicleTech3') == 2
    assert any(body.template == 'AlliedAntiAirVehicleTech1' for body in s.living())
    assert not any('警报！' in words for _, _, words in s.log)
    s.advance(12 * 15)
    assert any('警报！' in words for _, _, words in s.log)
    s.act('NAMED_KILL', [m.role('station').name], 'test')
    s.advance(28 * 15)
    assert s.reveal_all
    assert s.flags['CNV_A2_Bonus01_Done']
    assert s.ending is None
