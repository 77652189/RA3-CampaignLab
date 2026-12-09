"""play.py run on the bench walks the menus into the mission through the harness (D202: left on the main menu, a run
logged nothing of the mission); the harness's ra3ext log comes home to the run folder."""
import importlib.util
import sys
import types
from pathlib import Path

_spec = importlib.util.spec_from_file_location('play', Path(__file__).resolve().parents[2] / 'experimental' / 'cnv' / 'play.py')
play = importlib.util.module_from_spec(_spec)       # by its path: no sys.path edit
_spec.loader.exec_module(play)


def test_a_walked_run_passes_the_log_words_and_brings_the_log_home(tmp_path, monkeypatch):
    seen = {}

    class Session:
        def start(self, mod, hold):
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
