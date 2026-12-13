"""The bench driver (lab/testbench/bench.py): a check's step texts cut down to what the verdict does not
already say, the until condition, the speed a scripted run plays at, a watch's end by game time."""
import importlib.util
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_spec = importlib.util.spec_from_file_location('bench', os.path.join(ROOT, 'lab', 'testbench', 'bench.py'))
bench = sys.modules.setdefault('bench', importlib.util.module_from_spec(_spec))
if not hasattr(bench, 'S'):
    _spec.loader.exec_module(bench)


def test_brief_watch_keeps_span_and_events():
    text = ('box (0, 0, 1280, 720); #1 s1.0 change - [3 12 16 1] | #2 s6.3 change 10.1 CAPTION CHANGED (36.5) '
            '[3 12 16 1] | #3 s11.6 change 8.8 [3 12 14 1] | UNTIL met: c1==0')
    assert bench.brief('bench_watch', text) == '3 frames s1.0..s11.6; #2 s6.3 caption changed; UNTIL met: c1==0'
    assert bench.brief('bench_counters', 's1: 3 | s6: 3') == 'read'
    assert bench.brief('bench_start', 'started X; menu 0 main menu at 22 s; menu 8 in game at 39 s; in game') \
        == 'started X; in game'


def test_logic_counters_rows_by_logic_frame(tmp_path):
    """D262: ra3ext's ctr: lines -> bench_counters' text by logic frame (the same at x1 and fast-forward), cut at the
    watches' end, a short line padded with '?'; build.parse_counters reads them as logic seconds."""
    log = tmp_path / 'ra3ext.log'
    log.write_text('cap: name=ctr state=ok\nctr: frame=15 v=? 0 0\nunit: frame=20\nctr: frame=30 v=4 1 2\n'
                   'ctr: frame=45 v=4\nctr: frame=60 v=9 9 9\n', encoding='utf-8')
    text = bench.logic_counters(str(log), 3, 45)
    assert text == '#0 s1 f15: ? 0 0 | #0 s2 f30: 4 1 2 | #0 s3 f45: 4 ? ?'
    import test_plans  # noqa: F401  (puts lab/core on the path)
    from modkit import build
    assert build.parse_counters(text) == [(1.0, [None, 0, 0]), (2.0, [4, 1, 2]), (3.0, [4, None, None])]
    assert bench.logic_counters(str(tmp_path / 'none.log'), 3, 45).startswith('BENCH:')
    # D263: from the end line (Mission Won / Lost up) to the watches' end, rows of no counters: build's ENDED
    log.write_text('ctr: frame=15 v=1 2 3\nctr: frame=30 end=won\nctr: frame=30 v=1 2 3\nctr: frame=45 v=1 2 3\n',
                   encoding='utf-8')
    assert bench.logic_ended(str(log)) and not bench.logic_ended(str(tmp_path / 'none.log'))
    readings = build.parse_counters(bench.logic_counters(str(log), 3, 60))
    assert readings == [(1.0, [1, 2, 3]), (2.0, [None] * 3), (3.0, [None] * 3), (4.0, [None] * 3)]
    assert build.judge(type('T', (), {'counters': [], 'expect': [('ENDED', 4, '', None)]}), readings)[0][0]


def test_until():
    assert bench.until_met('c1==0|c4==0', [2, 0, 5, 0]) == 'c4==0'
    assert bench.until_met('c1==0', [2, None]) is None


def test_cnv_check_runs_the_mission_sped_up(monkeypatch):
    """A check's steps run at CHECK_SPEED from bench_start on, the harness back at x1 after."""
    import json
    plan = {'mod': 'CampX', 'steps': [['bench_start', {'mod': 'CampX'}], ['bench_watch', {'seconds': 5}]]}
    monkeypatch.setattr(bench, 'lab', lambda *a, **k: (0, 'PLAN ' + json.dumps(plan) if '--plan' in a
                                                           else 'RESULT PASS'))
    seen = []
    monkeypatch.setattr(bench, 'bench_start', lambda **a: seen.append(bench.harness.SPEED) or 'started')
    monkeypatch.setattr(bench, 'bench_watch', lambda **a: seen.append(bench.harness.SPEED) or ['1 frame'])
    monkeypatch.setattr(bench.harness, 'SPEED', 1.0)
    monkeypatch.setattr(bench, 'CHECK_SPEED', 8.0)
    assert 'RESULT PASS' in bench._cnv_check('x', 'win', True, False)
    assert seen == [8.0, 8.0] and bench.harness.SPEED == 1.0


def test_watch_ends_by_game_time(monkeypatch):
    """With ra3ext's frames a watch of 10 s ends at 150 logic frames on, not 10 wall seconds (review pp #3: the game
    ran ~7 frames a wall second, a check's window after the wall end went unread and was judged FAIL)."""
    from PIL import Image

    class Game:
        view, t = None, 0.0
        window = resume = pause = speed_up = lambda self, *a: None
        second = lambda self: self.t                                    # noqa: E731
        def run_for(self, s): self.t += s                               # noqa: E301,E704
        def frame(self, note):                                          # noqa: E301
            self.frames.append({'second': self.t, 'frame': round(self.t * 7)})
            return len(self.frames), Image.new('RGB', (1280, 720))
    monkeypatch.setattr(bench, 'S', Game())
    bench.S.frames = []
    rows = bench.bench_watch(seconds=10, every=2, sheet=False)[0].split(' | ')
    assert rows[-1].startswith('#12 s22.0 f154')


def test_run_steps_saves_pictures_and_stops_at_the_end(monkeypatch, tmp_path, capsys):
    """build.py --check's runner (was bench_client over the MCP): a line a step, the picture saved, a failed start
    ends the list, the game stopped whatever happens, at CHECK_SPEED meanwhile."""
    from PIL import Image
    seen, game = [], type('G', (), {'p': None})()
    monkeypatch.setattr(bench, 'S', game)

    def start(**a):
        game.p = object()
        seen.append(bench.harness.SPEED)
        return ['started', Image.new('RGB', (8, 8))]
    monkeypatch.setattr(bench, 'bench_start', start)
    monkeypatch.setattr(bench, 'bench_counters', lambda **a: 's1: 3')
    monkeypatch.setattr(bench, 'safe_stop', lambda: seen.append('stop') or 'stopped')
    monkeypatch.setattr(bench.harness, 'SPEED', 1.0)
    monkeypatch.setattr(bench, 'CHECK_SPEED', 8.0)
    bench.run_steps([['bench_start', {'mod': 'CampX'}], ['bench_counters', {'lines': 1}]], str(tmp_path))
    out = capsys.readouterr().out
    assert (tmp_path / '01_bench_start.png').exists() and '2 bench_counters {"lines": 1} => s1: 3' in out
    assert seen == [8.0, 'stop'] and bench.harness.SPEED == 1.0
    monkeypatch.setattr(bench, 'bench_start', lambda **a: 'BENCH: RA3 is running')
    game.p = None
    bench.run_steps([['bench_start', {'mod': 'CampX'}], ['bench_counters', {'lines': 1}]], str(tmp_path))
    assert 'bench_counters' not in capsys.readouterr().out


def test_testbench_needs_no_mcp():
    """ra3bench retired 2026-12-12: the bench is plain Python, no MCP server or client left in it."""
    folder = os.path.join(ROOT, 'lab', 'testbench')
    for name in os.listdir(folder):
        if name.endswith('.py'):
            src = open(os.path.join(folder, name), encoding='utf-8').read()
            assert 'from mcp' not in src and 'import mcp' not in src, name
