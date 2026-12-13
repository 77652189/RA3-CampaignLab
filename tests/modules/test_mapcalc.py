"""mapcalc route and arrive (ADR 0047, docs/engine/sdk-surface.md 5) on a .map written to a temporary folder -- a map
nobody committed: the command line's JSON, the A1 bridge the art release came in with (12-08, ed503244: the deck not
laid into the routing grid) reported as 桥面没接上, stuck on the bridge, and a force's arrival and first shot."""
import contextlib
import io
import json
import math
import pathlib

from analysis import mapcalc
from mapscript import MapFile

A1 = pathlib.Path(mapcalc.__file__).parents[1] / 'maps' / 'a1art-game.map'
TANK = 'AlliedAntiVehicleVehicleTech1'


def draft(tmp_path):
    path = tmp_path / 'draft.map'
    path.write_bytes(MapFile(A1.read_bytes()).map_file())
    return str(path)


def test_the_command_line_routes_a_tank_from_the_toll_over_the_bridge(tmp_path):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        mapcalc.main(['route', draft(tmp_path), TANK, 'toll,0,-30', '824,3690'])      # 30 off the toll
    got = json.loads(out.getvalue())
    assert got['way']['ok'] and got['stand']['ok'] and got['way']['seconds'] > 0, got
    assert (got['from']['x'], got['from']['y']) == (824, 3340 - 30), got           # toll: (824, 3340) on a1art
    end = got['way']['points'][-1]
    assert got['to']['near'] == 'convoy_escape' and math.dist((end['x'], end['y']), (824, 3690)) <= 20


def test_a_deck_left_out_of_the_routing_grid_is_reported_on_the_bridge(tmp_path):
    s = mapcalc.open_world(draft(tmp_path))
    g = s.ground                    # the bug: the native map's deck not laid into the land cells
    g.bridge_pairs.clear()
    g.rebuild_bridge_decks()
    g.cache.clear()
    way = mapcalc.route(s, TANK, 'toll', 'convoy_escape')['way']
    assert not way['ok'] and way['stuck']['why'] == '桥面没接上', way
    (a, z), p = [(o.x, o.y) for o in s.m.map.OBJECTS if o.flags in (16, 32)], (way['stuck']['x'], way['stuck']['y'])
    n = math.dist(a, z)
    u = ((p[0] - a[0]) * (z[0] - a[0]) + (p[1] - a[1]) * (z[1] - a[1])) / n
    assert 0 <= u <= n and abs(((p[0] - a[0]) * (z[1] - a[1]) - (p[1] - a[1]) * (z[0] - a[0])) / n) <= 60


def test_the_command_line_times_a_mixed_force_attack_moving_past_a_conscript(tmp_path):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        mapcalc.main(['arrive', draft(tmp_path), 'toll', '攻击移动', 'convoy_escape', '--unit', '维和步兵:4',
                      '--unit', f'{TANK}:2', '--foe', '动员兵:1@824,3790'])
    got = json.loads(out.getvalue())
    fire, first, half = got['fire'], got['first'], got['half']
    assert fire['who'].startswith('calc') and fire['target'] == 'foe0', got        # ours, at the foe
    assert math.dist((fire['x'], fire['y']), (fire['target_at']['x'], fire['target_at']['y'])) <= 250, fire
    assert got['fired_on']['who'] == 'foe0' and 0 < first['t'] <= half['t'] < got['seconds'] + 0.5, got
    assert got['arrived'] == 6 and first['near'] in ('convoy_escape', 'bridgehead', 'convoy_crossing'), got


def test_an_attack_is_there_when_it_fires_at_its_target(tmp_path):
    got = mapcalc.arrive(draft(tmp_path), [(TANK, 2)], (824, 3740), 'attack', 'foe0',
                         foes=[('SovietAntiInfantryInfantry', 1, (1124, 3740))])
    assert got['arrived'] == 2 and got['fire']['target'] == 'foe0' and got['first']['t'] == got['fire']['t'], got
    gap = math.dist((got['first']['x'], got['first']['y']), (got['fire']['target_at']['x'], 3740))
    assert 100 < gap <= 200 and got['seconds'] < 10, got           # stopped in its gun's range (150), not at the foe


def test_the_command_line_cuts_out_peacekeepers_losing_to_a_full_warehouse(tmp_path):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        mapcalc.main(['battle', draft(tmp_path), '--ours', '维和步兵:6@2710,3150/attack/dock_w_house',
                      '--theirs', '动员兵:5@dock_w_house', '--hold', 'dock_w_house'])
    got = json.loads(out.getvalue())
    hold = got['hold']
    assert hold['start'] == {'held_by': mapcalc.FOE, 'inside': 5} == hold['end'], got     # went in before the fight
    assert not hold['lost'] and not hold['regarrison'] and got['ours_left'] == 0, got
    assert got['ours'] == {'AlliedAntiInfantryInfantry': [6, 6]}, got
    assert got['theirs'] == {'SovietAntiInfantryInfantry': [0, 5]} and abs(got['fight'] + got['first_shot'] - got['seconds']) < 0.02


def test_tanks_empty_the_warehouse_and_it_can_be_garrisoned_again(tmp_path):
    got = mapcalc.battle(draft(tmp_path), [(TANK, 4, (2710, 3150), 'attack', 'dock_w_house')],
                         [('动员兵', 5, 'dock_w_house')], hold='dock_w_house', max_s=40)
    hold = got['hold']
    assert hold['lost'] and hold['end']['inside'] == 0 and hold['end']['held_by'] != mapcalc.FOE, got
    assert hold['regarrison'] and hold['alive'] and got['ours_left'] == 4, got


def test_names_lists_the_warehouse_as_enterable_and_the_barracks_not(tmp_path):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        mapcalc.main(['names', draft(tmp_path)])
    got = json.loads(out.getvalue())
    things = {t['name']: t for t in got['things']}
    assert things['dock_w_house']['enterable'] and (things['dock_w_house']['x'], things['dock_w_house']['y']) == (2710, 2850)
    assert not things['sov_dock_w']['enterable'] and 'names_probe0' not in things, things
    assert {'name': 'start', 'x': 3030, 'y': 250} in got['points'], got['points'][:5]


def test_the_command_line_shields_peacekeepers_up_off_a_named_point_and_clears_a_warehouse(tmp_path):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        mapcalc.main(['battle', draft(tmp_path), '--ours',
                      '维和步兵:6@dock_e_house,300,300/toggle:Command_ToggleRiotShieldSpecialPower/enter/dock_e_house',
                      '--theirs', '动员兵:5@dock_e_house', '--hold', 'dock_e_house'])
    got = json.loads(out.getvalue())
    assert got['hold']['start']['inside'] == 5 and got['theirs'] == {'SovietAntiInfantryInfantry': [5, 5]}, got
    assert got['ours_left'] == 1 and got['hold']['end'] == {'held_by': 'Player_1', 'inside': 1}, got
