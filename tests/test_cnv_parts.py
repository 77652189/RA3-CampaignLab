"""The decoupled build layer (lab/core): unit variants keep apart, a check merges into its mission, the
verdict follows the counters, the counter reader reads back its calibration -- all without the game."""
import dataclasses
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'lab', 'core'))
sys.path.insert(1, os.path.join(ROOT, 'lab', 'testbench'))
from modkit import build  # noqa: E402
import lint  # noqa: E402  (lab/campaign, put on the path by parts)
from modkit import parts  # noqa: E402
from modkit import registry  # noqa: E402
from missions import a8_rough as a8, liberty_bench  # noqa: E402
from units import liberty as lib  # noqa: E402
sys.path.insert(0, os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'lab', 'campaign')))
import labpaths  # noqa: E402


def test_liberty_variants_keep_apart():
    a, b = lib.liberty('CNV_Liberty_A', tag='A'), lib.liberty('CNV_Liberty_B', tag='B')
    assert not set(a.names.values()) & set(b.names.values())
    assert 'SpecialPower_CNV_ChronoDeck_B' not in a.xml + a.files['CNV_Liberty_A_UI.xml']
    # every name it links is its own (in its XML or files: its look's buttons are in <id>_Look.xml); the Art's
    # textures (Texture:<image>_tex) are in the SDK's Art, not here
    text = b.xml + ''.join(b.files.values())
    assert all(n.split(':')[1] in text for n in b.link if not n.startswith('Texture:'))


def test_riders_left_out_of_the_deck(tmp_path):
    u = lib.liberty(riders='CNV_DeckGuardian')
    assert u.xml.count('<ExcludeThing>CNV_DeckGuardian</ExcludeThing>') == 3        # the filter and both templates
    assert '<ExcludeThing>' not in lib.liberty().xml
    p = tmp_path / 'CNV_Liberty.xml'
    p.write_text(u.xml, encoding='utf-8')
    assert [f for f in lint.check([str(p)]) if f[0] == 'ERROR'] == []


def test_check_merges_into_its_mission():
    m = liberty_bench.mission(riders=True)
    t = build.MISSIONS['liberty_riders'][1]['jump'](m)
    mm = parts.merged(m, t)
    assert len(mm.objects) == len(m.objects) and 'Test Jump Target' in mm.waypoints
    shown = [s for s in mm.scripts if s.name == 'Test - counters'][0]
    assert [a[1] for a in shown.do] == ['Test Crew', 'Test Landed', 'Test Deck']
    assert mm.strings['SCRIPT:CNVTEST_COUNTER2'] == '乘员在甲板'
    assert len(m.scripts) == 0                                   # the mission itself untouched


def test_areas_count_and_merge():
    m = liberty_bench.mission(riders=True)
    t = build.MISSIONS['liberty_riders'][1]['jump'](m)
    mm = parts.merged(m, t)
    assert list(mm.areas) == ['Test Landing'] and not m.areas
    assert parts.missing_areas(mm) == []
    landed = [s for s in mm.scripts if s.name.startswith('Test - count Test Landed')]
    assert len(landed) == 9 and landed[3].when[0][1:] == ('Player_1', 2, 3, m.role('crew').template, 'Test Landing')
    assert landed[8].when[0][1:3] == ('Player_1', 3) and landed[8].do == [('SET_COUNTER', 'Test Landed', 8)]
    del mm.areas['Test Landing']
    assert len(parts.missing_areas(mm)) == 9                     # assemble refuses to build that
    ab, _ = build.PAIRS['liberty_ride_ab']()
    b = parts.side_by_side(parts.Mission(areas={'X': parts.square(0, 0, 10)}), parts.Mission(areas={'Y': [(1, 2)]}), 5)
    assert b.areas == {'X': [(-10, -10), (10, -10), (10, 10), (-10, 10)], 'Y': [(6, 2)]}


def test_trigger_areas_round_trip():
    import mapscript
    m = object.__new__(mapscript.MapFile)
    m.nodes = [mapscript.Node('TriggerAreas', 1, b'\0\0\0\0', [])]
    areas = {'Test Landing': parts.square(1480, 2315, 150), 'B': [(1.5, 2.5), (3, 4), (5, 6)]}
    m.set_trigger_areas(areas)
    assert m.trigger_areas() == {k: [(float(x), float(y)) for x, y in v] for k, v in areas.items()}
    assert len(m.nodes[0].head) == 4 + sum(2 + len(k) + 2 + 8 + 8 * len(v) + 4 for k, v in areas.items())


def test_a8_assault_same_for_both():
    names = {}
    for build_name in ('a8_rough', 'a8_rough_control'):
        m, t, mod = build.resolve(build_name, 'assault')
        names[build_name] = mod
        mm = parts.merged(m, t)
        assert not [s for s in mm.scripts if s.name in ('CNV A8 - Win', 'CNV A8 - Lost')]
        assert parts.missing_areas(mm) == []
        labels = [label for _, label in t.counters]
        assert labels[:3] == ['平台剩余', '敌方铁锤', '守护者']
        jumps = [s for s in t.scripts if s.name.startswith('Test - jump ')]
        assert len(jumps) == (3 if build_name == 'a8_rough' else 0) and labels[3:] == (['自由号'] if jumps else ['多功能车'])
        assert t.bench[0][0] == 'bench_camera'
        order = [s.name for s in t.scripts]
        assert order.index('Test - order again') > order.index('Test - attack 3')   # the tick resets after the orders
    assert names == {'a8_rough': 'CampA8RAssault', 'a8_rough_control': 'CampA8RCAssault'}
    assert parts.kindof('VEHICLE')[2] == 'VEHICLE'


def test_a8_lose_moves_the_carrier():
    m = a8.mission()
    build.MISSIONS['a8_rough'][1]['lose'](m)
    c = m.find(m.role('carrier').name)
    assert (c.x, c.y) == m.site('west shore') and c.props == {'objectInitialHealth': 1}
    assert a8.mission().find(a8.CARRIER).props == {}


def test_every_build_keeps_the_contract():
    """Every object placed by a map site, every name a script uses published (offline: what assemble asserts)."""
    failures = []
    for n, (_, checks) in build.MISSIONS.items():
        for c in [''] + list(checks):
            m, t, _ = build.resolve(n, c)
            errors = parts.contract(parts.merged(m, t))
            if errors:
                failures.append(f'{n}:{c or "<base>"}: {errors}')
    for n in build.PAIRS:
        m, t, _ = build.resolve(n, '')
        errors = parts.contract(parts.merged(m, t))
        if errors:
            failures.append(f'{n}:<pair>: {errors}')
    assert not failures, '\n'.join(failures)
    assert build.show('a8_rough', 'assault').endswith('contract: ok')


def test_a7_publishes_marks_facts_and_counts_by_name():
    m, t, mod = build.resolve('a7', 'jumps')         # a7 is its plan: the carrier device's landing points and timings
    assert {'carrier home', 'base edge', 'base ore', 'front'} <= set(m.marks) and m.point('base edge') == m.site('base edge')
    assert {'jump every', 'warning', 'stay', 'jump delay'} <= set(m.facts) and m.role('carrier').side == 's1'
    assert mod == 'CampA7Jumps'
    home = [s for s in t.scripts if s.name.startswith('Test - count Test At carrier home')]
    assert [s.when[0][0] for s in home] == ['NAMED_INSIDE_AREA', 'NAMED_OUTSIDE_AREA']
    assert any(a[0] == 'UNIT_SET_HEALTH' for s in t.scripts for a in s.do)       # pacing, not the fight
    assert a8.mission().role('hammer').sites == ['east 1', 'east 2', 'east 3']    # one part, every site it stands on


def test_contract_catches_what_nobody_published():
    from maps import island
    m = a8.mission()
    m.objects.append(parts.Obj('AlliedWarFactory', 100, 100))                          # raw coordinates
    m.scripts.append(parts.Script('X', [('NAMED_DESTROYED', 'UNIT - Nobody')],          # no such object
                                  [('NAMED_FIRE_SPECIAL_POWER_AT_WAYPOINT', a8.CARRIER, 'SpecialPower_X', 'WP X'),
                                   ('SET_PLAYER_OWNERSHIP_OF_TYPE_COUNTER', 'JapanNavalYard', 'Player_9', 'c'),
                                   ('SHOW_MILITARY_CAPTION', 'SCRIPT:NONE', 1.0)]))
    got = parts.contract(m)
    assert len(got) == 8, got                          # the 7 it names, and the caption outside the dialogue outlet
    assert any('dialogue outlet' in p for p in got)
    assert any('raw coordinates' in p for p in got) and any("object 'UNIT - Nobody'" in p for p in got)
    assert any("power 'SpecialPower_X'" in p for p in got) and any("waypoint 'WP X'" in p for p in got)
    assert any("template 'JapanNavalYard'" in p for p in got) and any("player 'Player_9'" in p for p in got)
    assert any("string 'SCRIPT:NONE'" in p for p in got)
    other = lib.liberty('CNV_Other', tag='O')                                           # someone else's ability
    m2 = parts.Mission(name='X', map=island, units=[a8.mission().units[0], other])
    m2.put(m2.units[0].id, 'west shore', name='C', role='carrier')
    m2.scripts.append(parts.Script('Y', [], [('NAMED_FIRE_SPECIAL_POWER_AT_WAYPOINT', 'C', other.abilities['jump'], 'W')]))
    m2.waypoints['W'] = m2.site('east 1')
    assert parts.contract(m2) == [f"Y: C (CNV_Liberty) fired {other.abilities['jump']}, an ability of CNV_Other"]
    import pytest
    with pytest.raises(AssertionError, match='no site'):
        m2.put('AlliedWarFactory', 'the moon')
    with pytest.raises(AssertionError, match='publishes no ability'):
        m2.ability('carrier', 'fly')


def test_contract_refuses_what_stands_past_the_playable_area():
    """A566: a unit put in the border (pkgx's 450 south of a house at y 400 = y -50) takes a garrison order but not an
    attack order, so nothing a build places stands there -- the edge itself is in (0-5000 on the 560-cell container,
    border 30), and only a listed bench's named objects may stand past it (contract.OFF_MAP_AS_BENCHED)."""
    from maps import island
    m = parts.Mission(name='CampFrNear', map=island, units=[a8.mission().units[0]])
    uid = m.units[0].id
    for k, (x, y) in enumerate([(3800.0, -50.0), (5000.0, 5000.0), (0.0, 0.0), (5250.0, 3400.0)]):
        m.put(uid, 'west shore', name=f'U{k}' if k < 3 else 'UNIT - Friendly second')
        m.find(m.objects[-1].name).x, m.find(m.objects[-1].name).y = x, y
    m.waypoints.update({'in': (4990.0, 10.0), 'out': (5050.0, 100.0)})
    assert [p for p in parts.contract(m) if 'playable' in p] == [
        f'object {uid} at (3800, -50): outside the playable area (0-5000, 0-5000)',
        "waypoint 'out' at (5050, 100): outside the playable area (0-5000, 0-5000)"]


def test_contract_refuses_a_role_key_that_is_another_objects_name():
    """A role's key that is another object's name, or an object named as a numbered group of roles stands, reads the
    role in a line (Sim.pick): the player's and autoplay's orders to the object went to another (same-name sweep 11-19b
    O22 / O23). A role keyed by its own object's name is fine."""
    from maps import island
    m = parts.Mission(name='X', map=island, units=[a8.mission().units[0]])
    uid = m.units[0].id
    m.put(uid, 'west shore', name='C', role='C')                         # its own name: fine
    m.put(uid, 'east 1', name='D', role='carrier')
    assert parts.contract(m) == []
    m.put(uid, 'east 2', name='carrier')                                 # an object named as the role 'carrier'
    m.put(uid, 'east 3', name='E', role='guard 1')
    m.put(uid, 'east field', name='guard')                                 # named as the roles 'guard 1' ... stand
    assert parts.contract(m) == ["cast carrier: the key is another object's name (the role is 'D')",
                                 "object guard: named as the roles guard 1, guard 2 ... are (a line naming it reads them)"]


def test_contract_refuses_a_role_key_that_is_a_map_objects_name():
    """The same for a named object the map places (its OBJECTS, which the Sim loads beside the mission's): a role
    keyed `a` or `a 1` beside the map's `a` sent the player's and autoplay's orders to `a` to the role (review 1119x
    P2)."""
    import types
    from maps import island
    for key, want in (('a', "cast a: the key is another object's name (the role is 'b')"),
                      ('a 1', 'object a: named as the roles a 1, a 2 ... are (a line naming it reads them)')):
        m = parts.Mission(name='X', map=island, units=[a8.mission().units[0]])
        uid = m.units[0].id
        m.put(uid, 'west shore', name='a')
        mine = m.objects.pop()                                  # the same object, the map's now
        m.map = types.ModuleType('island_with_a')
        m.map.__dict__.update({k: v for k, v in vars(island).items() if not k.startswith('__')})
        m.map.OBJECTS = list(getattr(island, 'OBJECTS', [])) + [mine]
        m.put(uid, 'west field', name='b', role=key)
        assert parts.contract(m) == [want], key


def test_ab_pair():
    m, t = build.PAIRS['liberty_ride_ab']()
    ids = [u.id for u in m.units]
    assert len(ids) == len(set(ids)) == 4
    carriers = [o for o in m.objects if o.template.startswith('CNV_Liberty')]
    assert [o.name for o in carriers] == ['UNIT - CNV Liberty', 'UNIT - CNV Liberty B']
    assert carriers[1].x - carriers[0].x == 500
    assert len(t.counters) == 4


def test_judge():
    t = parts.Test(counters=[('a', 'A'), ('b', 'B')], expect=[('A', 10, '>=', 3), ('B', 0, '==', 1)])
    v = build.judge(t, [(5, [1, 1]), (12, [4, 1]), (15, [None, None])])
    assert [ok for ok, _ in v] == [False, False]                 # every counter gone at s15: the mission ended
    # B unread to the end while A still reads: covered (the rank-up chevrons over the short lines), not gone
    v = build.judge(t, [(5, [1, 1]), (12, [4, 1]), (15, [3, None])])
    assert [ok for ok, _ in v] == [True, True]
    covered = [(5, [1, 1]), (12, [4, None]), (15, [3, 1])]       # unread a moment (the rank-up over the counters)
    assert [ok for ok, _ in build.judge(t, covered)] == [True, True]
    assert build.judge(t, [(5, [1, 1]), (12, [4, None]), (15, [3, 2])])[1][0] is False
    late = parts.Test(counters=[('a', 'A')], expect=[('A', 99, '==', 1)])    # the run stopped before s99: unread
    assert build.judge(late, [(5, [1])])[0][0] is None and build.report(late, [(5, [1])])[0][-1] == 'RESULT NO READING'
    island = parts.Test(counters=[('a', 'A'), ('b', 'B')], expect=[('B', 75, '==', 0, 76), ('A', 75, 'ever==', 0)])
    v = build.judge(island, build.parse_counters('s74 f1110: 0 0 | s75 f1125: 0 ?'))   # only B unread (review rr #4)
    assert [ok for ok, _ in v] == [None, True]
    assert build.judge(island, [(74, [0, 0]), (75, [None, None])])[0][0] is False      # nothing read: ended
    ended = [(5, [1]), (8, [0]), (9, [None])]                    # the mission ended: its counters went with it
    assert build.judge(parts.Test(counters=[('a', 'A')], expect=[('A', 6, 'ever==', 0)]), ended)[0][0] is True


def test_judge_until_and_the_bench_round_trip():
    t = parts.Test(counters=[('a', 'A')], expect=[('A', 0, '==', 0, 15), ('A', 19, '>=', 3)])
    lines, status = build.report(t, build.parse_counters('s3: 0 | s12: 0 | s18: 2 | s21: 4'))
    assert status == 0 and lines[-1] == 'RESULT PASS'           # s18's 2 is in neither window
    assert lines[1] == 'PASS A == 0 from s0 until s15: s3-s12: 0'
    assert lines[0] == 'counters (A): s3-s12: 0 | s18: 2 | s21: 4'
    assert build.report(t, build.parse_counters('s3: 0 | s14: 1 | s21: 4'))[1] == 1
    # the logic frames when every row has one (the wall clock's s21 ran ~s10 of game time), the wall clock otherwise
    assert build.parse_counters('#4 s3 f45: 0 | #5 s21 f150: 4') == [(3.0, [0]), (10.0, [4])]
    assert build.parse_counters('#4 s3: 0 | #5 s21 f150: 4') == [(3, [0]), (21, [4])]
    lines = build.report(t, build.parse_counters('#4 s3 f45: 0 | #5 s21 f300: 4'))[0]
    assert lines[0] == 'counters (A, logic seconds): s3.0: 0 | s20.0: 4'
    plan = build.steps('CampX', build.resolve('liberty_riders', 'jump')[1])
    assert plan[0] == ['bench_start', {'mod': 'CampX', 'look': False}] and plan[-1] == ['bench_counters', {'lines': 3}]
    assert 'liberty_riders --check jump -> CampLibRJump' in build.listing()


def test_placement_start_keeps_cursor_and_starts_only_one_game():
    t = parts.Test(bench=[('bench_start', {'hold': False, 'mod': 'WrongMod'}),
                          ('bench_click', {'x': 10, 'y': 20})])
    plan = build.steps('CampPlace', t)
    assert plan == [['bench_start', {'mod': 'CampPlace', 'look': False, 'hold': False}],
                    ['bench_click', {'x': 10, 'y': 20}]]
    assert t.bench[0][0] == 'bench_start'  # repeated resolution keeps the same start
    assert build.steps('CampPlace', t) == plan
    assert build.steps('CampOld', parts.Test()) == [
        ['bench_start', {'mod': 'CampOld', 'look': False}]]


def test_every_build_name_fits():
    """Mod names over 15 characters crash the game before the main menu (bench 2026-10-21), and so does one with an
    underscore (bench 2026-10-25: CampA7East_What, from a check named east_what)."""
    names = [build.resolve(n, c)[2] for n, (_, checks) in build.MISSIONS.items() for c in [''] + list(checks)]
    names += [build.resolve(n, '')[2] for n in build.PAIRS]
    assert all(len(n) <= parts.MAX_NAME for n in names), [n for n in names if len(n) > parts.MAX_NAME]
    assert not [n for n in names if '_' in n]


def test_every_until_names_a_counter_shown():
    """bench_watch's until counts counter lines from 1: c0 silently read the last one (Python's [-1]) -- the ice-wall
    smash watch ran its full 70 s on the health line (bench 2026-10-22)."""
    import re
    seen = 0
    for n, (_, checks) in build.MISSIONS.items():
        for c in checks:
            _, t, _ = build.resolve(n, c)
            for tool, kw in t.bench:
                for k in re.findall(r'c(\d+)', kw.get('until', '')):
                    seen += 1
                    assert 1 <= int(k) <= kw.get('lines', 0), (n, c, kw['until'], kw.get('lines'))
    assert seen, 'no until found: the walk over the checks is empty'


def test_judge_mission_ended():
    t = parts.Test(counters=[('a', 'A')], expect=[(build.ENDED, 5, '', None)])
    assert build.judge(t, [(1, [1]), (4, [1]), (6, [None])])[0][0] is True
    assert build.judge(t, [(1, [1]), (6, [1])])[0][0] is False
    assert build.judge(t, [(6, [None])])[0][0] is False                  # never up: no counters at all, not an end


def test_judge_mission_ended_before():
    """ENDED with an until: it must end before then (S5 escape: lost soon after the fleet sets out, not won late)."""
    t = parts.Test(counters=[('a', 'A')], expect=[(build.ENDED, 5, '', None, 20)])
    assert build.judge(t, [(1, [1]), (10, [1]), (15, [None])])[0][0] is True
    assert build.judge(t, [(1, [1]), (10, [1]), (25, [None])])[0][0] is False


def test_counter_reader_reads_its_calibration():
    import counters
    frames = os.path.join(labpaths.WORK, 'testbench', 'runs')
    shots = sorted(d for d in os.listdir(frames) if d.startswith('CampDigits_mcp_')) if os.path.isdir(frames) else []
    if not shots or len(counters.templates()) < 10:
        import pytest
        pytest.skip('no calibration frame or templates on this machine (work/ is local)')
    from PIL import Image
    im = Image.open(os.path.join(frames, shots[-1], '0001.png')).convert('RGB')
    assert counters.read(im, 3) == counters.CALIBRATION
    assert counters.read_line(im, counters.line_box(4)) is None   # under the bottom bar: nothing to read
    x1 = counters.glyphs(im, counters.line_box(2))[-1][1]         # a sparkle 6 px right of the 90's 0
    im.putpixel((x1 + 6, counters.line_box(2)[1] + 7), (255, 255, 120))
    assert counters.read_line(im, counters.line_box(2)) == 90


def test_not_is_read_off_a_flag_the_scripts_keep_first():
    """The game ignores a condition's inverted bit in a map's own scripts (bench 2026-10-29, probe align): a NOT
    condition is compiled to a flag that two every-frame scripts at the head of the list keep, one per test."""
    area = ('SKIRMISH_PLAYER_HAS_UNITS_IN_AREA', 'Player_2', 'Here')
    out = parts.unnot([parts.Script('a', [area + (parts.NOT,), ('FLAG', 'Go', 1)], [('SET_FLAG', 'A', 1)]),
                       parts.Script('b', [area + (parts.NOT,)], [('SET_FLAG', 'B', 1)])])
    assert [s.name for s in out] == ['CNV Not 0 - set', 'CNV Not 0 - holds', 'a', 'b']
    assert out[0].when == [] and out[0].do == [('SET_FLAG', 'CNV Not 0', 1)] and not out[0].once
    assert out[1].when == [area] and out[1].do == [('SET_FLAG', 'CNV Not 0', 0)] and not out[1].once
    assert out[2].when == [('FLAG', 'CNV Not 0', 1), ('FLAG', 'Go', 1)] and out[3].when == [('FLAG', 'CNV Not 0', 1)]
    assert all(c[-1] != parts.NOT for s in out for c in s.when)
    assert parts.unnot(out[2:]) == out[2:]                                  # nothing left to unnot


def test_a_voice_line_must_be_in_the_voice_pack():
    """A sound named CNV_* (PLAY_SOUND_EFFECT, HAS_FINISHED_AUDIO) is one of Mission.voice's events; retail's are free."""
    from types import SimpleNamespace
    m, _, _ = build.resolve('probe', '')
    m.scripts += [parts.Script('say', [], [('PLAY_SOUND_EFFECT', 'CNV_A4_007')]),
                  parts.Script('eva', [], [('PLAY_SOUND_EFFECT', 'Aeva_EnemyAircraftDet')])]
    assert [p for p in parts.contract(m) if 'voice' in p] == ["say: PLAY_SOUND_EFFECT voice line 'CNV_A4_007' not in "
                                                              "the voice pack"]
    m.voice = SimpleNamespace(events={'CNV_A4_007'})
    assert not [p for p in parts.contract(m) if 'voice' in p]


# the registry of builds (registry.py): every mission and check module declares its own
def test_every_registered_build_and_check_resolves():
    reg = registry.get()
    assert len(reg.builds) >= 80 and 'a4' in reg.builds and 'digits' in reg.pairs
    assert set(reg.checks) <= set(reg.builds)
    assert not set(reg.builds) & set(reg.pairs)
    assert build.MISSIONS.keys() == reg.builds.keys() and build.PAIRS is reg.pairs
    # build.py list makes every mission and every check's test (the mission and the check merge, or this raises)
    listed = build.listing().splitlines()
    assert len(listed) >= len(reg.builds) + len(reg.pairs)


def test_every_control_build_takes_one_module_out_and_nothing_else():
    """Review 1119 qq P3 / pp P3 #7: a two-build control (CONTROLS) keeps its original's placement, scripts, counters
    and bench calls; held here for every one, not in each reading file."""
    from modkit import contract
    reg = registry.get()
    assert len(reg.controls) >= 11
    drift = {f'{off} --check {c}': d for off, on in reg.controls.items() for c in reg.checks.get(on) or ['']
             for d in [contract.control_drift(build.resolve(on, c)[:2], build.resolve(off, c)[:2])] if d}
    assert drift == {}
    arms = {f'{n} --check {c}': d for n, tags in reg.arms.items() for c in reg.checks.get(n) or ['']
            for d in [contract.arm_drift([p for p in build.resolve(n, c)[:2] if p], *tags)] if d}
    assert len(reg.arms) >= 8 and arms == {}


def test_arm_drift_allows_one_shift_and_the_module_out():
    from modkit import contract
    xml = '<G id="XOn"><B><M a="1"/><K/></B></G>'

    def arms(off_xml=xml.replace('<K/>', '').replace('XOn', 'XOff'), dx=500.0, side='p1', point=(0.0, 0.0), gun='gun',
             extra=None, fire=('On', 'Off'), gate=()):
        m = parts.Mission(name='Camp', units=[parts.Unit('XOn', xml), parts.Unit('XOff', off_xml)])
        m.objects += [parts.Obj('XOn', 0.0, 0.0, name='X On'), parts.Obj('XOff', 500.0, 0.0, name='X Off'),
                      parts.Obj('Y', 0.0, 9.0, name='X On gun'), parts.Obj('Y', dx, 9.0, side=side, name='X Off ' + gun),
                      parts.Obj('Z', 0.0, 5.0), parts.Obj('Z', 500.0, 5.0)] + ([extra] if extra else [])
        m.scripts = [parts.Script('fire', [('COUNTER', 'F', 2, 9), *gate], [('NAMED_ATTACK_NAMED', f'X {t} gun', 'Z')
                                                                     for t in fire] + [('INCREMENT_COUNTER', 1, 'F')])]
        m.waypoints = {'start On': (0.0, 0.0), 'start Off': (500.0 + point[0], point[1])}
        return contract.arm_drift([m], 'On', 'Off')
    assert arms() == []
    assert arms(xml.replace('XOn', 'XOff')) == ['arm Off takes nothing out']
    assert [d.split(':')[0] for d in arms(xml.replace('<K/>', '<K>2</K>').replace('XOn', 'XOff'))] == [
        'XOn.xml', 'arm Off takes nothing out']
    assert arms(extra=parts.Obj('Z', 500.0, 5.0)) == [f"'Z' at ({x}, 5): not as many in the other arm"
                                                      for x in (0, 500)]   # one more in the control arm: tt P3 #7
    assert arms(extra=parts.Obj('Z', 900.0, 5.0)) == []     # outside both arms: shared
    assert arms(fire=('On',)) == ["script ('NAMED_ATTACK_NAMED', 'X Off gun', 'Z'): only in arm On"]
    gate = [('NAMED_NOT_DESTROYED', 'X On')]        # a step on both arms may wait on one (E880 slaughter_p z)
    assert arms(gate=gate) == []
    assert arms(gate=gate, fire=('On',)) == ["script ('NAMED_ATTACK_NAMED', 'X Off gun', 'Z'): only in arm On",
                                             "script ('NAMED_NOT_DESTROYED', 'X Off'): only in arm On"]
    assert arms(gate=gate, fire=()) == []           # only observes (INCREMENT_COUNTER): one arm may be read alone
    assert arms(dx=501.0) == ['arm Off is not one shift of arm On: [(500.0, 0.0), (501.0, 0.0)]']
    assert arms(point=(0.0, 1.0)) == ['arm Off is not one shift of arm On: [(500.0, 0.0), (500.0, 1.0)]']
    assert arms(side='s1') == ["X On gun.side: 'p1' -> 's1'"]
    assert arms(gun='cannon') == ["'X On gun': no twin 'X Off gun'", "'X Off cannon': no twin saying On"]


def test_control_drift_allows_only_the_module_out_and_on_said_off():
    from modkit import contract
    xml = '<?xml version="1.0"?><G id="XOn"><B><M a="1"/><K/></B><L/></G>'

    def pair(xml, x=1.0, bench=('go',), name='CampOn'):
        m = parts.Mission(name=name, units=[parts.Unit(name.replace('Camp', 'X'), xml)], facts={'on': name})
        m.objects.append(parts.Obj(name.replace('Camp', 'X'), x, 0.0, name='X ' + name))
        return m, parts.Test(bench=list(bench), expect=[name])
    on = pair(xml)
    assert contract.control_drift(on, pair(xml.replace('<M a="1"/>', '').replace('XOn', 'XOff'), name='CampOff')) == []
    assert contract.control_drift(on, pair(xml)) == ['the control takes nothing out']
    two, off = pair(xml), pair(xml.replace('<M a="1"/>', '').replace('XOn', 'XOff'), name='CampOff')
    two[0].units *= 2       # a second XML pair, lacking another element in the control (tt P3 #7)
    off[0].units.append(parts.Unit('XOff', xml.replace('<L/>', '').replace('XOn', 'XOff')))
    assert contract.control_drift(two, off) == ["the control takes out modules ['L', 'M']"]
    for changed in [xml.replace('<M a="1"/>', '<M a="2"/>').replace('<L/>', ''),
                    xml.replace('<K/>', '<K>2</K>').replace('<L/>', ''), xml.replace('<M a="1"/><K/>', ''),
                    xml.replace('<B><M a="1"/><K/></B>', '<M a="1"/><K/>')]:
        assert [d.split(':')[0] for d in contract.control_drift(on, pair(changed))] == [
            'Mission.units[0].xml', 'the control takes nothing out']
    gone = xml.replace('<L/>', '')
    assert contract.control_drift(on, pair(gone, x=2.0)) == ['Mission.objects[0].x: 1.0 -> 2.0']
    assert contract.control_drift(on, pair(gone, bench=('stop',))) == ["Test.bench[0]: 'go' -> 'stop'"]


def fake_modules(monkeypatch, **tables):
    """Put modules declaring `tables` ({'MISSION': {...}, 'CHECKS': {...}}) in place of the real ones for registry.load."""
    import types
    names = []
    for name, table in tables.items():
        module = types.ModuleType(name)
        module.__dict__.update(table)
        monkeypatch.setitem(sys.modules, name, module)
        names.append(name)
    monkeypatch.setattr(registry, 'modules', lambda: names)


def test_registry_refuses_a_build_made_twice(monkeypatch):
    import pytest
    fake_modules(monkeypatch, x1={'MISSION': {'dup': lambda: None}}, x2={'MISSION': {'dup': lambda: None}})
    with pytest.raises(registry.RegistryError, match='made twice'):
        registry.load()


def test_registry_refuses_checks_for_a_build_nobody_makes(monkeypatch):
    import pytest
    fake_modules(monkeypatch, x1={'MISSION': {'real': lambda: None}}, x2={'CHECKS': {'ghost': {'c': print}}})
    with pytest.raises(registry.RegistryError, match='no mission module makes'):
        registry.load()


def test_registry_refuses_checks_declared_twice_or_not_callable(monkeypatch):
    import pytest
    fake_modules(monkeypatch, x1={'MISSION': {'b': lambda: None}}, x2={'CHECKS': {'b': {'c': print}}},
                 x3={'CHECKS': {'b': {'c': print}}})
    with pytest.raises(registry.RegistryError, match='declared twice'):
        registry.load()
    fake_modules(monkeypatch, x1={'MISSION': {'b': lambda: None}}, x2={'CHECKS': {'b': {'c': 'nope'}}})
    with pytest.raises(registry.RegistryError, match='not callable'):
        registry.load()


def test_registry_finds_only_modules_that_declare(monkeypatch):
    mods = registry.modules()
    assert 'missions.a4' in mods and 'checks.a4' in mods and 'benches.other.diagnostics.scenes' in mods
    assert 'missions.music_bench' not in mods and 'missions.festival_parts' not in mods


def test_ctx_outlets_hand_over_the_same_actions():
    from plans.ctx import Ctx
    from plans.plantime import PlanError
    import pytest
    import types
    m = parts.Mission(name='X', map=types.SimpleNamespace(PLAYERS={'p1': 'Player_1', 's1': 'Soviet_2'}, TEAMS={}))
    ctx = Ctx(mission=m, tag='T')
    assert ctx.say('SCRIPT:K', 5.0) == ('SET_FLAG', 'CNV_T_Show_0', 1)      # a line only asks; its caption is up at once
    said = [s for s in ctx.talk_scripts() if s.name == 'CNV T - Now 0'][0]
    assert ('SHOW_MILITARY_CAPTION', 'SCRIPT:K', 5.0) in said.do
    assert ctx.final('SCRIPT:E', 10.0) == ('SHOW_MILITARY_CAPTION', 'SCRIPT:E', 10.0)
    # K6: a group is a team of the map's own, ordered as one; the units join it in the same script (UNIT_SET_TEAM)
    acts = ctx.order('attack', ['a', 'b'], 't', 's1')
    team = acts[-1][1]
    assert team.startswith('Soviet_2/teamCNVG') and team in m.teams.values()
    assert acts == [('UNIT_SET_TEAM', 'a', team), ('UNIT_SET_TEAM', 'b', team), ('TEAM_ATTACK_NAMED', team, 't')]
    assert ctx.order('attack', ['b', 'a'], 't', 's1')[-1] == acts[-1]        # the same group, the same team
    assert ctx.order('guard', ['a'], 'z', 's1')[-1][:1] == ('TEAM_GUARD_AREA',)
    assert ctx.order('hunt', ['a', 'b'], side='s1')[-1] == ('TEAM_HUNT', team)
    assert ctx.order('move', ['a'], 'w', 'p1', crew='Fleet') == [('UNIT_SET_TEAM', 'a', 'Player_1/teamCNVFleet'),
                                                                 ('MOVE_TEAM_TO', 'Player_1/teamCNVFleet', 'w')]
    assert ctx.order('stop', ['a'], side='p1', crew='Fleet') == [('TEAM_STOP', 'Player_1/teamCNVFleet')]   # joins nobody
    assert ctx.order('attack', [], 't', 's1') == []
    with pytest.raises(PlanError, match='no kind'):
        ctx.order('flee', ['a'], 't')
    with pytest.raises(PlanError, match='needs a target'):
        ctx.order('attack', ['a'])
    for ask in (lambda: ctx.camera({}, 1.0, 0, 0), lambda: ctx.mark('s'), lambda: ctx.side('我')):
        with pytest.raises(PlanError, match='written by hand'):
            ask()
    with pytest.raises(PlanError, match='needs a compiler or a mission'):
        Ctx()


def test_ctx_forwards_the_missions_own_writes():
    from plans.ctx import Ctx
    m = parts.Mission(name='X', map=None)
    ctx = Ctx(mission=m, tag='T')
    ctx.string('K', 'a')
    ctx.string('K', 'b', keep=True)
    ctx.add_area('A', 'area')
    ctx.add_point('P', (1.0, 2.0))
    ctx.spawns_add('u1', 'u2')
    ctx.countdown('timer')
    assert (m.strings['K'], m.areas['A'], m.waypoints['P'], m.countdowns) == ('a', 'area', (1.0, 2.0), ['timer'])
    assert {'u1', 'u2'} <= set(m.spawns)
    assert ctx.voice_has('anything')          # no voice pack: nothing is missing


def test_container_libraries_are_the_containers():
    """model.CONTAINER_LIBRARIES (what the simulator and contract G6c take the container to hand the skirmish AI) is
    the container map's LibraryMapLists; package.set_libraries writes the same bytes for the same names."""
    import make_campnew18 as c18
    import mapstudy
    from modkit import model
    from modkit import package
    from simhost import retail
    from mapscript import MapFile
    data = next(d for p, d in c18.c6._map_files() if p.lower().endswith('.map'))
    m = MapFile(data)
    order = [''] + list(mapstudy.players(m))
    have = dict(zip(order, retail.library_names(m)))
    assert have == {p: tuple(n.lower() for n in model.libraries(None).get(p, ())) for p in order}
    before = [n.head for _, n in m.walk() if n.name == 'LibraryMaps']
    package.set_libraries(m, model.CONTAINER_LIBRARIES)
    assert [n.head for _, n in m.walk() if n.name == 'LibraryMaps'] == before
    assert model.handed_to_ai(None) == {'Player_2', 'Soviet_1', 'Soviet_2', 'Soviet_3'}


def test_a_waypoint_path_is_written_as_retail_writes_it_and_read_back():
    """Part.path -> package.write_map: a path's waypoints carry waypointPathLabel1..3 (the unused ones empty, as a01
    writes them), the others none; the links go after the container's own in WaypointsList, by waypointID;
    retail.waypoint_links (what the simulator reads of a retail map) reads them back by name; contract holds a
    *_FOLLOW_WAYPOINTS label to the paths published and every link to a waypoint."""
    import make_campnew18 as c18
    import mapxml
    from modkit import package
    import pytest
    from simhost import retail
    import struct
    from maps import island
    from mapscript import MapFile
    m = parts.Mission(name='X', map=island)
    for k, site in enumerate(('east 1', 'east 2', 'east 3', 'west shore')):
        m.waypoints[f'WP {k}'] = m.site(site)
    m.path('Ring', 'WP 0', 'WP 1', 'WP 2', loop=True)
    m.path('Line', 'WP 2', 'WP 0')
    with pytest.raises(AssertionError, match='3 at most'):
        for label in ('A', 'B'):
            m.path(label, 'WP 0')
    m.labels['WP 0'].remove('A')
    assert m.links == [('WP 0', 'WP 1'), ('WP 1', 'WP 2'), ('WP 2', 'WP 0'), ('WP 2', 'WP 0')]
    assert m.labels == {'WP 0': ['Ring', 'Line'], 'WP 1': ['Ring'], 'WP 2': ['Ring', 'Line']}

    data = next(d for p, d in c18.c6._map_files() if p.lower().endswith('.map'))
    built = MapFile(data)
    head = next(n for _, n in built.walk() if n.name == 'WaypointsList').head
    assert struct.unpack_from('<I', head)[0] == 111             # the container's links, to waypoints long gone
    package.write_map(built, parts.merged(m))
    after = next(n for _, n in built.walk() if n.name == 'WaypointsList').head
    wps = {o['props']['waypointName']: o['props'] for o in mapxml.objects(built) if o['template'] == retail.WAYPOINT}
    ids = {p['waypointID']: n for n, p in wps.items()}
    raw = [struct.unpack_from('<II', after, 4 + 8 * k) for k in range(struct.unpack_from('<I', after)[0])]
    # the container's dangling ones went (their ids, 4 on, are ours now: bench 11-10 engine_waypath); its one link
    # between waypoints it still has stays, ours after
    assert [(ids[a], ids[b]) for a, b in raw] == [('InitialCameraPosition', 'Player_2_Start')] + m.links
    assert [wps['WP 0'].get(f'waypointPathLabel{k}') for k in (1, 2, 3)] == ['Ring', 'Line', '']
    assert [wps['WP 1'].get(f'waypointPathLabel{k}') for k in (1, 2, 3)] == ['Ring', '', '']
    assert not any(k.startswith('waypointPathLabel') for k in wps['WP 3'])

    m.put('AlliedAntiVehicleVehicleTech1', 'east 1', name='UNIT - T')
    m.scripts.append(parts.Script('Go', [], [('NAMED_FOLLOW_WAYPOINTS', 'UNIT - T', 'Ring'),
                                             ('NAMED_FOLLOW_WAYPOINTS', 'UNIT - T', 'Nowhere')]))
    m.links.append(('WP 3', 'WP 9'))
    got = [p for p in parts.contract(m) if 'path' in p]
    assert got == ["path link 'WP 3' -> 'WP 9': no waypoint 'WP 9'",
                   "Go: NAMED_FOLLOW_WAYPOINTS waypoint path 'Nowhere' not published"], got


def test_a_computer_player_the_mission_gives_no_ai_keeps_none_of_the_containers():
    """package.write_map: the container's computer players carry retail A03's personalities (Soviet_1's barracks
    trained bears and tesla troopers in A1 though no plan asked, A464); one the mission gives no aiPersonality gets
    DefaultPersonality (no build states -- what the simulator runs: no AI), its switches as they were; the one the
    mission gives a personality (plan.py 敌方AI) keeps it."""
    import make_campnew18 as c18
    import mapstudy
    from modkit import package
    from maps import island
    from mapscript import MapFile
    m = parts.Mission(name='X', map=island)
    m.sides['s1'] = {'playerFaction': 'PlayerTemplate:Japan'}
    m.sides['s2'] = {'aiPersonality': 'AIPersonalityDefinition:CNV_AIP_ZZ'}
    m.sides['Player_2'] = {'aiPersonality': 'AIPersonalityDefinition:CNV_AIP_P2'}   # no map key: its own name
    built = MapFile(next(d for p, d in c18.c6._map_files() if p.lower().endswith('.map')))
    assert mapstudy.players(built)['Soviet_1']['aiPersonality'].endswith('AIP_A03_Soviet01BaseMarshall')
    package.write_map(built, parts.merged(m))
    got = {n: p.get('aiPersonality') for n, p in mapstudy.players(built).items()}
    assert got.pop('Soviet_2') == 'AIPersonalityDefinition:CNV_AIP_ZZ' and got.pop('Player_1') is None
    assert got.pop('Player_2') == 'AIPersonalityDefinition:CNV_AIP_P2'
    assert set(got.values()) == {package.NO_AI}, got
    s1 = mapstudy.players(built)['Soviet_1']
    assert s1['playerFaction'] == 'PlayerTemplate:Japan' and s1['aiTactical'] == 255


def test_a_reinforcement_team_is_written_as_a_template_and_read_back():
    """Mission.reinforcement -> mapxml.add_team writes a team template (not a singleton, the unit lines, retail's other
    properties); retail.team_templates (what the simulator reads of a retail map) reads the same lines back; contract
    G6b counts CREATE_REINFORCEMENT_TEAM as a join (bench 11-10 engine_reinf)."""
    import make_campnew18 as c18
    from modkit import contract
    import mapxml
    from simhost import retail
    from mapscript import MapFile
    from maps import niagara
    from modkit.parts import Mission
    m = Mission(name='CampT', map=niagara, units=[], facts={})
    team = m.reinforcement('Wave', [('AlliedAntiInfantryInfantry', 2, 3), ('AlliedAntiVehicleVehicleTech1', 2)], 's1')
    assert team == 'Soviet_1/teamCNVRWave' and m.teams['RWave'] == team
    assert {'AlliedAntiInfantryInfantry', 'AlliedAntiVehicleVehicleTech1'} <= m.spawns
    data = next(d for p, d in c18.c6._map_files() if p.lower().endswith('.map'))
    mf = MapFile(data)
    spec = m.templates[team]
    mapxml.add_team(mf, 'teamCNVRWave', 'Soviet_1', units=spec['units'], instances=spec['instances'])
    got = next(t for t in mapxml.teams(mf) if t['teamName'][1] == 'teamCNVRWave')
    assert got['teamIsSingleton'] == (0, 0) and got['teamUnitType1'] == (5, 'GameObject:AlliedAntiInfantryInfantry')
    assert (got['teamUnitMinCount1'], got['teamUnitMaxCount1'], got['teamUnitMaxCount3']) == ((1, 2), (1, 3), (1, 0))
    assert retail.team_templates(mf)[team] == {'units': [('AlliedAntiInfantryInfantry', 2, 3),
                                                          ('AlliedAntiVehicleVehicleTech1', 2, 2)], 'instances': 1}
    assert contract.JOINS_TEAM['CREATE_REINFORCEMENT_TEAM'] == 0


def test_contract_g6c_placed_ai_units_take_no_team_order():
    """G6c: a placed unit of Soviet_1 (handed to the skirmish AI by the container) is on no team after the start, so a
    level order to its team is an error -- not on s4, not once a level script (not a first-frame one) fills the team."""
    import types
    from modkit import contract
    import mapscript
    from maps import island
    cat = mapscript.catalog()

    def broken(side, *more, libraries=None, placed=True):
        mp = types.SimpleNamespace(**{k: getattr(island, k) for k in ('PLAYERS', 'TEAMS')})
        if libraries is not None:
            mp.LIBRARIES = libraries
        team = f'{island.PLAYERS[side]}/team{island.PLAYERS[side]}'
        m = types.SimpleNamespace(name='CampG6c', map=mp, objects=[parts.Obj('SovietWarFactory', 1, 1, side=side,
                                                                              name='UNIT - G6c')][:int(placed)],
                                  scripts=[parts.Script('CNV G6c - Go', [('TIMER_EXPIRED', 'g')], [('TEAM_HUNT', team)]),
                                           *more])
        return contract.placed_ai_units_unordered(m, cat)
    assert broken('s1') and 'teamSoviet_1' in broken('s1')[0]
    assert broken('s4') == []
    assert broken('s1', libraries={'Soviet_1': ()}) == []
    fill = ('UNIT_SET_TEAM', 'UNIT - G6c', 'Soviet_1/teamSoviet_1')
    assert broken('s1', parts.Script('CNV G6c - Join', [('TIMER_EXPIRED', 'j')], [fill])) == []
    assert broken('s1', parts.Script('CNV G6c - Join', [], [fill]))       # the first frame's join is undone
    made = parts.Script('CNV G6c - Made', [], [('CREATE_UNNAMED_ON_TEAM_AT_WAYPOINT', 'SovietWarFactory',
                                                'Soviet_1/teamSoviet_1', 'W')])
    assert broken('s1', made, placed=False)                    # made in the first frame: taken off alike
    assert broken('s1', placed=False) == []


def test_a_retail_template_made_at_run_time_is_compiled_whole(monkeypatch):
    """D180 (bench 11-16): a placed CAMP_PowerStore_AlliedBomberDrop's type="instance" include brought its OCL into the
    stream but not CAMP_AlliedBomberAircraft_Infantry_1, the GameObject the OCL makes by name, so the drop made nothing.
    A mission's spawns reach the build (ModSpec.spawns -> make_campnew7.SPAWNS -> map_xml made=): a retail one the
    static stream lacks and the map does not place is included type="all", as retail's AlliedMapSpecific.xml does (a
    file a placed object shares goes in once, whole); a placed one stays instance, one in the static stream or ours
    (extra / also) adds nothing."""
    import mapxml
    from modkit import package
    from benches.script.orders.checks import engine_acts12
    a12 = engine_acts12()["shared"]
    m = a12.drop_mission()
    assert a12.BOMBER in package.spec_of(m, a12.own(m)).spawns
    store, bomber = 'DATA:A/Store.xml', 'DATA:A/Bomber.xml'
    index = {'store': {'file': store}, 'bomber': {'file': bomber}, 'gi': {'file': 'DATA:A/GI.xml'},
             'shared': {'file': 'DATA:A/Shared.xml'}}
    monkeypatch.setattr(mapxml, 'sage_index', lambda: index)
    monkeypatch.setattr(mapxml, 'stream_names', lambda: {'gameobject:gi'})
    monkeypatch.setattr(mapxml, 'game_map', lambda *a: '')

    def includes(placed, made, extra=None, also=()):
        monkeypatch.setattr(mapxml, 'object_templates', lambda _m: list(placed))
        text, _ = mapxml.map_xml(None, 'G', extra, also=also, made=made)
        return re.findall(r'<Include type="(\w+)" source="([^"]+)"/>', text)[3:]
    assert includes(['Store'], []) == [('instance', store)]                    # before: the bomber never came
    assert includes(['Store'], ['Bomber', 'GI', 'Store']) == [('instance', store), ('all', bomber)]
    assert includes(['Shared', 'Store'], ['Shared']) == [('instance', 'DATA:A/Shared.xml'), ('instance', store)]
    index['pilot'] = {'file': store}                    # made by name, its file one a placed object's: whole, once
    assert includes(['Store'], ['Pilot']) == [('all', store)]
    ours = {'CNV_X': {'file': 'DATA:CNVUnits/Data/CNV_X.xml'}}
    assert includes(['Store'], ['CNV_X'], extra=ours, also=['DATA:CNVUnits/Data/CNV_X.xml']) == \
        [('instance', store), ('all', 'DATA:CNVUnits/Data/CNV_X.xml')]


def test_a_spawned_template_is_linked_by_name_unless_the_static_stream_has_it(monkeypatch):
    """A272 (bench 11-17): with the bomber's file included type="all" the drop still made nothing -- the link keeps
    what the GameMap references, and nothing references a template an OCL names. make_campnew7.spawn_names links a
    SPAWNS GameObject from the library by name; one the static stream has (a GI) or one already linked is left be."""
    import make_campnew7 as c7
    import mapxml
    inst = lambda name, k: mapxml.Inst([k, k], None, [], name.encode(), b'', 'sdk')  # noqa: E731
    bomber, gi, store = inst('GameObject:CAMP_Bomber', 1), inst('GameObject:GI', 2), inst('GameObject:Store', 3)
    monkeypatch.setattr(c7, 'SPAWNS', ['camp_bomber', 'GI', 'Store'])
    monkeypatch.setattr(mapxml, 'stream_names', lambda: {'gameobject:gi'})
    assert c7.spawn_names([bomber, gi, store], own=[store]) == [bomber]
    monkeypatch.setattr(c7, 'SPAWNS', [])
    assert c7.spawn_names([bomber], own=[]) == []


def test_a_whole_number_for_a_real_argument_lands_in_the_real_slot():
    """The game reads a real argument's float slot only: SET_MILLISECOND_TIMER 'x', 2 (an int) was a 0 s timer (A453)."""
    import struct
    import mapscript
    t, i, f = struct.unpack_from('<Iif', mapscript.encode_arg(mapscript.REAL, 2))
    assert (t, i, f) == (mapscript.REAL, 0, 2.0)
    assert struct.unpack_from('<Iif', mapscript.encode_arg(0, 2))[1:] == (2, 0.0)


def test_bench_script_helpers_write_what_the_benches_count_on():
    """benchscript (was checks/engine_scripts8.py; ~36 bench files take their timers and counters from it): at()
    starts a timer and acts when it runs out, total() recounts its weights every frame, watch() shows every counter,
    put() and the waypoints place absolutely on probe_border."""
    from modkit import benchscript as s8
    t = parts.Test()
    s8.at(t, 'go', 2.0, [('NOOP',)])
    s8.total(t, 'c', 'C', [(1, ('A',)), (10, ('B',))])
    s8.watch(t, 30.0)
    assert [(s.name, s.when, s.do, s.once) for s in t.scripts] == [
        ('Test - S8 go timer', [], [('SET_MILLISECOND_TIMER', 'Test S8 go Timer', 2.0)], True),
        ('Test - S8 go', [('TIMER_EXPIRED', 'Test S8 go Timer')], [('NOOP',)], True),
        ('Test - c zero', [], [('SET_COUNTER', 'c', 0)], False),
        ('Test - c 0', [('A',)], [('INCREMENT_COUNTER', 1, 'c')], False),
        ('Test - c 1', [('B',)], [('INCREMENT_COUNTER', 10, 'c')], False)]
    assert t.bench == [('bench_watch', dict(seconds=30.0, every=1.0, sheet=False, lines=1))]
    m = s8.mission('CampX')
    anchor = next(o for o in m.objects if o.name == m.role('anchor').name)
    assert (anchor.x, anchor.y) == s8.ANCHOR and m.point('merge M') == s8.GOALS['merge M']
