"""experimental/testbench/prune.py loads and points at the bench folders.

The daily ra3-prune-bench task runs it with --apply; a typo in a module-level line (11-10, `os.path.joinlabpaths`)
made every run die at import for four days and the test mods filled the disk. Importing it here catches that.
"""
import importlib.util
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location('prune', ROOT / 'experimental' / 'testbench' / 'prune.py')
prune = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(prune)


def test_runs_is_the_bench_archive():
    assert Path(prune.RUNS).parts[-2:] == ('testbench', 'runs')


def test_mods_is_the_game_mod_folder():
    assert Path(prune.MODS).parts[-3:] == ('Documents', 'Red Alert 3', 'Mods')


def test_player_mods_are_kept():
    assert 'CampShell' in prune.KEEP and 'CampA4Demo' in prune.KEEP
    assert callable(prune.candidates) and callable(prune.main)


def test_oldest_go_first_until_under_cap_and_free_enough():
    day, gb = 86400, prune.GB
    items = [(3 * day, 40 * gb, 'mid'), (1 * day, 40 * gb, 'old'), (5 * day, 40 * gb, 'new')]
    now = 10 * day
    # 120 over a cap of 100: only the oldest goes
    assert [p for p, _ in prune.pick(items, 500 * gb, now, cap=100 * gb, min_free=0)] == ['old']
    # under the cap but the drive is short: oldest first until free reaches the line
    assert [p for p, _ in prune.pick(items, 30 * gb, now, cap=999 * gb, min_free=100 * gb)] == ['old', 'mid']
    # nothing over either line: nothing goes
    assert prune.pick(items, 500 * gb, now, cap=999 * gb, min_free=0) == []
    # fresh ones never go, even when still over
    assert [p for p, _ in prune.pick(items, 0, 5 * day + 60, cap=0, min_free=0, fresh=2 * day)] == ['old', 'mid']


def test_only_bench_built_mods_count(tmp_path):
    for name, files in (('MGTown150Walk', ['cnv_map.json']), ('CampPlan07Shots', []), ('CampShellEn', []),
                        ('HDTex', ['launch_hdtex.bat']), ('A1Old214Sight', ['Play_A1Old214Sight.bat'])):
        (tmp_path / name).mkdir()
        for f in files:
            (tmp_path / name / f).write_text('')
    assert sorted(n.name for n in tmp_path.iterdir() if prune.is_bench_mod(str(n))) == [
        'A1Old214Sight', 'CampPlan07Shots', 'MGTown150Walk']
