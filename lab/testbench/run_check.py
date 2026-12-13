"""Run one cnv check: build it, play it on the bench, judge the counters (bench._cnv_check; run_queue runs this, one
process a check). Run it with the bench's interpreter (../envs/bench_mcp/Scripts/python.exe: pycaw mutes the game).
    python -I -X utf8 run_check.py <mission> <check> [--no-build] [--keep] [--x1] [--ffwd]
--ffwd (or RA3_BENCH_LOGIC=ffwd, which run_queue's runs inherit): the game's own fast-forward, the counters read off
ra3ext's log by logic frame (D262); RA3_BENCH_LOGIC=x1 the same at the game's own speed -- the two give the same rows."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bench  # noqa: E402

if __name__ == '__main__':
    name, check = sys.argv[1], sys.argv[2]
    logic = 'ffwd' if '--ffwd' in sys.argv else os.environ.get('RA3_BENCH_LOGIC') or None
    build, keep = '--no-build' not in sys.argv, '--keep' in sys.argv
    if logic:
        print(bench._cnv_run(name, check, build, keep, logic=logic))
    else:
        run = bench._cnv_run if '--x1' in sys.argv else bench._cnv_check    # x1: the game at its own speed
        print(run(name, check, build, keep))
