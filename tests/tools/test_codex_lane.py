"""codex_lane.landed: only the lane's own pushed commits count as a round that got work (11-30)."""
import importlib.util
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location('codex_lane', ROOT / 'experimental' / 'outsource' / 'codex_lane.py')
lane = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(lane)


def git(cwd, *args):
    return subprocess.run(['git', '-c', 'user.email=t@example.test', '-c', 'user.name=t', '-c', 'commit.gpgsign=false',
                           *args], cwd=cwd, capture_output=True, text=True, check=True).stdout.strip()


def test_landed_counts_only_own_pushed_commits(tmp_path):
    origin, wt, other = tmp_path / 'o.git', tmp_path / 'wt', tmp_path / 'other'
    git(tmp_path, 'init', '--bare', '--initial-branch=main', str(origin))
    git(tmp_path, 'clone', str(origin), str(wt))
    git(wt, 'commit', '--allow-empty', '-m', 'base')
    git(wt, 'push', 'origin', 'HEAD:main')
    git(tmp_path, 'clone', str(origin), str(other))
    before = git(wt, 'rev-parse', 'HEAD')
    git(other, 'commit', '--allow-empty', '-m', 'another line')
    git(other, 'push', 'origin', 'HEAD:main')
    git(wt, 'fetch', 'origin')
    assert not lane.landed(wt, before, git(wt, 'rev-parse', 'origin/main'))
    git(wt, 'rebase', 'origin/main')
    git(wt, 'commit', '--allow-empty', '-m', 'mine, not pushed')
    git(wt, 'fetch', 'origin')
    assert not lane.landed(wt, before, git(wt, 'rev-parse', 'origin/main'))
    git(wt, 'push', 'origin', 'HEAD:main')
    git(wt, 'fetch', 'origin')
    assert lane.landed(wt, before, git(wt, 'rev-parse', 'origin/main'))
