"""buildstamp: one fingerprint per kind of content per level (docs/engine/launcher.md section 2)."""
import dataclasses
import importlib.util
import sys
from pathlib import Path

_spec = importlib.util.spec_from_file_location(
    'modkit.buildstamp', Path(__file__).resolve().parents[2] / 'lab' / 'core' / 'modkit' / 'buildstamp.py')
bs = importlib.util.module_from_spec(_spec)     # by its path: no sys.path edit
_spec.loader.exec_module(bs)


@dataclasses.dataclass
class M:                                        # stands in for model.Mission: kinds() only reads dataclass fields
    scripts: list = dataclasses.field(default_factory=list)
    waypoints: dict = dataclasses.field(default_factory=dict)
    spawns: set = dataclasses.field(default_factory=set)
    title: str = ''


def test_a_script_edit_flags_only_that_levels_scripts():
    old = bs.stamp('CampShell', {'a1': M(scripts=['go']), 'a2': M(scripts=['go'])})
    new = bs.stamp('CampShell', {'a1': M(scripts=['go']), 'a2': M(scripts=['go', 'win'])})
    assert bs.changes(old, new) == {'a2': ['scripts']}
    moved = bs.stamp('CampShell', {'a1': M(scripts=['go'], waypoints={'p': (1, 2)}), 'a2': M(scripts=['go', 'win'])})
    assert bs.changes(new, moved) == {'a1': ['map']}


def test_order_free_containers_and_closures_count_by_content():
    def edit(n):
        return lambda m: m.add(n)
    a = bs.kinds(M(spawns={'x', 'y', 'z'}, scripts=[edit(1)]))
    assert a == bs.kinds(M(spawns={'z', 'y', 'x'}, scripts=[edit(1)]))
    assert bs.kinds(M(spawns={'x', 'y', 'z'}, scripts=[edit(2)]))['scripts'] != a['scripts']


def test_an_old_or_missing_stamp_is_unknown_not_fresh():
    new = bs.stamp('CampShell', {'a1': M()})
    assert bs.changes(None, new) is None
    assert bs.changes(dict(new, tool=bs.TOOL - 1), new) is None
    assert bs.changes(dict(new, dll='0'), new) == {'dll': ['inject']}


def test_a_written_stamp_compares_with_a_fresh_one(tmp_path):
    """The campaign's slots are ints and JSON keys strings (D251: play.py status crashed sorting the two together)."""
    bs.write(tmp_path, bs.stamp('CampShell', {1: M(), 2: M()}))
    assert bs.changes(bs.read(tmp_path), bs.stamp('CampShell', {1: M(), 2: M(scripts=['go'])})) == {'2': ['scripts']}


def test_the_campaign_build_stamps_the_levels_as_status_sees_them(tmp_path, monkeypatch):
    """Assembly resolves Later fields in place (voice_link.Later sets made / subtitled): a stamp taken after it never
    matched play.py status's fresh one (D252: CampShellEn "stale" right after its build)."""
    spec = importlib.util.spec_from_file_location('cnv_build', Path(_spec.origin).with_name('build.py'))
    build = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(build)

    def assemble(lv, **_):
        lv[4].scripts.append('resolved')
        return str(tmp_path)
    package = type(sys)('package')
    package.assemble_campaign = assemble
    monkeypatch.setattr(build, 'campaign_levels', lambda lang: ({4: M(scripts=['go'])}, set()))
    for name, mod in (('package', package), ('buildstamp', bs)):     # `from modkit import x` reads the package first
        monkeypatch.setitem(sys.modules, f'modkit.{name}', mod)
        monkeypatch.setattr(sys.modules['modkit'], name, mod, raising=False)
    build.campaign()
    assert bs.changes(bs.read(tmp_path), bs.stamp('x', {4: M(scripts=['go'])}, build.DLL)) == {}
