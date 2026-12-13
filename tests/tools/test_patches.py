"""The launcher's third-party patches (lab/core/gameside/patches.py; launcher.md section 9): offline, a fake download."""
import dataclasses
import hashlib
import importlib.util
import io
import json
import os
import zipfile

import pytest

_P = os.path.join(os.path.dirname(__file__), '..', '..', 'lab', 'core', 'gameside', 'patches.py')
_spec = importlib.util.spec_from_file_location('patches_t', _P)
patches = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(patches)

FILES = {'d3d9.dll': b'loader', 'CnCFpsUnlocker.dll': b'unlocker', 'SAGEUnlocked.ini': b'fps=120\n'}
idle = lambda: False                                    # noqa: E731


@pytest.fixture
def game(tmp_path, monkeypatch):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w') as z:
        for f, b in FILES.items():
            z.writestr('SAGE-Unlocked/Red Alert 3/' + f, b)
    blob = buf.getvalue()
    p = dataclasses.replace(patches.PATCHES['fps'], sha256=hashlib.sha256(blob).hexdigest())
    monkeypatch.setitem(patches.PATCHES, 'fps', p)
    (tmp_path / 'Data').mkdir()
    (tmp_path / 'Data' / 'RA3_1.13.game').write_bytes(b'game')
    return tmp_path, (lambda _p: blob)


def listing(data):
    return {f: patches.sha1(os.path.join(data, f)) for f in os.listdir(data)}


def test_install_then_uninstall_leaves_data_as_it_was(game):
    g, fetch = game
    before = listing(g / 'Data')
    got = patches.install(str(g), 'fps', fetch, idle)
    assert got['ok'] and got['files'] == sorted(FILES)
    assert patches.status(str(g), 'fps')['state'] == 'ours'
    rec = json.loads((g / 'Data' / patches.RECORD).read_text(encoding='utf-8'))
    assert rec['fps']['files'] == {f: hashlib.sha1(b).hexdigest() for f, b in FILES.items()}
    assert str(g) not in json.dumps(rec) and os.sep not in json.dumps(rec)      # no paths
    assert patches.uninstall(str(g), 'fps', idle)['removed'] == list(FILES)
    assert listing(g / 'Data') == before


def test_a_players_own_file_is_never_touched(game):
    g, fetch = game
    (g / 'Data' / 'd3d9.dll').write_bytes(b'theirs')
    assert patches.status(str(g), 'fps')['state'] == 'foreign'
    assert not patches.install(str(g), 'fps', fetch, idle)['ok']
    assert not patches.uninstall(str(g), 'fps', idle)['ok']
    assert sorted(os.listdir(g / 'Data')) == ['RA3_1.13.game', 'd3d9.dll']
    assert (g / 'Data' / 'd3d9.dll').read_bytes() == b'theirs'


def test_uninstall_keeps_a_changed_file(game):
    g, fetch = game
    patches.install(str(g), 'fps', fetch, idle)
    (g / 'Data' / 'SAGEUnlocked.ini').write_bytes(b'fps=60\n')
    assert patches.status(str(g), 'fps')['state'] == 'changed'
    got = patches.uninstall(str(g), 'fps', idle)
    assert got['kept'] == {'SAGEUnlocked.ini': '被改过，没删'} and sorted(got['removed']) == ['CnCFpsUnlocker.dll', 'd3d9.dll']
    assert sorted(os.listdir(g / 'Data')) == ['RA3_1.13.game', 'SAGEUnlocked.ini']


def test_refusals_write_nothing(game, monkeypatch):
    g, fetch = game
    before = listing(g / 'Data')
    assert not patches.install(str(g), 'fps', fetch, lambda: True)['ok']           # game running
    assert not patches.install(str(g), 'fps', lambda _p: b'PK tampered', idle)['ok']   # sha256
    real = open                                                                 # the second file fails to write

    def flaky(path, mode='r', *a, **k):
        if 'x' in mode and str(path).endswith('CnCFpsUnlocker.dll'):
            raise PermissionError(path)
        return real(path, mode, *a, **k)
    monkeypatch.setattr('builtins.open', flaky)
    assert not patches.install(str(g), 'fps', fetch, idle)['ok']
    monkeypatch.undo()
    assert listing(g / 'Data') == before


@pytest.mark.skipif(os.name != 'nt', reason='an open file blocks deleting only on Windows')
def test_a_locked_file_stays_recorded_till_a_retry(game):
    g, fetch = game
    patches.install(str(g), 'fps', fetch, idle)
    with open(g / 'Data' / 'd3d9.dll', 'rb'):
        got = patches.uninstall(str(g), 'fps', idle)
    assert got['kept'] == {'d3d9.dll': '被占用，没删'} and patches.status(str(g), 'fps')['state'] == 'partial'
    assert patches.uninstall(str(g), 'fps', idle)['removed'] == ['d3d9.dll']
    assert sorted(os.listdir(g / 'Data')) == ['RA3_1.13.game']
