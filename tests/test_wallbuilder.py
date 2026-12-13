"""WallBuilder configuration census."""
import importlib.util
from pathlib import Path


def _load(name):
    cnv = Path(__file__).resolve().parents[1] / 'lab' / 'core'
    spec = importlib.util.spec_from_file_location(name, cnv / (name.replace('.', '/') + '.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_wallbuilder_configuration_and_no_module_control():
    rm = _load('audit.retailmodules')
    # Inventory sets up the CNV import paths used by the mission's dependencies.
    _load('audit.inventory')
    wall = _load('missions.wallbuilder_bench').wall

    state = rm._load()
    carriers = {name for name, _, _ in state['objs'].values()
                if any(t == 'WallBuilderBehavior' for _, t, _ in rm.effective_modules(name))}
    assert carriers == {side + 'Wall' + suffix for side in ('Allied', 'Japan', 'Soviet')
                        for suffix in ('Piece', 'SegmentPiece')}
    c = rm.module_census()['Behaviors', 'WallBuilderBehavior']
    assert (c['campaign'], c['templates']) == (6, 6)
    assert not any(t == 'WallBuilderBehavior' for _, t, _ in rm.effective_modules('BaseWallPiece'))
    for side in ('Allied', 'Japan', 'Soviet'):
        for suffix in ('Piece', 'SegmentPiece'):
            root = rm._parse(str(Path(rm.SAGEXML) / side / 'Structures' / (side + 'Wall' + suffix + '.xml')))
            obj = next(n for n in root if rm._tag(n) == 'GameObject')
            mod = next(n for n in obj.iter() if rm._tag(n) == 'WallBuilderBehavior')
            if suffix == 'Piece':
                assert obj.get('inheritFrom') == 'BaseWallPiece'
                assert mod.attrib == {'id': 'ModuleTag_WallBuilder', 'MaxNumSegments': '10'}
                filt = list(mod)[0]
                assert rm._tag(filt) == 'ConnectingObjectFilter' and filt.attrib == {'Rule': 'NONE'}
                assert [n.text for n in filt] == [side + 'WallPiece', side + 'WallSegmentPiece']
            else:
                assert obj.get('inheritFrom') == side + 'WallPiece'
                assert mod.attrib == {'id': 'ModuleTag_WallBuilder', 'StartInSecondaryModel': 'true'}
                assert list(mod) == []
    # Same source, parent and everything else: only the module differs.
    import re
    strip = lambda u: re.sub(r'<WallBuilderBehavior\b.*?</WallBuilderBehavior>', '',
                             u.xml.replace(u.id, 'CONTROL'), flags=re.S)
    assert strip(wall('hub')) == strip(wall('segment')) == strip(wall('none'))
    # Complete module-specific schema surface; defaults are data, not measured rules.
    import xml.etree.ElementTree as ET
    schema = ET.parse(str(Path(rm.labpaths.SDK3) / 'Schemas/xsd/Modules/WallBuilderBehavior.xsd'))
    ns = {'xs': 'http://www.w3.org/2001/XMLSchema'}
    ext = schema.find('.//xs:extension', ns)
    assert ext.get('base') == 'BehaviorModuleData'
    assert {n.get('name'): n.get('default') for n in ext.findall('xs:attribute', ns)} == {
        'MaxNumSegments': '5', 'SecondaryModelConditions': 'WALL_SEGMENT',
        'SecondaryObjectStatus': 'WALL_SEGMENT', 'StartInSecondaryModel': 'false'}
    assert [(n.get('name'), n.get('type')) for n in ext.findall('.//xs:element', ns)] == [
        ('ConnectingObjectFilter', 'ObjectFilter')]
