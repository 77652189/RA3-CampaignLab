"""mapcalc route (ADR 0047, docs/engine/sdk-surface.md 5) on a .map written to a temporary folder -- a map nobody
committed: the command line's JSON, and the A1 bridge the art release came in with (12-08, ed503244: the deck not laid
into the routing grid) reported as 桥面没接上, stuck on the bridge."""
import contextlib
import io
import json
import math
import pathlib

import mapcalc
from mapscript import MapFile

A1 = pathlib.Path(mapcalc.__file__).with_name('maps') / 'a1art-game.map'
TANK = 'AlliedAntiVehicleVehicleTech1'


def draft(tmp_path):
    path = tmp_path / 'draft.map'
    path.write_bytes(MapFile(A1.read_bytes()).map_file())
    return str(path)


def test_the_command_line_routes_a_tank_from_the_toll_over_the_bridge(tmp_path):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        mapcalc.main(['route', draft(tmp_path), TANK, 'toll', '824,3690'])
    got = json.loads(out.getvalue())
    assert got['way']['ok'] and got['stand']['ok'] and got['way']['seconds'] > 0, got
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
