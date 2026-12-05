"""WallBuilder initialization controls and player placement of retail Allied hubs."""
import os
import re

import labpaths
from maps import festival, probe_range
from parts import Mission, Unit


def wall(mode, secondary_status=None, numeric_start=False, secondary_model=None):
    name = 'CNVWall' + mode.title()
    if secondary_model:
        name += 'Model'
    with open(os.path.join(labpaths.SDK3, 'SageXML', 'Allied', 'Structures',
                           'AlliedWallPiece.xml'), encoding='utf-8-sig') as f:
        xml = f.read()
    xml = xml.replace('id="AlliedWallPiece"', f'id="{name}"', 1)
    pattern = r'<WallBuilderBehavior\b.*?</WallBuilderBehavior>'
    assert len(re.findall(pattern, xml, re.S)) == 1
    module = re.search(pattern, xml, re.S).group()
    if mode == 'none':
        replacement = ''
    else:
        starts_secondary = mode == 'segment'
        start_value = str(int(starts_secondary)) if numeric_start else str(starts_secondary).lower()
        attrs = f'MaxNumSegments="10" StartInSecondaryModel="{start_value}"'
        if secondary_status:
            attrs += f' SecondaryObjectStatus="{secondary_status}"'
        if secondary_model:
            attrs += f' SecondaryModelConditions="{secondary_model}"'
        replacement = module.replace('MaxNumSegments="10"', attrs)
    xml = re.sub(pattern, lambda _: replacement, xml, flags=re.S)
    return Unit(name, xml, what='WallBuilder initialization ' + mode)


def inherit_wall(name, parent, override=''):
    return Unit(name, f'''<AssetDeclaration xmlns="uri:ea.com:eala:asset">
    <Includes><Include type="instance" source="DATA:CNVUnits/Data/{parent}.xml"/></Includes>
    <GameObject id="{name}" inheritFrom="{parent}">{override}</GameObject>
</AssetDeclaration>''')


def mission(secondary_status=None, inherited=False, child_status=None, child_starts_secondary=None,
            grandchild=False, grandchild_starts_secondary=False, numeric_start=False):
    parent_mode = 'hub' if child_starts_secondary is True else 'segment'
    units = [wall(mode, secondary_status, numeric_start) for mode in ('hub', parent_mode, 'none')]
    name = 'CampWallAlt' if secondary_status else 'CampWallInit'
    if secondary_status == 'NO_ATTACK WALL_SEGMENT':
        name = 'CampWallFlags'
    if numeric_start:
        name = 'CampWallNum'
    roles = ('hub', 'segment', 'none')
    if inherited:
        parent = units[1].id
        child = 'CNVWallChild'
        attrs = ''
        if child_starts_secondary is not None:
            attrs = f'StartInSecondaryModel="{str(child_starts_secondary).lower()}"'
        elif child_status:
            attrs = f'SecondaryObjectStatus="{child_status}"'
        module = '<Behaviors><WallBuilderBehavior id="ModuleTag_WallBuilder" {}/></Behaviors>'
        override = module.format(attrs) if attrs else ''
        units[0] = inherit_wall(child, parent, override)
        if child_starts_secondary is None:
            name = 'CampWallInhr' if secondary_status == 'NO_ATTACK WALL_SEGMENT' else 'CampWallChild'
            roles = ('child', 'segment', 'none')
        else:
            name = 'CampWallStart' if child_starts_secondary else 'CampWallStop'
            roles = ('child', 'parent', 'none')
        if grandchild:
            override = module.format('StartInSecondaryModel="true"') if grandchild_starts_secondary else ''
            units[2] = inherit_wall('CNVWallGrandchild', child, override)
            name = 'CampWallAgain' if grandchild_starts_secondary else 'CampWallGrand'
            roles = ('child', 'parent', 'grandchild')
    m = Mission(name=name, map=festival, units=units, facts={})
    m.ext = secondary_status is not None
    for i, (role, unit) in enumerate(zip(roles, units)):
        dy = (i - 1) * 300
        m.put(unit.id, 'west field', 0, dy, role=role, name='UNIT - Wall ' + role)
        m.waypoint('spawn ' + role, 'Test Wall Spawn ' + role, 'west field', 300, dy)
    return m


def construction(enabled=True, max_segments=None, exclude_template=None):
    from checks.engine_modulebatch import native

    yard = native('AlliedConstructionYard', 'Structures', 'CNVWallYard')
    yard.xml = re.sub(r'="=([0-9.]+s)"', r'="\1"', yard.xml)
    yard.xml = yard.xml.replace('CommandSet="AlliedConstructionYardCommandSet"', 'CommandSet="CNVWallMenu"')
    yard.xml = yard.xml.replace('</AssetDeclaration>',
                               '<LogicCommandSet id="CNVWallMenu"><Cmd>Command_ConstructAlliedWall</Cmd>'
                               '</LogicCommandSet></AssetDeclaration>')
    yard.link.append('LogicCommandSet:CNVWallMenu')
    name = 'CampWallOn' if enabled else 'CampWallOff'
    if max_segments is not None:
        name = f'CampWallMax{max_segments}'
    if exclude_template:
        name = 'CampWallSeg' if exclude_template == 'AlliedWallSegmentPiece' else 'CampWallFilter'
    m = Mission(name=name, map=probe_range, units=[yard])
    m.put(yard.id, 'legs start', 0, -200, role='yard', name='UNIT - Wall yard')
    m.spawns.update(('AlliedWallPiece', 'AlliedWallSegmentPiece'))
    if not enabled or max_segments is not None:
        hub = native('AlliedWallPiece', 'Structures', 'AlliedWallPiece')
        pattern = r'<WallBuilderBehavior\b.*?</WallBuilderBehavior>' if not enabled else 'MaxNumSegments="10"'
        replacement = '' if not enabled else f'MaxNumSegments="{max_segments}"'
        hub.xml, count = re.subn(pattern, replacement, hub.xml, flags=re.S)
        assert count == 1
        if exclude_template:
            hub.xml, count = re.subn(rf'(?m)^[ \t]*<IncludeThing>{re.escape(exclude_template)}</IncludeThing>\r?\n',
                                     '', hub.xml)
            assert count == 1
        link = 'GameObject:AlliedWallPiece'
        m.assets.append(('CNVWallOff.xml' if not enabled else 'CNVWallMax.xml', hub.xml, link))
        m.replaces.append(link)
    m.ext = True
    return m


def model_start(custom_model='SPECIALPOWER1_READY', child_starts_secondary=None):
    controls = {
        'default': wall('segment'),
        'custom': wall('segment', secondary_model=custom_model),
        'disabled': wall('hub', secondary_model='SPECIALPOWER1_READY'),
    }
    name = 'CampWallModel' if custom_model == 'SPECIALPOWER1_READY' else 'CampWallModMix'
    if child_starts_secondary is not None:
        parent, child = ('disabled', 'custom') if child_starts_secondary else ('custom', 'disabled')
        name = 'CampWallInMod' if child_starts_secondary else 'CampWallOffMod'
        if child_starts_secondary:
            controls[parent] = wall('hub', secondary_model=custom_model)
        controls[child] = inherit_wall(
            'CNVWallModelChild', controls[parent].id,
            '<Behaviors><WallBuilderBehavior id="ModuleTag_WallBuilder" '
            f'StartInSecondaryModel="{str(child_starts_secondary).lower()}"/></Behaviors>')
    m = Mission(name=name, map=festival, units=list(controls.values()))
    m.ext = True
    for i, (role, unit) in enumerate(controls.items()):
        dy = (i - 1) * 300
        m.put(unit.id, 'west field', 0, dy, role=role, name='UNIT - Wall ' + role)
        m.waypoint('spawn ' + role, 'Test Wall Spawn ' + role, 'west field', 0, dy)
    return m


MISSION = {'engine_wallinit': mission, 'wallbuildon': construction,
           'wallinitmodel': model_start,
           'wallinitmix': lambda: model_start('WALL_SEGMENT SPECIALPOWER1_READY'),
           'wallinitimod': lambda: model_start('WALL_SEGMENT SPECIALPOWER1_READY', child_starts_secondary=True),
           'wallinitoffmod': lambda: model_start('WALL_SEGMENT SPECIALPOWER1_READY', child_starts_secondary=False),
           'wallinitnum': lambda: mission(numeric_start=True),
           'wallinitflags': lambda: mission(secondary_status='NO_ATTACK WALL_SEGMENT'),
           'wallinitalt': lambda: mission(secondary_status='NO_ATTACK'),
           'wallinitchild': lambda: mission(secondary_status='NO_ATTACK', inherited=True),
           'wallinitinherit': lambda: mission(secondary_status='NO_ATTACK WALL_SEGMENT', inherited=True),
           'wallinitover': lambda: mission(secondary_status='NO_ATTACK', inherited=True, child_status='WALL_SEGMENT'),
           'wallinitstart': lambda: mission(secondary_status='NO_ATTACK', inherited=True, child_starts_secondary=True),
           'wallinitstop': lambda: mission(secondary_status='NO_ATTACK', inherited=True, child_starts_secondary=False),
           'wallinitgrand': lambda: mission(secondary_status='NO_ATTACK', inherited=True,
                                            child_starts_secondary=False, grandchild=True),
           'wallinitagain': lambda: mission(secondary_status='NO_ATTACK', inherited=True,
                                            child_starts_secondary=False, grandchild=True,
                                            grandchild_starts_secondary=True),
           'wallbuildoff': lambda: construction(enabled=False),
           'wallmax10': lambda: construction(max_segments=10),
           'wallmax1': lambda: construction(max_segments=1),
           'wallmax2': lambda: construction(max_segments=2),
           'wallhubfilter': lambda: construction(max_segments=2, exclude_template='AlliedWallPiece'),
           'wallsegfilter': lambda: construction(max_segments=2, exclude_template='AlliedWallSegmentPiece'),
           'wallmax3': lambda: construction(max_segments=3)}
