"""EngineerContain: replay the four ordinary-entry routes, not instant garrison."""
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location('simbench_engineer', ROOT / 'lab/core/simhost/simbench.py')
_module = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_module)


def test_engineer_four_routes_as_on_the_bench():
    """Every scene of checks/engine_engineer.py SCENES (bench rows in its docstring): before entry each row is
    10000 + start HP; s30-s34 and the end are the scene's expected row. Arrival timing is INFERRED."""
    from modkit import build
    from simhost import sim
    from checks.engine_engineer import SCENES
    for v, (rows, _, _) in SCENES.items():
        m, t, _ = build.resolve('engine_engineer', v)
        s = sim.Sim(m, t).run(36)
        expected = [row[4] for row in rows]
        assert s.series[0][1] == [10000 + row[3] for row in rows], v
        window = [values for second, values in s.series if 30 <= second <= 34]
        assert window and all(values == expected for values in window), v
        assert s.series[-1][1] == expected, v
        assert not any(key[0] == 'EngineerContain' for key in s.unmodeled), v


def test_engineer_filters_reject_wrong_template_and_enemy_defence_and_report_replacements():
    from modkit import build
    from simhost import sim
    import engine.data.units as simunits
    m, t, _ = build.resolve('engine_engineer', 'a')
    s = sim.Sim(m, t)
    man = s.body(m.role('neutral man').name)
    tower = s.body(m.role('refused').name)
    assert not s.engineer_entry(man, tower)
    tower.owner = man.owner
    assert s.engineer_entry(man, tower)
    man.template = 'AlliedAntiInfantryInfantry'
    assert not s.engineer_entry(man, tower)
    assert simunits.engineer_contain(man.template) is None
    own = {'Child': '<GameObject id="Child" inheritFrom="AlliedPowerPlant"/>'}
    assert simunits.engineer_contain('Child', own) == simunits.engineer_contain('AlliedPowerPlant')
    # A replacement is deliberately not implemented by the capture-only path.
    own['Replacement'] = ('<GameObject id="Replacement"><Behaviors>'
                          '<EngineerContain ImmediatelyEnabled="true" ReplaceWith="Unmeasured"/>'
                          '</Behaviors></GameObject>')
    s.own.update(own)
    tower.template = 'Replacement'
    assert not s.engineer_entry(man, tower)
    assert ('EngineerContain', 'Replacement') in s.unmodeled
    own['Filtered'] = ('<GameObject id="Filtered"><Behaviors><EngineerContain ImmediatelyEnabled="true">'
                       '<CanEnterFilter Rule="NONE" ExcludeStatusBitFlags="IMMOBILE">'
                       '<IncludeThing>AlliedEngineer</IncludeThing></CanEnterFilter>'
                       '</EngineerContain></Behaviors></GameObject>')
    assert not simunits.engineer_contain('Filtered', own)['supported']


def test_engineer_partial_slice_does_not_register_the_whole_module_as_benched():
    from audit import inventory
    key = inventory.MODULE, 'Behaviors/EngineerContain'
    assert key not in inventory.BENCHED_TESTS
    assert inventory.NOTES[key][0] == inventory.GUESSED
