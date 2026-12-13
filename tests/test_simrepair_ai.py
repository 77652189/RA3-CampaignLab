"""Replay the funded / zero-credit AI RepairUpdate probes by name."""
import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location('repair_simai_run', ROOT / 'lab/core/simhost/simai_run.py')
simai_run = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(simai_run)
simai = simai_run.simai    # one copy of simai, the run's (R3 13f-2d)


def _job(b):
    """The repair under way: its RepairUpdate module's (step M13)."""
    from engine.kernel import interfaces
    (m,) = b.find(interfaces.Repair)
    return m.job()


@pytest.mark.parametrize('name, expected', [
    ('repairai', [100, 50, 9900]), ('repairzero', [50, 50, 0]),
    # B round 181, RepairBuildingsAtDifficulty at MEDIUM (bench 11-13 work/bench_results/repairoff__a.json /
    # repairmed__a.json, both PASS): "" -> 50 50 10000 the whole run; "MEDIUM" -> +1 HP/s, 100 50 9900 from s49
    ('repairoff', [50, 50, 10000]), ('repairmed', [100, 50, 9900])])
def test_ai_repair_funded_and_zero_credit_final_readings(name, expected):
    from modkit import build
    from modkit.parts import contract, merged

    w = simai_run.run(name, 'a', until=81, blocks=())
    e = w.sim
    assert not contract(merged(e.m, e.test))
    assert e.m.player('s1') in w.brains
    assert e.ai_switches[e.m.player('s1')]['SKIRMISH_AI_USE_REPAIRS'] == 1
    rows = [row for sec, row in e.series if 75 <= sec <= 80]
    assert rows
    assert all(row == expected for row in rows), rows
    assert build.report(e.test, e.series)[1] == 0


def test_ai_repair_funded_activation_and_cost_prediction():
    from modkit import build

    w = simai_run.run('repairai', 'a', until=81, blocks=())
    rows = [row for sec, row in w.sim.series if 75 <= sec <= 80]
    assert rows
    assert all(row == [100, 50, 9900] for row in rows), rows
    assert build.report(w.sim.test, w.sim.series)[1] == 0
    assert 'repair' in w.sim.used


def test_ai_repair_quarter_health_cost_prediction_and_bench_readings():
    from modkit import build
    from simhost import sim
    from modkit.parts import contract, merged

    m, t, _ = build.resolve('repairq', 'a')
    assert not contract(merged(m, t))
    e = sim.Sim(m, t)
    e.advance(15 * 25)
    plant = e.body(m.role('repair').name)
    assert plant.hp == pytest.approx(500, abs=6)
    assert e.money[plant.owner] == pytest.approx(9925, abs=1)
    assert _job(plant)['cost'] == 300
    assert _job(plant)['r'] == pytest.approx(1 / 1500)
    e.advance(15 * 76)
    rows = [row for sec, row in e.series if 90 <= sec <= 95]
    assert rows and all(row == [100, 50, 9775] for row in rows), rows
    assert build.report(t, e.series)[1] == 0
    assert 10000 - e.money[plant.owner] == 800 * .5 * .75 ** 2
    # A finished repair leaves the module (step M13): hurt to a measured share again, a fresh repair starts.
    assert plant.hp == 1000 and _job(plant) is None
    plant.set_hp(500.0, tell=False)
    e.advance(15 * 5)
    assert plant.hp > 500 and _job(plant)['cost'] == 200


def test_ai_repair_three_quarter_health_cost_prediction_and_bench_readings():
    from modkit import build
    from simhost import sim
    from modkit.parts import contract, merged

    m, t, _ = build.resolve('repairt', 'a')
    assert not contract(merged(m, t))
    e = sim.Sim(m, t)
    e.advance(15 * 10)
    plant = e.body(m.role('repair').name)
    assert plant.hp == pytest.approx(850, abs=12)
    assert e.money[plant.owner] == pytest.approx(9990, abs=1)
    assert _job(plant)['cost'] == 100
    assert _job(plant)['r'] == pytest.approx(1 / 1500)
    e.advance(15 * 41)
    rows = [row for sec, row in e.series if 40 <= sec <= 45]
    assert rows and all(row == [100, 50, 9975] for row in rows), rows
    assert build.report(t, e.series)[1] == 0
    assert 10000 - e.money[plant.owner] == 800 * .5 * .25 ** 2


def test_ai_repair_rate_and_unmeasured_configuration_gate():
    from modkit import build
    from simhost import sim

    m, t, _ = build.resolve('repairai', 'a')
    e = sim.Sim(m, t)
    e.advance(15 * 25)
    plant = e.body(m.role('repair').name)
    assert plant.hp == pytest.approx(750, abs=6)
    assert e.money[plant.owner] == pytest.approx(9950, abs=1)
    assert _job(plant)['cost'] == 200
    assert _job(plant)['r'] == pytest.approx(1 / 1500)
    assert ('物体模块', 'RepairUpdate boundaries') in e.unmodeled
    plant.set_hp(plant.hp - 10, tell=False)     # by no hand of the game's (no Damage module told), as it was written
    hp = plant.hp
    e.advance(15)
    assert plant.hp == hp
    assert ('物体模块', 'RepairUpdate interrupted') in e.unmodeled
    plant.set_hp(750.0, tell=False)     # a measured share again: a refused repair stays refused for the run
    e.advance(15 * 5)
    assert plant.hp == 750.0
    # An unhandled field must not disappear in the compact rule dictionary.
    m, t, _ = build.resolve('repairai', 'a')
    # Replace the include with an explicit unsupported default-like module -- in the mission's template, before the
    # run: the RepairUpdate module reads its block when the plant is made (step M13).
    import re
    for u in m.units:
        u.xml = re.sub(r'<xi:include\s+href="DATA:Includes/GenericBuildingRepair.xml"\s*/>',
                       '<RepairUpdate id="Repair" RepopThreshold="50%"/>', u.xml)
    e = sim.Sim(m, t)
    plant = e.body(m.role('repair').name)
    assert 'RepopThreshold' in e.own[plant.template]
    e.advance(15 * 80)
    assert plant.hp == 500
    assert e.money[plant.owner] == 10000
    assert ('物体模块', 'RepairUpdate') in e.unmodeled


@pytest.mark.parametrize('initial_health', [10, 90])
def test_ai_repair_unmeasured_initial_health_is_refused(initial_health):
    from simhost import sim
    from missions.repair_bench import mission
    from checks.engine_repair_ai import check

    m = mission(True, initial_health)
    e = sim.Sim(m, check(m))
    e.advance(15 * 80)
    plant = e.body(m.role('repair').name)
    assert plant.hp == initial_health * 10
    assert e.money[plant.owner] == 10000
    assert ('物体模块', 'RepairUpdate') in e.unmodeled
