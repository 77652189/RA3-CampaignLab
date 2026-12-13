"""The launcher's front (docs/engine/launcher.md; ADR 0028): is the installed campaign the newest build, start it
through the injector, bring the run's log home.

  python -I -X utf8 lab/core/gameside/play.py status [--lang zh|intl] [--json]
  python -I -X utf8 lab/core/gameside/play.py run [<mod>] --game bench|steam [--seconds N] [--no-inject] [--menus]
                                                     [--save S] [--at M:SS] [--skirmish] [--json]
  python -I -X utf8 lab/core/gameside/play.py update [campaign|<build>] [--lang zh|intl] [--json]
  pythonw lab/core/gameside/play.py gui [--game bench|steam]          the player's window (tkinter)
  python -I -X utf8 lab/core/gameside/play.py digest <run folder>      events.jsonl + summary.md again (a bench run's too)
  python -I -X utf8 lab/core/gameside/play.py patch status|install|uninstall [fps|online] --game bench|steam [--json]
                                                     third-party patches in the game's Data (patches.py, section 9)

status recomputes the campaign's fingerprints from the missions (buildstamp.py: no SDK, a few seconds) against the
cnv_build.json the build wrote; exit 0 fresh, 1 stale, 2 unknown. run starts <game>\\Data\\RA3_1.13.game directly
through ra3ext_launch (gamecmd.py: the bench's command line too) and waits for the game to exit (or kills it after
--seconds; on the bench the harness walks the menus into the mission first, --menus stays on them); the run folder work/playtest/<time>-<mod>/ holds ra3ext.log, meta.json and what digest makes of the log
(events.jsonl, summary.md: spawns and losses off ra3ext's unit log, UNITS_PLAY); one line of JSON with --json.
Jumping to a moment (bench, D206): --save S keeps a CNV_f<frame> save every S mission seconds in the run folder's
saves/ (never the player's save folder); --at M:SS loads the newest such save of the mod at or before that moment on the
main menu (the game can load only there, D205) and fast-forwards to it, then x1 (none: fast-forward from the start).
STEAM_INJECT gates injection into the Steam game (off until step 4, section 6). Scripted runs are windowed (WIN);
only the gui's 开始 on Steam goes fullscreen by the player's Options.ini. Nothing polls and nothing stays running once the game is gone.
"""
import argparse
import collections
import contextlib
import datetime
import importlib.util
import io
import json
import os
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _load(name, path):
    """A module by its path (G4)."""
    if name not in sys.modules:
        spec = importlib.util.spec_from_file_location(name, path)
        sys.modules[name] = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(sys.modules[name])
    return sys.modules[name]


build = _load('modkit.build', os.path.join(HERE, 'modkit/build.py'))     # it puts this folder and lab/campaign on the path
slots = _load('slots', os.path.join(HERE, '..', 'testbench', 'slots.py'))
from modkit import buildstamp                               # noqa: E402
from gameside import gamecmd                                  # noqa: E402
from gameside import teamlog                                  # noqa: E402
import labpaths                                 # noqa: E402
from modkit import langs                                    # noqa: E402
from modkit import package                                  # noqa: E402
from gameside import patches                                  # noqa: E402

MODS = os.path.join(os.path.expanduser('~'), 'Documents', 'Red Alert 3', 'Mods')
GAMES = {'bench': slots.BENCH, 'steam': labpaths.GAME}
RUNS = os.path.join(labpaths.WORK, 'playtest')          # one folder a run; in no repository
SETTINGS = os.path.join(MODS, 'CampShell', 'launcher_settings.json')   # options only: no paths, no user names
BENCH_LIMIT = 15 * 60                   # gui on the bench: its slot comes free after this even if nobody closes the game
WIN = (1280, 720)       # every scripted run is windowed; only the player's 开始 on Steam goes by Options.ini
STEAM_INJECT = True                 # the user said yes to step 4 on 12-07 (launcher.md section 6)
UNITS_PLAY = 'new15'    # ra3ext's unit log for a player's run: first sight and gone, a walk every 15 frames (D199)
PLAYER = 2              # the human's player index (own= in the unit log); INFERRED: every bench AI's enemy (D199)
FPS = 15                # logic frames a mission second


def at_frame(text):
    """--at's moment, 'M:SS' or mission seconds, as a logic frame."""
    m, _, s = text.rpartition(':')
    return round((int(m or 0) * 60 + float(s)) * FPS)


def nearest_save(mod, frame, ext='.RA3Campaign'):
    """(frame, path) of the latest CNV_ save at or before `frame` in the newest run of `mod` holding one, or None.
    `ext`: the kind of save (a skirmish's are .RA3Skirmish, D207)."""
    for d in sorted((d for d in os.listdir(RUNS) if d.endswith('-' + mod)), reverse=True) if os.path.isdir(RUNS) else []:
        saves = os.path.join(RUNS, d, 'saves')
        got = sorted((int(n[5:n.index('.')]), os.path.join(saves, n)) for n in
                     (os.listdir(saves) if os.path.isdir(saves) else []) if n.startswith('CNV_f') and n.endswith(ext)
                     and n[5:n.index('.')].isdigit() and int(n[5:n.index('.')]) <= frame)
        if got:
            return got[-1]
    return None


def shell_mod(lang):
    from modkit import shell
    return shell.NAME + langs.edition(lang)['suffix']


def update_command(lang):
    return 'python -I -X utf8 lab/core/gameside/play.py update' + ('' if lang == 'zh' else f' --lang {lang}')


def status(lang='zh'):
    """{'state': fresh|stale|unknown, 'mod', 'changes': {slot: [kind]}, 'update'}"""
    mod = shell_mod(lang)
    with contextlib.redirect_stdout(io.StringIO()):         # the levels' MISSING lines: the build's business
        levels, _ = build.campaign_levels(lang)
    now = buildstamp.stamp(mod, levels, build.DLL)
    diff = buildstamp.changes(buildstamp.read(os.path.join(MODS, mod)), now)
    state = 'unknown' if diff is None else 'stale' if diff else 'fresh'
    return {'state': state, 'mod': mod, 'changes': diff or {}, 'update': update_command(lang)}


def text(st):
    if st['state'] == 'fresh':
        return f"{st['mod']}：已是最新构建"
    head = (f"{st['mod']}：不知道是不是最新（装着的构建没有指纹记录，或是旧版指纹）" if st['state'] == 'unknown'
            else f"{st['mod']}：该更新了，变了的内容：")
    rows = [f"  {slot}：" + '、'.join(buildstamp.WORDS.get(k, k) for k in kinds) for slot, kinds in st['changes'].items()]
    return '\n'.join([head] + rows + ['交给 agent 的更新命令：', '  ' + st['update']])


def skudef(mod):
    return os.path.join(MODS, mod, f'{mod}_1.0.skudef')


def preflight(mod, game, inject=True):
    """Why this start cannot inject (launcher.md R1 step 4), each a line for the player; [] = all clear. A missing
    mod or a running game stops the start itself: those come back as ('stop', why)."""
    root = GAMES[game]
    if not os.path.isfile(skudef(mod)):
        return [('stop', f'没有装 {mod}（{update_command("zh")}）')]
    if not os.path.isfile(gamecmd.game_file(root)):
        return [('stop', '找不到游戏程序 Data\\RA3_1.13.game')]
    if game == 'steam' and package.game_running():
        return [('stop', '红警3 已经开着（先关掉再开）')]
    if not inject:
        return []
    why = []
    if game == 'steam' and not STEAM_INJECT:
        why.append('真游戏还没放开注入（启动器第 4 步之前）')
    if not gamecmd.game_known(gamecmd.game_sha(root)):
        why.append('游戏程序不是认得的那份（本体 + 大内存补丁）')
    if not (os.path.isfile(gamecmd.DLL) and os.path.isfile(gamecmd.EXT_LAUNCH)):
        why.append('注入程序没编（work/re/ext/ra3ext/build.bat）')
    return [('noinject', w) for w in why]


def _kill(pid):
    subprocess.run(['taskkill', '/PID', str(pid), '/F'], capture_output=True)


def _launched(cmd, env, slot, seconds):
    """The launcher waits for the game (killed after `seconds`): its first line, killed, its fields."""
    try:
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors='replace',
                             env=env)
        first = p.stdout.readline()
        got = gamecmd.parse_launch(first)
        if slot and 'pid' in got:
            slots.note_game(slot, int(got['pid']))
            for _ in range(60):                         # its one-copy mutex: the next bench game can start
                if slots.free_instance(int(got['pid'])) or p.poll() is not None:
                    break
                time.sleep(0.5)
        try:
            rest = p.communicate(timeout=seconds)[0]
            killed = False
        except subprocess.TimeoutExpired:
            if got.get('pid'):
                _kill(got['pid'])
            p.kill()                                    # the launcher too, should it hang on its own
            rest = p.communicate()[0]
            killed = True
        got.update(gamecmd.parse_launch(rest))
    finally:
        if slot:
            slots.release(slot)
    return first, killed, got


def _walked(mod, seconds, inject, ext_env, log, go=None, skirmish=False):
    """A bench run into the mission itself: the harness walks the menus (a game left on the main menu shows only the
    "connection lost" box, D201), the mission runs `seconds` (None: till the game exits), ra3ext's log comes to `log`.
    `go` (--at with a save): the walk stops on the main menu and writes that file, ra3ext's cue to load (RA3EXT_LOAD).
    The launcher's fields of run(): pid, inject, dll_loaded, exit; plus bench_run, the harness's run folder, and x1_at,
    the time.monotonic() ra3ext's speed came back to x1 (its `back to x1` line)."""
    harness = _load('harness', os.path.join(HERE, '..', 'testbench', 'harness.py'))
    S = harness.Session()
    S.ext, S.ext_env = inject, ext_env
    try:
        if go:
            with open(os.path.join(harness.nav.OUT, 'nav.json'), encoding='utf-8') as f:
                r = S.start(mod, hold=False, steps=[dict(json.load(f)[0], actions=[])])
            open(go, 'w').close()
        else:
            r = S.start(mod, hold=False, steps=harness.skirmish_steps() if skirmish else None)
    except harness.BenchError as e:
        return {'inject': 'no', 'reason': f'menus: {e}', 'bench_run': S.run_dir}
    with open(os.path.join(os.path.dirname(log), 'live.txt'), 'w', encoding='utf-8') as f:
        f.write(S.run_dir)                              # where the log is while it runs (send)
    t0, x1_at, seen = time.monotonic(), None, 0
    while S.p.poll() is None and (seconds is None or time.monotonic() - t0 < seconds):
        time.sleep(1)
        if x1_at is None and 'RA3EXT_SPEED' in ext_env and os.path.isfile(S.ext_log or ''):
            with open(S.ext_log, 'rb') as f:
                f.seek(max(0, seen - 16))                   # a line the last read cut in two
                new = f.read()
            seen = max(0, seen - 16) + len(new)
            x1_at = time.monotonic() if b'back to x1' in new else None
    code = S.p.poll()
    S.stop()
    ext = bool(S.ext_log)
    got = {'pid': str(r['pid']), 'inject': 'yes' if ext else 'no', 'dll_loaded': 'yes' if ext else None,
           'bench_run': S.run_dir, 'reason': next((x for x in S.log if x.startswith('in game')), ''), 'x1_at': x1_at}
    if code is not None:
        got['exit'] = str(code)
    if ext and os.path.isfile(S.ext_log):
        shutil.copyfile(S.ext_log, log)
    return got


def run(mod, game='bench', seconds=None, inject=True, win=WIN, walk=None, save=None, at=None, skirmish=False):
    """Start `mod` on `game` and wait for it to exit (killed after `seconds`); the run's JSON (launcher.md R1).
    `win` (w, h) a window; None = the player's Options.ini (fullscreen: the gui's 开始 on Steam). `walk` (default: on
    the bench) walks the menus into the mission (_walked; the bench's window size); off, the game stays on its menus.
    `save` mission seconds between CNV_ saves; `at` a logic frame to jump to (bench walks only; module doc).
    `skirmish`: the walk goes into a skirmish game instead (harness.skirmish_steps; its saves are .RA3Skirmish)."""
    walk = game == 'bench' if walk is None else walk
    if at is not None and not (walk and game == 'bench'):
        return {'exit': None, 'inject': 'no', 'reason': '--at: bench only, through the walk', 'caps': {}, 'seconds': 0,
                'run_dir': None}
    t0 = time.monotonic()
    root = GAMES[game]
    checks = preflight(mod, game, inject)
    stop = [w for k, w in checks if k == 'stop']
    if stop:
        return {'exit': None, 'inject': 'no', 'reason': stop[0], 'caps': {}, 'seconds': 0, 'run_dir': None}
    inject = inject and not checks
    began = datetime.datetime.now()
    args = gamecmd.game_args(root, skudef(mod), win)
    env = {k: v for k, v in os.environ.items() if not k.startswith('RA3EXT_')}
    slot = None
    if game == 'bench' and not walk:                    # the bench copy: one slot of its queue (slots.py)
        slot = slots.take_waiting('gameside/play.py', note=skudef(mod))
        if slot is None:
            return {'exit': None, 'inject': 'no', 'reason': 'bench busy (no slot, or another game is up)', 'caps': {},
                    'seconds': round(time.monotonic() - t0, 1), 'run_dir': None}
        env['CNV_SHOT_DIR'] = slots.shots_dir(slot)
    run_dir = os.path.join(RUNS, began.strftime('%Y%m%d-%H%M%S') + '-' + mod)
    os.makedirs(run_dir, exist_ok=True)
    log = os.path.join(run_dir, 'ra3ext.log')
    if inject and gamecmd.ext_wanted(args):
        env.update(gamecmd.ext_logs(args))
        env.setdefault('RA3EXT_UNITS', UNITS_PLAY)          # the mod's own `units` word wins (a bench probe)
        env.setdefault('RA3EXT_SCRIPTS', '1')               # D200: scr: lines, the script timeline
        env.setdefault('RA3EXT_OVERLAY', '1')               # D201: range rings of the selection, recent scripts
        env.setdefault('RA3EXT_SPAWN', '1')                 # D209: `play.py cmd "spawn ..."` while it runs
        env.setdefault('RA3EXT_AIPLAN', '15')               # D211: aip:/aib: what each AI's teams and builder do
        if save:                                            # D206: into this run's folder, never the player's saves
            os.makedirs(os.path.join(run_dir, 'saves'), exist_ok=True)
            env['RA3EXT_SAVE'] = f'every{save}@' + os.path.join(run_dir, 'saves')
    go = from_save = None
    if at is not None and inject and walk:
        env['RA3EXT_SPEED'] = f'ffwd~{at}'
        from_save = nearest_save(mod, at, '.RA3Skirmish' if skirmish else '.RA3Campaign')
        if from_save:
            go = os.path.join(run_dir, 'load.req')
            env['RA3EXT_LOAD'] = f'?{go}@{from_save[1]}'
    cmd = gamecmd.launch_command(args, log, root, wait=True)
    if not inject:
        cmd.insert(1, '--no-inject')
    if walk:                                            # the harness takes the slot and walks the menus
        got = _walked(mod, seconds, inject, {k: v for k, v in env.items() if k.startswith('RA3EXT_')}, log, go, skirmish)
        first, killed = '', 'exit' not in got and 'pid' in got
    else:
        first, killed, got = _launched(cmd, env, slot, seconds)
    logtext = open(log, encoding='utf-8', errors='replace').read() if os.path.isfile(log) else ''
    caps = {k: s for k, (s, _) in gamecmd.caps(logtext).items()}
    out = {'exit': None if killed else int(got['exit']) if got.get('exit', '').lstrip('-').isdigit() else None,
           'killed': killed, 'inject': got.get('inject', 'no'), 'reason': got.get('reason') or first.strip()[:200],
           'dll_loaded': got.get('dll_loaded'), 'caps': caps, 'seconds': round(time.monotonic() - t0, 1),
           'run_dir': run_dir, 'noinject': [w for _, w in checks]}
    if got.get('bench_run'):        # relative to the work folder's parent: no user folder in meta.json
        out['bench_run'] = os.path.relpath(got['bench_run'], os.path.dirname(labpaths.WORK))
    if at is not None:      # D206: the save it came from and how long the jump took (None: never back to x1)
        out['at'] = {'frame': at, 'save': os.path.basename(from_save[1]) if from_save else None,
                     'seconds': round(got['x1_at'] - t0, 1) if got.get('x1_at') else None}
    stamp = buildstamp.read(os.path.join(MODS, mod)) or {}
    meta = dict(out, build=mod, game=game, game_sha=gamecmd.game_sha(root), dll=buildstamp._file_sha(gamecmd.DLL),
                stamp=stamp.get('spec'), began=began.isoformat(timespec='seconds'),
                ended=datetime.datetime.now().isoformat(timespec='seconds'))
    meta.pop('run_dir')
    with open(os.path.join(run_dir, 'meta.json'), 'w', encoding='utf-8') as f:
        json.dump(meta, f, ensure_ascii=False, indent=1)
    if logtext:
        digest(run_dir)
    return out


def template_names():
    """{nk: name} for the unit log's template hashes (nk = 'x' + FastHash(lower-case id), D199): every retail
    GameObject id and (D233, the `ait:` sid) AIStrategicStateDefinition id in the SDK's SageXML, hashed once
    (sagehash) into work/playtest/names2.json. Our own units are not in it yet: they stay as hashes."""
    path = os.path.join(RUNS, 'names2.json')
    try:
        with open(path, encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        pass
    import glob
    import re
    import sagehash
    ids = set()
    for p in glob.glob(os.path.join(labpaths.SDK3, 'SageXML', '**', '*.xml'), recursive=True):
        with open(p, encoding='utf-8-sig', errors='replace') as f:
            ids.update(re.findall(r'<(?:GameObject|AIStrategicStateDefinition)\b[^>]*?\bid="([^"]+)"', f.read()))
    low = {i.lower(): i for i in ids}
    out = {'x%x' % h: low[n] for n, h in sagehash.fast_hash_many(sorted(low)).items()}
    os.makedirs(RUNS, exist_ok=True)
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(out, f)
    return out


def send(line, wait=10.0):
    """D209: one command line into the newest unfinished run (no meta.json yet), e.g. `spawn <template> [n=<k>]
    [p=<player>] [at=<x>,<y>|at=sel]`: ra3ext reads ra3ext_cmd.txt once a logic frame and deletes it. Written under
    a temporary name, then renamed, so the game never reads half a file. Returns the log lines it added."""
    runs = sorted(d for d in os.listdir(RUNS) if os.path.isdir(os.path.join(RUNS, d))) if os.path.isdir(RUNS) else []
    run = os.path.join(RUNS, runs[-1]) if runs else ''
    if not runs or os.path.isfile(os.path.join(run, 'meta.json')):
        return ['no running game (start one with play.py run)']
    if os.path.isfile(os.path.join(run, 'live.txt')):  # a bench walk: the log is in the harness's run folder
        with open(os.path.join(run, 'live.txt'), encoding='utf-8') as f:
            run = f.read().strip()
    if not os.path.isfile(os.path.join(run, 'ra3ext.log')):
        return ['the running game has no ra3ext log (not injected?)']
    log, cmd = os.path.join(run, 'ra3ext.log'), os.path.join(run, 'ra3ext_cmd.txt')
    seen = os.path.getsize(log)
    with open(cmd + '.tmp', 'w', encoding='ascii') as f:
        f.write(line + '\n')
    os.replace(cmd + '.tmp', cmd)
    t0 = time.monotonic()
    while os.path.exists(cmd) and time.monotonic() - t0 < wait:
        time.sleep(0.1)
    if os.path.exists(cmd):
        os.remove(cmd)
        return [f'not taken in {wait:.0f} s (is the spawn capability on? see the cap: lines)']
    time.sleep(0.3)
    with open(log, encoding='utf-8', errors='replace') as f:
        f.seek(seen)
        return [x.rstrip() for x in f if x.startswith(('spawn:', 'cmd:'))]


def digest(run_dir, player=PLAYER):
    """events.jsonl + summary.md beside the run's ra3ext.log: each segment's frames and time, spawns and the
    player's losses (launcher.md step 5). Returns the summary's text."""
    log = os.path.join(run_dir, 'ra3ext.log')
    caps = gamecmd.caps(open(log, encoding='utf-8', errors='replace').read())
    evs = [dict(kind='cap', name=k, state=s) for k, (s, _) in caps.items()] + teamlog.events(log, player)
    with open(os.path.join(run_dir, 'events.jsonl'), 'w', encoding='utf-8') as f:
        f.writelines(json.dumps(e, ensure_ascii=False) + '\n' for e in evs)
    lines = ['# 试玩摘要', '']
    bad = [f"{e['name']}={e['state']}" for e in evs if e['kind'] == 'cap' and e['state'] not in ('ok', 'off')]
    lines.append('能力：' + ('全部 ok' if not bad else '有问题 ' + '、'.join(bad)))
    segs, cur = [], []
    for e in evs:
        if e['kind'] == 'load':
            segs.append(cur)
            cur = []
        elif 'f' in e:
            cur.append(e)
    segs.append(cur)
    for i, seg in enumerate(s for s in segs if s):
        f0, f1 = seg[0]['f'], seg[-1]['f']
        spawn = [e for e in seg if e['kind'] == 'spawn' and not e['start']]
        lost = [e for e in seg if e['kind'] == 'unit_lost']

        def by_own(es):
            n = {}
            for e in es:
                n[e['own']] = n.get(e['own'], 0) + 1
            return '、'.join(f'玩家 {o}：{k}' for o, k in sorted(n.items())) or '无'
        lines += ['', f'## 第 {i + 1} 段：帧 {f0}–{f1}（{(f1 - f0) / 15:.0f} 秒）', '',
                  f"开局物体：{by_own([e for e in seg if e['kind'] == 'spawn' and e['start']])}",
                  f'之后出现（刷兵、生产、召唤）：{by_own(spawn)}',
                  f"别家没了：{by_own([e for e in seg if e['kind'] == 'gone'])}",
                  f'玩家（{player}）损失：{len(lost)}']
        if lost:
            lines += ['', '| 秒 | 帧 | id | 模板 |', '|---|---|---|---|']
            names = template_names()
            lines += [f"| {e['t']} | {e['f']} | {e['id']} | {names.get(e['tp'], e['tp'])} |" for e in lost]
        lines += beats(seg) + ai_plan(seg)
    text ='\n'.join(lines) + '\n'
    with open(os.path.join(run_dir, 'summary.md'), 'w', encoding='utf-8') as f:
        f.write(text)
    return text


def beats(seg):
    """6b (D230): the segment cut into beats where a script fires for the first time (scripts starting on one frame
    make one beat; a script firing again starts none). Each beat: its start, scripts (F = took its false actions,
    S = a sequential step), seconds until the next and what happened in it. Every firing stays in events.jsonl."""
    seen, cuts = set(), {}
    for e in seg:
        if e['kind'] == 'script' and e['name'] not in seen:
            seen.add(e['name'])
            cuts.setdefault(e['f'], []).append(e['name'] + ('' if e['tf'] == 'T' else f"（{e['tf']}）"))
    if not cuts:
        return []
    fs = sorted(cuts) + [seg[-1]['f'] + 1]
    out = ['', f'节拍（脚本第一次触发处切开，同帧算一拍；{len(cuts)} 拍、{len(seen)} 个脚本）：', '',
           '| 秒 | 帧 | 脚本 | 持续秒 | 出现 | 别家没了 | 玩家损失 |', '|---|---|---|---|---|---|---|']
    for a, b in zip(fs, fs[1:]):
        n = collections.Counter(e['kind'] for e in seg if a <= e['f'] < b and not e.get('start'))
        names = cuts[a] if len(cuts[a]) <= 3 else cuts[a][:2] + [f'等 {len(cuts[a])} 个']
        out.append(f"| {round(a / 15, 1)} | {a} | {'、'.join(names)} | {(b - a) / 15:.1f} | {n['spawn']} | "
                   f"{n['gone']} | {n['unit_lost']} |")
    return out


MICRO = {8: '待命', 6: '交战', 1: '撤退', 2: '集结', 3: '集结', 4: '集结', 5: '集结'}   # Micro_state (aiteamstate.md)


def ai_plan(seg, rows=60):
    """D211: a segment's AI plan for the summary: each AI team's state / destination when it changes (a team's first
    row too), (D233) each strategic state's new target and the `aistate` asks / overridden picks, the build orders sent and (D212) the units the teams asked for, per player by template."""
    out, last, sent, asked, had = [], {}, {}, {}, {}
    names = template_names()
    for e in seg:
        if e['kind'] == 'ai_order' and e.get('st') == 'sent':
            k = sent.setdefault(e['pl'], {})
            k[names.get(e.get('nk'), e.get('nk'))] = k.get(names.get(e.get('nk'), e.get('nk')), 0) + 1
        if e['kind'] == 'ai_want':   # the list as it is now: count what it gained since the player's last line
            now = collections.Counter(x for x in e['nk'].split(',') if x != '-')
            for nk, c in (now - had.get(e['pl'], collections.Counter())).items():
                k = asked.setdefault(e['pl'], {})
                k[names.get(nk, nk)] = k.get(names.get(nk, nk), 0) + c
            had[e['pl']] = now
        if e['kind'] == 'ai_target':   # D233: a strategic state picked another target (sid = its name's hash)
            out.append(f"| {e['t']} | {e['f']} | {e['pl']} | 策略 {names.get(e['sid'], e['sid'])} | - | "
                       f"目标 {e['tgt'] if e['tgt'] >= 0 else '（点）'} | {'%.0f,%.0f' % e['pt']} |")
        if e['kind'] == 'ai_ask' or e['kind'] == 'ai_pin' and e['tgt'] != e['was']:   # `aistate`: the ask, a pick it overrode
            out.append(f"| {e['t']} | {e['f']} | {e['pl']} | {'要求' if e['kind'] == 'ai_ask' else '改写'} "
                       f"{names.get(e['sid'], e['sid'])} | - | " + (f"权重×{float(e['mul']):g}" + (f" 钉目标 {e['tgt']}" if e['tgt'] else '')
                       if e['kind'] == 'ai_ask' else f"目标 {e['was']}→{e['tgt']}") + ' | - |')
        if e['kind'] != 'ai_team' or e.get('gone') or last.get(e['team']) == (e['st'], e['dest']):
            continue
        last[e['team']] = (e['st'], e['dest'])
        dest = '%.0f,%.0f' % e['dest'] if isinstance(e['dest'], tuple) else '-'
        out.append(f"| {e['t']} | {e['f']} | {e['pl']} | {e.get('name', '')} | {e['n']} | "
                   f"{MICRO.get(e['st'], e['st'])} | {dest} |")
    if not out and not sent and not asked:
        return []
    more = [f'（另有 {len(out) - rows} 行见 events.jsonl）'] if len(out) > rows else []
    return (['', 'AI 计划（队伍状态或去向一变一行）：', '', '| 秒 | 帧 | 玩家 | 队 | 人数 | 状态 | 去哪 |',
             '|---|---|---|---|---|---|---|'] + out[:rows] + more +
            [f"AI 发出的造兵订单：玩家 {p}：" + '、'.join(f'{n}×{c}' for n, c in sorted(k.items())) for p, k in sent.items()] +
            [f"AI 队伍点名要的兵：玩家 {p}：" + '、'.join(f'{n}×{c}' for n, c in sorted(k.items())) for p, k in asked.items()])


def update(target='campaign', lang='zh'):
    """Build the campaign (or one build) with build.py, the one way builds are made; it lands in Mods, or in
    work/staging while the game is up (package.mod_folder). {'ok', 'where', 'seconds', 'tail'}"""
    t0 = time.monotonic()
    argv = [sys.executable, '-I', '-X', 'utf8', os.path.join(HERE, 'modkit/build.py'), target] + \
        (['--shell'] if target == build.CAMPAIGN else []) + ([] if lang == 'zh' else ['--lang', lang])
    r = subprocess.run(argv, capture_output=True, text=True, encoding='utf-8', errors='replace')
    tail = (r.stdout + r.stderr).strip().splitlines()[-3:]
    where = 'staging' if package.game_running() else 'mods'
    return {'ok': r.returncode == 0, 'where': where, 'seconds': round(time.monotonic() - t0, 1), 'tail': tail}


# ---- the player's window ---------------------------------------------------------------------------------------

def load_settings():
    try:
        with open(SETTINGS, encoding='utf-8') as f:
            got = json.load(f)
        return {'lang': got['lang'] if got.get('lang') in langs.EDITIONS else 'zh'}
    except (OSError, ValueError, AttributeError):
        return {'lang': 'zh'}


def save_settings(st):
    try:
        os.makedirs(os.path.dirname(SETTINGS), exist_ok=True)
        with open(SETTINGS, 'w', encoding='utf-8') as f:
            json.dump({'lang': st['lang']}, f)
    except OSError:
        pass


def patch_row(parent, name, game_dir, font, colours, ask):
    """One patch on the 设置 page: its name, its state as the files are now, one 安装 / 卸载 button (none for a
    player's own install); install only after the player has seen where it comes from."""
    import threading
    import tkinter as tk
    panel, fg, dim = colours
    p, row = patches.PATCHES[name], tk.Frame(parent, bg=panel)
    row.pack(fill='x', pady=(6, 0))
    tk.Label(row, text=p.label, fg=fg, bg=panel, font=font).pack(side='left')
    note = tk.StringVar()
    btn = tk.Button(row, font=('Microsoft YaHei UI', 9), bd=0, relief='flat', cursor='hand2', width=6, bg='#2c3038',
                    fg=fg, activebackground='#3a3f48', activeforeground=fg, disabledforeground=dim)
    btn.pack(side='right')
    tk.Label(parent, textvariable=note, fg=dim, bg=panel, font=('Microsoft YaHei UI', 9), wraplength=330,
             justify='left').pack(anchor='w', padx=8)

    def show(extra=''):
        st = patches.status(game_dir, name)
        note.set(st['note'] + (f'\n{extra}' if extra else ''))
        act = {'none': '安装', 'ours': '卸载', 'changed': '卸载', 'partial': '卸载'}.get(st['state'])
        btn.config(text=act or '—', state='normal' if act else 'disabled', command=lambda: click(act))

    def click(act):
        if act == '安装' and not ask('安装' + p.label, f'从作者发布处下载：\n{p.page}\n{p.url.rsplit("/", 1)[-1]}（{p.licence}）'
                                    f'\n\n写进游戏目录 Data：{"、".join(p.members)}'
                                    + (f'\n{p.warn}' if p.warn else '') + '\n\n继续？'):
            return
        btn.config(state='disabled')
        note.set('正在' + act + '…')
        do = (lambda: patches.install(game_dir, name)) if act == '安装' else (lambda: patches.uninstall(game_dir, name))
        threading.Thread(target=lambda: row.after(0, done, do()), daemon=True).start()

    def done(out):
        msg = out['why'] if not out['ok'] else ''
        msg += ''.join(f'\n{f}：{w}' for f, w in out.get('kept', {}).items())
        if out.get('left'):
            msg += '\n插件自己生成的没删：' + '、'.join(out['left'])
        show(msg.strip())
    show()


def gui(game='steam'):
    """A dark window: our icon and name, one big 开始 button, a 设置 page with the edition (the voice and subtitles
    follow it). On 开始: the freshness check once, the preflight, the run; the window waits and says where the log is."""
    import threading
    import tkinter as tk
    from tkinter import messagebox
    BG, PANEL, FG, DIM, RED, RED2 = '#14161a', '#1f2228', '#efe6d0', '#8c8a84', '#b3221c', '#d8352a'
    st = load_settings()
    try:                                                # sharp on a scaled screen (else Windows stretches a bitmap)
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except (AttributeError, OSError):
        pass
    root = tk.Tk()
    px = lambda n: round(n * root.winfo_fpixels('1i') / 96)     # noqa: E731  layout pixels at this screen's scale
    root.title('红警3 · 战役实验室')
    root.configure(bg=BG)
    root.resizable(False, False)
    ico = os.path.join(MODS, 'CampShell', 'CampShell.ico')
    if os.path.isfile(ico):
        root.iconbitmap(ico)
    try:
        from PIL import Image, ImageTk
        from gameside import launcher
        star = ImageTk.PhotoImage(launcher.draw_icon(256).resize((px(132), px(132)), Image.LANCZOS))
    except Exception:                                   # no PIL: the window goes without the star
        star = None
    font = ('Microsoft YaHei UI', 11)

    def ask(title, body):
        return messagebox.askyesno(title, body, parent=root)
    home, page = tk.Frame(root, bg=BG), tk.Frame(root, bg=BG)
    if star:
        tk.Label(home, image=star, bg=BG).pack(pady=(26, 6))
    tk.Label(home, text='红警3 · 战役实验室', fg=FG, bg=BG, font=('Microsoft YaHei UI', 20, 'bold')).pack()
    edition = tk.StringVar()
    tk.Label(home, textvariable=edition, fg=DIM, bg=BG, font=font).pack(pady=(2, 18))
    say = tk.StringVar(value='')
    go = tk.Button(home, text='开  始', font=('Microsoft YaHei UI', 16, 'bold'), fg='white', bg=RED, bd=0, width=14,
                   activebackground=RED2, activeforeground='white', cursor='hand2', relief='flat')
    go.pack(ipady=8)
    tk.Label(home, textvariable=say, fg=DIM, bg=BG, font=('Microsoft YaHei UI', 9), wraplength=360).pack(pady=(10, 0))

    def link(parent, label, cmd):
        b = tk.Label(parent, text=label, fg=DIM, bg=BG, font=font, cursor='hand2')
        b.bind('<Button-1>', lambda e: cmd())
        b.bind('<Enter>', lambda e: b.config(fg=FG))
        b.bind('<Leave>', lambda e: b.config(fg=DIM))
        return b
    link(home, '设置', lambda: (home.pack_forget(), page.pack(fill='both', expand=True))).pack(pady=(14, 18))

    tk.Label(page, text='设置', fg=FG, bg=BG, font=('Microsoft YaHei UI', 16, 'bold')).pack(pady=(28, 14))
    box = tk.Frame(page, bg=PANEL, padx=22, pady=16)
    box.pack(padx=30, fill='x')
    tk.Label(box, text='界面语言（配音和字幕跟着它）', fg=FG, bg=PANEL, font=font).pack(anchor='w')
    lang = tk.StringVar(value=st['lang'])
    for code, label in (('zh', '中文版'), ('intl', '国际版')):
        tk.Radiobutton(box, text=label, value=code, variable=lang, fg=FG, bg=PANEL, selectcolor=BG, font=font,
                       activebackground=PANEL, activeforeground=FG).pack(anchor='w', padx=8)
    tk.Label(box, text='音量：在游戏里的"选项"调（启动器不改原版设置）', fg=DIM, bg=PANEL,
             font=('Microsoft YaHei UI', 9)).pack(anchor='w', pady=(12, 0))
    pbox = tk.Frame(page, bg=PANEL, padx=22, pady=12)
    pbox.pack(padx=30, pady=(10, 0), fill='x')
    tk.Label(pbox, text='第三方补丁（装进游戏目录，Steam 开也生效）', fg=FG, bg=PANEL, font=font).pack(anchor='w')
    for name in patches.PATCHES:
        patch_row(pbox, name, GAMES[game], font, (PANEL, FG, DIM), ask)

    def back():
        st['lang'] = lang.get()
        save_settings(st)
        show()
        page.pack_forget()
        home.pack(fill='both', expand=True)
    link(page, '返回', back).pack(pady=18)

    def show():
        edition.set(('中文版' if st['lang'] == 'zh' else '国际版') + ('  ·  测试台' if game == 'bench' else ''))

    def start():
        go.config(state='disabled')
        say.set('正在检查是不是最新构建…')
        threading.Thread(target=lambda: root.after(0, decide, status(st['lang'])), daemon=True).start()

    def decide(fresh):
        if fresh['state'] != 'fresh' and not ask('该更新了', text(fresh) + '\n\n照旧开始？'):
            return done('')
        mod = fresh['mod']
        checks = preflight(mod, game)
        stop = [w for k, w in checks if k == 'stop']
        if stop:
            messagebox.showwarning('开不了', stop[0], parent=root)
            return done('')
        inject = not checks
        if checks and not ask('不带注入', '\n'.join(w for _, w in checks) + '\n\n不带注入开始？（注入做的功能这局用不了）'):
            return done('')
        say.set('游戏开着；关掉游戏后这里会写本局日志在哪')
        root.withdraw()
        threading.Thread(target=lambda: root.after(0, finished, run(mod, game, BENCH_LIMIT if game == 'bench' else None,
                                                                       inject=inject, win=WIN if game == 'bench' else None,
                                                                       walk=False)),
                         daemon=True).start()

    def finished(out):
        root.deiconify()
        done(f"本局日志在 {out['run_dir']}" if out.get('run_dir') else out.get('reason', ''))

    def done(msg):
        say.set(msg)
        go.config(state='normal')
    go.config(command=start)
    show()
    home.pack(fill='both', expand=True)
    root.geometry(f'{px(420)}x{px(470)}')
    root.mainloop()


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('what', choices=['status', 'run', 'update', 'gui', 'digest', 'cmd', 'patch'])
    ap.add_argument('target', nargs='?', help='run: the mod (default: the campaign shell of --lang); update: '
                                               'campaign (default) or a build name')
    ap.add_argument('name', nargs='?', choices=sorted(patches.PATCHES), help='patch: which one (default: all)')
    ap.add_argument('--lang', default=None, choices=sorted(langs.EDITIONS))
    ap.add_argument('--game', default='bench', choices=sorted(GAMES))
    ap.add_argument('--seconds', type=float)
    ap.add_argument('--no-inject', action='store_true')
    ap.add_argument('--menus', action='store_true', help='bench: stay on the menus, no walk into the mission')
    ap.add_argument('--save', type=int, help='run: a CNV_ save every SAVE mission seconds, in the run folder')
    ap.add_argument('--at', help='run (bench): jump to M:SS (the nearest earlier --save save, then fast-forward)')
    ap.add_argument('--skirmish', action='store_true', help='run (bench): a skirmish game (Cabana Republic, easy AI)')
    ap.add_argument('--json', action='store_true')
    a = ap.parse_args(argv)
    lang = a.lang or load_settings()['lang']
    if a.what == 'gui':
        return gui(a.game if '--game' in (argv or sys.argv) else 'steam')
    if a.what == 'status':
        st = status(lang)
        print(json.dumps(st, ensure_ascii=False) if a.json else text(st))
        return {'fresh': 0, 'stale': 1, 'unknown': 2}[st['state']]
    if a.what == 'patch':                           # launcher.md section 9; --game steam: ask the coordinator first
        do = {'install': patches.install, 'uninstall': patches.uninstall}.get(a.target or 'status', patches.status)
        out = {n: do(GAMES[a.game], n) for n in ([a.name] if a.name else patches.PATCHES)}
        print(json.dumps(out, ensure_ascii=False) if a.json else '\n'.join(f'{n}: {v}' for n, v in out.items()))
        return 0 if all(v.get('ok', True) for v in out.values()) else 1
    if a.what == 'digest':
        print(digest(a.target))
        return 0
    if a.what == 'cmd':                                 # D209: into the running game, e.g. "spawn <template> n=3"
        got = send(a.target)
        print('\n'.join(got))
        return 0 if got and got[0].startswith(('spawn: frame', 'cmd:')) else 1
    if a.what == 'update':
        out = update(a.target or build.CAMPAIGN, lang)
    else:
        out = run(a.target or shell_mod(lang), a.game, a.seconds, not a.no_inject, walk=False if a.menus else None,
                  save=a.save, at=at_frame(a.at) if a.at else None, skirmish=a.skirmish)
    print(json.dumps(out, ensure_ascii=False) if a.json else '\n'.join(f'{k}: {v}' for k, v in out.items()))
    return 0 if out.get('ok', out.get('inject') == 'yes' or a.no_inject) else 1


if __name__ == '__main__':
    sys.exit(main())
