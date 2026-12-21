"""A1 art release: the native map owns the terrain, scenery and authored positions."""
from dataclasses import replace
from pathlib import Path

from experimental.mapgen.export import CampaignMap
from maps import a1mc_names, a1old
from mapscript import MapFile
import mapxml
from mapterrain import CELL, HeightMap

GEOMETRY = Path(__file__).with_name('a1art-game.map')
source = MapFile(GEOMETRY.read_bytes())
height = HeightMap(source)
rect, = height.borders()
BORDERS = {'whole': tuple(i * CELL for i in rect)}
west, south, east, north = BORDERS['whole']
rows = mapxml.objects(source)
marks = {o['props']['waypointName']: o for o in rows if 'waypointName' in o['props']}
named = {o['props']['objectName']: o for o in rows if 'objectName' in o['props']}
CAST_PLACEMENTS = {
    role: named[role] for role in (
        'home_barracks', 'home_outpost', 'home_power', 'home_power_2', 'prototype',
        'st_p1', 'st_p2', 'st_p3', 'st_p4', 'st_p5', 'st_p6', 'st_p7',
        'wash_house', 'p4_guard', 'fwd_n_2', 'fwd_n_3', 'sov_forward',
        'sov_dock_w', 'sov_dock_e', 'dock_w_house', 'dock_e_house',
        'gate_s', 'gate', 'gate_n', 'coil_s', 'coil_n', 'fort_base', 'fort_factory',
        'fort_power_2', 'fort_power_3', 'fort_barracks', 'fort_power', 'fort_tank',
        'toll_tank', 'toll_troop',
    )
}
CAST_PLACEMENTS.update({
    'home_oil': named['start_oil'], 'coast_tank': marks['coast_tank'],
    'fort_infantry 1': named['fort_guard_1'], 'fort_infantry 2': named['fort_guard_2'],
})
# The opening and cover already built into this map take the place of these white-box props.
OMIT_LAYOUT_ROLES = frozenset(('wash_guard', 'sq_e1', 'sq_e2', 'sq_e3'))
# These houses and the gate keep the art release's exact templates. Base buildings keep
# the mission's template, including the destroy-only copies of the dock barracks.
STRONGPOINT_ROLES = frozenset((
    'st_p1', 'st_p2', 'st_p3', 'st_p4', 'st_p5', 'st_p6', 'st_p7',
    'wash_house', 'p4_guard', 'fwd_n_2', 'fwd_n_3', 'dock_w_house', 'dock_e_house',
    'gate_s', 'gate', 'gate_n',
))
replaced = {o['props'].get('objectName') for role, o in CAST_PLACEMENTS.items() if role not in STRONGPOINT_ROLES}
replaced.discard(None)

points = {name: (o['x'], o['y']) for name, o in {**marks, **CAST_PLACEMENTS}.items()}
# Additional stops along the authored spy lane in a1_full_city.py. The old
# barracks approach check uses the new yard's published assembly point.
points.update(spy_bend=(2960, 1580), spy_alley=(3045, 1745), spy_hill=(3060, 1930),
              spy_corner=(3030, 2030), spy_return=(2990, 2180),
              marina_green=(2005, 2480))  # west_pier_approach on the authored map
for alias, target in {
    'barracks_door': 'forward_rally', 'bridge_end': 'convoy_escape',
    'convoy start': 'convoy_yard', 'road exit': 'bridgehead',
}.items():
    points[alias] = points[target]

# The binary keeps the entire release, including skyline scenery outside the
# playable border. Play and build consume the same in-bounds placements.
placements = []
for o in rows:
    key = o['props'].get('objectName', '')
    if o['template'] == '*Waypoints/Waypoint' or key in replaced:
        continue
    if not (west <= o['x'] <= east and south <= o['y'] <= north):
        continue
    if o['flags'] & 15:
        side = 'road'
    elif o['flags'] in (16, 32) or o['props'].get('originalOwner', '').startswith('PlyrNeutral'):
        side = 'neutral'
    else:
        side = 'civ'
    # The two native bridge records share one engine name, but the simulation
    # treats each endpoint as a distinct placed object.
    if key == 'convoy_crossing' and o['flags'] == 32:
        key = ''
    placements.append((o['template'], o['x'], o['y'], side, key, o['angle'], o['flags'], o['z']))

# Queue on the asphalt before the spans. In the game a stop on the deck sends the
# trailing trucks around the booths onto the west promenade, outside the trigger.
points.update(toll=(820, 3138), toll_lane=(981, 3035), toll_rear=(888, 3050), toll_mid=(822, 3100),
              toll_stop_1=(819, 3158), toll_stop_2=(822, 3100), toll_stop_3=(888, 3050))
REGIONS = {'CNV A1 Area toll': [(640, 3000), (960, 3000), (960, 3380), (640, 3380)]}
PATHS = {}
for truck in range(1, 4):
    PATHS[f'A1 Toll Road {truck}'] = (
        'gate_north', 'toll_lane', 'toll_rear', 'toll_mid',
    )[:5 - truck] + (f'toll_stop_{truck}',)

MAP = CampaignMap(
    __file__, {name: (at, name) for name, at in points.items()}, placements, {}, BORDERS, {'base': 0},
    PATHS, {slot: 'start' for slot in a1old.STARTS}, {},
)
SITES = {
    name: replace(a1old.SITES[name], x=site.x, y=site.y, what=a1mc_names.NAMES.get(name, name))
    if name in a1old.SITES else site
    for name, site in MAP.SITES.items()
}
MAP.SITES = SITES
STATE_BORDERS, OBJECTS, STRONGPOINTS = MAP.STATE_BORDERS, MAP.OBJECTS, MAP.STRONGPOINTS
PLAYERS, TEAMS, terrain, like = MAP.PLAYERS, MAP.TEAMS, MAP.terrain, MAP.like


def register_units(mission):
    from units.a1bridge import bridge_units

    mission.units.extend(bridge_units())
