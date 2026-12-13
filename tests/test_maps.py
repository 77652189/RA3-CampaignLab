"""Every map built with the platform generator (lab/campaign/platmap.py) passes its design lint without the
game: ramps gentle enough, the sites meant for building flat, ore and tech buildings on flat dry ground, every bridge
from bank to bank of one level over water (docs/story/map-language.md 6). Bench 2026-10-23: a gate mid-ramp got no
ice built and a bridge end on a raised plaza -- both now caught here in a second."""
import importlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MAPS = ROOT / 'lab' / 'core' / 'maps'
sys.path.insert(0, str(ROOT / 'lab' / 'core'))
sys.path.insert(0, str(ROOT / 'lab' / 'campaign'))
import platmap  # noqa: E402


def platform_maps():
    assert MAPS.is_dir(), f'扫描目标不存在，测试会静默通过：{MAPS}'
    out = []
    for p in sorted(MAPS.glob('*.py')):
        if p.stem.startswith('_'):
            continue
        mod = importlib.import_module(f'maps.{p.stem}')
        if hasattr(mod, 'LAYOUT'):
            out.append(mod)
    assert out, 'no map uses the platform generator'
    return out


def test_platform_maps_pass_their_lint():
    for mod in platform_maps():
        problems = platmap.lint(mod.LAYOUT, mod.SITES, getattr(mod, 'OBJECTS', []), getattr(mod, 'SCENERY', []))
        assert not problems, f'{mod.__name__}: ' + '; '.join(problems)


def _field0_vs_rule(e, bits):
    """(steep dry cells with no bit, bits set where the rule has none): the game reads only field 0 (docs/engine/terrain.md
    3), so the first are cliffs a tank walks over and the second are walls nobody can see."""
    import terrain_rules as tr
    want = tr.impassable_bits(e, platmap.newmap.WATERLINE)
    return int((want & ~bits).sum()), int((bits & ~want).sum())


def test_field0_check_names_a_cliff_without_its_bit():
    import numpy as np
    e = np.full((20, 20), 400.0)
    e[:, 10:] += 100.0                                   # a 100-high step: both cells beside it are steep
    import terrain_rules as tr
    bits = tr.impassable_bits(e, platmap.newmap.WATERLINE)
    assert _field0_vs_rule(e, bits) == (0, 0)
    bad = bits.copy()
    bad[5, 9] = False                                     # the writer forgot one cell of the wall
    bad[0, 0] = True                                      # and painted one that is not a wall
    assert _field0_vs_rule(e, bad) == (1, 1)


def test_every_platform_map_is_written_with_the_impassable_bit_the_rule_gives():
    """Read back from the map as built (container map + the map's terrain()): field 0 equals terrain_rules.impassable_bits
    of the heights written. A cliff with no bit is a wall tanks climb (A4's alley, 2026-11-04 engine line); a bit with no
    cliff is an invisible wall. Needs the game's Heidelberg map as container."""
    import numpy as np
    import make_campnew18 as c18
    import mapterrain
    from mapscript import MapFile
    try:
        data = next(d for p, d in c18.c6._map_files() if p.lower().endswith('.map'))
    except Exception as err:                              # no game install
        import pytest
        pytest.skip(f'no container map: {err}')
    for mod in platform_maps():
        m = MapFile(data)
        mod.terrain(m)
        hm = mapterrain.HeightMap(m)
        e = np.array(hm.elev, float).reshape(hm.height, hm.width) / mapterrain.SCALE
        t = mapterrain.Tiles(m, hm.width)
        raw = np.frombuffer(bytes(t.extra[:t.row_bytes * t.height]), dtype=np.uint8).reshape(t.height, t.row_bytes)
        bits = np.unpackbits(raw, axis=1, bitorder='little')[:, :t.width].astype(bool)
        assert _field0_vs_rule(e, bits) == (0, 0), f'{mod.__name__}: field 0 differs from the rule (missing, extra)'


def test_island_scenery_keeps_off_and_counts_as_nothing():
    """The noise island (no layout) dresses its coasts only: its scenery clear of every site on its own heights, and
    none of it a STRUCTURE (CampKinds counts that kind over the whole island, every player's)."""
    import platprops
    isl = importlib.import_module('maps.island')
    assert isl.SCENERY
    assert platprops.lint(None, isl.SITES, [], isl.SCENERY, ground=isl.ground()) == []
    assert not {o.template for o in isl.SCENERY} & platprops.STRUCTURE


def test_scenery_lint_catches_a_prop_on_the_way():
    from modkit.parts import Obj
    fest = importlib.import_module('maps.festival')
    on_road = [Obj('HB_Tree03', 3000.0, fest.ROAD_Y, side='civ', site='map'),
               Obj('TH_Fish_Market02', fest.SITES['inside 1'].x, fest.SITES['inside 1'].y, side='civ', site='map')]
    problems = platmap.lint(fest.LAYOUT, fest.SITES, fest.OBJECTS, on_road)
    assert len(problems) == 2 and all(p.startswith('scenery ') for p in problems), problems


def test_every_landmark_placed_by_hand_is_in_the_scenery():
    """A landmark is placed by hand where the map wants it (a torii before the shrine, a lookout over the falls):
    each one is in SCENERY where its list puts it, and place(must=True) raises for one that may not stand there
    rather than dropping it unseen (2026-10-26: six were dropped by the keep-off margins, none in the built map)."""
    import platprops
    for name in ('festival', 'niagara'):
        mod = importlib.import_module(f'maps.{name}')
        have = {(o.template, o.x, o.y) for o in mod.SCENERY}
        missing = [(t, x, y) for t, x, y, _ in mod.LANDMARKS if (t, float(x), float(y)) not in have]
        assert not missing, f'{name}: {missing}'
    fest = importlib.import_module('maps.festival')
    on_plaza = [('TH_PHpagoda_01', fest.SITES['plaza 3'].x, fest.SITES['plaza 3'].y, 0.0)]
    try:
        platprops.place(on_plaza, fest.LAYOUT, fest.SITES, fest.OBJECTS, must=True)
    except ValueError as e:
        assert 'TH_PHpagoda_01' in str(e)
    else:
        raise AssertionError('a landmark on a plaza was dropped, not refused')


def test_place_keeps_wide_footprints_apart():
    """The thinning looks as far as the widest footprint reaches: two houses of radius ~77 130 apart overlap,
    though their 100-wide grid cells are two apart."""
    import platprops
    wide = max(platprops.CATALOG, key=platprops.radius)
    r = platprops.radius(wide)
    assert r > 60
    x, y, d = 1099.0, 1000.0, 1.6 * r
    assert int((x + d) // 100) - int(x // 100) >= 2
    ground = platprops.Ground(None, e=__import__('numpy').full((platmap.CONTAINER[1], platmap.CONTAINER[0]), 300.0))
    out = platprops.place([(wide, x, y, 0.0), (wide, x + d, y, 0.0)], None, ground=ground)
    assert len(out) == 1, out


def test_every_refinery_by_its_ore():
    """Every build's refineries (the map's, the mission's, any side) stand by an ore node, as retail (~180; user
    2026-10-27: ore and its refinery belong together)."""
    from modkit import build
    from modkit import parts
    bad = []
    for n, (_, checks) in build.MISSIONS.items():
        m, t, _ = build.resolve(n, '')
        bad += [f'{n}: {p}' for p in platmap.ore_lint(list(getattr(m.map, 'OBJECTS', [])) + parts.merged(m, t).objects)]
    assert not bad, '\n'.join(bad)
    from modkit.parts import Obj
    far = [Obj('OreNode', 0, 0), Obj('AlliedRefinery', 300, 0)]
    assert platmap.ore_lint(far) and not platmap.ore_lint([far[0], Obj('AlliedRefinery', 180, 0)])


# Benched as placed, on scenery: engine B's EnterBaseDefenses probes (benches/ai/tactics/scenes.py#aibasedef_bench, round 66c) put two
# turrets on a fence and a tree; moving them changes which turrets the team reaches (test_simai turret order), and the
# bench readings were taken there. A new probe goes clear of the scenery instead of joining this list.
ON_SCENERY_AS_BENCHED = {'aibd0', 'aibd1', 'aibdidle', 'aibdwho', 'aibdpre',
                         # A518's wall ring crosses two Cape Cod wood fences as benched (12-02, readings.toml)
                         'aifbw1', 'aifbw2',
                         # C's ThreatToWater guard stands on a bush as it was benched (c_water_report.md)
                         'aiwaterdist', 'aiwaterthreat', 'aiwaternear', 'aiwaterfar',
                         # C's 11-15 target-pick benches on niagara: the control at (2900, 3300) / the plant at
                         # (4500, 2000) stand by an MR_Tree04 as benched (tests/fixtures/<build>_target_picks.txt,
                         # aiuab*_fight.txt, underattack_*_c.txt; moving them drops the readings; B 11-27's aihuskkind
                         # is aihusknone's derrick spot, the pair's contrast)
                         'aiclosest', 'aicrateoff', 'aicrateon', 'aiegarroff', 'aiegarron', 'aigarroff', 'aigarron',
                         'aihuskkind', 'aihusknamed', 'aihusknone', 'aiuabl', 'aiuabw', 'aiuagate', 'aiuaunit', 'aiunderatk',
                         'aiteam'}   # B 12-04: aiclosest's base, the team's tanks clear

# B's EnterGarrisons house on this grass tuft as benched 11-09 (engine_aigarrison readings).
GARRISON_SCENERY_PAIR = ((3740.0, 2600.0), ('CC_GRASS06', 3733.2, 2598.6))


# AllBuild and AllFlip were measured with the same six Hammers on this scenery.
# A prop's position distinguishes fence segments with the same template.
BENCH_PINNED = {
    'pairs': {
        ((1000, 3250), ('MR_Redwood01', 1025.5, 3240.8)),
        ((1000, 3250), ('MR_TREE01', 978.6, 3261.6)),
        ((1000, 3350), ('OK_Shrub01', 976.3, 3335.6)),
        ((1100, 3350), ('CC_WOODFENCE01', 1123.7, 3366.8)),
        ((1100, 3350), ('CC_WOODFENCE01', 1127.5, 3333.0)),
        ((1100, 3450), ('CC_WOODFENCE01', 1112.5, 3468.2)),
        ((1100, 3450), ('CC_WOODFENCE01', 1116.2, 3434.4)),
        ((1300, 3250), ('CC_WOODFENCE01', 1303.9, 3284.2)),
        ((1300, 3250), ('CC_WOODFENCE02', 1307.7, 3250.4)),
        ((1300, 3350), ('CC_WOODFENCE02', 1296.4, 3351.8)),
        ((1300, 3350), ('CC_WOODFENCE02', 1300.2, 3318.0)),
    },
    'readings': {
        'aiallbuildon': 'bench_results/aiallbuildon__a.json',
        'aiallbuildoff': 'bench_results/aiallbuildoff__a.json',
        'aiallflipon': 'bench_results/aiallflipon__a.json',
        'aiallflipoff': 'bench_results/aiallflipoff__a.json',
        'aiallfliplate': 'bench_results/aiallfliplate__a.json',
        'aiallflipnever': 'bench_results/aiallflipnever__a.json',
        'aiallflipwoff': 'bench_results/aiallflipwoff__a.json',
        'aiallflipwon': 'bench_results/aiallflipwon__a.json',
    },
}


def test_nothing_a_build_places_stands_on_scenery():
    """Every build's objects and waypoints (missions, their checks, the benches) keep clear of its map's scenery:
    a unit is not made inside a tree or a house, a waypoint is not inside a rock."""
    from modkit import build
    import labpaths
    from modkit import parts
    import platprops
    bad = []
    pinned_pairs = BENCH_PINNED['pairs']
    readings = BENCH_PINNED['readings']
    seen = set()
    names = [(n, c) for n, (_, checks) in build.MISSIONS.items() for c in [''] + list(checks)]
    for n, c in names + [(p, '') for p in build.PAIRS]:
        if n in ON_SCENERY_AS_BENCHED:
            continue
        m, t, _ = build.resolve(n, c)
        scenery = getattr(m.map, 'SCENERY', [])
        if not scenery:
            continue
        mm = parts.merged(m, t)
        grid = {}
        for o in scenery:
            grid.setdefault((int(o.x // 200), int(o.y // 200)), []).append(o)
        points = [(o.template, o.x, o.y, True) for o in mm.objects]
        points += [(w, x, y, False) for w, (x, y) in mm.waypoints.items()]
        for what, x, y, is_object in points:
            for i in range(int(x // 200) - 1, int(x // 200) + 2):
                for j in range(int(y // 200) - 1, int(y // 200) + 2):
                    for o in grid.get((i, j), ()):
                        if ((o.x - x) ** 2 + (o.y - y) ** 2) ** 0.5 < platprops.radius(o.template) + 20:
                            pair = ((x, y), (o.template, o.x, o.y))
                            if (n in readings and is_object and what == 'SovietAntiVehicleVehicleTech1'
                                    and pair in pinned_pairs):
                                seen.add((n, c, pair))
                                continue
                            if (n in {'aigar1', 'aigar0', 'aigar1t'} and c in ('', 'a')
                                    and is_object and what == 'AM_Apartments_01' and pair == GARRISON_SCENERY_PAIR):
                                continue
                            bad.append(f'{n} {c}: {what} at ({x:.0f}, {y:.0f}) on {o.template} ({o.x:.0f}, {o.y:.0f})')
    assert not bad, '\n'.join(sorted(set(bad))[:20])
    stale = []
    for n, reading in readings.items():
        if not (Path(labpaths.WORK) / reading).is_file():
            stale.append(f'{n}: missing reading work/{reading}')
        for c in ('', 'a'):
            for pair in sorted(pinned_pairs):
                if (n, c, pair) not in seen:
                    stale.append(f'{n}:{c or "base"}: missing pinned overlap {pair}')
    assert not stale, '\n'.join(stale)


def test_lint_catches_what_the_bench_caught():
    """The two bench failures of 2026-10-23, put back: a building site on a ramp, a bridge end on a plaza."""
    from modkit.parts import Obj, Site
    fest = importlib.import_module('maps.festival')
    x, y = fest.SITES['gate 1'].x, fest.SITES['gate 1'].y
    mid_ramp = {'mid ramp': Site(x, fest.ROAD_Y + (fest.RAMP_FOOT + fest.RAMP_LEN / 2), 0.0, '', build=160.0)}
    assert any('mid ramp' in p for p in platmap.lint(fest.LAYOUT, mid_ramp))
    ends = [Obj('HB_Bridge_02', b[0], b[1], side='neutral', flags=f, site='map')
            for b, f in (((x, fest.SITES['plaza 1'].y), 16), ((3890, 3150), 32))]
    assert any('one level' in p or 'dry ground' in p for p in platmap.lint(fest.LAYOUT, {}, ends))


def test_bench_probe_maps_stand_on_the_map_layer_alone():
    """The probe maps are the benches' ground (probe_range alone ~105 importers, docs/engine/testing.md): they and the
    island they take their scenery from import no make_campnew* build chain (S6b, 12-09: they used to go through c18)."""
    import ast
    for p in sorted(MAPS.glob('probe_*.py')) + [MAPS / 'island.py']:
        tree = ast.parse(p.read_text(encoding='utf-8'))
        names = {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
        names |= {n.module or '' for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
        assert not {n for n in names if n.startswith('make_camp')}, p.name
