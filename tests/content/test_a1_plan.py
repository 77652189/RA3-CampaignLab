"""The A1 rewrite's ownership, unlock and loss rules."""
from test_plans import small  # noqa: F401, I001
import build  # noqa: E402
import sim  # noqa: E402
from engine.data.units import engineer_contain  # noqa: E402


def state():
    m, _, _ = build.resolve('a1', '')
    return m, sim.Sim(m, script='不打')


def test_four_current_garrisons_trigger_the_prototype_only_once():
    m, s = state()
    role = lambda k: m.role(k).name  # noqa: E731
    held = next(g.held_counter for g in m.objectives if g.title_text == '占领电站')
    light = held + ' light 4'
    s.advance(700)  # beyond the opening (about 39 s, 15 frames a second) and into the street fight
    for man, plant in ((1, 1), (2, 4), (3, 5)):
        s.act('NAMED_GARRISON_SPECIFIC_BUILDING_INSTANTLY', [role(f'peace {man}'), role(f'st_p{plant}')], 'test')
    s.advance(120)  # the objective's normal reveal delay
    assert s.counters[held] == 3
    assert s.body(light).alive
    assert not s.flags.get('CNV_A1_Phase_4')
    assert all('SCRIPT_DISABLED' in s.script_disabled[s.body(role(coil)).serial] for coil in ('coil_n', 'coil_s'))

    s.act('NAMED_EXIT_BUILDING', [role('peace 2')], 'test')
    s.advance(2)
    assert s.counters[held] == 2
    assert not s.body(light).alive
    assert not any(s.body(role(coil)).serial in s.script_disabled for coil in ('coil_n', 'coil_s'))
    for man, plant in ((2, 2), (4, 3)):
        s.act('NAMED_GARRISON_SPECIFIC_BUILDING_INSTANTLY', [role(f'peace {man}'), role(f'st_p{plant}')], 'test')
    s.advance(4)
    assert s.counters[held] == 4
    assert s.flags['CNV_A1_Phase_4'] == 1

    def delivered():
        return [b.serial for b in s.living() if b.template in ('AlliedCommandoTech1', 'AlliedAntiAirVehicleTech1')]

    squad = delivered()
    assert len(squad) == 2
    s.act('NAMED_EXIT_BUILDING', [role('peace 4')], 'test')
    s.advance(2)
    assert s.counters[held] == 3
    s.act('NAMED_GARRISON_SPECIFIC_BUILDING_INSTANTLY', [role('peace 4'), role('st_p3')], 'test')
    s.advance(4)
    assert delivered() == squad


def test_only_forward_barracks_has_an_engineer_entry():
    m, _, _ = build.resolve('a1', '')
    own = {u.id: u.xml for u in m.units}
    assert engineer_contain(m.role('sov_forward').template, own)
    assert all(engineer_contain(m.role(part).template, own) is None for part in ('sov_dock_w', 'sov_dock_e'))


def test_losing_both_starting_buildings_before_retake_loses():
    m, s = state()
    s.advance(440)
    s.act('NAMED_KILL', [m.role('home_barracks').name], 'test')
    s.advance(75)
    assert s.ending is None
    s.act('NAMED_KILL', [m.role('home_power').name], 'test')
    s.advance(75)
    assert s.ending and s.ending[0] == '输'
