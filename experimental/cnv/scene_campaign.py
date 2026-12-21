"""Build the Chinese Allied campaign with the nine review maps and full player vision.

Run experimental/cnv/scene_campaign.py in a CNV build environment. Use CNV_OUT_DIR
to stage a local copy. An optional --brussels folder can supply the exhibition
tower XML from the art export instead of assembling the same retail props again.
For the standalone Mandarin A1 trial, set CNV_A1_MEDIA to its media directory and add --toll.
"""

import argparse
import hashlib
import runpy
import json
import math
import struct
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import build
import package
from mapscript import MapFile
import mapxml
import mapterrain
import maplight
import platmap
from model import Obj, Script, Unit
from experimental.mapgen.export import CampaignMap, GROUND_CHUNKS

EDITION = (
    'bayside-signed',
    'canyon-signed',
    'meridian-signed',
    'hokkaido-signed',
    'panama-wide',
    'stonehenge-wide',
    'niagara-wide',
    'atlantic-wide',
    'brussels-wide',
)
# Authored in terrain cells. A story reference may intentionally sit beside its landmark.
# fmt: off
SITES = {
    3: {'start': (81, 270), 'observatory': (313, 148), 'trapped squad': (226, 256),
        'engineers': (127, 184), 'church': (170, 190), 'frozen camp': (350, 172),
        'frozen raiders': (413, 227), 'blackheath': (310, 60)},
    4: {'island': (219, 154), 'start': (55, 192), 'entry': (10, 192), 'convoy start': (30, 192),
        'view start': (63, 188), 'road exit': (425, 191), 'harbour': (440, 191), 'halt': (232, 127),
        'lane foot': (85, 190), 'lane mouth': (172, 191), 'lane depot': (225, 186), 'lane end': (235, 140),
        'gun north': (274, 223), 'gun plaza 3': (322, 187), 'gun east': (353, 206),
        'north mouth': (287, 166), 'east mouth': (355, 196), 'north camp': (304, 259),
        'north base': (293, 260), 'north power': (249, 261), 'back ramp': (210, 221),
        'front ramp west': (258, 229), 'front ramp east': (315, 224),
        'south base': (192, 34), 'south ramp': (222, 65), 'tv tower': (246, 147), 'ridge ramp': (150, 221),
        'beach': (344, 126), 'sea east': (411, 105), 'north bridge': (386, 191), 'south bridge': (386, 191),
        'north refinery': (276, 261), 'south refinery': (179, 30),
        'harbour refinery': (444, 239), 'low ground refinery': (78, 116),
        'gate 1': (130, 168), 'inside 1': (130, 174), 'plaza 1': (130, 188), 'approach 1': (102, 171),
        'gate 2': (219, 117), 'inside 2': (219, 112), 'plaza 2': (220, 103), 'approach 2': (196, 132),
        'gate 3': (323, 180), 'inside 3': (322, 183), 'plaza 3': (320, 196), 'approach 3': (303, 158)},
    5: {'island': (280, 310), 'start': (144, 217), 'base yard': 'siteAHQ', 'base barracks': 'siteABoot',
        'base factory': 'siteAMill', 'base power': 'siteAGrid', 'base refinery': 'siteAMine',
        'west field': (171, 221), 'base edge': (170, 228), 'west quay': 'west_slip', 'chamber': (280, 310),
        'south gate': 'lower_gate', 'north gate': 'upper_gate', 'sea exit': 'departure', 'south canal': 'exit',
        'control room': 'control', 'control yard': (338, 305), 'bluff ramp': (363, 315), 'back stair': 'back_gate',
        'north bank': (318, 356), 'dig out': (224, 233), 'east beach': 'east_beach', 'west slip': 'west_slip',
        'east shore': (427, 299), 'east base': 'siteSHQ', 'east barracks': 'siteSBoot', 'east factory': 'siteSMill',
        'east power': 'siteSGrid', 'east gate': (405, 326), 'lake': 'lake', 'east refinery': 'siteSMine',
        'west south refinery': 'AReserveMine', 'bluff refinery': 'SReserveMine'},
    6: {'east grove': (373, 241), 'start': 'field_camp', 'south camp': (173, 174), 'outer rim': (220, 271), 'outer ramp': 'north_cut',
        'outer east': (352, 216), 'inner ramp': 'gate_in', 'pit': 'archive', 'tower north': (282, 285),
        'tower west': (275, 273), 'tower east': (287, 271), 'dog route': (309, 228), 'north road': (300, 342),
        'ring north': (286, 324), 'ring northwest': (247, 307), 'ring west': (209, 263), 'south ore refinery': 'siteAMine'},
    7: {'island': 'core_yard', 'start': 'siteAHQ', 'west field': (122, 283), 'base factory': 'siteAMill',
        'base power': 'siteAGrid', 'base edge': (144, 288), 'base yard': 'siteAHQ', 'base ore': 'siteAOre',
        'front': (168, 284), 'outpost 1': (149, 338), 'outpost 2': (136, 219), 'outpost 3': (153, 386),
        'goat island': (261, 276), 'station': 'core_yard', 'north bridge': (208, 283),
        'east base': (431, 265), 'east barracks': 'siteSBoot', 'east factory': 'siteSMill', 'east airfield': (463, 290),
        'east power': 'siteSGrid', 'east gate': (349, 245), 'carrier home': (360, 341),
        'route 1': (357, 265), 'route 2': (300, 354), 'north exit': (275, 425),
        'base refinery': 'siteAMine', 'east refinery': 'siteSMine', 'north refinery': 'AReserveMine',
        'south refinery': 'SReserveMine', 'bluff refinery': 'QuarryReserveMine'},
    8: {'island': (285, 304), 'start': 'registration', 'base factory': (145, 305), 'base power': (161, 303),
        'west field': (136, 274), 'west shore': (135, 267), 'base edge': (144, 263), 'east field': (354, 303),
        'east 1': (256, 364), 'east 2': (380, 376), 'east 3': (424, 232)},
    9: {'start': (144, 213), 'west suburb': (144, 213), 'ring road': (211, 224), 'tv tower': 'museum',
        'tower': 'node_0', 'garage': 'south_square', 'shield west': 'node_8', 'shield east': 'node_6',
        'shield north': 'node_3', 'shield south': 'node_5', 'north street': 'exchange', 'south street': 'hall_transfer',
        'airport': (373, 314), 'east bridge': (429, 232), 'east bank': 'east_command', 'relay': (476, 182),
        'beach': 'slip_1', 'beach camp': 'slip_0', 'fleet': 'northern_basin',
        'west ore 1 refinery': 'siteAMine', 'west ore 2 refinery': 'AReserveMine',
        'ring ore refinery': (226, 154), 'east ore 1 refinery': 'siteSMine', 'east ore 2 refinery': 'siteFMine',
        'beach ore refinery': 'AnchorageReserveMine'}
}
# The six entries to the festival, in order: spawn, closed crossing, sculpture, clear lane.
CROSS = {
    'V1': [(85, 201), (85, 190), (86, 207), (82, 179)],
    'V2': [(130, 188), (130, 167), (128, 197), (132, 159)],
    'V3': [(220, 103), (219, 117), (222, 97), (218, 126)],
    'L1': [(291, 181), (287, 166), (293, 188), (286, 154)],
    'L2': [(320, 196), (323, 180), (318, 203), (325, 170)],
    'L3': [(352, 210), (355, 196), (351, 218), (357, 186)]
}
# Exact placements where a mission put multiple actors on the same site.
CAST = {
    2: {'rocket 5': (450.8, 245.8)},
    3: {'guardian 1': (70, 261), 'frozen soviet 1': (409, 228)},
    4: {'engineer': (65, 197), 'peacekeeper 1': (50, 197), 'peacekeeper 2': (56, 197),
        'peacekeeper 3': (62, 196), 'peacekeeper 4': (68, 195), 'north guard 1': (293, 248),
        'north command': (293, 260), 'north factory': (317, 260), 'north barracks': (307, 250),
        'camp power': (306, 266), 'north refinery': (276, 261), 'north miner': (269, 267),
        'north power': (249, 256), 'ramp tower 1': (260, 229), 'ramp tower 2': (316, 226),
        'tower': (246, 147)},
    5: {'guardian 1': (180, 225), 'guardian 2': (192, 221), 'guardian 3': (195.5, 221), 'guardian 4': (198, 224),
        'riptide 1': (189.8, 215), 'beacon': (189, 211), 'control tesla 1': (336, 316), 'control tesla 2': (343, 316),
        'shore guard 1': (418, 302), 'shore guard 2': (424, 302), 'shore guard 3': (430, 302),
        'shore guard 4': (437, 302), 'east guard 1': (400, 324), 'east guard 3': (411, 324),
        'fleet 1': (270, 329), 'fleet 2': (280, 331), 'fleet 3': (290, 329), 'carrier': (280, 290)},
    6: {'athena 2': (182, 181), 'sentry 4': (236, 277)},
    7: {'loyal 1': (154, 334), 'loyal 1 troops 1': (143, 326), 'loyal 1 troops 2': (153, 329),
        'loyal 2 troops 1': (132, 229), 'traitor': (151, 388), 'traitor troops 1': (142, 376),
        'traitor troops 4': (158, 374), 'mcv': (104, 282), 'station': (264, 290), 'Liberty': (360, 341)},
    8: {'aa north 1': (248, 372), 'gun mid 1': (368, 376), 'aa mid 1': (371, 383), 'aa mid 2': (377, 383),
        'carrier': (135, 274), 'factory': (145, 305), 'power': (162, 303)},
    9: {'guardian 2': (153, 214), 'guardian 3': (159, 215), 'spectrum 1': (221, 234), 'spectrum 2': (226, 236),
        'peace 1': (227, 215), 'peace 2': (235, 208), 'peace 3': (238, 208), 'peace tower 2': (254.6, 254),
        'peace tower 3': (259.6, 253), 'ball 9': (304, 254),
        **{'ball ' + str(i + 1): 'node_' + str(n) for i, n in enumerate([8, 4, 7, 3, 6, 2, 5, 1])}}
}
# fmt: on
STARTS = ('Player_1_Start', 'Player_2_Start', 'InitialCameraPosition')


def read(p):
    return json.loads(p.read_text(encoding='utf-8-sig'))


def points(rows):
    return {r['props']['waypointName']: (r['x'], r['y']) for r in rows if 'waypointName' in r['props']}


def area_centre(poly):
    return tuple(sum(c) / len(poly) for c in zip(*poly))


def visible(mm):
    player = mm.player('p1')
    reveal = ('MAP_REVEAL_ALL_PERM', player)

    def action(a):
        if a[0] == 'MAP_SWITCH_BORDER':
            return ('MAP_SWITCH_BORDER', 0)
        if a[0].startswith(('MAP_UNDO_REVEAL', 'MAP_SHROUD', 'MAP_HIDE')):
            return reveal
        return a

    keep = [replace(s, do=[action(a) for a in s.do], orelse=[action(a) for a in s.orelse]) for s in mm.scripts]
    return [Script('Allied scenic trial - full vision', [], [reveal])] + keep


def anchors(k, mm, locations):
    old = {name: s.at() for name, s in mm.map.SITES.items()}

    def new(v):
        return locations[v] if isinstance(v, str) else tuple(10 * x for x in v)

    here = {
        name: new(SITES.get(k, {}).get(name, name)) if name in SITES.get(k, {}) or name in locations else pos
        for name, pos in old.items()
    }
    if k > 2 and (unknown := set(old) - set(SITES[k]) - set(locations)):
        raise ValueError(f'A{k}: no scene position for {sorted(unknown)}')

    def place(p, site=None, scale=1):
        if site not in old:
            site = min(old, key=lambda s: math.dist(old[s], p))
        return tuple(v + (x - o) * scale for v, x, o in zip(here[site], p, old[site]))

    def mark(label, xy):
        if k == 1:
            # The simulation clamps the camera to its safe frame. At hand-back on this coastal map
            # that leaves the barracks under the HUD. Centre on the platoon, as in the art release.
            return here['start'] if label.startswith('CNV A1 Cam start ') else xy
        if label in here:
            return here[label]
        q = label.removeprefix(f'CNV A{k} ')
        if k == 4:
            single = {
                'Exit': 'road exit',
                'Sea': 'sea east',
                'Shore': 'beach',
                'Demo Home': 'start',
                'Demo Approach': 'approach 1',
                'Demo View A1': 'gate 1',
                'Demo View A2': 'plaza 1',
                'Demo View B': 'lane foot',
            }
            if q in single:
                return here[single[q]]
            act, _, group = q.partition(' ')
            if group in CROSS:
                a = CROSS[group]
                if act in ('Spawn', 'IceAt', 'Sign', 'Clear'):
                    return new(a[('Spawn', 'IceAt', 'Sign', 'Clear').index(act)])
                if act == 'Chips':
                    return new((a[2][0] + 4, a[2][1]))
        if q.startswith('At ') and q[3:] in here:
            return here[q[3:]]
        if q.startswith('Cam '):
            name = q[4:].rsplit(' ', 2)[0]
            if name in here:
                return here[name]
        return place(xy)

    def region(n, p):
        if k == 1:
            return p  # Already surveyed on the art map. A region can straddle several queue stops.
        if k == 2 and n in locations:
            return locations[n]
        suffix = n.removeprefix(f'CNV A{k} Area ')
        if suffix in here:
            return here[suffix]
        if k == 4:
            name = n.split(' A4 ')[-1]
            if name in ('Shore', 'Exit Area', 'Demo Stand', 'Demo Hole'):
                return here[
                    {
                        'Shore': 'beach',
                        'Exit Area': 'road exit',
                        'Demo Stand': 'approach 1',
                        'Demo Hole': 'plaza 1',
                    }[name]
                ]
            a, _, b = name.partition(' ')
            if b in CROSS:
                return new(CROSS[b][1])
        return place(p)

    def actor(o):
        role = o.name.split(f' - CNV A{k} ')[-1]
        if role in CAST.get(k, {}):
            return new(CAST[k][role])
        if k == 4 and role.startswith('Sign '):
            return new(CROSS[role[5:]][2])
        # Only the old plaza dressing is redundant. Keep every named objective.
        if (
            k == 4
            and not o.name
            and o.side == 's3'
            and o.template in ('CNV_A4IceDisplay', 'OK_LANTERN01', 'TH_Fish_Market02', 'TH_Fish_Market03')
        ):
            return None
        if k == 8 and o.site == 'west shore':
            return new((129 + (o.x / 10 - 121) * 0.7, 265))
        if k == 5 and o.site == 'west field':
            return place((o.x, o.y), o.site, 0.72)
        if k == 7 and o.site == 'goat island':
            return place((o.x, o.y), o.site, 0.42)
        if k == 4 and o.site == 'north base':
            return place((o.x, o.y), o.site, 0.64)
        if k == 3 and o.site in ('start', 'observatory'):
            return place((o.x, o.y), o.site, 0.68)
        return place((o.x, o.y), o.site)

    return here, mark, region, actor


def terrain_at(art, folder, starts):
    def terrain(m):
        m.cnv_own_atlas = True
        platmap.blank(m, start=starts['Player_1_Start'])
        body = MapFile(art.read_bytes())
        chunks = {n.name: n for n in body.nodes if n.name in GROUND_CHUNKS}
        m.nodes = [chunks.get(n.name, n) for n in m.nodes]
        maplight.apply_atmosphere(m, maplight.read_atmosphere(body))
        hm = mapterrain.HeightMap(m)
        for r in next(n for n in m.nodes if n.name == 'ObjectsList').kids:
            if r.head[22:].startswith(b'*Waypoints/Waypoint'):
                wp = mapxml.typed_props_of(m, r)[0]['waypointName'][1]
                if wp in starts:
                    r.head = struct.pack('<ff', *starts[wp]) + r.head[8:]

        def cache(data):
            data.update(
                width=hm.width, height=hm.height, border=hm.border, starts=[(n, *starts[n], 0.0) for n in STARTS]
            )
            return data

        m.cnv_cache_entry = cache
        return {
            tag: (folder / (art.stem + suffix)).read_bytes()
            for tag, suffix in [('small', '.tga'), ('art', '_art.tga')]
        }

    return terrain


def tower(maps, assets):
    if assets is None:
        return runpy.run_path(str(maps / 'brussels-art/assemble.py'))['unit']()
    return Unit(
        'CNExpoFrame',
        (assets / 'CNExpoFrame.xml').read_text(encoding='utf8'),
        files={'CNSol1927.xml': (assets / 'CNSol1927.xml').read_text(encoding='utf8')},
    )


def adapt(k, mission, maps, assets=None):
    """Keep the authored scripts, owners and links. Relocate their map layer before writing it."""
    import resources

    folder = maps / EDITION[k - 1]
    (src,) = folder.glob('*.map')
    body = MapFile(src.read_bytes())
    hm = mapterrain.HeightMap(body)
    width, height = hm.width - 2 * hm.border, hm.height - 2 * hm.border
    rows = mapxml.objects(body)
    loc = points(rows)
    mm = package.merged(mission)
    here, mark, region, actor = anchors(k, mm, loc)
    if k == 1:
        # NR_PowerPlnt has engineer capture but no model in this stream. Draw the local grid like the base plant.
        grid = Unit('CNV_GridStation', (maps / 'a1grid.xml').read_text(encoding='utf8'))
        # The four stations power a story prop. A live superweapon creates its own EVA, power warning and clock.
        relay = Unit('CNV_FieldRelay', (maps / 'a1relay.xml').read_text(encoding='utf8'))
        mission = replace(mission, units=mission.units + [grid, relay])
    if k == 3:
        mission = replace(
            mission,
            units=mission.units
            + [Unit('CNV_Meridian', (maps / 'greenwich-art/CNV_Meridian.xml').read_text(encoding='utf8'))],
        )
    if k == 9:
        mission = replace(mission, units=mission.units + [tower(maps, assets)])
    lv = package.spec_of(mission)
    for key in ('CNV_Meridian', 'CNExpoFrame', 'CNV_GridStation', 'CNV_FieldRelay'):
        if key in lv.templates:
            lv.templates[key]['EditorSorting'] = 'STRUCTURE'
    starts = {n: loc.get(n, here.get('start', here.get('camp'))) for n in STARTS}
    if k == 1:
        starts = dict(zip(STARTS, [here['start'], here['fort_base'], here['opening']]))
    if k == 3:
        starts['InitialCameraPosition'] = here['start']
    if k >= 4:
        starts['Player_1_Start'] = here['start']
        starts['InitialCameraPosition'] = here.get('view start', here['start'])
    direct = {name: mark(name, p) for name, p in mm.waypoints.items()}
    areas = body.trigger_areas()
    for name, poly in mm.areas.items():
        if name in areas:
            continue
        u, v = area_centre(poly)
        x, y = region(name, (u, v))
        areas[name] = [(max(0, min(width * 10, x + a - u)), max(0, min(height * 10, y + b - v))) for a, b in poly]
    orient = {o['id']: o for o in read(folder / 'bases.json')['buildingsAndGroups']} if k >= 5 else {}
    active = []
    for o in mm.objects:
        pos = actor(o)
        if pos is None:
            continue
        ang = o.angle
        if k >= 5:
            key = SITES[k].get(o.site)
            if isinstance(key, str) and key.startswith('site') and key[4:] in orient:
                ang = math.radians(orient[key[4:]]['angle'])
        if k == 1 and o.template == 'NR_PowerPlnt':
            o = replace(o, template='CNV_GridStation')
        if k == 1 and o.name == mission.role('prototype').name:
            o = replace(o, template='CNV_FieldRelay')
        active.append(replace(o, x=pos[0], y=pos[1], angle=ang))
    keep = []
    # The campaign supplies actual actors in place of the scenic base stand-ins.
    if k == 2:
        keep = resources.objects([resources.Field(**read(maps / 'a2dam.json')['fields']['campRefinery'])])
    if k == 4:
        for site, angle in [('north refinery', 135), ('south refinery', 225)]:
            x, y = here[site]
            keep.extend(resources.objects([resources.Field(site, x, y, angle, twin=0)]))
    strong = {o.name for o in getattr(mm.map, 'OBJECTS', []) if o.name}
    for r in rows:
        t = r['template']
        tag = r['props'].get('objectName', '')
        flags = r['flags']
        if t.startswith('*'):
            continue
        if (
            k == 4
            and t.startswith('ST_Tent')
            and any(
                math.dist((r['x'], r['y']), (x * 10, y * 10)) < 112
                for label, (x, y) in CAST[4].items()
                if label.startswith(('north ', 'camp '))
            )
        ):
            continue
        if k == 8 and t == 'FI_FloatingFortressPowerCore':
            continue
        if (
            k == 9
            and t in ('GE_GlobeStatue01', 'FI_DeckVentMedium')
            and any(math.dist((r['x'], r['y']), loc['node_' + str(i)]) < 48 for i in range(1, 9))
        ):
            continue
        if k == 1 and tag and tag not in strong:
            continue
        if k >= 5 and tag.startswith('Base'):
            if orient[tag[4:]]['role'] not in ('Tech', 'Ore'):
                continue
        owner = (
            'road'
            if flags & 15
            else 'neutral'
            if flags in (16, 32) or r['props'].get('originalOwner', '').startswith('PlyrNeutral')
            else 'civ'
        )
        if flags == 32:
            # A1's custom span is invisible to the retail reader without a name. Keep both endpoints distinct.
            tag = 'convoy_crossing_end' if k == 1 and tag == 'convoy_crossing' else ''
        keep.append(
            Obj(t, r['x'], r['y'], side=owner, name=tag, angle=r['angle'], props={'z': r['z']}, flags=flags)
        )
    holder = SimpleNamespace(
        PLAYERS=mm.map.PLAYERS,
        TEAMS=mm.map.TEAMS,
        OBJECTS=keep,
        SCENERY=[],
        BORDERS={'whole': (0, 0, width * 10, height * 10)},
        like=CampaignMap.like,
        terrain=terrain_at(src, folder, starts),
        LIBRARIES=getattr(mm.map, 'LIBRARIES', {}),
    )
    scripts = visible(mm)
    if k == 1 and mission.voice:
        # The retail announcer has a separate mixer. Give the spoken line a short, bounded priority window.
        lengths = {ev: mission.voice.length(who, text) for (who, text), ev in mission.voice.said.items()}
        timer = 'A1 radio'
        for script in scripts:
            for i, act in enumerate(script.do):
                if act[0] == 'PLAY_SOUND_EFFECT' and (secs := lengths.get(act[1])):
                    script.do[i:i] = [('EVA_SET_ENABLED_DISABLED', 0), ('SET_MILLISECOND_TIMER', timer, secs + .15)]
                    break
        scripts.append(Script('A1 radio clear', [('TIMER_EXPIRED', timer)],
                              [('EVA_SET_ENABLED_DISABLED', 1), ('SET_MILLISECOND_TIMER', timer, 86400.)], once=False))
    adapted = replace(mm, map=holder, waypoints=direct, objects=active, areas=areas, scripts=scripts)

    def edit(m):
        return package.write_map(m, adapted)

    return replace(lv, map_edits=(edit,), border_names=('whole',))


def keep_radar(spec):
    # The shell appends briefing thumbnails after the map's radar images. Keep
    # the briefing screens and let the terrain's two TGA files win in-game.
    def screens(draw):
        def files(m):
            return [(path, data) for path, data in draw(m) if not path.lower().endswith('.tga')]

        return files

    levels = tuple((k, replace(lv, map_files=tuple(map(screens, lv.map_files)))) for k, lv in spec.levels)
    return replace(spec, levels=levels)


def campaign(assets=None):
    import shell
    import buildstamp

    levels, fallback = build.campaign_levels('zh')
    maps = Path(__file__).resolve().parent / 'maps'
    name = shell.NAME
    if set(levels) != set(range(1, 10)):
        raise ValueError(f'Expected the nine Allied chapters, got {sorted(levels)}')
    # The launcher compares the actual script sources. Keep the separate scenic provenance too.
    stamp = buildstamp.stamp(name, levels, build.DLL)
    specs = {}
    stamp['scenes'] = {}
    for k, m in levels.items():
        specs[k] = adapt(k, m, maps, assets)
        (src,) = (maps / EDITION[k - 1]).glob('*.map')
        stamp['scenes'][str(k)] = {
            'name': src.stem,
            'sha256': hashlib.sha256(src.read_bytes()).hexdigest(),
            'full_vision': True,
        }
    spec = shell.campaign(specs, name=name, lang='zh', fallback=fallback)
    if package.game_running():
        raise RuntimeError('Close the game before installing the campaign')
    out = package.build_mod(keep_radar(spec), package.mod_folder(name))
    buildstamp.write(out, stamp)
    return out


def toll_trial():
    """A1 only, with the Mandarin cut and 15-second readouts. Does not replace the nine-slot campaign."""
    import langs
    import shell
    from parts import Script

    if not langs.a1_media('zh') or package.game_running():
        raise RuntimeError('Set CNV_A1_MEDIA and close the game before building BayToll')
    m = build.resolve('a1', None)[0]
    timer = 'Toll sample'
    pulse = [('FLAG', 'CNV_A1_Phase_2', 1), ('TIMER_EXPIRED', timer)]
    m.scripts.append(Script('Toll ready', pulse[:1], [('SET_MILLISECOND_TIMER', timer, 0.)]))
    reads = [('SET_PLAYER_MONEY_TO_COUNTER', m.player('p1'), 'Toll cash')]
    for key, side, role in (
        ('pk', 'p1', 'AlliedAntiInfantryInfantry'), ('jav', 'p1', 'AlliedAntiVehicleInfantry'),
        ('eng', 'p1', 'engineer'), ('spy', 'p1', 'spy'), ('recruits', 'p1', 'muster_s 1'),
        ('red', 's1', 'muster_s 1'), ('tank', 's1', 'coast_tank'), ('ifv', 'p1', 'AlliedAntiAirVehicleTech1'),
        ('tanya', 'p1', 'AlliedCommandoTech1'), ('recap', 's1', 'SovietEngineer'),
    ):
        template = role if role.startswith(('Allied', 'Soviet')) else m.role(role).template
        m.spawns.add(template)
        reads.append(('SET_PLAYER_OWNERSHIP_OF_TYPE_COUNTER', template, m.player(side), 'Toll ' + key))
    # The launcher records fired script names. Split copies into powers of two, never change a player's balance.
    m.scripts.append(Script('Toll tick', pulse, reads, once=False))
    for *_, counter in reads:
        for k in reversed(range(16 if counter.endswith('cash') else 8)):
            bit = 1 << k
            m.scripts.append(Script(f'{counter} {bit}', pulse + [('COUNTER', counter, 3, bit)],
                                    [('DECREMENT_COUNTER', bit, counter)], once=False))
    m.scripts.append(Script('Toll done', pulse, [('SET_MILLISECOND_TIMER', timer, 15.)], once=False))
    name = 'TollBay'
    level = adapt(1, m, Path(__file__).resolve().parent / 'maps')
    spec = keep_radar(shell.campaign({1: level}, name=name, lang='zh'))
    return package.build_mod(replace(spec, ext=True, ext_logs=('scripts',)), package.mod_folder(name))


if __name__ == '__main__':
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument('--brussels', type=Path)
    args.add_argument('--toll', action='store_true')
    options = args.parse_args()
    print(toll_trial() if options.toll else campaign(options.brussels))
