r"""Screen-driven menu navigation for run_bench.ps1 -Nav: from the main menu into the CNV test mission as soon as each
screen appears, instead of clicks at fixed seconds (the fixed timeline reached the mission at ~66 s, idling 16 s on
a main menu that was ready at 20 s; load times also vary run to run).

Each step waits for its screen, recognised by a small patch compared with a template cut from a reference run
(mean absolute grey difference), or by the mean brightness of a region (videos: dark, then bright), and then does
its actions. The templates are cut locally from a reference timeline (work/, not in git: no game art in the repo).

  python -I experimental/testbench/nav.py build <reference shots dir>     -> work/testbench/nav/ (templates + nav.json)
  python -I experimental/testbench/nav.py check <frame.bmp> <step index>  -> "match <metric>" | "no <metric>"

Reference frames (1280 x 720, see STEPS): run_bench.ps1 with the old fixed clicks and -Shots every few seconds.
"""
import json
import os
import sys

from PIL import Image, ImageStat
sys.path.insert(0, os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'campaign')))
import labpaths  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(labpaths.WORK, 'testbench', 'nav')

# (name, how, reference frame, box (x0, y0, x1, y1), threshold, actions); how: 'tpl' = patch matches the template
# (diff below threshold), 'dark' / 'bright' = mean brightness of the box below / above threshold.
# actions: ('click', x, y), ('key', vk), ('wait', seconds)
STEPS = [
    ('main menu', 'tpl', '028s', (290, 245, 430, 272), 18, [('click', 330, 258)]),
    ('campaign submenu', 'tpl', '037s', (330, 300, 430, 326), 18, [('click', 370, 313)]),
    ('faction select', 'tpl', '039s', (560, 220, 720, 420), 25, [('click', 637, 315), ('wait', 0.6),
                                                                  ('click', 875, 676)]),
    ('briefing video: black', 'dark', None, (440, 200, 840, 520), 12, []),
    ('briefing video: playing', 'bright', None, (440, 200, 840, 520), 30, [('key', 27)]),
    ('mode select', 'tpl', '048s', (640, 655, 800, 690), 18, [('click', 715, 672)]),
    ('world map', 'tpl', '053s', (960, 660, 1120, 690), 18, [('key', 27), ('wait', 1.5), ('click', 1040, 676)]),
    ('mission briefing', 'tpl', '062s', (800, 660, 960, 690), 18, [('click', 877, 675)]),
    ('in game', 'tpl', '066s', (1105, 580, 1275, 715), 25, []),
]


# Popups over the menus that eat the steps' clicks: (name, template, box, threshold, click). The Tacitus update
# dialog (C&C:Online's game patch, Data\dsound.dll) comes up on every start, even after updating (2026-10-20):
# answer No, which changes nothing (Never ask again would write the user's Tacitus.ini in the game folder).
# Tacitus 1.1.1 (2026-10-21) put its update dialog up again and the bench copy's dsound.dll was renamed off
# (dsound.dll.tacitus110.off: the bench plays offline and needs no C&C:Online). Without it the game's own "connection
# lost" box (连接中断通知, no backend server) comes up over the menus instead: OK.
POPUPS = [('tacitus update', 'popup_tacitus.png', (390, 132, 890, 152), 18, (553, 561)),
          ('connection lost', 'popup_offline.png', (540, 155, 740, 190), 18, 'popup_ok')]   # D207: found, not fixed

# The skirmish lobby's way (D207, play.py run --skirmish): reference frames in OUT/skirm_ref/ (bench 12-10, 1280 x 720,
# the profile's Skirmish.ini remembering an Allied player); `build_skirmish` cuts the screens' templates and the buttons
# the walk looks for. FINDS: name -> (reference, box of the button's face). ('find', name, area) clicks the centre of
# the topmost place in `area` that looks like it; ('unless', name, area, actions) does `actions` only when nothing in
# `area` looks like it (the lobby remembers its last AI slot: no second AI).
FINDS = {'btn_versus': ('menu', (285, 305, 375, 345)), 'btn_skirmish': ('versus', (330, 366, 415, 391)),
         'map_cabana': ('lobby', (190, 241, 312, 261)), 'slot_closed': ('lobby', (188, 475, 222, 493)),
         'ai_easy': ('dropdown', (188, 527, 222, 545)), 'btn_start': ('lobby', (800, 662, 890, 692)),
         'popup_ok': ('popup', (590, 416, 680, 446))}
FIND_THR = 20
SKIRMISH = [
    ('main menu', 'menu', (290, 245, 430, 272), 18, [('find', 'btn_versus', (250, 150, 540, 560))]),
    ('versus submenu', 'versus', (300, 366, 470, 470), 18, [('find', 'btn_skirmish', (280, 350, 540, 480))]),
    ('skirmish lobby', 'lobby', (185, 22, 330, 72), 18, [
        ('find', 'map_cabana', (185, 140, 495, 368)), ('wait', 1),
        ('unless', 'ai_easy', (185, 468, 500, 604), [('find', 'slot_closed', (185, 468, 500, 604)), ('wait', 1),
                                                     ('find', 'ai_easy', (185, 496, 500, 612))]),
        ('wait', 1), ('find', 'btn_start', (300, 640, 980, 712))]),
]


def cut_popups(frame, only=None):
    for name, tpl, box, _, _ in POPUPS:
        if only and name != only:
            continue
        Image.open(frame).convert('L').crop(box).save(os.path.join(OUT, tpl))
        print(name, '->', os.path.join(OUT, tpl))


def popup(frame):
    """(name, (x, y)) of the click that dismisses a popup on this frame, or None (none up, or its button not found)."""
    for name, tpl, box, thr, click in POPUPS:
        path = os.path.join(OUT, tpl)
        if os.path.exists(path) and metric(frame, dict(how='tpl', box=box, template=tpl)) < thr:
            xy = locate(frame, click) if isinstance(click, str) else click
            return (name, xy) if xy else None
    return None


def locate(frame, name, area=(0, 0, 1280, 720), thr=FIND_THR):
    """Centre (x, y) of the topmost place in `area` where FINDS `name` (OUT/find_<name>.png) matches (mean absolute grey
    difference below `thr`, every second pixel; the best within 4 rows of the first that does), or None."""
    import numpy as np
    tpl = np.asarray(Image.open(os.path.join(OUT, f'find_{name}.png')), dtype=np.int16)[::2, ::2]
    img = np.asarray(Image.open(frame).convert('L').crop(tuple(area)), dtype=np.int16)
    th, tw = tpl.shape[0] * 2 - 1, tpl.shape[1] * 2 - 1
    if img.shape[0] < th or img.shape[1] < tw:
        return None
    win, best = np.lib.stride_tricks.sliding_window_view(img, (th, tw))[:, :, ::2, ::2], None
    for y in range(win.shape[0]):
        d = np.abs(win[y] - tpl).mean(axis=(1, 2))
        x = int(d.argmin())
        if d[x] < thr and (best is None or d[x] < best[0]):
            best = (float(d[x]), x, y)
        if best is not None and y - best[2] > 4:
            break
    return None if best is None else (area[0] + best[1] + tw // 2, area[1] + best[2] + th // 2)


def build_skirmish():
    """SKIRMISH's screen templates and FINDS' buttons cut from OUT/skirm_ref/<reference>.png; OUT/skirmish.json."""
    ref = os.path.join(OUT, 'skirm_ref')
    for name, (r, box) in FINDS.items():
        Image.open(os.path.join(ref, r + '.png')).convert('L').crop(box).save(os.path.join(OUT, f'find_{name}.png'))
    steps = []
    for k, (name, r, box, thr, actions) in enumerate(SKIRMISH):
        Image.open(os.path.join(ref, r + '.png')).convert('L').crop(box).save(os.path.join(OUT, f'skirm{k}.png'))
        steps.append(dict(name=name, how='tpl', box=box, threshold=thr, template=f'skirm{k}.png', actions=actions))
    with open(os.path.join(OUT, 'skirmish.json'), 'w', encoding='utf-8') as f:
        json.dump(steps, f, ensure_ascii=False, indent=1)
    print(len(steps), 'skirmish steps,', len(FINDS), 'buttons ->', OUT)


def build(ref):
    os.makedirs(OUT, exist_ok=True)
    steps = []
    for k, (name, how, frame, box, thr, actions) in enumerate(STEPS):
        tpl = None
        if how == 'tpl':
            tpl = f'step{k}.png'
            Image.open(os.path.join(ref, frame + '.png')).convert('L').crop(box).save(os.path.join(OUT, tpl))
        steps.append(dict(name=name, how=how, box=box, threshold=thr, template=tpl, actions=actions))
    with open(os.path.join(OUT, 'nav.json'), 'w', encoding='utf-8') as f:
        json.dump(steps, f, ensure_ascii=False, indent=1)
    print(len(steps), 'steps ->', OUT)


def _scaled_metric(frame, box, tpl, shift=3):
    """metric for a frame scaled down from a bigger window (harness CNV_BENCH_WIN): its text sits 1-2 px off and draws
    thinner than at 1280x720 (connection-lost title 39.7 plain), so both blurred, the best of +-`shift` px (5.4-7.2)."""
    import numpy as np
    from PIL import ImageFilter
    img, x0, y0, x1, y1 = Image.open(frame).convert('L'), *box
    a = np.asarray(tpl.convert('L').filter(ImageFilter.GaussianBlur(1.5)), dtype=np.int16)
    return min(float(np.abs(np.asarray(img.crop((x0 + dx, y0 + dy, x1 + dx, y1 + dy)).filter(
        ImageFilter.GaussianBlur(1.5)), dtype=np.int16) - a).mean())
        for dx in range(-shift, shift + 1) for dy in range(-shift, shift + 1))


def metric(frame, step):
    patch = Image.open(frame).convert('L').crop(tuple(step['box']))
    if step['how'] == 'tpl':
        tpl = Image.open(os.path.join(OUT, step['template']))
        if os.environ.get('CNV_BENCH_WIN', '1280x720') != '1280x720':
            return _scaled_metric(frame, step['box'], tpl)
        a, b = patch.tobytes(), tpl.tobytes()
        return sum(abs(x - y) for x, y in zip(a, b)) / len(a)
    return ImageStat.Stat(patch).mean[0]


def matches(step, m):
    return m > step['threshold'] if step['how'] == 'bright' else m < step['threshold']


if __name__ == '__main__':
    if sys.argv[1] == 'build':
        build(sys.argv[2])
    elif sys.argv[1] == 'skirmish':           # nav.py skirmish -> the skirmish lobby's templates (D207)
        build_skirmish()
    elif sys.argv[1] == 'find':               # nav.py find <frame> <FINDS name> -> "x y" | "none"
        xy = locate(sys.argv[2], sys.argv[3])
        print(*xy if xy else ['none'])
    elif sys.argv[1] == 'cutpopups':          # nav.py cutpopups <frame with the popups up> [popup name]
        cut_popups(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else None)
    elif sys.argv[1] == 'popup':              # nav.py popup <frame> -> "popup <name> <x> <y>" | "none"
        p = popup(sys.argv[2])
        print(f'popup {p[0].replace(" ", "_")} {p[1][0]} {p[1][1]}' if p else 'none')
    else:
        with open(os.path.join(OUT, 'nav.json'), encoding='utf-8') as f:
            step = json.load(f)[int(sys.argv[3])]
        m = metric(sys.argv[2], step)
        print('match' if matches(step, m) else 'no', round(m, 1))
