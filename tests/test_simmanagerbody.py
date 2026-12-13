"""Whole bridge proxy only; generated segments and shared health remain gaps."""
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location('manager_simbench', ROOT / 'lab/core/simhost/simbench.py')
_module = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_module)


def test_manager_body_script_damage_preserves_retail_bridge_proxy():
    """engine_managerbody:a: untouched / NAMED_DAMAGE 200, HP and live retail proxy."""
    from modkit import build
    from simhost import sim
    import engine.data.units as simunits
    from engine.ports.templates import attr
    from modkit.parts import contract, merged

    m, t, mod = build.resolve('engine_managerbody', 'a')
    assert len(mod) <= 15 and mod.isalnum()
    assert not contract(merged(m, t))
    # Both real bridge pairs, with start/end adjacent and matching retail flags.
    assert [o.flags for o in m.objects] == [16, 32, 16, 32]
    assert all(o.template == 'HB_Bridge_02' for o in m.objects)
    assert all(m.objects[k + 1].x - m.objects[k].x == 270 for k in (0, 2))
    s = sim.Sim(m, t).run(24)
    for start, end, wanted in ((2, 7, [100, 100, 11, 11]), (15, 23, [100, 80, 11, 11])):
        rows = [values for second, values in s.series if start <= second <= end]
        assert rows and all(row == wanted for row in rows), rows
    for role in ('control', 'hit'):
        body = s.body(m.role(role).name)
        assert body.alive and body.template == 'HB_Bridge_02'
        assert body.immortal and body.max_hp == 1000
        assert body.health == (100 if role == 'control' else 80)
    assert ('ManagerBody', 'HB_Bridge_02') in s.unmodeled
    # Effective ManagerOverride Body: one ActiveBody id="Body" MaxHealth="75", no inherited ManagerBody.
    own = {'ManagerOverride': '<GameObject id="ManagerOverride" inheritFrom="HB_Bridge_02">'
                             '<Body><ActiveBody id="Body" MaxHealth="75" /></Body></GameObject>'}
    assert not simunits.module_blocks('ManagerOverride', 'ManagerBody', own)     # Sim.add asks no proxy
    (head, _), = simunits.module_blocks('ManagerOverride', 'ActiveBody', own)
    assert (attr(head, 'id'), attr(head, 'MaxHealth')) == ('Body', '75')

    # b: the same readings at 270 and 700; lethal script damage leaves 1%, alive.
    m, t, _ = build.resolve('engine_managerbody_b', 'b')
    assert not contract(merged(m, t))
    assert [m.objects[k + 1].x - m.objects[k].x for k in (0, 2)] == [270, 700]
    s = sim.Sim(m, t).run(34)
    for start, end, hp in ((2, 7, 100), (14, 17, 80), (24, 33, 1)):
        rows = [values for second, values in s.series if start <= second <= end]
        assert rows and all(row == [hp, hp, 11, 11] for row in rows), rows
    assert all(s.body(m.role(role).name).alive for role in ('control', 'hit'))
