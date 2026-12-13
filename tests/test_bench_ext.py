"""The bench's ra3ext switch (engine line D, ADR 0027/0028): a mod starts through ra3ext_launch only when its folder
holds ra3ext.allow, which a build writes exactly for a mission with ext=True; every other start is the plain Popen,
as before -- without the game."""
import importlib.util
import os
import subprocess
import sys

import pytest

import test_plans  # noqa: F401  (puts lab/core on the path: package, checks)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _load(name):
    """A testbench module by its path (as test_bench_boxes.py does), not by editing the import path."""
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, os.path.join(ROOT, 'lab', 'testbench', name + '.py'))
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


harness = _load('harness')


def game_args(sku):
    return ['RA3_1.13.game', '-config', 'x.SkuDef', '-win'] + (['-modConfig', str(sku)] if sku else [])


@pytest.fixture
def mod(tmp_path):
    sku = tmp_path / 'CampExt_1.0.skudef'
    sku.write_text('mod-game 1.12\r\n')
    return tmp_path, sku


def test_no_allow_file_no_retail_no_ext(mod):
    folder, sku = mod
    assert not harness.ext_wanted(game_args(sku))
    assert not harness.ext_wanted(game_args(None))
    assert not harness.ext_wanted(['RA3_1.13.game', '-modConfig'])      # a dangling flag
    (folder / 'ra3ext.allow').write_text('')
    assert harness.ext_wanted(game_args(sku))


def test_the_launcher_command_wraps_the_game_command():
    args = game_args('m.skudef')
    cmd = harness.ext_command(args, 'r/ra3ext.log')
    assert cmd[0] == harness.EXT_LAUNCH and cmd[cmd.index('--log') + 1] == 'r/ra3ext.log'
    assert cmd[cmd.index('--cwd') + 1] == harness.BENCH
    assert cmd[cmd.index('--') + 1:] == args


def test_the_launcher_line_is_read():
    got = harness.parse_launch('noise\npid=24376 inject=yes reason=our mod dll_loaded=yes\n')
    assert got == dict(pid='24376', inject='yes', reason='our mod', dll_loaded='yes')
    assert harness.parse_launch('CreateProcess failed 2') == {}
    assert harness.parse_launch('pid=7 inject=no reason=--no-inject dll_loaded=no\nexit=3\n')['exit'] == '3'   # --wait


def test_bench_and_player_start_the_game_the_same_way():
    """launcher.md R1: one command line for both (gamecmd.game_args): the .game directly, the 1.13 config, the mod."""
    args = harness.gamecmd.game_args('G', 'M.skudef', (1280, 720))
    assert args[0] == os.path.join('G', 'Data', 'RA3_1.13.game') and args[args.index('-config') + 1].endswith(
        'RA3_chinese_t_1.13.SkuDef') and args[-2:] == ['-modConfig', 'M.skudef'] and '-win' in args
    assert '-win' not in harness.gamecmd.game_args('G', 'M.skudef') and '-modConfig' not in harness.gamecmd.game_args('G')
    assert harness.gamecmd.game_known('d9b6b37d09e4aaaa') and not harness.gamecmd.game_known(None)
    assert not harness.gamecmd.game_known('5858b50683ec0000')


def test_the_capability_lines_are_read():
    """The dll's `cap: name= state=` lines (launcher.md section 4); the state is the dll's, the rest is detail."""
    got = harness.gamecmd.caps('ra3ext loaded pid=1 exe=x.game\r\ncap: name=modules state=ok ok: patched\r\n'
                               'cap: name=target state=off off (word)\r\nnoise cap: name=x state=ok\r\n')
    assert got == {'modules': ('ok', 'ok: patched'), 'target': ('off', 'off (word)')}


class Started(Exception):
    pass


def test_a_plain_mod_starts_with_popen_as_before(monkeypatch, mod):
    folder, sku = mod
    seen = []
    monkeypatch.setattr(harness.subprocess, 'Popen', lambda a, **kw: seen.append(a) or 'popen')
    monkeypatch.setattr(harness.subprocess, 'run', lambda *a, **kw: (_ for _ in ()).throw(Started('launcher')))
    s = harness.Session()
    s.run_dir = str(folder)
    assert s._start(game_args(sku), {}) == 'popen' and seen == [game_args(sku)]


def test_a_mod_asking_for_ext_goes_through_the_launcher(monkeypatch, mod, tmp_path):
    folder, sku = mod
    (folder / 'ra3ext.allow').write_text('')
    exe = tmp_path / 'ra3ext_launch.exe'
    exe.write_text('')
    monkeypatch.setattr(harness, 'EXT_LAUNCH', str(exe))
    monkeypatch.setattr(harness.subprocess, 'Popen', lambda *a, **kw: (_ for _ in ()).throw(Started('popen')))
    ran = []

    def run(cmd, **kw):
        ran.append(cmd)
        return subprocess.CompletedProcess(cmd, 0, 'pid=4242 inject=yes reason=our mod dll_loaded=yes\n', '')
    monkeypatch.setattr(harness.subprocess, 'run', run)
    monkeypatch.setattr(harness, 'GameProcess', lambda pid: ('game', pid))
    s = harness.Session()
    s.run_dir = str(folder)
    assert s._start(game_args(sku), {}) == ('game', 4242)
    assert ran[0][0] == str(exe) and s.ext_log == os.path.join(str(folder), 'ra3ext.log')


def test_a_launch_without_the_dll_is_an_error_and_the_game_goes(monkeypatch, mod, tmp_path):
    folder, sku = mod
    (folder / 'ra3ext.allow').write_text('')
    exe = tmp_path / 'ra3ext_launch.exe'
    exe.write_text('')
    monkeypatch.setattr(harness, 'EXT_LAUNCH', str(exe))
    monkeypatch.setattr(harness.subprocess, 'run', lambda cmd, **kw: subprocess.CompletedProcess(
        cmd, 0, 'pid=4242 inject=yes reason=our mod dll_loaded=no\n', ''))
    killed = []

    class Game:
        def __init__(self, pid):
            self.pid = pid

        def kill(self):
            killed.append(self.pid)
    monkeypatch.setattr(harness, 'GameProcess', Game)
    s = harness.Session()
    s.run_dir = str(folder)
    with pytest.raises(harness.BenchError, match='not in the game'):
        s._start(game_args(sku), {})
    assert killed == [4242]


def test_a_missing_launcher_is_an_error_not_a_plain_start(monkeypatch, mod, tmp_path):
    folder, sku = mod
    (folder / 'ra3ext.allow').write_text('')
    monkeypatch.setattr(harness, 'EXT_LAUNCH', str(tmp_path / 'none.exe'))
    s = harness.Session()
    s.run_dir = str(folder)
    with pytest.raises(harness.BenchError, match='missing'):
        s._start(game_args(sku), {})


def test_game_process_polls_a_real_child():
    p = subprocess.Popen([sys.executable, '-c', 'import sys; sys.exit(7)'])
    g = harness.GameProcess(p.pid)
    assert g.wait(10) == 7 and g.poll() == 7
    p.wait()
    gone = harness.GameProcess(2 ** 31 - 1)
    assert gone.poll() == -1


def test_a_build_marks_ext_exactly_when_asked(tmp_path):
    from modkit import package
    package.mark_ext(str(tmp_path), True)
    assert (tmp_path / 'ra3ext.allow').exists()
    package.mark_ext(str(tmp_path), False)
    assert not (tmp_path / 'ra3ext.allow').exists()
    package.mark_ext(str(tmp_path), False)           # nothing to remove: fine
    assert package.ModSpec(name='x').ext is False


def test_costly_ext_logs_are_on_only_when_the_mod_names_them(tmp_path):
    # D173: the dock log runs on every setState of every unit; only a mod that names it turns it on
    from modkit import package
    sku = tmp_path / 'x.skudef'
    sku.write_text('')
    args = ['RA3_1.13.game', '-modConfig', str(sku)]
    package.mark_ext(str(tmp_path), True)
    assert harness.ext_wanted(args) and harness.ext_logs(args) == {}
    package.mark_ext(str(tmp_path), True, ('dock',))
    assert harness.ext_logs(args) == {'RA3EXT_DOCK': '1'}
    from missions.dockphase_bench import mission
    assert mission().ext_logs == ('dock',)
    # D174: the target log (tgt: lines) is on only for the benches that read it; aiexpb50 runs without it
    package.mark_ext(str(tmp_path), True, ('target',))
    assert harness.ext_logs(args) == {'RA3EXT_TARGET': '1'}
    from benches.ai.targets.scenes import aipoint_bench
    point = aipoint_bench()["shared"].point
    from benches.ai.production.scenes import aiexpansion_bench
    expansion = aiexpansion_bench()["shared"].mission
    assert 'target' in point('CampPtX', 1).ext_logs and 'target' not in expansion().ext_logs
    # A496: the per-frame unit log, all frames or a window; read back by teamlog.units
    package.mark_ext(str(tmp_path), True, ('units',))
    assert harness.ext_logs(args) == {'RA3EXT_UNITS': '1'}
    package.mark_ext(str(tmp_path), True, ('units10to90',))
    assert harness.ext_logs(args) == {'RA3EXT_UNITS': '10-90'}
    package.mark_ext(str(tmp_path), True, ('save60', 'save'))   # D205: timed CNV_ saves; a bare 'save' is no word
    assert harness.ext_logs(args) == {'RA3EXT_SAVE': 'every60'}
    package.mark_ext(str(tmp_path), True, ('speed4',))
    assert harness.ext_logs(args) == {'RA3EXT_SPEED': '4'}
    package.mark_ext(str(tmp_path), True, ('speedffwd',))
    assert harness.ext_logs(args) == {'RA3EXT_SPEED': 'ffwd'}
    package.mark_ext(str(tmp_path), True, ('uicell', 'aiplan5'))     # D222: unit-panel cell, default every 15 frames
    assert harness.ext_logs(args) == {'RA3EXT_UICELL': '15', 'RA3EXT_AIPLAN': '5'}
    from gameside import teamlog
    (tmp_path / 'ra3ext.log').write_text(
        'unit: frame=12 id=7 own=2 tp=1a x=1.5 y=2.0 z=0.0 hd=0.100 st=1 goal=0 gp=3.0:4.0:0.0 cmd=ffffffff in=0 s=0.0.0.0\n'
        'ucmd: frame=12 id=7 type=x22 src=3 obj=9 p=3.0:4.0:0.0\nunitgone: frame=20 id=7\n'
        'unit: frame=13 id=8 own=2 tp=1a x=1.0 y=1.0 z=0.0 hd=0.000 st=0 goal=0 gp=0.0:0.0:0.0 cmd=0 in=5 s=0.0.0.0\n')
    rows = teamlog.units(str(tmp_path), ids={7})
    assert [(r['kind'], r['frame']) for r in rows] == [('unit', 12), ('order', 12), ('gone', 20)]
    assert rows[0]['gp'] == (3.0, 4.0, 0.0) and rows[0]['x'] == 1.5 and rows[1]['obj'] == 9
    assert [r['in'] for r in teamlog.units(str(tmp_path), frames=(13, 13))] == [5]


def test_ext_summary_counts_the_dll_lines(tmp_path):
    log = tmp_path / 'ra3ext.log'
    assert harness.ext_summary(None) is None and harness.ext_summary(str(log)) is None
    log.write_text('ra3ext loaded pid=1 exe=x.game\r\ncap: name=modules state=ok ok: patched\r\n'
                   'create #1 module=0 object=0 type=42409853 tag=bef51f8e every=30 limit=40 frame=3\r\n'
                   'update module=0 object=0 n=30 frame=33\r\nupdate module=0 object=0 n=60 frame=63\r\n')
    assert harness.ext_summary(str(log)).startswith('ra3ext: ok: patched; 1 create, 2 update (')
    with open(log, 'a') as f:
        f.write('sweep module=0 object=0 node=1 at=1.0,2.0,3.0 laser=0 frame=9\r\n')
    assert harness.ext_summary(str(log)).startswith('ra3ext: ok: patched; 1 create, 2 update, 1 sweep (')


def test_the_probe_check_asks_for_ra3ext_and_its_control_does_not():
    from modkit.build import resolve
    on, _, _ = resolve('engine_ext', '')
    off, check, _ = resolve('engine_extoff', 'a')
    assert on.ext is True and off.ext is False
    for m in (on, off):
        assert len(m.name) + 1 <= 15 and '_' not in m.name      # the build adds the check's letter
    xml = on.units[0].xml
    assert xml.count('<DeletionUpdate id="ModuleTag_CNVLog"') == 1 and 'id="CNVExtProbe"' in xml
    assert {e[0]: e[3] for e in check.expect}['探针'] == 0


def test_the_sweep_check_carries_one_tagged_linear_damage_and_a_laser():
    from benches.weapon.target_effects.checks import engine_sweep
    sweep_bench = engine_sweep()
    missions = sweep_bench['MISSION']
    on, off = missions['engine_sweep'](), missions['engine_sweepoff']()
    assert on.ext is True and off.ext is False
    for m in (on, off):
        assert len(m.name) + 1 <= 15 and '_' not in m.name
        for check in sweep_bench['CHECKS']['engine_sweep'].values():
            assert len(check(m).counters) <= 4
    tag = sweep_bench['shared'].TAG
    for u in on.units[:2]:
        assert u.xml.count(f'<LinearDamageUpdate id="{tag}"') == 1
        assert u.xml.count('<LaserState id=') == 1 and u.xml.count('LaserStateID="1"') == 1
        assert 'ActivateLinearDamageNugget' in u.xml and 'ActivateLaserNugget' in u.xml


def test_the_build_writes_the_plan_only_with_lines_and_the_bench_hands_it_over(tmp_path):
    """D round 135b ("注入摆"): package.mark_plan writes ra3ext_plan.txt next to ra3ext.allow; harness.hand_plan copies
    it into the run folder as ra3ext_cmd.txt before the start (CNVCmd reads it there)."""
    from modkit import package
    mod, run = tmp_path / 'mod', tmp_path / 'run'
    mod.mkdir()
    run.mkdir()
    args = ['game.exe', '-modConfig', str(mod / 'x.skudef')]
    line = 'at 250 pos UNIT - CNV AI Rev Foe 2 3553.0 3304.0'
    package.mark_plan(str(mod), [line])
    assert (mod / package.PLAN).read_text(encoding='ascii') == line + '\n'
    assert harness.hand_plan(args, str(run))
    assert (run / 'ra3ext_cmd.txt').read_text(encoding='ascii') == line + '\n'
    package.mark_plan(str(mod), ())
    assert not (mod / package.PLAN).exists()
    assert not harness.hand_plan(args, str(tmp_path / 'other'))
    assert not package.ra3ext_plan_ok(['x' * 200]) and not package.ra3ext_plan_ok(['a\nb'])


def test_a_test_parts_plan_lines_join_the_missions():
    from modkit import model
    m = model.Mission(inject=['at 1 pos A 0.0 0.0'])
    t = model.Test(inject=['at 2 pos B 0.0 0.0'])
    assert model.merged(m, t).inject == ['at 1 pos A 0.0 0.0', 'at 2 pos B 0.0 0.0']
