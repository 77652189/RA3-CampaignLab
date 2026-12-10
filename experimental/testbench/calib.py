r"""World -> screen calibration of the bench camera at the CNV mission start (maps built on CampNew18's island:
the camera starts at its InitialCameraPosition), so bench clicks and box selections are computed, not guessed.

Two frames 3 s after the mission start (run_bench.ps1 -Nav), built with make_campnew28.py: CNV_CALIB=base (no
markers) and CNV_CALIB=grid (a 5 x 5 grid of Guardians, make_campnew28.CALIB_GRID = CALIB_GRID below). Their difference gives the
markers on screen; rows / columns are matched to the grid (rows top to bottom = north to south, columns left to
right = west to east; points off screen are skipped) and a homography (ground plane -> screen) is fitted.

  python -I experimental/testbench/calib.py fit [base.png grid.png]   -> work/testbench/calib.json
  python -I experimental/testbench/calib.py screen <x> <y>            world -> screen
  python -I experimental/testbench/calib.py world <u> <v>             screen -> world

From code: calib.world_to_screen(x, y), calib.screen_to_world(u, v).
"""
import json
import os
import sys

import numpy as np
from PIL import Image
sys.path.insert(0, os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'campaign')))
import labpaths  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
DIR = os.path.join(labpaths.WORK, 'testbench', 'calib')
OUT = os.path.join(labpaths.WORK, 'testbench', 'calib.json')
UI = [(1040, 0, 1280, 270), (1100, 575, 1280, 720), (0, 0, 140, 100), (0, 650, 200, 720),
      (345, 135, 835, 175)]                                  # minimap, panels, caption bar: never markers


def blobs(base, grid, thr=60, min_area=120):
    a = np.asarray(Image.open(base).convert('RGB'), dtype=np.int16)
    b = np.asarray(Image.open(grid).convert('RGB'), dtype=np.int16)
    mask = np.abs(a - b).sum(axis=2) > thr
    for x0, y0, x1, y1 in UI:
        mask[y0:y1, x0:x1] = False
    m = mask[::2, ::2]                                        # half resolution is plenty
    seen = np.zeros_like(m)
    out = []
    h, w = m.shape
    for y in range(h):
        for x in range(w):
            if m[y, x] and not seen[y, x]:
                stack, pts = [(y, x)], []
                seen[y, x] = True
                while stack:
                    cy, cx = stack.pop()
                    pts.append((cy, cx))
                    for ny in range(cy - 2, cy + 3):          # 5 x 5 neighbourhood joins barrels to bodies
                        for nx in range(cx - 2, cx + 3):
                            if 0 <= ny < h and 0 <= nx < w and m[ny, nx] and not seen[ny, nx]:
                                seen[ny, nx] = True
                                stack.append((ny, nx))
                if len(pts) * 4 >= min_area:
                    ys, xs = zip(*pts)
                    out.append((2 * sum(xs) / len(xs), 2 * sum(ys) / len(ys), 4 * len(pts)))
    return out


def homography(world, screen):
    A = []
    for (x, y), (u, v) in zip(world, screen):
        A.append([x, y, 1, 0, 0, 0, -u * x, -u * y, -u])
        A.append([0, 0, 0, x, y, 1, -v * x, -v * y, -v])
    _, _, vt = np.linalg.svd(np.asarray(A, float))
    H = vt[-1].reshape(3, 3)
    return H / H[2, 2]


def _apply(H, x, y):
    p = H @ np.array([x, y, 1.0])
    return float(p[0] / p[2]), float(p[1] / p[2])


# make_campnew28.A (the first 游隼, on the island's west field) and its CALIB_GRID, copied: importing make_campnew28 runs
# the probes 23 .. 27, which point the packaging chain at themselves (the product's import tree has none: G7b)
A = (1180.0, 2375.0)
CALIB_GRID = [(A[0] + dx, A[1] + dy) for dy in (-150, 0, 150, 300, 450) for dx in (-300, -150, 0, 150, 300)]
# seed: units read off CampNew28 frames by eye (offsets from A): the two 游隼 and the three Hammers
SEED = [((0, 0), (530, 507)), ((45, 0), (580, 507)), ((-60, 460), (495, 62)), ((0, 460), (563, 62)),
        ((60, 460), (630, 62))]


def fit(base, grid, radius=70):
    """Markers are matched to grid points by nearest prediction (seed homography first, then refitted), not by
    sorting into rows: perspective tilts the rows and units of the base map move between the two runs."""
    pts = [p[:2] for p in blobs(base, grid)]
    ax, ay = A
    H = homography([(ax + dx, ay + dy) for (dx, dy), _ in SEED], [s for _, s in SEED])
    for _ in range(4):
        world, screen = [], []
        for g in CALIB_GRID:
            u, v = _apply(H, *g)
            d = [np.hypot(u - p[0], v - p[1]) for p in pts]
            if d and min(d) < radius:
                world.append(g)
                screen.append(pts[int(np.argmin(d))])
        H = homography(world, screen)
    err = [np.hypot(*np.subtract(_apply(H, *w), s)) for w, s in zip(world, screen)]
    with open(OUT, 'w', encoding='utf-8') as f:
        json.dump(dict(H=H.tolist(), points=[dict(world=w, screen=[round(s[0], 1), round(s[1], 1)])
                                             for w, s in zip(world, screen)],
                       note='world (map units) -> 1280x720 screen at the CNV mission start camera'), f, indent=1)
    print(f'{len(pts)} blobs, {len(world)} of {len(CALIB_GRID)} grid points matched; residual mean {np.mean(err):.1f} px, '
          f'max {np.max(err):.1f} px -> {OUT}')


# A retail campaign map's start camera is not the CNV island's (its scripts zoom the camera), so the mapping is fitted
# again from landmarks read off a frame of that map. A profile is retail_cam/<map>.json (in the repo): the landmarks
# ("points", written by hand off a frame: world (x, y) from retail_objects, screen (u, v) of the same thing) and what
# fit_retail derived from them: a pinhole camera facing north (look-at point, pitch, distance, focal length), its
# ground-plane homography H and `start_view`, the look-at point (a minimap jump moves the same camera over the ground,
# so a point at world p is drawn where p - view + start_view was at the start). set_profile(name) switches H and
# START_VIEW to it, set_profile(None) back to the CNV island's (harness.Session does so at every start).
PROFILE = None
DEFAULT_VIEW = None
RETAIL_CAM = os.path.join(HERE, 'retail_cam')


def profile_path(name):
    return os.path.join(RETAIL_CAM, f'{name}.json')


def set_profile(name):
    """Use the camera fitted for retail map `name` (True: found and used; False: none fitted, the CNV island's
    mapping stays -- then clicks on that map are not to be trusted)."""
    global PROFILE, START_VIEW, DEFAULT_VIEW
    if DEFAULT_VIEW is None:
        DEFAULT_VIEW = START_VIEW
    PROFILE, START_VIEW = None, DEFAULT_VIEW
    if not name or not os.path.exists(profile_path(name)):
        return False
    with open(profile_path(name), encoding='utf-8') as f:
        d = json.load(f)
    if 'H' not in d:
        return False
    PROFILE, START_VIEW = d, tuple(d['start_view'])
    return True


def pinhole(p, x, y, z=0.0):
    """Screen (u, v) of world point (x, y, z) for a camera facing north: p = (look-at x, look-at y, pitch, distance
    to the look-at point, focal length in px); the look-at point stands at the centre of the 1280x720 screen."""
    cx, cy, th, dist, f = p[:5]
    cam = np.array([cx, cy - dist * np.cos(th), dist * np.sin(th)])
    fwd = np.array([0, np.cos(th), -np.sin(th)])
    up = np.array([0, np.sin(th), np.cos(th)])
    q = np.array([x, y, z]) - cam
    zc = fwd @ q
    return 640 + f * q[0] / zc, 360 - f * (up @ q) / zc


def fit_retail(name):
    """Fit retail map `name`'s camera from the landmarks of its profile file (needs scipy): "points" lists
    {"what", "world": [x, y], "screen": [u, v], "raised": true when the screen point is the top of something
    `height` world units tall (a fence post: the height is fitted, shared by all raised points)}; "corners" (optional,
    same shape, weak prior) the screen corners' world points read off the minimap's view trapezoid."""
    from scipy.optimize import least_squares
    with open(profile_path(name), encoding='utf-8') as f:
        d = json.load(f)
    pts, corners = d['points'], d.get('corners', [])

    def res(p, wc=0.5):
        r = []
        for q in pts:
            u, v = pinhole(p, *q['world'], z=p[5] if q.get('raised') else 0.0)
            r += [u - q['screen'][0], v - q['screen'][1]]
        for q in corners:
            u, v = pinhole(p, *q['world'])
            r += [wc * (u - q['screen'][0]), wc * (v - q['screen'][1])]
        return np.asarray(r)

    cx = float(np.mean([q['world'][0] for q in pts]))
    cy = float(np.mean([q['world'][1] for q in pts]))
    best = None
    for th in (0.7, 0.9, 1.1):                      # a few starts: the focal length / distance trade off
        for dist in (800, 1500, 2500):
            s = least_squares(res, [cx, cy, th, dist, 0.7 * dist + 300, 25.0], x_scale=[100, 100, 0.2, 300, 200, 10],
                              bounds=([-500, 0, 0.2, 200, 200, 0], [5000, 5000, 1.5, 8000, 6000, 80]))
            if best is None or s.cost < best.cost:
                best = s
    p = best.x
    r = res(p, 1.0)[:2 * len(pts)].reshape(-1, 2)
    world = [(x, y) for x in np.linspace(p[0] - 400, p[0] + 400, 5) for y in np.linspace(p[1] - 300, p[1] + 300, 5)]
    H = homography(world, [pinhole(p, *w) for w in world])
    d.update(H=H.tolist(), start_view=[round(float(p[0]), 1), round(float(p[1]), 1)], height=round(float(p[5]), 1),
             pinhole=dict(look_at=[round(float(p[0]), 1), round(float(p[1]), 1)],
                          pitch_deg=round(float(np.degrees(p[2])), 1), distance=round(float(p[3]), 1),
                          focal_px=round(float(p[4]), 1)),
             residual_px=dict(rms=round(float(np.sqrt((r ** 2).mean())), 1), max=round(float(np.abs(r).max()), 1)),
             note=f'ground plane (map units) -> 1280x720 screen at the start camera of retail map {name}')
    with open(profile_path(name), 'w', encoding='utf-8') as f:
        json.dump(d, f, indent=1, ensure_ascii=False)
    print(f'{len(pts)} landmarks; pinhole {d["pinhole"]}, post height {d["height"]}; residual {d["residual_px"]} px '
          f'-> {profile_path(name)}')


def _H():
    if PROFILE:
        return np.asarray(PROFILE['H'])
    with open(OUT, encoding='utf-8') as f:
        return np.asarray(json.load(f)['H'])


# minimap (1280x720 bench, maps built on CampNew18's island): our four Guardians at MINIMAP_MARKS of
# make_campnew28 (CNV_CALIB=minimap) read off the minimap as 3x3 blue squares (enemy units in the fog are not drawn).
# Clicking a minimap point centres the camera there (bench: the yellow view box jumps to the click; arrow keys
# barely moved it).
MINIMAP_POINTS = [((1700.0, 1500.0), (1145.0, 141.0)), ((3500.0, 1700.0), (1211.0, 134.0)),
                  ((3300.0, 3500.0), (1204.0, 68.0)), ((1600.0, 3300.0), (1141.0, 75.0))]


def _minimap_affine():
    A = np.array([[x, y, 1.0] for (x, y), _ in MINIMAP_POINTS])
    B = np.array([s for _, s in MINIMAP_POINTS])
    M, *_ = np.linalg.lstsq(A, B, rcond=None)
    return M                                          # 3 x 2: [x y 1] @ M = (u, v)


FULL = (0.0, 0.0, 5000.0, 5000.0)     # the island's playable area when MINIMAP_POINTS were read: the minimap's box


def _fit(x, y, border):
    """Where (x, y) sits on the minimap in terms of the whole map: the minimap draws only the playable area, fitted
    into its square box with the aspect kept and centred (bench 2026-10-27: the festival's 'west of the canal',
    3640 x 5000, was drawn 1108..1242 across of the box's 1083..1268, the full height)."""
    if not border:
        return x, y
    x0, y0, x1, y1 = border
    k = (FULL[2] - FULL[0]) / max(x1 - x0, y1 - y0)
    return (FULL[0] + FULL[2]) / 2 + (x - (x0 + x1) / 2) * k, (FULL[1] + FULL[3]) / 2 + (y - (y0 + y1) / 2) * k


def world_to_minimap(x, y, border=None):
    """The minimap pixel of world (x, y); border (x0, y0, x1, y1): the playable area now (None: the whole map)."""
    u, v = np.array([*_fit(x, y, border), 1.0]) @ _minimap_affine()
    return round(float(u)), round(float(v))


def minimap_drawn(img):
    """(width, height) in pixels of what the minimap draws on a frame: its box less the black bars beside or above a
    playable area narrower or flatter than square. None when the box is all black (no minimap: a cut scene)."""
    (u0, v0), (u1, v1) = world_to_minimap(FULL[0], FULL[3]), world_to_minimap(FULL[2], FULL[1])
    a = np.asarray(img.convert('RGB').crop((u0 + 2, v0 + 2, u1 - 2, v1 - 2)), dtype=np.int16).sum(axis=2) > 30
    if not a.any():
        return None
    return int((a.mean(axis=0) > 0.2).sum()) + 4, int((a.mean(axis=1) > 0.2).sum()) + 4


def drawn_size(border):
    """The (width, height) in pixels the minimap draws a playable area at."""
    x0, y0, x1, y1 = border
    (u0, v0), (u1, v1) = world_to_minimap(x0, y1, border), world_to_minimap(x1, y0, border)
    return u1 - u0, v1 - v0


# what the start camera looks at, in minimap-click terms: not the InitialCameraPosition waypoint (1250, 2500) --
# with that the three Hammers of CampNew30's second group landed (+71, +35) px off after a minimap click; solved
# from them (1293.8..1297.7, 2462.7..2469.1)
START_VIEW = (1296.0, 2466.0)


def world_to_screen_at(x, y, view):
    """Screen point of world (x, y) once a minimap click at world_to_minimap(*view) has moved the camera there
    (same zoom and angle, so the start camera's mapping shifted by view - START_VIEW)."""
    return world_to_screen(x - view[0] + START_VIEW[0], y - view[1] + START_VIEW[1])


def world_to_screen(x, y):
    u, v = _apply(_H(), x, y)
    return round(u), round(v)


# -- terrain under the camera (engine line round 8, benches/ui/presentation/checks.py#engine_camera, run CampCameraWhere_mcp_1104_150834) --
# The mapping above is a flat ground plane. The game's camera looks at a height of its own: over flat ground the
# ground's, but near higher ground it looks higher (A4's back lane V1, a terrace edge 40-60 south: 43 of our units
# up, the engineer drawn 26 px low); lower ground around does not pull it down. A point HEIGHT_Y world units north
# per unit of our height (ours = stored / 16) above that look height is drawn where that flat-ground point is (solved
# from four heights under one camera: ~52 deg down). The look height is fitted, not read from the game: the ground at
# the point plus the root mean square of what rises above it within PIVOT_R (13 probes, rows within 12 px, RMS 6 --
# as close as the flat mapping itself gets on flat ground; the old flat-only mapping was 66 px off at worst).
HEIGHT_Y = 0.48
PIVOT_R = 100


def _load_file(name, path):
    import importlib.util
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


class Ground:
    """A map's terrain heights (our units), bilinear between cells, and the height the camera looks at. `mod`: a
    built mod's name, a .map / .big path, or a retail campaign map's name (maprender.load)."""

    def __init__(self, mod):
        maprender = _load_file('maprender', os.path.join(ROOT, 'experimental', 'campaign', 'maprender.py'))
        hm = sys.modules['mapterrain'].HeightMap(maprender.load(mod))
        self.w, self.h, self.border = hm.width, hm.height, hm.border
        self.e = np.asarray(hm.elev, dtype=np.float64).reshape(hm.height, hm.width) / sys.modules['mapterrain'].SCALE
        self._pivots = {}

    def at(self, x, y):
        fx = min(max(x / 10.0 + self.border, 0.0), self.w - 1.001)
        fy = min(max(y / 10.0 + self.border, 0.0), self.h - 1.001)
        i, j = int(fx), int(fy)
        a, b = fx - i, fy - j
        e = self.e
        return float(e[j, i] * (1 - a) * (1 - b) + e[j, i + 1] * a * (1 - b) + e[j + 1, i] * (1 - a) * b +
                     e[j + 1, i + 1] * a * b)

    def pivot(self, x, y):
        key = (round(x, 1), round(y, 1))
        if key not in self._pivots:
            g = self.at(x, y)
            rise = [max(self.at(x + dx, y + dy) - g, 0.0) ** 2 for dx in range(-PIVOT_R, PIVOT_R + 1, 10)
                    for dy in range(-PIVOT_R, PIVOT_R + 1, 10) if dx * dx + dy * dy <= PIVOT_R * PIVOT_R]
            self._pivots[key] = g + (sum(rise) / len(rise)) ** 0.5
        return self._pivots[key]

    def lift(self, x, y, view):
        """World y to add to (x, y) before the flat mapping, the camera on `view`: negative (drawn lower) where the
        ground at (x, y) is below the height the camera looks at."""
        return HEIGHT_Y * (self.at(x, y) - self.pivot(*view))


def screen_to_world(u, v):
    x, y = _apply(np.linalg.inv(_H()), u, v)
    return round(x, 1), round(y, 1)


if __name__ == '__main__':
    cmd = sys.argv[1]
    if cmd == 'fit':
        fit(*(sys.argv[2:4] or [os.path.join(DIR, 'base.png'), os.path.join(DIR, 'grid.png')]))
    elif cmd == 'fit_retail':       # fit_retail <map>: from retail_cam/<map>.json's landmarks
        fit_retail(sys.argv[2])
    elif cmd == 'screen':
        print(*world_to_screen(float(sys.argv[2]), float(sys.argv[3])))
    elif cmd == 'world':
        print(*screen_to_world(float(sys.argv[2]), float(sys.argv[3])))
