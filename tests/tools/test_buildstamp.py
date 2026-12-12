"""buildstamp: one fingerprint per kind of content per level (docs/engine/launcher.md section 2)."""
import dataclasses
import importlib.util
from pathlib import Path

_spec = importlib.util.spec_from_file_location(
    'buildstamp', Path(__file__).resolve().parents[2] / 'experimental' / 'cnv' / 'buildstamp.py')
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
