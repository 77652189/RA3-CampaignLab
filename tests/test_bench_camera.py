"""The bench camera and menu walk without the game: the minimap draws only the playable area (a mission that opens
west of a canal or a river had every camera jump ~600 off), and a "connection lost" box no longer sends the walk
back to the main menu while the mission runs."""
import os
import sys

import pytest
from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'experimental', 'cnv'))
sys.path.insert(1, os.path.join(ROOT, 'experimental', 'testbench'))
import calib  # noqa: E402
import harness  # noqa: E402
import parts  # noqa: E402

WEST = (0.0, 0.0, 3640.0, 5000.0)               # festival's 'west of the canal'


def test_the_whole_map_maps_as_calibrated():
    for p in [(1700, 1500), (3500, 1700), (3300, 3500), (1250, 2500)]:
        assert calib.world_to_minimap(*p, calib.FULL) == calib.world_to_minimap(*p)


def test_a_narrow_area_is_drawn_centred_full_height():
    # read off a bench frame (2026-10-27): 'west of the canal' drawn 1108..1242 across, the box's full height
    (u0, v0), (u1, v1) = calib.world_to_minimap(0, 5000, WEST), calib.world_to_minimap(3640, 0, WEST)
    (f0, g0), (f1, g1) = calib.world_to_minimap(0, 5000), calib.world_to_minimap(5000, 0)
    assert abs(u0 - 1108) <= 2 and abs(u1 - 1242) <= 2
    assert abs(v0 - g0) <= 1 and abs(v1 - g1) <= 1                 # (the calibration's slight skew)
    # the old mapping put an aim at x=2900 near 2200 on this map: the map line's "~600 off"
    u_old = calib.world_to_minimap(2900, 2850)[0]
    assert calib.world_to_minimap(2900, 2850, WEST)[0] - u_old > 20


def frame_with(border):
    """A frame whose minimap draws `border`: black bars round a sea-blue area of the drawn size."""
    img = Image.new('RGB', (1280, 720), (90, 120, 60))
    (b0, c0), (b1, c1) = calib.world_to_minimap(0, 5000), calib.world_to_minimap(5000, 0)
    d = ImageDraw.Draw(img)
    d.rectangle((b0, c0, b1, c1), fill=(0, 0, 0))
    if border:
        (u0, v0), (u1, v1) = (calib.world_to_minimap(border[0], border[3], border),
                              calib.world_to_minimap(border[2], border[1], border))
        d.rectangle((u0, v0, u1 - 1, v1 - 1), fill=(25, 60, 95))
    return img


def test_drawn_size_read_off_a_frame():
    for b in (calib.FULL, WEST, (0.0, 0.0, 5000.0, 2400.0)):
        w, h = calib.minimap_drawn(frame_with(b))
        pw, ph = calib.drawn_size(b)
        assert abs(w - pw) <= 4 and abs(h - ph) <= 4, b
    assert calib.minimap_drawn(frame_with(None)) is None             # a cut scene: no minimap


@pytest.fixture
def session(monkeypatch):
    s = harness.Session()
    s.borders = [('whole', calib.FULL), ('west of the canal', WEST)]
    s.last_border = s.borders[0]
    shown = {'img': frame_with(WEST)}
    clicks = []
    monkeypatch.setattr(s, '_capture', lambda name, **k: shown['img'])
    monkeypatch.setattr(s, 'window', lambda: 1)
    monkeypatch.setattr(harness, 'click', lambda h, u, v, right=False: clicks.append((u, v)))
    monkeypatch.setattr(harness.time, 'sleep', lambda t: None)
    return s, shown, clicks


def test_the_camera_follows_the_border_on_screen(session):
    s, shown, clicks = session
    s.camera(2900, 2850)
    assert clicks[-1] == calib.world_to_minimap(2900, 2850, WEST)
    shown['img'] = frame_with(calib.FULL)                            # the mission opened the whole map
    s.camera(2900, 2850)
    assert clicks[-1] == calib.world_to_minimap(2900, 2850)


def test_the_camera_refuses_outside_the_playable_area(session):
    s, _, clicks = session
    with pytest.raises(harness.BenchError, match='outside the playable area'):
        s.camera(4400, 3400)
    assert not clicks


def test_a_cut_scene_keeps_the_last_border(session):
    s, shown, _ = session
    s.camera(1000, 1000)
    shown['img'] = frame_with(None)
    assert s.border()[0] == 'west of the canal'


def test_sidecar_round_trip(tmp_path):
    parts.write_sidecar(str(tmp_path), 'festival', [('whole', [0.0, 0.0, 5000.0, 5000.0]), ('west', list(WEST))])
    sku = str(tmp_path / 'CampA4_1.0.skudef')
    assert harness.map_borders(sku) == [('whole', calib.FULL), ('west', WEST)]
    assert harness.map_borders(str(tmp_path / 'nothing' / 'X_1.0.skudef')) == []


def test_empty_borders_are_left_out(tmp_path, session):
    # the island's container keeps retail leftovers of zero size: they once divided the minimap fit by zero
    parts.write_sidecar(str(tmp_path), 'island', [('0', [0.0, 0.0, 5000.0, 5000.0]), ('1', list(WEST)),
                                                  ('3', [5010.0, 5010.0, 5010.0, 5010.0]),
                                                  ('4', [4210.0, 0.0, 4210.0, 0.0])])
    borders = harness.map_borders(str(tmp_path / 'X_1.0.skudef'))
    assert [n for n, _ in borders] == ['0', '1']
    s, _, clicks = session
    s.borders = borders
    s.camera(1000, 1000)
    assert clicks


STEPS = [dict(name='main menu', how='tpl', threshold=10), dict(name='submenu', how='tpl', threshold=10),
         dict(name='video', how='bright', threshold=50), dict(name='in game', how='tpl', threshold=10)]


def test_the_walk_resumes_from_the_screen(monkeypatch):
    on = {}
    # template steps: 0 when on screen, 99 not; the video's brightness step matches any bright screen (the mission's)
    monkeypatch.setattr(harness.nav, 'metric', lambda frame, step: 200 if step['how'] == 'bright' else
                        (0 if step['name'] == on['name'] else 99))
    on['name'] = 'in game'
    assert harness.seen_step(STEPS, 'f', 0, back=True) == 3          # the box came up in the mission
    assert harness.seen_step(STEPS, 'f', 1) == 3                     # ahead of the walk: on from there
    on['name'] = 'main menu'
    assert harness.seen_step(STEPS, 'f', 3) is None                  # back only after a "connection lost" box
    assert harness.seen_step(STEPS, 'f', 3, back=True) == 0
    on['name'] = 'none'
    assert harness.seen_step(STEPS, 'f', 1, back=True) is None       # the bright step alone moves nothing


def test_a_button_is_found_where_it_is_the_topmost_of_its_likes(tmp_path, monkeypatch):
    # D207: the skirmish lobby's rows all say 关闭; the walk opens the first one, and finds nothing where none is
    monkeypatch.setattr(harness.nav, 'OUT', str(tmp_path))
    img = Image.new('L', (300, 200), 40)
    d = ImageDraw.Draw(img)
    for y in (50, 120):
        d.rectangle((100, y, 139, y + 15), fill=220)
        d.line((105, y + 3, 130, y + 12), fill=0, width=2)
    img.save(tmp_path / 'f.png')
    img.crop((100, 120, 140, 136)).save(tmp_path / 'find_row.png')
    assert harness.nav.locate(str(tmp_path / 'f.png'), 'row', (0, 0, 300, 200)) == (119, 57)
    assert harness.nav.locate(str(tmp_path / 'f.png'), 'row', (0, 80, 300, 200)) == (119, 127)
    assert harness.nav.locate(str(tmp_path / 'f.png'), 'row', (150, 0, 300, 200)) is None


def _a4_back_lane():
    """A calib.Ground shaped like A4's back lane at x 1200 (maps/sapporo.py, our units): the lane at 340 from y 2380,
    a terrace at 455 south of y 2340 (the edge between), flat everywhere else."""
    import numpy as np
    g = object.__new__(calib.Ground)
    g.w = g.h = 560
    g.border = 30
    rows = np.arange(560)[:, None]                                   # cell row j: world y = (j - 30) * 10
    y = (rows - 30) * 10.0
    g.e = np.broadcast_to(np.interp(y, [2340, 2380], [455, 340]), (560, 560)).astype(float)
    g._pivots = {}
    return g


def test_the_camera_looks_higher_beside_a_terrace_and_clicks_follow():
    # bench 2026-11-04 (engine line round 8, benches/ui/presentation/checks.py#engine_camera): with the mission's camera on A4's V1
    # (1200, 2400), 20-60 units north of a terrace edge, the engineer there was drawn at row 376, not 350; 50 further
    # north, at (1200, 2450), the ground looked at is the lane's own and he was at 352
    s = harness.Session()
    s.mod, s._ground = 'CampA4Place', _a4_back_lane()
    s.scripted_view(1200, 2400)
    u, v = s.to_screen(1200, 2400)
    assert u == pytest.approx(640, abs=5) and v == pytest.approx(376, abs=10)
    assert s.to_world(u, v) == pytest.approx((1200, 2400), abs=1)   # and back
    s.scripted_view(1200, 2450)
    assert s.to_screen(1200, 2450)[1] == pytest.approx(352, abs=5)


def test_a_map_that_cannot_be_read_clicks_as_on_flat_ground(monkeypatch):
    s = harness.Session()
    s.mod = 'CampNoSuchMod'
    monkeypatch.setattr(calib, 'Ground', lambda mod: (_ for _ in ()).throw(SystemExit(f'not found: {mod}')))
    s.scripted_view(1200, 2400)
    assert s.to_screen(1200, 2400) == pytest.approx((640, 350), abs=0.5)
    assert any('not read' in line for line in s.log)
