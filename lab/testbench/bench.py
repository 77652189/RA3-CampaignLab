"""The test bench, step by step: one game (harness.Session, `S`) driven by plain calls -- bench_start, bench_click,
bench_watch, bench_counters, bench_stop... -- each returning text, or [text, picture]. A run is a list of steps
[tool, {args}] (build.py --check writes them; run_queue / run_check run a cnv check through _cnv_check). Was the
ra3bench MCP server till 2026-12-12; the step format and the names stayed. Python: envs/bench_mcp (Pillow, NumPy,
pycaw to mute the game; the venv kept its old name).

Coordinates are world (map) units by default -- the same numbers the builders place units at -- converted with the
bench calibration (maps built on CampNew18's island). Every frame is archived full size in the run folder; tools
return a half-size view, and bench_inspect crops any archived frame at any zoom. Mission scripts report what a test
needs to know in the military caption (bench_caption reads it).

  ../envs/bench_mcp/Scripts/python.exe -I -X utf8 lab/testbench/bench.py steps.json [out_dir]
  ... bench.py '[["bench_start", {"mod": "CampNew38", "look": false}], ["bench_watch", {"seconds": 30}]]'
Text replies are printed one line a step; pictures go to out_dir (default work/testbench/client/) as
<step>_<tool>.png. bench_stop runs at the end whatever happens.
"""
import functools
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import harness  # noqa: E402
sys.path.insert(0, os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'campaign')))
import labpaths  # noqa: E402

S = harness.Session()


def view(img, scale=0.5):
    """A picture a tool returns (PIL), scaled; run_steps saves it."""
    return img if scale == 1 else img.resize((round(img.width * scale), round(img.height * scale)))


def looked(note, scale=0.5, settle=0.5):
    """After an action: let it settle, archive a frame, pause again (hold mode), return the frame."""
    time.sleep(settle)
    fid, img = S.frame(note)
    S.pause()
    return [f'frame {fid} at mission second {S.frames[-1]["second"]} (camera {"start" if S.view is None else S.view})'
            f'{"; paused" if S.paused else ""}', view(img, scale)]


def go():
    """Before an action: the window, the menu closed (hold mode)."""
    h = S.window()
    S.resume()
    return h


def guard(fn):
    """Bench errors come back as text (the game state, what to do), not as a tool failure."""
    @functools.wraps(fn)
    def wrapped(*a, **k):
        try:
            return fn(*a, **k)
        except harness.BenchError as e:
            return f'BENCH: {e}'
    return wrapped


@guard
def bench_start(mod: str, visible: bool = False, hold: bool = True, look: bool = True, chapter: int = 0,
                menu_frames: float = 0.0, retail_map: str = '') -> list:
    """Start the bench game with a built mod (a folder name under Documents/Red Alert 3/Mods, e.g. CampNew38) and
    walk the menus into its mission. Refuses while RA3 runs (the user may be playing) or the bench lock is held.
    visible=true leaves the window on the desktop (default: parked off screen, muted). hold=true (default): the
    mission is paused (its Esc menu) between tool calls and only runs while a tool acts or waits. look=false: no
    first frame (a scripted test that only needs bench_watch). The campaign shell (CampShell / CampShellEn, every
    Allied level): chapter=N walks its chapter list into level N (default: the slot its build names, 1 for the
    release shell). menu_frames=S (e.g. 2): also archive the menu walk -- a half-size frame every S seconds and one
    of each menu screen before its click (chapter list, briefing cards, mission briefing, the opening cutscene till
    the HUD is up); they are frames 1..N (mission second None, listed in the reply), bench_inspect reads them with
    the box in 1280x720 screen pixels as usual. mod="" starts the plain game (no mod) in the retail campaign: the
    first Allied mission (retail_map: its map's name, default camp_a01_brightonbeach_smith; the map's borders and
    terrain are read from the game's own files and the camera mapping fitted for it is used: calib.py fit_retail)."""
    r = S.start(mod, visible=visible, hold=hold, chapter=chapter or None, menu_frames=menu_frames,
                retail_map=retail_map or None)
    msg = f'started {r["mod"]} (pid {r["pid"]}); frames archived in {r["run_dir"]}; ' + '; '.join(r['log'])
    walk = [f for f in S.frames if f['second'] is None]
    if walk:
        msg += (f'; menu walk: frames 1..{len(walk)}, menu screens at '
                + ', '.join(f'{f["id"]} {f["note"][6:].split(" (")[0]}' for f in walk if '(before' in f['note']))
    return [msg] + looked('start', settle=1.0) if look else after(msg, False)


@guard
def bench_look(note: str = '', scale: float = 0.5) -> list:
    """The current frame (scale 0.5 = 640x360; full size stays in the archive). Paused (hold mode): the last frame,
    the game has not moved since."""
    if S.paused and S.frames and S.frames[-1]['second'] is not None:
        fid = S.frames[-1]['id']
        return [f'frame {fid} at mission second {S.second()} (paused: nothing moved since)', view(S.archived(fid), scale)]
    S.window()
    return looked(note, scale, settle=0)


def after(msg, look):
    """The end of an acting tool: a frame (look) or just the pause."""
    if look:
        return [msg] + looked(msg)
    time.sleep(0.3)
    S.pause()
    return [msg]


@guard
def bench_inspect(frame: int, x0: float, y0: float, x1: float, y1: float, world: bool = False,
                  zoom: float = 2.0) -> list:
    """Crop an archived frame and enlarge it. Box in screen pixels (1280x720), or world units with world=true
    (converted with that frame's camera). Menu-walk frames (bench_start menu_frames) are kept at half size: the box
    is scaled to them."""
    img = S.archived(frame)
    meta = S.frames[frame - 1]
    if world and meta['second'] is None:
        return 'BENCH: a menu-walk frame has no camera: give the box in screen pixels'
    if world:
        keep = S.view
        S.view = S.frames[frame - 1]['view']
        (u0, v0), (u1, v1) = S.to_screen(x0, y0), S.to_screen(x1, y1)
        S.view = keep
        x0, y0, x1, y1 = min(u0, u1), min(v0, v1), max(u0, u1), max(v0, v1)
    k = meta.get('scale', 1.0)
    x0, y0, x1, y1 = x0 * k, y0 * k, x1 * k, y1 * k
    box = tuple(int(max(0, min(lim, c))) for c, lim in zip((x0, y0, x1, y1), (img.width, img.height) * 2))
    if box[2] <= box[0] or box[3] <= box[1]:
        return f'BENCH: empty box {box}'
    return [f'frame {frame} box {box} x{zoom}', view(img.crop(box), zoom / k)]


@guard
def bench_caption(frame: int = 0) -> list:
    """The military-caption strip (where mission scripts report test signals) of a frame, enlarged; frame 0 = a new
    frame now."""
    if not frame:
        if S.paused and S.frames and S.frames[-1]['second'] is not None:
            frame = S.frames[-1]['id']
        else:
            frame, _ = S.frame('caption')
            S.pause()
    return bench_inspect(frame, *harness.CAPTION_BOX, zoom=1.5)


@guard
def bench_click(x: float, y: float, world: bool = True, right: bool = False, air: bool = False,
                look: bool = True, ctrl: bool = False) -> list:
    """Left click (select) or right click (move / attack the thing under it) at a world point (or a screen pixel with
    world=false, e.g. a UI button). air=true: a hovering aircraft, clicked where it is drawn. ctrl=true: Ctrl held
    (force attack)."""
    u, v = S.to_screen(x, y, air) if world else (x, y)
    harness.click(go(), u, v, right, ctrl)
    with_ctrl = ' with ctrl' if ctrl else ''
    return after(f'{"right" if right else "left"} click at screen ({u:.0f}, {v:.0f}){with_ctrl}', look)


@guard
def bench_box(x0: float, y0: float, x1: float, y1: float, world: bool = True, air: bool = False,
              look: bool = True, right: bool = False, both: bool = False) -> list:
    """Box-select between two corners (world units, or screen pixels with world=false). right=true: a right-button
    drag instead (RA3 pans the camera with it; the bench's posted drag pans nothing). both=true: right and left held
    together while dragging -- a try at the formation preview, the line from the first point to the second its front."""
    (u0, v0), (u1, v1) = ((S.to_screen(x0, y0, air), S.to_screen(x1, y1, air)) if world else ((x0, y0), (x1, y1)))
    harness.drag(go(), u0, v0, u1, v1, right, both)
    what = 'two-button drag' if both else 'right drag' if right else 'box select'
    return after(f'{what} screen ({u0:.0f}, {v0:.0f})-({u1:.0f}, {v1:.0f})', look)


@guard
def bench_ability(x: float, y: float, world: bool = True, look: bool = True, bx: float = 0, by: float = 0) -> list:
    """Use the selected unit's first ability button (or the HUD button at screen bx, by: the sell button), then click
    its target point (world units by default) -- one resume: a pause between the two (Esc) would drop the mode."""
    h = go()
    harness.click(h, *((bx, by) if bx else harness.ABILITY_SLOT))
    time.sleep(0.3)
    u, v = S.to_screen(x, y) if world else (x, y)
    harness.click(h, u, v)
    return after(f'ability 1 at screen ({u:.0f}, {v:.0f})', look)


@guard
def bench_key(vk: int, look: bool = True) -> list:
    """Press a key (Windows virtual-key code, e.g. 32 space). Not Esc in hold mode: Esc is the pause itself."""
    if vk == 0x1B and S.hold:
        return 'BENCH: Esc is the hold-mode pause; start with hold=false to send it'
    harness.key(go(), vk)
    return after(f'key {vk}', look)


@guard
def bench_view(x: float, y: float, look: bool = True) -> list:
    """Tell the bench the camera now stands on a world point because the MISSION put it there (a MOVE_CAMERA_TO of a
    test script, exact where bench_camera's minimap click is off by ~100 units): later world clicks follow it."""
    go()
    S.scripted_view(x, y)
    return after(f'camera set by the mission on ({x}, {y})', look)


@guard
def bench_camera(x: float, y: float, look: bool = True) -> list:
    """Centre the camera on a world point (a minimap click); later world clicks follow the new camera."""
    go()
    S.camera(x, y)
    return after(f'camera on ({x}, {y})', look)


@guard
def bench_wait(seconds: float, look: bool = True) -> list:
    """Let the game run for some seconds (max 120), then look."""
    go()
    S.run_for(min(120.0, seconds))
    S.window()
    if look:
        return [f'ran {seconds} s'] + looked(f'after {seconds} s', settle=0)
    S.pause()
    return f'ran {seconds} s; mission second {S.second()}'


def box_of(frame_view, x0, y0, x1, y1, world, size):
    """A box in screen pixels, clamped; world corners converted with the given camera."""
    if world:
        keep = S.view
        S.view = frame_view
        (u0, v0), (u1, v1) = S.to_screen(x0, y0), S.to_screen(x1, y1)
        S.view = keep
        x0, y0, x1, y1 = min(u0, u1), min(v0, v1), max(u0, u1), max(v0, v1)
    return tuple(int(max(0, min(lim, c))) for c, lim in zip((x0, y0, x1, y1), size * 2))


CAPTION_DIFF = 20           # the caption strip changed this much: a caption came, went or changed (first run: a
                            # caption staying up drifts 8-10, one coming or going 29-40)


def change(a, b):
    """Mean absolute difference of two same-size images, 0..255 (a cheap 'did anything move' number)."""
    pa, pb = a.convert('L').tobytes(), b.convert('L').tobytes()
    return round(sum(abs(x - y) for x, y in zip(pa, pb)) / max(1, len(pa)), 1)


UNTIL_OPS = {'==': lambda a, b: a == b, '>=': lambda a, b: a >= b, '<=': lambda a, b: a <= b, '>': lambda a, b: a > b,
             '<': lambda a, b: a < b}


def logic(fid):
    """' f<n>': the archived frame's logic frame (ra3ext's clock when the shot was asked for), '' without one -- the
    game time a reading goes by; the s<n> beside it is wall time x the rate asked for (wallclock_audit_1121)."""
    f = S.frames[fid - 1].get('frame')
    return f' f{f}' if f is not None and f >= 0 else ''


def until_met(until, vals):
    """'c1==0|c4==0' (counter lines from 1, any of them) against one frame's counter values."""
    import re
    for part in filter(None, until.replace(' ', '').split('|')):
        k, op, want = re.fullmatch(r'c(\d+)(==|>=|<=|>|<)(-?\d+)', part).groups()
        v = vals[int(k) - 1] if int(k) <= len(vals) else None
        if v is not None and UNTIL_OPS[op](v, int(want)):
            return part
    return None


@guard
def bench_watch(seconds: float, every: float = 3.0, x0: float = 0, y0: float = 0, x1: float = 1280, y1: float = 720,
                world: bool = False, air: bool = False, scale: float = 0.5, sheet: bool = True, lines: int = 0,
                until: str = '') -> list:
    """Let the game run for some seconds (max 120) and archive a frame every `every` seconds -- one call instead of a
    wait/look per step. Returns, per frame: mission second, how much the box changed since the previous frame (mean
    pixel difference; water and idle animation alone give ~8) and whether the military caption changed; plus ONE
    contact sheet of the box cut from each frame (sheet=false: numbers only, look later with bench_inspect). Box in
    screen pixels, or world units with world=true (the current camera); air=true also takes in the ~170 px above it
    where hovering aircraft over that ground are drawn. lines=n: also each frame's n counters as numbers; until
    (with lines): stop as soon as a frame meets it, e.g. 'c1==0' or 'c1==0|c4==0' (counter lines from 1) -- the
    row then says UNTIL met."""
    from PIL import Image as PImage, ImageDraw
    import counters
    go()
    S.speed_up(every)               # no faster than frames can follow
    start = S.second()              # frames on a schedule in mission time: k * every from here, capture time and all
    span = max(0.0, min(120.0, seconds))
    end, rows, cuts, prev, prev_cap = start + span, [], [], None, None
    k, f0 = 0, None     # with ra3ext's logic frames the watch ends by game time, span x 15 frames from the first, the
    # wall clock 3x only as a backstop (it ran 6-7.5 frames a wall second, wallclock_audit_1121; review pp #3)
    while True:
        try:
            fid, img = S.frame(f'watch {every} s')
        except harness.BenchError as e:         # the game went (a crash): what was seen so far still counts
            rows.append(f'stopped: {e}')
            break
        box = box_of(S.view, x0, y0, x1, y1, world, img.size)
        if air:
            box = (box[0], max(0, box[1] - harness.AIR_LIFT), box[2], box[3])
        cut, cap = img.crop(box), img.crop(harness.CAPTION_BOX)
        moved = '-' if prev is None else change(prev, cut)
        d = 0 if prev_cap is None else change(prev_cap, cap)
        text = f' CAPTION CHANGED ({d})' if d >= CAPTION_DIFF else ''
        vals = counters.read(img, lines) if lines else []
        if vals:
            text += ' [' + ' '.join('?' if v is None else str(v) for v in vals) + ']'
        shot_at = S.frames[-1]['second']        # when the shot was asked for, not when it was read back
        rows.append(f'#{fid} s{shot_at}{logic(fid)} change {moved}{text}')
        prev, prev_cap = cut, cap
        cuts.append((fid, shot_at, cut))
        met = until_met(until, vals) if until and vals else None
        if met:
            rows.append(f'UNTIL met: {met}')
            break
        f = S.frames[-1].get('frame', -1)
        f0 = f if f0 is None else f0
        k += 1
        if (f - f0 >= span * 15 or start + k * every > end + 2 * span) if min(f, f0) >= 0 else start + k * every > end:
            break
        S.run_for(start + k * every - S.second())
    try:
        S.pause()
    except harness.BenchError:                  # no mission menu: the mission has ended (won / lost screen)
        rows.append('could not pause: the mission has ended?')
    out = [f'box {box}; ' + ' | '.join(rows)]
    if sheet and cuts:
        w, h = round(cuts[0][2].width * scale), round(cuts[0][2].height * scale)
        cols = min(len(cuts), max(1, 1280 // max(1, w)))
        page = PImage.new('RGB', (cols * w, -(-len(cuts) // cols) * h))
        d = ImageDraw.Draw(page)
        for k, (fid, s, cut) in enumerate(cuts):
            at = (k % cols * w, k // cols * h)
            page.paste(cut.resize((w, h)), at)
            d.text((at[0] + 4, at[1] + 4), f'#{fid} s{s}', fill=(255, 255, 0))
        out.append(view(page, 1))
    return out


@guard
def bench_counters(lines: int, frames: str = 'all') -> str:
    """The mission's on-screen counters (DISPLAY_COUNTER, bottom left) read as numbers from archived frames -- text,
    no image, the game untouched. lines: how many counters the map shows (top to bottom). frames as bench_strip.
    '?' = nothing read there (no digit templates yet: counters.py calibrate)."""
    import counters
    ids = [f['id'] for f in S.frames if f['second'] is not None]        # not the menu walk's frames (I22)
    if frames.startswith('last'):
        ids = ids[-int(frames[4:] or 5):]
    elif frames != 'all':
        ids = [int(v) for v in frames.split(',')]
    rows = []
    for fid in ids:
        vals = counters.read(S.archived(fid), lines)
        rows.append(f'#{fid} s{S.frames[fid - 1]["second"]:.0f}{logic(fid)}: '
                    + ' '.join('?' if v is None else str(v) for v in vals))
    return ' | '.join(rows) or 'BENCH: no frames'


@guard
def bench_strip(x0: float = harness.COUNTER_BOX[0], y0: float = harness.COUNTER_BOX[1],
                x1: float = harness.COUNTER_BOX[2], y1: float = harness.COUNTER_BOX[3], frames: str = 'all',
                zoom: float = 1.5) -> list:
    """The same screen box (pixels) cut from several archived frames, side by side with their mission seconds --
    a timeline in one small image, the game untouched. Default box: the script counters (DISPLAY_COUNTER, bottom
    left), so a test map that counts what it checks reads as numbers over time. frames: 'all', 'last5' or '3,7,10'."""
    from PIL import Image as PImage, ImageDraw
    ids = [f['id'] for f in S.frames if f['second'] is not None]        # not the menu walk's frames (I22)
    if frames.startswith('last'):
        ids = ids[-int(frames[4:] or 5):]
    elif frames != 'all':
        ids = [int(v) for v in frames.split(',')]
    if not ids:
        return 'BENCH: no frames'
    box = tuple(int(v) for v in (x0, y0, x1, y1))
    w, h, tag = box[2] - box[0], box[3] - box[1], 44
    cols = max(1, min(len(ids), 1280 // (w + tag)))
    page = PImage.new('RGB', (cols * (w + tag), -(-len(ids) // cols) * h))
    d = ImageDraw.Draw(page)
    for k, fid in enumerate(ids):
        x, y = k % cols * (w + tag), k // cols * h
        page.paste(S.archived(fid).crop(box), (x + tag, y))
        d.text((x + 2, y + h // 2 - 6), f's{S.frames[fid - 1]["second"]:.0f}', fill=(255, 255, 0))
    return [f'box {box}, frames {ids[0]}..{ids[-1]}', view(page, zoom)]


@guard
def bench_where(x: float, y: float, to_world: bool = False) -> str:
    """World point -> screen pixel under the current camera (or screen -> world with to_world=true)."""
    if to_world:
        return f'screen ({x}, {y}) -> world {S.to_world(x, y)}'
    return f'world ({x}, {y}) -> screen {S.to_screen(x, y)}; minimap {harness.calib.world_to_minimap(x, y)}'


@guard
def bench_status() -> str:
    """Is a game running, which mod, mission second, frames so far, the last log lines."""
    alive = S.p is not None and S.p.poll() is None
    return (f'alive={alive} mod={S.mod} second={S.second()} paused={S.paused} frames={len(S.frames)} camera={S.view} '
            f'run_dir={S.run_dir} log={S.log[-5:]}')


@guard
def bench_stop() -> str:
    """Close the bench game and free the bench lock (frames stay in the run folder)."""
    r = S.stop()
    return f'stopped {r["mod"]}: {r["frames"]} frames in {r["run_dir"]}' + (f' -- WARNING {r["warning"]}'
                                                                          if r.get('warning') else '')


# ------------------------------------------------------------- the decoupled builds (lab/core), one call each
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BUILD = os.path.join(ROOT, 'lab', 'core', 'modkit', 'build.py')
# the builds run in the base interpreter, in their own process: fresh code on every call (a check just edited), and
# the pipeline's module state (templates, strings) starts empty each time
BASE_PY = getattr(sys, '_base_executable', sys.executable)


def lab(*args, timeout=900):
    import subprocess
    r = subprocess.run([BASE_PY, '-I', '-X', 'utf8', *args], capture_output=True, text=True, encoding='utf-8',
                       errors='replace', cwd=ROOT, timeout=timeout)
    return r.returncode, r.stdout + (('\n' + r.stderr) if r.stderr.strip() else '')


def tail(text, n=12):
    return '\n'.join(text.strip().splitlines()[-n:])


def brief(tool, text):
    """A step's text inside cnv_check, without what the verdict repeats: the counters come once, folded, in the
    judge's report, so a watch keeps only its frame span and its events (captions, the stop) and bench_counters
    nothing; bench_start drops the menu-by-menu log. The full rows stay in bench_watch itself and the run folder."""
    import re
    if tool == 'bench_counters':
        return 'read' if not text.startswith('BENCH') else text
    if tool == 'bench_start':
        return re.sub(r'; menu \d+ [^;]*', '', text)
    if tool != 'bench_watch':
        return text[:600]
    rows = text.split(' | ')
    frames = [(m.group(0), r) for r in rows for m in [re.search(r'#\d+ s[\d.]+', r)] if m]
    seconds = [f.split()[1] for f, _ in frames]
    events = [f + ' caption changed' for f, r in frames if 'CAPTION CHANGED' in r]
    events += [r for r in rows if r.startswith(('UNTIL met', 'stopped:', 'could not pause'))]
    span = f'{len(seconds)} frames {seconds[0]}..{seconds[-1]}' if seconds else 'no frames'
    return span + ('; ' + '; '.join(events) if events else '')


# scripted runs (_cnv_check, run_steps) play the mission at x8: the same verdicts as x1 on six checks, a quarter of
# the time (bench 2026-10-27, ADR 0007); harness.SPEED stays x1 for anything else that imports the harness
CHECK_SPEED = float(os.environ.get('RA3_BENCH_SPEED') or 8)


def run_steps(steps, out):
    """[[tool, {args}], ...] in this process at CHECK_SPEED, one printed line a step ('k tool args => text | ...');
    pictures saved to out. A failed bench_start ends the list (later steps could only read what it archived), and
    bench_stop runs at the end whatever happens."""
    was, harness.SPEED = harness.SPEED, CHECK_SPEED
    try:
        for k, (name, args) in enumerate(steps, 1):
            got = globals()[name](**args)
            texts = []
            for x in got if isinstance(got, list) else [got]:
                if isinstance(x, str):
                    texts.append(x)
                else:                           # one picture a step at most
                    p = os.path.join(out, f'{k:02d}_{name}.png')
                    x.save(p)
                    texts.append(f'[image -> {p}]')
            print(f'{k} {name} {json.dumps(args)} => ' + ' | '.join(texts), flush=True)
            if name == 'bench_start' and texts and texts[0].startswith('BENCH:'):
                break
    finally:
        if S.p is not None:
            print('bench_stop =>', safe_stop(), flush=True)
        harness.SPEED = was


def _cnv_check(name, check, build, keep, shell=()):
    was = harness.SPEED
    harness.SPEED = CHECK_SPEED         # before bench_start: the shim hooks the clocks only when the game starts sped up
    try:
        return _cnv_run(name, check, build, keep, shell)
    finally:
        harness.SPEED = was


def _prune_if_low():
    """Disk near full: start prune.py (oldest bench leftovers first) in the background (user 12-02)."""
    import shutil
    import subprocess
    if shutil.disk_usage(os.path.expanduser('~')).free < 100 * 2 ** 30:     # prune.MIN_FREE_GB
        prune = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'prune.py')
        subprocess.Popen([sys.executable, '-I', '-X', 'utf8', prune, '--apply'],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def logic_counters(log, n, end):
    """ra3ext's `ctr: frame=F v=a b ?` lines (RA3EXT_CTR, D262: the counters every 15 logic frames) up to frame `end`
    as bench_counters' text, a row a logic second: '#0 s2 f30: 6 0 5 | ...' (build.parse_counters reads f / 15)."""
    rows = []
    for line in open(log, encoding='utf-8', errors='replace') if log and os.path.isfile(log) else ():
        if line.startswith('ctr: frame='):
            f, _, vals = line[11:].strip().partition(' v=')
            if ' end=' in f:    # D263: Mission Won / Lost came up -- the counters leave the screen from then to the
                # watches' end, rows of none (the bench's ENDED, as the shots of the counters showed it)
                rows += [f'#0 s{g // 15} f{g}: ' + ' '.join(['?'] * n) for g in range(int(f.split()[0]), int(end) + 1, 15)]
                break
            if int(f) <= end:
                rows.append(f'#0 s{int(f) // 15} f{f}: ' + ' '.join((vals.split() + ['?'] * n)[:n]))
    return ' | '.join(rows) or 'BENCH: no ctr lines (ra3ext RA3EXT_CTR)'


def logic_ended(log):
    """ra3ext's log has the end line (D263: Mission Won / Lost came up)."""
    return bool(log) and os.path.isfile(log) and any(
        x.startswith('ctr: frame=') and ' end=' in x for x in open(log, encoding='utf-8', errors='replace'))


def _cnv_run(name, check, build, keep, shell=(), logic=None):
    """logic='x1' | 'ffwd' (D262): the counters come from ra3ext's log by logic frame, not off screen shots by wall
    second -- the same rows at the game's own speed and in its fast-forward (RA3EXT_SPEED=ffwd, ~60x); the dll goes in
    even for a mod without ra3ext.allow (an empty one for the run). Watches then run their whole span (no `until`)."""
    _prune_if_low()
    args = [BUILD, name] + (['--check', check] if check else []) + list(shell)
    code, out = lab(*args, '--plan', *([] if build else ['--no-build']))
    plan = next((json.loads(x[5:]) for x in out.splitlines() if x.startswith('PLAN ')), None)
    if code or plan is None:
        return 'BUILD FAILED:\n' + tail(out, 25)
    built = [x for x in out.splitlines() if x.startswith(('lint:', '-> ', plan['mod'] + ':'))]
    if plan.get('staged'):
        return '\n'.join(built + ['RA3 is running: built to work/staging, no bench run'])
    if not plan['steps']:
        return '\n'.join(built + ['built (no check: nothing to run)'])
    lines, counted, done, verdict = built, '', '', ''
    ctr = plan.get('ctr') or []
    allow = os.path.join(os.path.dirname(harness.skudef(plan['mod'])), 'ra3ext.allow')
    made = bool(logic) and not os.path.isfile(allow)
    if logic:
        if not ctr:
            return '\n'.join(built + ['logic counters: the check shows no counters'])
        if made:
            open(allow, 'w').close()
        S.ext_env = {'RA3EXT_CTR': ','.join(ctr), **({'RA3EXT_SPEED': 'ffwd'} if logic == 'ffwd' else {})}
    end = 15 * sum(a.get('seconds', 0) for t, a in plan['steps'] if t == 'bench_watch')
    try:
        for tool, a in plan['steps']:
            if logic and tool == 'bench_watch':
                a = {k: v for k, v in a.items() if k != 'until'}
            if logic and tool == 'bench_counters':
                counted = logic_counters(S.ext_log, len(ctr), end)
                lines.append(f'bench_counters (logic, to f{end:g}): {brief(tool, counted)}')
                continue
            # D263: the log says the mission ended (in fast-forward it can end before the bench is in: a9:win won at
            # f495, the bench in at ~f1100) -- the rows are all in the log, nothing more to watch
            if logic and tool == 'bench_watch' and logic_ended(S.ext_log):
                done = 'mission has ended'
            # the condition came: the waits for it go; a watch without one (a look after it) still runs
            if done and tool == 'bench_watch' and (done != 'UNTIL met' or a.get('until')):
                lines.append(f'bench_watch: skipped ({done})')
                continue
            got = globals()[tool](**a)
            text = ' '.join(x for x in (got if isinstance(got, list) else [got]) if isinstance(x, str))
            lines.append(f'{tool}: {brief(tool, text)}')
            if text.startswith('BENCH:') and tool == 'bench_start' and not (logic and logic_ended(S.ext_log)):
                return '\n'.join(lines)
            if tool == 'bench_counters':
                counted = text
            if tool == 'bench_watch':           # nothing more to wait for: the condition came, or the game ended
                done = next((w for w in ('UNTIL met', 'mission has ended', 'stopped:') if w in text), '')
        ext = harness.ext_summary(S.ext_log)    # engine line D: the dll's create / update lines, read before the stop
        if ext:
            lines.append(ext)
        # judged and written down while the game is still up: a stop that goes wrong (bench 2026-11-10: the game not
        # out 10 s after its kill, TimeoutExpired) must not take the readings and the verdict with it
        code, out = lab(*args, '--judge', counted, timeout=120)
        if done == 'stopped:' and 'RESULT FAIL' in out:     # bench 2026-10-22: the shim went quiet, the rerun passed
            out += ('\nBENCH DROPOUT: the capture stopped before the check was over -- "no reading" FAILs say nothing '
                    'about the mission; run again with build=false')
        verdict = out.strip()
        save_result(S.run_dir, lines + [verdict])
    finally:
        if not keep and S.p is not None:
            lines.append(safe_stop())
        if made:
            os.remove(allow)
    return '\n'.join(lines + [verdict])


def safe_stop():
    """bench_stop at cnv_check's end: whatever goes wrong in the stop is a warning line, never the run's result."""
    try:
        return bench_stop()
    except Exception as e:      # noqa: BLE001 -- the verdict is already out; the stop only reports
        return f'bench_stop: WARNING {type(e).__name__}: {e}'


def save_result(run_dir, lines):
    """cnv_check's steps, readings and verdict as run_dir/cnv_result.txt -- written before the stop."""
    if not run_dir or not os.path.isdir(run_dir):
        return
    with open(os.path.join(run_dir, 'cnv_result.txt'), 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines) + '\n')


@guard
def bench_menu(scale: float = 0.5) -> list:
    """The mission menu (what Esc opens) as the player sees it: the objectives list (green main, yellow bonus, done
    / failed marks), the selected one's description, the battlefield map with the objective markers. Hold mode: the
    pause is that menu; otherwise Esc opens it for the picture and closes it again."""
    h = S.window()
    if S.hold:
        S.pause()
        fid, img = S.frame('mission menu')
    else:
        harness.key(h, 0x1B)
        time.sleep(0.8)
        fid, img = S.frame('mission menu')
        harness.key(h, 0x1B)
    return [f'frame {fid} at mission second {S.second()}: the mission menu', view(img, scale)]


if __name__ == '__main__':
    a = sys.argv[1]
    plan = json.load(open(a, encoding='utf-8')) if os.path.exists(a) else json.loads(a)
    dest = sys.argv[2] if len(sys.argv) > 2 else os.path.join(labpaths.WORK, 'testbench', 'client')
    os.makedirs(dest, exist_ok=True)
    run_steps(plan, dest)


