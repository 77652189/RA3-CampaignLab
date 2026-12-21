"""Exercise the actual launcher widgets with a temporary profile and no game or patch I/O."""
import importlib.util
from pathlib import Path
from types import SimpleNamespace

import pytest

tk = pytest.importorskip('tkinter')
spec = importlib.util.spec_from_file_location('launch_ui', Path(__file__).parents[2] / 'lab/core/gameside/launch_ui.py')
ui = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ui)


@pytest.fixture
def window(tmp_path, monkeypatch):
    monkeypatch.setenv('LOCALAPPDATA', str(tmp_path))
    try:
        root = tk.Tk()
    except tk.TclError as e:
        pytest.skip(str(e))
    root.withdraw()
    path = tmp_path / 'CampShell_1.0.skudef'
    path.touch()
    play = SimpleNamespace(MODS=tmp_path, GAMES={'steam': ''}, patches=SimpleNamespace(PATCHES={}),
                           load_settings=lambda: {'lang': 'zh'}, shell_mod=lambda lang: 'CampShell',
                           skudef=lambda mod: str(path), buildstamp=SimpleNamespace(WORDS={'map': '地图'}))
    try:
        yield ui.Launcher(root, play, 'steam')
    finally:
        root.destroy()


def test_cover_choice_and_settings_return_do_not_switch_campaign(window):
    w = window
    if w.tiles:
        w.cycle(-1)
        assert w.preference.read_text() == ui.SCENES[-1][0]
    w.setting.invoke()
    w.back_btn.invoke()
    assert w.home.winfo_manager() == 'pack' and w.options == {'lang': 'zh'}


def test_version_check_alone_or_cancel_must_never_start_a_game(window):
    w = window
    starts = []
    w.prepare = starts.append
    result = dict(state='stale', changes={'1': ['map']}, mod='CampShell', update='command')
    w.review(result, False)
    w.back_btn.invoke()
    w.review(result, True)
    w.back_btn.invoke()
    w.review(dict(result, state='fresh'), False)
    assert starts == []
    w.review(dict(result, state='fresh'), True)
    assert starts == ['CampShell']
