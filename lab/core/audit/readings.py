"""Bench readings as data (ADR 0035 2): beside the bench's check, read by one conformance
runner (tests/conformance/test_readings.py) that runs each scene once and checks every reading of it in that run.

A file is a list of [[reading]] tables. A merged bench directory's readings.toml gives each reading the logical bench
whose CHECKS make its (first) scene's build (bench_of_build: the folder's bench factories run, so lab/core must
be on sys.path). A legacy checks/<bench>.readings.toml takes it from its filename.

    [[reading]]
    id = "crush_keeps_all_four_tanks_alive"            # unique for the logical bench
    scene = {build = "aicrush1", check = "a", until = 35}
    bench = "坦克数 4 at s28-s33 (bench 2026-11-09)"      # what the bench read
    proves = "simai team attack: Crush -- the tanks survive the run-over"   # which module's which rule
    expect = "win(28, 33, '坦克数') == [4] * 6"         # or a list: every one must hold
    mismatch = "sim 4, 4, 3, 2, 2, 1 guards at s28-33; bench 0"   # only when the simulator does not match yet

- scene: one run, its counters once a second; until is the mission seconds the run goes to. Several readings of the
  same (build, check) share one run: it goes to the longest until and each reading sees its rows as a run to its own
  until would have given (the world advances frame by frame, so a run stopped at 35 is a prefix of one to 76).
  Three optional keys say how the simulator is run, and a run is one (build, check, script, shot_clock, blocks):
  readings that differ in any get a run each; a key written out at its default is no option (the same run).
    script = "不打"       the player's script of events (sim.py's 剧本, one event a line or ';' between: "5 摧毁 camp");
                          default "" (no player orders); "不打": the player's units hold fire (Sim.combat)
    shot_clock = true     sim.Sim.shot_clock: the frame clock (discrete shots, movement between script frames);
                          default false (the benched coarse tick)
    blocks = []           which of A's blocks the AI brains get (simai.SimAI blocks, each of BLOCKS at most once, in
                          any order); default all of them; [] = the opening, states and teams only (the opening benches)
    teams = true          the AI brains keep their team trail (simai record, the model's Brain.snap) for teams()
                          and orders() below -- the bench's side is its ext log's team: / cmd: lines; default false
    seeds = [1, ..., 8]   one run per AI seed (simai.SimAI seed), for a bench read once whose outcome is a draw: the
                          scene's name is bound to the list of Run (.rows .times .counters .teams ...), one a seed,
                          `rows` to `runs`; assert the bench value lies in spread(f) and the rule holds in most,
                          share(pred) -- never what one seed draws; default [1] (one run, rows as usual)
- scenes = {name = {build, check, until}, ...} for a reading comparing runs: each name is bound to that run's rows
  (script / shot_clock / blocks as in scene, each scene its own).
- each = [{build = "aiowt", plants = 0}, ...]: one reading per entry, id[build]; build (and check / until / script /
  shot_clock / blocks) replace the scene's, mismatch replaces the reading's for that entry, the other keys are names
  the expressions can use; an entry that sets a
  run option adds it to its id: id[build~script=...~shot_clock], blocks in BLOCKS order (~blocks=targets+micro,
  ~blocks=none for []). With scenes, an entry key naming a scene takes a
  table that overrides that scene's keys (each = [{got = {build = "aiidle30"}}, ...]), id[the overridden scenes'
  builds, as above]; every entry overrides at least one scene, the other keys are names as above.
- let = {name = "expression", ...}: evaluated in order before expect (lambdas welcome).
- item = "脚本动作 TEAM_HUNT" (or a list of them): the inventory items (inventory.py) the reading proves, "<part>
  <name>": the part one of inventory.PARTS, the name as the inventory lists it (no spaces in either). A reading with
  no mismatch mark makes each one 已对拍 (inventory.declared_items) -- for an item whose name the bench's source never
  says (a module, a command button); tests/test_inventory.py checks every declared item exists. load gives `items`,
  a list ([] when the key is absent), the same for every each entry.
- mismatch: the reading is checked in the same run, expected not to hold (expect evaluates false); if it holds the
  runner says so (drop the mark). Write both numbers. A reading that raises (in let or expect: an index past the end,
  a second missing) is a problem, mismatch mark or not: a run that breaks is never "still off".
  Use {xfail = "reason and note path"} to report the verified mismatch as a strict pytest xfail.
- mismatch_nomodel = "why, both numbers": the same mark only where the engine model is not on this computer (the plan
  simulator's own path: run_group(..., model=False)); with the model the reading must hold as written. A non-empty
  string. Not for a scene that hands a player to the AI: that one is skipped without the model (simai.NoModel).

Expressions see: rows (list of {counter label: value}, row i ~ mission second i + 1), times (each row's mission
second), first(key, pred=None, rows=rows), vals(rows) (each row's values in counter order), win(t0, t1, key)
(the key's values at the whole mission seconds in t0..t1, asserting every one is there; a bench frame f is
f / 15), counter(name, scene=None) (a script
counter's value at until, by its name in the scripts: shown on the counter display or not), verdicts(scene=None)
(the check's own expectations judged on the rows to until, build.judge: [(ok, text)]), teams(scene=None) (with
teams = true: every AI frame's team rows to until, the model's Brain.snap rows: frame, state_key, state, foe_id,
members, ...; [] without), orders(scene=None) (with teams = true: every order the AI's blocks gave, rec['orders']:
frame, member, kind, target, point; [] without), heading(role, scene=None) (a living cast member's hull angle in
degrees at until), the scene names, the each-entry keys, and the builtins. With scenes, counter / verdicts name
the scene. A seeded scene gives no times / win and counter() etc.: read them off each Run; share(pred, runs=runs) the
share of its Runs pred holds on, spread(f, runs=runs) (min, max) of f over them."""
import collections
import math
import os
import tomllib
from pathlib import Path

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHECKS = os.path.join(HERE, 'checks')
SUFFIX = '.readings.toml'
KEYS = {'id', 'scene', 'scenes', 'each', 'bench', 'proves', 'expect', 'mismatch', 'mismatch_nomodel', 'let', 'item'}
NEEDED = {'id', 'bench', 'proves', 'expect'}
BLOCKS = ('targets', 'defense', 'micro', 'specials')   # simai.BLOCKS (checked by tests/tools/test_readings_format.py)
# how the simulator runs a scene: name -> (its TOML type, its default as a run key holds it)
RUN_OPTS = {'script': (str, ''), 'shot_clock': (bool, False), 'blocks': (list, BLOCKS), 'teams': (bool, False),
            'seeds': (list, (1,))}
SCENE_KEYS = {'build', 'check', 'until'} | set(RUN_OPTS)


class ReadingError(ValueError):
    pass


def files(folder=None):
    old = sorted(os.path.join(folder or CHECKS, f) for f in os.listdir(folder or CHECKS) if f.endswith(SUFFIX))
    return old if folder is not None else old + sorted(map(str, (Path(HERE) / 'benches').glob('*/*/readings.toml')))


def bench_of(path):
    """benches/ai/tactics/readings.toml#engine_aicrush -> engine_aicrush (the check module it sits beside)."""
    return os.path.basename(path)[:-len(SUFFIX)]


def bench_of_build(folder, _cache={}):
    """{build: logical bench} of a merged folder (benches/<domain>/<group>): which factory's CHECKS has the build."""
    if folder not in _cache:
        from modkit import registry
        stems = [p.stem for p in (Path(folder) / 'checks.py', Path(folder) / 'scenes.py')
                 if p.is_file() and 'BENCHES' in registry.declared(p)]
        dotted = '.'.join(Path(folder).resolve().relative_to(HERE).parts)
        _cache[folder] = {b: bench for s in stems for bench, t in registry.entries(f'{dotted}.{s}')
                          for b in t.get('CHECKS', {})}
    return _cache[folder]


def _scene(d, where):
    """(build, check, until, opts): opts the run options set to other than their default, ((name, value), ...)."""
    if not isinstance(d, dict) or set(d) - SCENE_KEYS or 'build' not in d or 'until' not in d:
        raise ReadingError(f'{where}: a scene is {{build, check, until[, {", ".join(sorted(RUN_OPTS))}]}}, got {d!r}')
    for k, (kind, _) in RUN_OPTS.items():
        if k in d and type(d[k]) is not kind:
            raise ReadingError(f'{where}: {k} is a {kind.__name__}, got {d[k]!r}')
    if 'blocks' in d and (set(d['blocks']) - set(BLOCKS) or len(set(d['blocks'])) != len(d['blocks'])):
        raise ReadingError(f'{where}: blocks names each of {list(BLOCKS)} at most once, got {d["blocks"]!r}')
    if 'seeds' in d and (not d['seeds'] or any(type(s) is not int for s in d['seeds'])
                         or len(set(d['seeds'])) != len(d['seeds'])):
        raise ReadingError(f'{where}: seeds is a list of distinct ints, got {d["seeds"]!r}')
    vals = {k: _opt_value(k, d[k]) for k in RUN_OPTS if k in d}
    opts = tuple((k, vals[k]) for k in sorted(vals) if vals[k] != RUN_OPTS[k][1])
    return (d['build'], d.get('check', ''), float(d['until']), opts)


def _opt_value(k, v):
    """A run option as a run key holds it: blocks a tuple in BLOCKS order (how the list was written is no matter)."""
    return tuple(b for b in BLOCKS if b in v) if k == 'blocks' else tuple(v) if k == 'seeds' else v


def _opt_text(k, v):
    """A run option in an id: ~shot_clock, ~script=..., ~blocks=targets+micro (~blocks=none for [])."""
    if v is True:
        return f'~{k}'
    if k in ('blocks', 'seeds'):
        return f'~{k}=' + ('+'.join(map(str, _opt_value(k, v))) or 'none')
    return f'~{k}={v}'


def _tag(scene, entry):
    """An each entry's id suffix: the scene's build, then the run options the entry sets (~script=..., ~shot_clock)."""
    return str(scene.get('build')) + ''.join(_opt_text(k, entry[k]) for k in sorted(RUN_OPTS) if k in entry)


def _items(value, where):
    """item = "<part> <name>" or a list of them -> [(part, name), ...]."""
    vals = value if isinstance(value, list) else [value]
    out = []
    for v in vals:
        bits = v.split(' ') if isinstance(v, str) else []
        if len(bits) != 2 or not all(bits):
            raise ReadingError(f'{where}: an item is "<part> <name>" (one space, neither empty), got {v!r}')
        out.append(tuple(bits))
    if not out:
        raise ReadingError(f'{where}: item lists no item')
    return out


def run_key(scene):
    """The run a scene is a snapshot of: (build, check, opts) -- its until left out."""
    return scene[:2] + scene[3:]


def load(path):
    """The file's readings, `each` expanded: [{id, bench_file, scenes {name: (build, check, until)}, single, expect
    [..], let {..}, vars {..}, items [(part, name)], mismatch, bench, proves}]."""
    with open(path, 'rb') as f:
        data = tomllib.load(f)
    if set(data) - {'reading'}:
        raise ReadingError(f'{path}: only [[reading]] tables, got {sorted(set(data) - {"reading"})}')
    merged = os.path.basename(path) == 'readings.toml'
    out, seen = [], set()
    for i, r in enumerate(data.get('reading', [])):
        where = f'{os.path.basename(path)} reading {i + 1} ({r.get("id")})'
        if set(r) - KEYS or NEEDED - set(r):
            raise ReadingError(f'{where}: unknown {sorted(set(r) - KEYS)} / missing {sorted(NEEDED - set(r))}')
        if ('scene' in r) == ('scenes' in r):
            raise ReadingError(f'{where}: one of scene / scenes')
        bench_id = None if merged else bench_of(path)
        mismatch = r.get('mismatch')
        if isinstance(mismatch, dict) and not (
            set(mismatch) == {'xfail'} and isinstance(mismatch['xfail'], str) and mismatch['xfail'].strip()
        ):
            raise ReadingError(f'{where}: mismatch table must contain only xfail, a non-empty reason string')
        if 'mismatch_nomodel' in r and not (isinstance(r['mismatch_nomodel'], str) and r['mismatch_nomodel'].strip()):
            raise ReadingError(f'{where}: mismatch_nomodel is the reason, a non-empty string')
        expect = r['expect'] if isinstance(r['expect'], list) else [r['expect']]
        for e in expect + list(r.get('let', {}).values()):
            compile(e, where, 'eval')
        items = _items(r['item'], where) if 'item' in r else []
        for entry in r.get('each', [None]):
            one = {'expect': expect, 'let': dict(r.get('let', {})), 'vars': {},
                   'items': list(items),
                   'mismatch': mismatch, 'mismatch_nomodel': r.get('mismatch_nomodel'),
                   'bench': r['bench'], 'proves': r['proves'], 'id': r['id']}
            if 'scene' in r:
                sc = dict(r['scene'])
                if entry is not None:
                    sc.update({k: v for k, v in entry.items() if k in SCENE_KEYS})
                    one['vars'] = {k: v for k, v in entry.items() if k not in SCENE_KEYS | {'mismatch'}}
                    one['mismatch'] = entry.get('mismatch', mismatch)
                    one['id'] = f'{r["id"]}[{_tag(sc, entry)}]'
                one['scenes'], one['single'] = {'rows': _scene(sc, where)}, True
            else:
                scs = {n: dict(s) if isinstance(s, dict) else s for n, s in r['scenes'].items()}
                if entry is not None:
                    over = [k for k in entry if k in scs]
                    if not over or set(entry) & SCENE_KEYS or any(not isinstance(entry[k], dict) for k in over):
                        raise ReadingError(f'{where}: an each entry of scenes overrides a scene by name with a table '
                                           f'({sorted(scs)}), got {entry!r}')
                    for k in over:
                        scs[k].update(entry[k])
                    one['vars'] = {k: v for k, v in entry.items() if k not in scs}
                    one['id'] = f'{r["id"]}[{",".join(_tag(scs[k], entry[k]) for k in over)}]'
                one['scenes'] = {n: _scene(s, where) for n, s in scs.items()}
                one['single'] = False
            if bench_id is None:      # the table's bench: its first entry's first scene's build
                build = next(iter(one['scenes'].values()))[0]
                bench_id = bench_of_build(os.path.dirname(path)).get(build)
                if bench_id is None:
                    raise ReadingError(f'{where}: no bench beside it checks build {build!r}')
            one['bench_file'] = bench_id
            key = (bench_id, one['id'])
            if key in seen:
                raise ReadingError(f'{where}: id {one["id"]} twice')
            seen.add(key)
            out.append(one)
    return out


def located(folder=None):
    """(path, reading) in logical bench order, preserving table order within each bench."""
    found = [(p, r) for p in files(folder) for r in load(p)]
    seen = set()
    for p, r in sorted(found, key=lambda pair: pair[1]['bench_file']):
        key = (r['bench_file'], r['id'])
        if key in seen:
            raise ReadingError(f'{p}: duplicate reading {key!r}')
        seen.add(key)
        yield p, r


def load_all(folder=None):
    return [r for _, r in located(folder)]


def groups(readings):
    """Readings in groups that share runs (a comparison joins its scenes' groups): [(sorted run keys, readings)],
    a run key (build, check, opts) (run_key). Each group is one conformance test: its runs once, all its readings."""
    parent = {}

    def find(k):
        while parent.setdefault(k, k) != k:
            k = parent[k]
        return k
    for r in readings:
        keys = [run_key(s) for s in r['scenes'].values()]
        for k in keys[1:]:
            parent[find(k)] = find(keys[0])
        find(keys[0])
    out = {}
    for r in readings:
        out.setdefault(find(run_key(next(iter(r['scenes'].values())))), []).append(r)
    res = []
    for rs in out.values():
        keys = sorted({run_key(s) for r in rs for s in r['scenes'].values()})
        res.append((keys, rs))
    return sorted(res, key=lambda g: g[0])


def test_id(keys, group):
    """A group's conformance test id: its first reading's bench and its runs' labels (affected_tests.py picks by it)."""
    return f'{group[0]["bench_file"]}:' + '+'.join(label(k) for k in keys)


def untils(readings):
    """{run key (build, check, opts): sorted untils the readings ask of it}."""
    out = {}
    for r in readings:
        for s in r['scenes'].values():
            out.setdefault(run_key(s), set()).add(s[2])
    return {k: sorted(v) for k, v in out.items()}


def snapshots(start, advance, rows_of, wanted):
    """Run each (build, check, opts) once: start(build, check, **opts) -> world (no keyword for a scene with the
    default options), advance(world, frames), rows_of(world) -> (times, rows, counters, verdicts[, teams, orders]).
    {(build, check, until, opts): Run} for every until in wanted, the world advanced to each in turn: counters
    {script counter name: value} then, verdicts the check's own [(ok, text)] on the rows so far. With seeds: start(...,
    seed=s) for each, a list of Run (one a seed) for each until."""
    out = {}
    for (b, c, opts), us in sorted(wanted.items()):
        rest = dict(opts)
        seeds = rest.pop('seeds', None)
        for seed in seeds or (None,):
            w, done = start(b, c, **rest, **({} if seed is None else {'seed': seed})), 0
            for u in us:
                frames = int(u * FPS) - done
                advance(w, frames)
                done += frames
                times, rows, counters, verdicts, *extra = rows_of(w)
                teams, orders, headings = extra + [[], [], {}][len(extra):]
                run = Run(list(times), [dict(r) for r in rows], dict(counters), list(verdicts),
                          list(teams), list(orders), dict(headings))
                if seed is None:
                    out[(b, c, u, opts)] = run
                else:
                    out.setdefault((b, c, u, opts), []).append(run)
    return out


def label(key):
    """A run key for a test id: build[.check][~blocks=...][~script=...][~shot_clock]."""
    b, c, opts = key
    return b + (f'.{c}' if c else '') + ''.join(_opt_text(k, v) for k, v in opts)


Run = collections.namedtuple('Run', 'times rows counters verdicts teams orders headings')


FPS = 15     # engine/ai/consts.py FPS (checked by tests/tools/test_readings_format.py against the simulator's)


def namespace(reading, runs):
    """The names a reading's expressions see, its runs given as {(build, check, until): Run}."""
    ns = dict(reading['vars'])
    seeded = {n for n, k in reading['scenes'].items() if isinstance(runs[k], list)}
    for name, key in reading['scenes'].items():
        ns['runs' if name == 'rows' and name in seeded else name] = runs[key] if name in seeded else runs[key].rows

    def run_of(scene):
        if scene is None and not reading['single']:
            raise ReadingError(f'{reading["id"]}: name the scene ({sorted(reading["scenes"])})')
        if ('rows' if scene is None else scene) in seeded:
            raise ReadingError(f'{reading["id"]}: a seeded scene is one Run a seed: read it off each')
        return runs[reading['scenes']['rows' if scene is None else scene]]

    def over(rs):
        if rs is None and 'runs' not in ns:
            raise ReadingError(f'{reading["id"]}: share / spread over which seeded scene')
        return ns['runs'] if rs is None else rs
    ns['share'] = lambda pred, runs=None: sum(bool(pred(r)) for r in over(runs)) / len(over(runs))
    ns['spread'] = lambda f, runs=None: (min(map(f, over(runs))), max(map(f, over(runs))))
    ns['counter'] = lambda name, scene=None: run_of(scene).counters[name]
    ns['verdicts'] = lambda scene=None: run_of(scene).verdicts
    ns['teams'] = lambda scene=None: run_of(scene).teams
    ns['orders'] = lambda scene=None: run_of(scene).orders
    ns['heading'] = lambda role, scene=None: run_of(scene).headings[role]
    if reading['single'] and not seeded:
        times, rows = runs[reading['scenes']['rows']][:2]
        ns['times'] = times

        def first(key, pred=None, rows=rows):
            pred = pred or (lambda v: v >= 1)
            return next((i for i, r in enumerate(rows) if pred(r[key])), None)

        def win(t0, t1, key):
            got = [(t, r[key]) for t, r in zip(times, rows) if t0 <= t <= t1]
            assert [t for t, _ in got] == list(range(math.ceil(t0), math.floor(t1) + 1)), [t for t, _ in got]
            return [v for _, v in got]
        ns.update(first=first, win=win)
    else:
        def first(key, pred=None, rows=None):
            pred = pred or (lambda v: v >= 1)
            return next((i for i, r in enumerate(rows) if pred(r[key])), None)
        ns['first'] = first
    ns['vals'] = lambda rows: [list(r.values()) for r in rows]
    return ns


def check(reading, runs, model=True):
    """None when the reading is as its data says (holds, or is marked a mismatch and evaluates false); else what is
    wrong, one line. Raising is always wrong: a mismatch mark covers a run that reads otherwise, not one that breaks.
    model False: the run had no engine model, mismatch_nomodel marks it too."""
    ns = namespace(reading, runs)
    try:
        for name, e in reading['let'].items():
            ns[name] = eval(e, ns)
        failed = next((e for e in reading['expect'] if not eval(e, ns)), None)
    except Exception as x:       # a reading that cannot be evaluated on this run (an index past the end, ...)
        return f'{reading["id"]}: {type(x).__name__}: {x}'
    mark = 'mismatch' if reading['mismatch'] else 'mismatch_nomodel' if (
        not model and reading.get('mismatch_nomodel')) else None
    if mark:
        return None if failed else f'{reading["id"]}: marked {mark} but now holds -- drop the mark'
    if failed is None:
        return None
    return f'{reading["id"]}: does not hold: {failed}'


def run_group(keys, readings, start, advance, rows_of, model=True):
    """Every reading of a group checked on one run per scene: [problems]. model: check's."""
    runs = snapshots(start, advance, rows_of, untils(readings))
    return [p for p in (check(r, runs, model) for r in readings) if p]
