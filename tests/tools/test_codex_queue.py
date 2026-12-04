"""Exercise queue admission without launching Codex."""

import importlib.util
import json
import os
from pathlib import Path
import sys
import time
from types import SimpleNamespace

import pytest


ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location('codex_queue', ROOT / 'experimental' / 'outsource' / 'codex_queue.py')
queue_runner = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(queue_runner)


@pytest.fixture
def paused_queue(tmp_path, monkeypatch):
    queue = tmp_path / 'shared' / 'codex_queue_b'
    queue.mkdir(parents=True)
    flag = queue.parent / 'codex_pause.json'
    flag.write_text(json.dumps({'who': 'test', 'since': time.time(), 'reason': 'test landing'}), encoding='utf-8')
    monkeypatch.setattr(queue_runner, 'STATE_DIR', str(tmp_path / 'logs'))
    return queue, flag


@pytest.mark.parametrize('lane', [None, 'x'])
def test_waits_for_pause_to_clear(paused_queue, monkeypatch, capsys, lane):
    queue, flag = paused_queue
    running = queue / 'running.json'
    argv = ['codex_queue.py', str(queue), '--hours', '1']
    if lane:
        argv.extend(['--lane', lane])
    else:
        (queue / '01-demo.md').touch()
    monkeypatch.setattr(sys, 'argv', argv)
    now = 0
    events = []

    def sleep(seconds):
        nonlocal now
        assert not running.exists()
        assert flag.exists()
        events.append(seconds)
        flag.unlink()
        now += seconds

    def run_job(job):
        nonlocal now
        assert not flag.exists()
        assert json.loads(running.read_text(encoding='utf-8'))['job'] == job
        events.append(job)
        now += 3600

    def run_lane(command, **kwargs):
        assert Path(command[4]).name == 'codex_lane.py'
        run_job(f'lane {command[5]}')
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(queue_runner, 'time', SimpleNamespace(time=lambda: now, sleep=sleep))
    monkeypatch.setattr(queue_runner, 'run_one', lambda brief, *_: run_job(Path(brief).name))
    monkeypatch.setattr(queue_runner, 'subprocess', SimpleNamespace(run=run_lane))
    queue_runner.main()
    assert events == [60, f'lane {lane}' if lane else '01-demo.md']
    assert not running.exists()
    assert 'checking again in 60 seconds' in capsys.readouterr().out


def test_ignores_stale_pause(paused_queue, monkeypatch, capsys):
    queue, flag = paused_queue
    stale = time.time() - (3 * 60 * 60 + 1)
    os.utime(flag, (stale, stale))
    brief = queue / '01-demo.md'
    brief.touch()
    monkeypatch.setattr(sys, 'argv', ['codex_queue.py', str(queue), '--hours', '1'])
    times = iter([0, 0, 3600])
    monkeypatch.setattr(queue_runner, 'time', SimpleNamespace(time=lambda: next(times)))
    started = []
    monkeypatch.setattr(queue_runner, 'run_one', lambda path, *_: started.append(Path(path)))
    queue_runner.main()
    assert started == [brief]
    assert flag.exists()
    assert 'Ignoring stale pause flag' in capsys.readouterr().out
