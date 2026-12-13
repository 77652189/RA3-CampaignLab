"""play.py run on the bench walks the menus into the mission through the harness (D202: left on the main menu, a run
logged nothing of the mission); the harness's ra3ext log comes home to the run folder."""
import importlib.util
import sys
import types
from pathlib import Path

_spec = importlib.util.spec_from_file_location('gameside.play', Path(__file__).resolve().parents[2] / 'lab' / 'core' / 'gameside' / 'play.py')
play = importlib.util.module_from_spec(_spec)       # by its path: no sys.path edit
_spec.loader.exec_module(play)


def test_a_walked_run_passes_the_log_words_and_brings_the_log_home(tmp_path, monkeypatch):
    seen = {}

    class Session:
        def start(self, mod, hold, steps=None):
            seen.update(mod=mod, hold=hold, ext=self.ext, env=self.ext_env)
            self.ext_log, self.run_dir, self.log = str(tmp_path / 'bench.log'), 'bench', ['in game at 9 s']
            Path(self.ext_log).write_text('scr: frame=1 tf=T n=1 name=x\n', encoding='utf-8')
            self.p = types.SimpleNamespace(poll=lambda: None)      # still up when the seconds run out
            return {'pid': 7}

        def stop(self):
            seen['stopped'] = True

    monkeypatch.setitem(sys.modules, 'harness', types.SimpleNamespace(Session=Session, BenchError=RuntimeError))
    log = tmp_path / 'run.log'
    got = play._walked('M', 0, True, {'RA3EXT_SCRIPTS': '1'}, str(log))
    assert seen == dict(mod='M', hold=False, ext=True, env={'RA3EXT_SCRIPTS': '1'}, stopped=True)
    assert got['inject'] == 'yes' and 'exit' not in got and got['bench_run'] == 'bench'
    assert log.read_text(encoding='utf-8').startswith('scr:')


def test_at_loads_the_nearest_earlier_save_of_the_newest_run_on_the_main_menu(tmp_path, monkeypatch):
    for run, frames in (('20261201-000000-M', (300, 900)), ('20261202-000000-M', (300, 600, 1200)),
                        ('20261203-000000-Other', (900,))):
        (tmp_path / run / 'saves').mkdir(parents=True)
        for f in frames:
            (tmp_path / run / 'saves' / f'CNV_f{f}.RA3Campaign').write_bytes(b'')
    monkeypatch.setattr(play, 'RUNS', str(tmp_path))
    assert play.at_frame('1:00') == 900 and play.at_frame('45') == 675
    assert play.nearest_save('M', 900)[0] == 600 and play.nearest_save('M', 299) is None
    (tmp_path / '20261204-000000-M' / 'saves').mkdir(parents=True)     # D207: a skirmish's saves, kept apart
    (tmp_path / '20261204-000000-M' / 'saves' / 'CNV_f450.RA3Skirmish').write_bytes(b'')
    assert play.nearest_save('M', 900)[0] == 600 and play.nearest_save('M', 900, '.RA3Skirmish')[0] == 450
    seen = {}

    class Session:
        def start(self, mod, hold, steps=None):
            seen.update(steps=steps)
            self.ext_log, self.run_dir, self.log = str(tmp_path / 'bench.log'), 'bench', []
            Path(self.ext_log).write_text('clk: frame=900 back to x1\n', encoding='utf-8')
            self.p = types.SimpleNamespace(poll=lambda: None)
            return {'pid': 7}

        def stop(self):
            pass

    (tmp_path / 'nav.json').write_text('[{"name": "main menu", "actions": [["click", 1, 2]]}, {"name": "next"}]')
    monkeypatch.setitem(sys.modules, 'harness', types.SimpleNamespace(Session=Session, BenchError=RuntimeError,
                                                                      nav=types.SimpleNamespace(OUT=str(tmp_path))))
    go = tmp_path / 'load.req'
    got = play._walked('M', 1.5, True, {'RA3EXT_SPEED': 'ffwd~900'}, str(tmp_path / 'run.log'), str(go))
    assert seen['steps'] == [{'name': 'main menu', 'actions': []}] and go.exists() and got['x1_at']


def test_the_desktop_shortcut_opens_the_launchers_window():
    """launcher.md R5 E1 (D251): the shortcut runs this play.py's gui on Steam with the windowless Python, not the old HTA."""
    spec = importlib.util.spec_from_file_location('gameside.launcher', Path(play.__file__).with_name('gameside/launcher.py'))
    launcher = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(launcher)
    pyw, args, wd = launcher.shortcut_target(r'C:\Py\python.exe')
    path, rest = args[1:].split('" ', 1)
    assert (pyw, Path(path), rest.split(), Path(wd)) == (r'C:\Py\pythonw.exe', Path(play.__file__), ['gui', '--game', 'steam'],
                                                         Path(play.__file__).parent)
