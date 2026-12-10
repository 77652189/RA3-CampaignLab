"""Write a design's native maps and its generated CNV map data and loader."""

from dataclasses import asdict, replace
import json
from pathlib import Path
import struct


GROUND_CHUNKS = ('HeightMapData', 'BlendTileData', 'GlobalWaterSettings',
                 'StandingWaterAreas', 'RiverAreas', 'StandingWaveAreas')
WATER_SCENERY = 'CNV_GoldenGate'
NO_GARRISON = 'CNV_NoGarrison_'


class CampaignMap:
    """The same map part used for the initial export and later CNV builds."""

    def __init__(self, module_file, points, objects, regions, borders, state_borders,
                 paths, starts, fields, render=None, profile=None, site_details=None, opening_view=None, derricks=()):
        from maps import island
        from model import Obj, Site, square
        import resources

        self.__name__ = Path(module_file).stem
        self.game_file = Path(module_file).with_name(f'{self.__name__}-game.map')
        details = site_details or {}
        self.SITES = {key: Site(*xy, what=what, **details.get(key, {})) for key, (xy, what) in points.items()}
        self.OBJECTS = [Obj(template, x, y, side=side, name=name, angle=angle, flags=flags, props={'z': z})
                        for template, x, y, side, name, angle, flags, z in objects]
        self.water_scenery = [o for o in self.OBJECTS if o.template == WATER_SCENERY and o.props['z']]
        self.OBJECTS = [o for o in self.OBJECTS if o not in self.water_scenery]
        self.STRONGPOINTS = {o.name: o for o in self.OBJECTS if o.name}
        self.PLAYERS = island.PLAYERS
        self.TEAMS = {**island.TEAMS, **{side: f'{p}/team{p}' for side, p in island.SPARE.items()}}
        self.BORDERS, self.STATE_BORDERS = borders, state_borders
        self.PATHS, self.STARTS = paths, starts
        self.FIELDS = []
        for pad, spec in fields.items():
            site = self.SITES[pad]
            field = resources.Field(**spec)
            site.build = field.build
            site.facing = resources.sites([field])[f'{field.name} refinery'].facing
            self.FIELDS.append(field)
        self.DERRICKS = list(derricks)
        self.OBJECTS.extend(resources.objects(self.FIELDS, self.DERRICKS))
        self.REGIONS = {name: tuple(square(*self.SITES[p['point']].at(), p['radius'])) if isinstance(p, dict)
                        else tuple(map(tuple, p)) for name, p in regions.items()}
        self._render = render
        self._opening_view = opening_view
        if profile is not None:
            from experimental.mapgen.terrain import profile_layout

            self.LAYOUT = profile_layout(profile)

    def mission(self, name):
        """Seed the existing mission model with the names already declared by the map."""
        from model import Mission, Script, view_rect

        m = Mission(name=name, map=self)
        self.add_map_units(m)
        for point in self.SITES:
            m.waypoint(point, point, point)
        m.areas.update({name: list(poly) for name, poly in self.REGIONS.items()})
        for path, points in self.PATHS.items():
            m.path(path, *points)
        if index := self.STATE_BORDERS['base']:
            m.scripts.append(Script('Map design border', [], [('MAP_SWITCH_BORDER', index)]))
        if self._opening_view is not None:
            mark = m.mark(self._opening_view)
            m.views[mark] = view_rect([list(self.BORDERS.values())[self.STATE_BORDERS['base']]])
            m.scripts.append(Script('Map design opening camera', [], [('MOVE_CAMERA_TO', mark, .5, 0., 1., 1.)]))
        return m

    def add_map_units(self, mission):
        """The mission-side units the map's objects need: its no-garrison copies and the water scenery (placed over
        water at an explicit elevation; the dry-ground map lint is for structures and bridge landings)."""
        if copies := {o.template for o in self.OBJECTS if o.template.startswith(NO_GARRISON)}:
            from units.unsellable import no_garrison

            mission.units.extend(no_garrison(t.removeprefix(NO_GARRISON)) for t in sorted(copies))
        if self.water_scenery:
            from units.landmark import golden_gate

            mission.units.append(golden_gate())
        for obj in self.water_scenery:
            site = next((name for name, point in self.SITES.items() if point.at() == (obj.x, obj.y)), None)
            if site is None:
                raise ValueError(f'{obj.template} at ({obj.x:g}, {obj.y:g}) needs a published map point')
            mission.put(obj.template, site, side=obj.side, angle=obj.angle, props=obj.props)

    def terrain(self, m):
        import mapterrain
        import newmap
        import mapxml
        import maplight
        import platmap
        from mapscript import MapFile

        atmosphere = maplight.read_atmosphere(m) if self._render is not None else None
        m.cnv_own_atlas = True          # our terrain atlas (package.Build.own_atlas)
        platmap.blank(m)
        if self._render is not None:
            maplight.apply_atmosphere(m, atmosphere)
            previews = self._render(m)
        else:
            source = MapFile(self.game_file.read_bytes())
            chunks = {n.name: n for n in source.nodes if n.name in GROUND_CHUNKS}
            m.nodes = [chunks.get(n.name, n) for n in m.nodes]
            maplight.apply_atmosphere(m, maplight.read_atmosphere(source))
            hm = mapterrain.HeightMap(m)
            tiles = mapterrain.Tiles(m, hm.width)
            previews = {}
            for key, suffix, size, depth in (('art', '_art.tga', 512, 24), ('small', '.tga', 128, 32)):
                picture = self.game_file.with_name(self.__name__ + suffix)
                previews[key] = picture.read_bytes() if picture.is_file() else newmap.preview_tga(hm, tiles, size, depth)

        if self.STARTS:
            starts = {slot: self.SITES[point].at() for slot, point in self.STARTS.items()}
            for _, node in m.walk():
                if node.name == 'Object' and node.head[22:].startswith(b'*Waypoints/Waypoint'):
                    props, _ = mapxml.typed_props_of(m, node)
                    slot = props['waypointName'][1]
                    if slot in starts:
                        node.head = struct.pack('<ff', *starts[slot]) + node.head[8:]
            if self._render is None:
                def cache_entry(data):  # this map's map cache entry (package.Build.cache_fix)
                    data.update(width=hm.width, height=hm.height, border=hm.border)
                    data['starts'] = [(slot, *starts.get(slot, (x, y)), z) for slot, x, y, z in data['starts']]
                    return data

                m.cnv_cache_entry = cache_entry
        return previews

    @staticmethod
    def like(m, objs, template):
        from maps import island

        props = island.like(m, objs, template)
        props['road'] = ({'originalOwner': (3, 'PlyrCivilian/teamPlyrCivilian')}, 0)
        return props


def _borders(built, padding):
    """Use the terrain's base frame and enclose each state's selected faces."""
    from experimental.mapgen.terrain import CELL

    sketch = built.sketch
    whole = built.frame.map_borders(padding)[0]
    borders = {'whole' if built.frame.exact else '<whole map>': whole}
    states = {}
    for state in sketch.playable:
        rect = built.frame.state_view(sketch, state, padding)
        if rect not in borders.values():
            borders[state] = rect
        states[state] = list(borders.values()).index(rect)
    return {name: tuple(v * CELL for v in rect) for name, rect in borders.items()}, states


def _interface(built, padding):
    from experimental.mapgen.design import DesignError

    sketch = built.sketch
    if sketch is None:
        raise ValueError('map module export requires a design')
    mission = sketch.mission
    points = {name: (tuple(p['at']), p.get('use', name)) for name, p in sketch.points.items()}
    points.update({name: (tuple(xy), name) for name, xy in mission.get('points', {}).items()})
    for node, (_, field, placement) in built.ore.items():
        points[node] = ((float(placement.x), float(placement.y)), f'{field.name} ore')
    starts = dict(mission.get('starts', {}))
    if 'Player_1_Start' in starts:
        for slot in ('InitialCameraPosition', 'Player_2_Start'):
            starts.setdefault(slot, starts['Player_1_Start'])
    borders, states = _borders(built, padding)

    houses = dict(built.layout.blocks)
    named = {}
    for name, block in mission.get('strongpoints', {}).items():
        matches = [p for p in houses.get(block, ()) if p.protagonist and p.garrisonable]
        if len(matches) != 1:
            raise DesignError(name, 'garrison', f'{block} needs exactly one garrisonable protagonist')
        p, = matches
        key = p.template, p.x, p.y
        if key in named:
            raise DesignError(name, 'garrison', f'{block} already exported as {named[key]}')
        named[key] = name
    if built.ungarrisoned:
        copies = {(b.template, b.x, b.y): NO_GARRISON + b.template
                  for group in houses.values() for b in group if b.template in built.ungarrisoned}
        # Rename on the export's layout so coincident fixed objects or scenery keep their original template.
        blocks = tuple((block, tuple(replace(b, template=template)
                                     if (template := copies.get((b.template, b.x, b.y))) else b for b in group))
                       for block, group in built.layout.blocks)
        built = replace(built, layout=replace(built.layout, blocks=blocks))
    deposits = {id(placement) for _, _, placement in built.ore.values()}
    objects, derricks = [], []
    for p in built.placements():
        if id(p) in deposits:
            continue
        name = p.name or named.get((p.template, p.x, p.y), '')
        if (p.template, p.side, name, p.angle, p.flags, p.z) == ('OilDerrick', 'neutral', '', 0, None, 0):
            derricks.append((float(p.x), float(p.y)))
        else:
            objects.append((p.template, float(p.x), float(p.y), p.side, name,
                            float(p.angle), None if p.flags is None else int(p.flags), float(p.z)))
    fields = {pad: asdict(field) for pad, field, _ in built.ore.values()}
    regions = {name: dict(sorted(p.items())) if isinstance(p, dict) else p
               for name, p in mission.get('regions', {}).items()}
    site_details = {name: {'r': p.get('radius', 0), 'build': p.get('build', 0)} for name, p in sketch.points.items()
                    if 'radius' in p or 'build' in p}
    for alias, target in mission.get('aliases', {}).items():
        points[alias] = points[target]
        if target in site_details:
            site_details[alias] = site_details[target]
    return dict(points=points, objects=objects, regions=regions, borders=borders, state_borders=states,
                paths=mission.get('paths', {}), starts=starts, fields=fields,
                profile=sketch.terrain_profile, site_details=site_details, opening_view=mission.get('opening_view'),
                derricks=derricks)


def load_map(module_file):
    """Read the generated data and restore the tuples published by the map."""
    data = json.loads(Path(module_file).with_suffix('.json').read_text(encoding='utf-8'))
    data['borders'] = {name: tuple(rect) for name, rect in data['borders'].items()}
    data['derricks'] = [tuple(at) for at in data.get('derricks', ())]
    return CampaignMap(module_file, **data)


def write_module(module, interface):
    """Keep interface order (border indices depend on it) and put each placed object on its own line."""
    fields = []
    for name, value in interface.items():
        if name == 'objects' and value:
            rows = (json.dumps(obj, ensure_ascii=False, allow_nan=False) for obj in value)
            encoded = '[\n    ' + ',\n    '.join(rows) + '\n  ]'
        else:
            encoded = json.dumps(value, ensure_ascii=False, allow_nan=False, indent=2).replace('\n', '\n  ')
        fields.append(f'  "{name}": {encoded}')
    module.with_suffix('.json').write_text('{\n' + ',\n'.join(fields) + '\n}\n', encoding='utf-8', newline='\n')
    source = b'''# Generated by experimental.mapgen.export. Edit the design and regenerate.
from pathlib import Path
from runpy import run_path
from labpaths import ROOT

MAP = run_path(str(Path(ROOT) / "experimental/mapgen/export.py"))["load_map"](__file__)
_names = ("SITES", "OBJECTS", "STRONGPOINTS", "PLAYERS", "TEAMS", "REGIONS", "BORDERS",
          "STATE_BORDERS", "PATHS", "STARTS", "FIELDS", "terrain", "like", "mission")
globals().update({name: getattr(MAP, name) for name in _names})
'''
    if 'derricks' in interface:
        source += b'DERRICKS = MAP.DERRICKS\n'
    if interface.get('profile') is not None:
        source += b'LAYOUT = MAP.LAYOUT\n'
    module.write_bytes(source)


def export(built, container, stem):
    """Write game/editor maps, a lock and a CNV data/loader pair.

    The input is the normal CNV campaign container, with its player and waypoint
    property templates. The exported maps contain the map part, ready for missions.
    """
    built.require_full()
    from experimental.cnv import build as cnv
    from experimental.mapgen.campaign_writer import MapFile, mapterrain
    from package import write_map

    stem = Path(stem)
    m = MapFile(Path(container).read_bytes())
    interface = _interface(built, mapterrain.HeightMap(m).border)
    module = stem.with_name(f'{stem.name}.py')
    map_part = CampaignMap(module, **interface, render=built.apply_terrain)
    mission = map_part.mission('GeneratedMap')
    errors = cnv.parts.contract(mission)
    if errors:
        raise ValueError('\n'.join(errors))
    write_map(m, mission)
    for suffix, data in zip(('game.map', 'editor.map', 'locked.json'), built.outputs(m), strict=True):
        stem.with_name(f'{stem.name}-{suffix}').write_bytes(data)
    write_module(module, interface)
    return module
