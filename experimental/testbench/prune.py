"""Delete test-bench leftovers that can be rebuilt, oldest first, to keep the disk from filling.

  python -I -X utf8 experimental/testbench/prune.py           # dry run: what would go
  python -I -X utf8 experimental/testbench/prune.py --apply   # delete

Rule (user 12-02: "限制总占用大小，如果接近满了自动删除最早的"): bench leftovers together stay under CAP_GB and
the system drive keeps MIN_FREE_GB free; past either line the oldest go first. What counts as a leftover:
- Documents/Red Alert 3/Mods/<name>: mods the bench builds (Camp*, or holding cnv_map.json / Play_<name>.bat).
  cnv_check rebuilds them on demand. Mods the player launches (KEEP) and anything else are never touched, nor
  is the folder while the game runs (AGENTS.md: no writes to Mods then).
- work/testbench/runs/*: archived frames of bench runs.
Nothing changed in the last FRESH_HOURS goes (a run may be using it).
"""
import os, shutil, subprocess, sys, time
sys.path.insert(0, os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'campaign')))
import labpaths  # noqa: E402

CAP_GB = 200
MIN_FREE_GB = 100
FRESH_HOURS = 3
KEEP = ("CampShell", "CampA4Demo")  # prefixes the player launches by hand
GAME = ("ra3_1.12.game", "ra3_1.13.game", "ra3ep1_1.0.game", "ra3ep1_1.1.game")

HOME = os.path.expanduser("~")
MODS = os.path.join(HOME, "Documents", "Red Alert 3", "Mods")
RUNS = os.path.join(labpaths.WORK, 'testbench', 'runs')
GB = 2 ** 30


def newest_and_size(path):
    newest, size = os.path.getmtime(path), 0
    for root, _, files in os.walk(path):
        for f in files:
            try:
                st = os.stat(os.path.join(root, f))
            except OSError:
                continue
            newest = max(newest, st.st_mtime)
            size += st.st_size
    return newest, size


def has_link(path):
    """A link or junction inside: rmtree could reach through it (AGENTS.md red line), so never delete."""
    for root, dirs, _ in os.walk(path):
        if any(os.path.islink(os.path.join(root, d)) or os.path.isjunction(os.path.join(root, d)) for d in dirs):
            return True
    return False


def is_bench_mod(path):
    name = os.path.basename(path)
    if name.startswith(KEEP):
        return False
    return name.startswith("Camp") or any(
        os.path.exists(os.path.join(path, f)) for f in ("cnv_map.json", f"Play_{name}.bat"))


def game_running():
    try:
        out = subprocess.run(["tasklist"], capture_output=True, text=True, errors="replace").stdout.lower()
    except OSError:
        return True  # can't tell: treat Mods as in use
    return any(g in out for g in GAME)


def leftovers(skip_mods=False):
    """(newest mtime, size, path) of every bench leftover."""
    out = []
    if os.path.isdir(MODS) and not skip_mods:
        for name in os.listdir(MODS):
            p = os.path.join(MODS, name)
            if os.path.isdir(p) and is_bench_mod(p):
                out.append((*newest_and_size(p), p))
    if os.path.isdir(RUNS):
        for name in os.listdir(RUNS):
            p = os.path.join(RUNS, name)
            if os.path.isdir(p):
                out.append((*newest_and_size(p), p))
    return out


def pick(items, free, now, cap=CAP_GB * GB, min_free=MIN_FREE_GB * GB, fresh=FRESH_HOURS * 3600):
    """Oldest first, while the leftovers' total is over cap or the drive's free space under min_free."""
    total = sum(s for _, s, _ in items)
    chosen = []
    for newest, size, p in sorted(items):
        if total <= cap and free >= min_free:
            break
        if now - newest < fresh:
            break
        chosen.append((p, size))
        total -= size
        free += size
    return chosen


def candidates():
    skip_mods = game_running()
    return pick(leftovers(skip_mods), shutil.disk_usage(HOME).free, time.time())


def main():
    apply = "--apply" in sys.argv
    n = total = failed = 0
    for p, size in candidates():
        if has_link(p):
            continue
        if apply:
            try:
                shutil.rmtree(p)
            except OSError:
                failed += 1
                continue
        n += 1
        total += size
    verb = "deleted" if apply else "would delete"
    print(f"{verb} {n} folders, {total / GB:.1f} GB" + (f", {failed} failed (in use?)" if failed else ""))


if __name__ == "__main__":
    main()
