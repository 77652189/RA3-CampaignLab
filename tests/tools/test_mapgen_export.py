from dataclasses import replace
import json
from pathlib import Path
from runpy import run_path
from struct import unpack_from
from types import SimpleNamespace
from xml.etree import ElementTree as ET

import numpy as np
import pytest

from experimental.mapgen import build as builder, paint
from experimental.mapgen.build import MapBuild
from experimental.mapgen.buildings import Building, Foundation, Layout
from experimental.mapgen.campaign_writer import MapFile, labpaths, mapterrain
from experimental.mapgen.design import Design
from experimental.mapgen.export import CampaignMap, _interface, write_module
from experimental.mapgen.roads import Placement
from experimental.mapgen.terrain import DesignFrame, TerrainPlan, expand
from test_mapgen_terrain import _container


def test_exported_mission_interface(tmp_path):
    from experimental.cnv import build as cnv
    from model import Script

    data = {
        'version': 2,
        'borders': {
            'rim': {'line': [[0, 0], [4000, 0], [4000, 4000], [0, 4000], [0, 0]]},
            'divide': {'line': [[1800, 0], [1800, 4000]]},
        },
        'blocks': {
            'west': {'at': [900, 2000], 'height': 3, 'use': 'park'},
            'east': {'at': [2700, 2000], 'height': 3, 'use': 'park'},
        },
        'points': {
            'spawn': {'block': 'west', 'at': [1200, 1800]},
            'lookout': {'block': 'east', 'at': [2700, 2200], 'use': 'watch the road'},
        },
        'states': {'eastOnly': {'playable': ['east']}, 'reopened': {}},
        'mission': {
            'starts': {'Player_1_Start': 'spawn'},
            'paths': {'patrol': ['spawn', 'lookout']},
            'regions': {'watchZone': {'point': 'lookout', 'radius': 40}},
        },
    }

    def generate(data):
        frame = DesignFrame(np.empty((500, 500), dtype=bool), (0, 0, 400, 400))
        built = MapBuild(TerrainPlan(), SimpleNamespace(pieces=()), None, Layout(()), Design(data), frame, (),
                         fixed=(Placement('OilDerrick', 1500, 2000, 0., side='neutral'),))
        return _interface(built, 0)

    path = tmp_path / 'generated.py'
    interface = generate(data)
    write_module(path, interface)
    source = path.with_suffix('.json').read_bytes()
    reordered = dict(reversed(tuple(data.items())))
    reordered['points'] = dict(reversed(tuple(data['points'].items())))
    reordered['states'] = dict(reversed(tuple(data['states'].items())))
    write_module(path, generate(reordered))
    assert path.with_suffix('.json').read_bytes() == source

    published = run_path(str(path))
    assert vars(published['MAP']) == vars(CampaignMap(path, **interface))
    assert published['SITES']['lookout'].at() == (2700, 2200)
    assert published['STARTS']['Player_1_Start'] == 'spawn'
    borders = list(published['BORDERS'].values())
    assert {name: borders[index] for name, index in published['STATE_BORDERS'].items()} == {
        'base': (0, 0, 4400, 4400),
        'eastOnly': (1400, 0, 4400, 4400),
        'reopened': (0, 0, 4400, 4400),
    }

    mission = published['mission']('GeneratedMap')
    mission.put('AlliedAntiInfantryInfantry', 'spawn', name='Scout')
    mission.scripts.append(Script('Patrol', [('NAMED_INSIDE_AREA', 'Scout', 'watchZone')],
                                  [('NAMED_FOLLOW_WAYPOINTS', 'Scout', 'patrol')]))
    contract = cnv.parts.contract
    assert contract(mission) == []
    mission.scripts.append(Script('Test - missing mark', [], [('MOVE_NAMED_UNIT_TO', 'Scout', 'missing')]))
    assert contract(mission) == ["Test - missing mark: MOVE_NAMED_UNIT_TO waypoint 'missing' not published"]


def test_export_registers_one_no_garrison_copy_for_layout_houses(monkeypatch):
    from model import Unit
    from units import unsellable

    sketch = Design({'version': 2, 'blocks': {'town': {'at': [150, 150], 'height': 3, 'use': 'park'}},
                     'borders': {'frame': {'line': [[0, 0], [300, 0], [300, 300], [0, 300], [0, 0]]}}})
    frame = DesignFrame(np.empty((40, 40), dtype=bool), (0, 0, 30, 30))
    house = Building('T_House', 120, 150, 0., '', False, (), (), Foundation(0, 0, 0), False, 'all')
    layout = Layout((('town', (house, replace(house, x=180))),))
    scenery = Placement('T_House', 180, 150, 0.)
    fixed = Placement('T_House', 120, 150, 0., name='fixed')
    built = MapBuild(TerrainPlan(), SimpleNamespace(pieces=()), None, layout, sketch, frame, (scenery,),
                     fixed=(fixed,), ungarrisoned=frozenset({'T_House'}))
    monkeypatch.setattr(unsellable, 'no_garrison', lambda template: Unit(f'CNV_NoGarrison_{template}', ''))

    native = CampaignMap('Generated.py', **_interface(built, 0))
    assert [(o.template, o.name) for o in native.OBJECTS] == [
        ('CNV_NoGarrison_T_House', ''), ('CNV_NoGarrison_T_House', ''), ('T_House', ''), ('T_House', 'fixed')]
    assert [u.id for u in native.mission('Generated').units] == ['CNV_NoGarrison_T_House']


def test_no_garrison_uses_retail_building_xml():
    from units.unsellable import no_garrison

    if not Path(labpaths.SDK3).is_dir():
        pytest.skip('Retail SDK missing')
    unit = no_garrison('SA_Store03')
    assert unit.id == 'CNV_NoGarrison_SA_Store03'
    assert 'xmlns:xai="uri:ea.com:eala:asset:instance"' in unit.xml.partition('<AssetDeclaration')[2].split('>')[0]
    obj = ET.fromstring(unit.xml).find('{*}GameObject')
    assert obj.get('id') == unit.id
    behaviors = obj.find('{*}Behaviors')
    removes = behaviors.findall('{*}ContestableGarrisonContain')
    assert removes == [behaviors[0]]
    assert removes[0].attrib == {'id': 'ModuleTag_Garrison', '{uri:ea.com:eala:asset:instance}joinAction': 'Remove'}
    shop = no_garrison('SA_OrganicDoughnutShoppe')  # its file also holds the retail tutorial twin
    assert [o.get('id') for o in ET.fromstring(shop.xml).findall('{*}GameObject')] == [shop.id]
    with pytest.raises(ValueError, match='TH_ShinzoHouse: declares ModuleTag_Garrison locally'):
        no_garrison('TH_ShinzoHouse')


def test_full_export_replaces_template_texture_table():
    size = (11, 11, 0)
    container = _container(*size)
    tiles = mapterrain.Tiles(container, size[0])
    tiles.blend(0, 0, 'Grass_Heidelberg01', (0, 1, 0, 0))
    tiles.store()

    plan = TerrainPlan(ground='Snow_Iceland03')
    ground = expand(plan, {}, *size)
    ground.textures[:, :5] = 'Snow_Solvang01'
    ground.rank = ('Snow_Iceland03', 'Snow_Solvang01')
    built = MapBuild(plan, ground, None, Layout(()), None, None, ())
    built.apply_terrain(container)
    game, editor, _ = built.outputs(container)

    for raw in (game, editor):
        tiles = mapterrain.Tiles(MapFile(raw), size[0])
        assert set(tiles.textures) == {'Snow_Iceland03', 'Snow_Solvang01'}
        assert (tiles.texture_at(4, 5), tiles.texture_at(5, 5)) == ('Snow_Solvang01', 'Snow_Iceland03')
        used_blends = set(tiles.arrays[1]) - {0}
        assert used_blends == set(range(1, len(tiles.descs) + 1))
        start, cells, _ = tiles.textures['Snow_Iceland03']
        assert used_blends and all(start <= unpack_from('<I', d)[0] // 4 < start + cells for d in tiles.descs)


def test_export_preserves_surveyed_ground_bridge_and_named_cast(tmp_path):
    from experimental.cnv import build as cnv
    from experimental.mapgen import roads, terrain
    import platmap

    data = {'version': 2, 'blocks': {'town': {'at': [1500, 1500], 'height': 3, 'use': 'park'}},
            'borders': {'frame': {'line': [[0, 0], [3000, 0], [3000, 2600], [0, 2600], [0, 0]]}},
            'points': {'start': {'block': 'town', 'at': [149.5, 160], 'radius': 25, 'build': 40},
                       'gate': {'block': 'town', 'at': [1500, 1500]}},
            'terrain_profile': {'base': 0, 'cliff': 1, 'shapes': [
                {'kind': 'rect', 'at': [0, 0, 3000, 900], 'tier': 1},
                {'kind': 'rect', 'at': [0, 1400, 3000, 2600], 'tier': 1}],
                'brushes': [{'op': 'flatten', 'r': 16, 's': 1000, 'height': 375, 'dabs': [400, 500]}]},
            'bridges': {'river_bridge': {'from': [600, 800], 'to': [600, 1500], 'template': 'HB_Bridge_02'}},
            'mission': {'aliases': {'road exit': 'gate'}, 'opening_view': 'gate',
                        'paths': {'Gate Road': ['start', 'road exit']},
                        'regions': {'gate': {'point': 'gate', 'radius': 90}},
                        'starts': {'Player_1_Start': 'start'}}}
    sketch = Design(data)
    size = (360, 320, 30)
    plan = terrain.from_design(sketch, TerrainPlan(), 'test')
    ground = terrain.apply_profile(expand(plan, {}, *size), sketch.terrain_profile, *size)
    frame = terrain.design_frame(sketch, ground, 0, size[2])
    roadbed = roads.corridors(sketch, ground, size[2], 'test', None)
    fixed = roads.Placement('MJ_Structure_02', 500, 500, .75, side='neutral', name='watch')
    built = MapBuild(plan, ground, roadbed, Layout(()), sketch, frame, (), fixed=(fixed,))
    path = tmp_path / 'survey.py'
    write_module(path, _interface(built, size[2]))
    native = run_path(str(path))

    heights, _ = platmap.heights(native['LAYOUT'], *size)
    assert np.array_equal(ground.raw, (heights * 16).round())
    assert heights[80, 70] == 375 and heights[140, 90] == 220
    assert native['BORDERS'] == {'whole': (0, 0, 3000, 2600)}
    assert [o.flags for o in native['OBJECTS'][:2]] == [16, 32]
    assert (native['STRONGPOINTS']['watch'].x, native['STRONGPOINTS']['watch'].angle) == (500, .75)
    start = native['SITES']['start']
    assert (start.at(), start.r, start.build) == ((149.5, 160), 25, 40)
    assert native['SITES']['road exit'].at() == (1500, 1500)
    mission = native['mission']('Survey')
    assert mission.links == [('start', 'road exit')]
    assert mission.areas['gate'][0] == (1410, 1410)
    assert mission.scripts[-1].do[0][:2] == ('MOVE_CAMERA_TO', 'gate')


def test_declared_ore_occupies_the_ground_that_the_module_writes(tmp_path, monkeypatch):
    from experimental.cnv import build as cnv

    monkeypatch.setattr(builder, 'CONTAINER', (111, 91, 5))
    monkeypatch.setattr(paint, 'ART', tmp_path)
    (tmp_path / 'tile').touch()
    data = {'version': 2,
            'borders': {'rim': {'line': [[0, 0], [1000, 0], [1000, 800], [0, 800], [0, 0]]}},
            'blocks': {'yard': {'at': [500, 400], 'height': 3, 'use': 'park'}},
            'points': {'pad': {'block': 'yard', 'at': [350, 350]}, 'clear': {'block': 'yard', 'at': [477, 477]}},
            'mission': {'ore': {'field': {'pad': 'pad', 'node': 'deposit', 'facing': 45}}},
            'relations': {'room': {'type': '放得下', 'point': 'clear', 'side': 40}}}
    shape = {'Type': 'BOX', 'MajorRadius': 30, 'MinorRadius': 30}
    catalogue = {'kits': {'Test_T': {'buildings': [], 'destructibles': [], 'props': [
        {'template': 'OreNode', 'geometry': {'shapes': [shape]}}]}},
        'blocking': {'orenode': {'cls': 'all'}},
        'texture_kits': {'Test': {'Grass': [
            {'id': 'Grass_Heidelberg01', 'Texture': 'tile', 'BumpTexture': 'tile'}]}}}
    source, library = tmp_path / 'design.json', tmp_path / 'library.json'
    source.write_text(json.dumps(data))
    library.write_text(json.dumps(catalogue))
    for level in ('sketch', 'layout', 'full'):
        built = builder.build(source, library, kit='Test_T', level=level)
        assert built.check_relations()['room'].status == 'fail'
    native = CampaignMap('Generated.py', **_interface(built, 5))
    ore, = native.OBJECTS
    assert (ore.template, ore.x, ore.y) == ('OreNode', 477.3, 477.3)
    assert native.SITES['deposit'].at() == (ore.x, ore.y)
    placed, = built.placements()
    assert (placed.template, placed.x, placed.y, placed.angle) == (ore.template, ore.x, ore.y, ore.angle)


def test_moodless_campaign_export_preserves_container_lighting(monkeypatch):
    from experimental.cnv import build as cnv
    from mapscript import Node
    import make_campnew18 as c18
    import mapxml
    import maplight
    import platmap

    m = _container(11, 11, 0)
    for name in maplight.ATMOSPHERE_CHUNKS:
        m.nodes.append(Node(name, 1, b'\x03' if name == 'GlobalLighting' else b'', []))
    m.nodes.append(Node('WorldInfo', 1, mapxml.encode_props(m, {'weather': (1, 0)}), []))
    theme = maplight.read_atmosphere(m)
    lighting = next(n for n in m.nodes if n.name == 'GlobalLighting')
    monkeypatch.setattr(platmap, 'blank', lambda m: setattr(lighting, 'head', b'\x01'))
    native = CampaignMap('Generated.py', {}, [], {}, {}, {}, {}, {}, {}, render=lambda m: {})
    native.terrain(m)
    assert maplight.read_atmosphere(m) == theme
    assert m.cnv_own_atlas and not c18.c7.OWN_ATLAS         # on the map (package.Build), not the pipeline's global
