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


def test_overview_matches_outline_and_separates_plans_from_install(window):
    doc = (Path(__file__).parents[2] / 'docs/story/outline.md').read_text(encoding='utf-8')
    w = window
    base = Path(w.play.MODS)
    (base / 'CampShell.big').touch()
    stamp = base / 'cnv_build.json'
    stamp.write_text('{"levels":{"1":{},"9":{}}}', encoding='utf-8')
    w.show_home()
    w.guide.invoke()
    pages = [c for c in w.sheet.winfo_children()[0].winfo_children() if isinstance(c, tk.Canvas)]
    assert len(pages) == 3 and w.levels == {'A1', 'A9'}
    for page, (code, faction, _, _, rows) in zip(pages, ui.CAMPAIGNS):
        labels = [page.itemcget(item, 'text') for item in page.find_all() if page.type(item) == 'text']
        assert faction in labels and len(rows) == 9
        assert ('已安装 2 关' if code == 'A' else '规划中') in labels
        for i, (name, _) in enumerate(rows, 1):
            assert name in labels and f'| {code}{i} | {name} |' in doc
    w.back_btn.invoke()
    assert w.home.winfo_manager() == 'pack' and '已安装 2 关' in w.status['text']
    stamp.write_text('{', encoding='utf-8')
    w.show_home()
    assert w.levels is None and '2 关' not in w.status['text']
