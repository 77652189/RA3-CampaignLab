"""The map file layer (ADR 0047): any .map reads and writes back byte for byte, and a picture of it is north up.
The committed maps run anywhere (a1art-game.map is WorldBuilder's own save, EAR-compressed); the retail campaign maps
and the picture need the game's data and skip without it."""
import importlib.util
import os
import pathlib

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location('maprender', ROOT / 'experimental' / 'campaign' / 'maprender.py')
maprender = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(maprender)                         # puts experimental/campaign on the path
mapscript, mapterrain = maprender.mapscript, maprender.mapterrain

MAPS = ROOT / 'experimental' / 'cnv' / 'maps'
WORLDBUILDER = MAPS / 'a1art-game.map'
GAME_MAPS = os.path.join(mapscript.mapfile.DATA, 'MapsCampaign.big')
needs_game = pytest.mark.skipif(not os.path.exists(GAME_MAPS), reason='no game data')


def test_committed_maps_round_trip_worldbuilders_save_too():
    assert WORLDBUILDER.read_bytes()[:4] == b'EAR\0'           # still WorldBuilder's save, not one of ours
    maps = sorted(MAPS.glob('*.map'))
    assert len(maps) >= 3
    assert [p.name for p in maps if not mapscript.round_trips(p.read_bytes())] == []


def test_load_takes_a_path_or_bytes_and_save_writes_it_back(tmp_path):
    m = mapscript.load(str(WORLDBUILDER))
    out = mapscript.save(m, str(tmp_path / 'draft' / 'a.map'))     # a folder not there yet
    assert mapscript.load(pathlib.Path(out).read_bytes()).chunk_bytes == m.chunk_bytes


@needs_game
def test_load_finds_a_retail_map_by_its_name():
    assert mapscript.load('camp_a01_brightonbeach').chunk_bytes[:4] == b'CkMp'


@needs_game
@pytest.mark.parametrize('name', mapscript.campaign_maps()[1] if os.path.exists(GAME_MAPS) else [])
def test_retail_campaign_maps_round_trip(name):
    assert mapscript.round_trips(mapscript.big.read_files(GAME_MAPS, [name])[name])


@needs_game
def test_the_picture_is_north_up(tmp_path):
    """The north half of the map under water, the south half dry: the picture's top half is the sea."""
    import numpy as np
    from PIL import Image
    m = mapscript.MapFile(WORLDBUILDER.read_bytes())
    hm = mapterrain.HeightMap(m)
    for j in range(hm.height):
        for i in range(hm.width):
            hm.set(i, j, 0 if j >= hm.height // 2 else 600)
    hm.store()
    img = np.asarray(Image.open(maprender.render(m, str(tmp_path / 'm.png'), px=1, plain=True)), float)
    blue = img[..., 2] - img[..., 0]                         # the sea is blue, the dry ground is not
    top, bottom = blue[: img.shape[0] // 3].mean(), blue[-img.shape[0] // 3:].mean()
    assert top > 20 > bottom, (top, bottom)
