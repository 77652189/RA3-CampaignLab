"""X48: compare the SDK Harbinger's named weapon toggle with a no-press copy.

SampleMod declares GENERIC_TOGGLE_STATE on its second weapon mode. Predict
both live, only Pressed in that mode after the first press, then neither
after the second. The 1.12 SDK sample is the host measured here.
"""
import re
from pathlib import Path

import labpaths
from modkit import benchscript as s8
from maps import probe_air
from modkit.parts import Mission, Test, Unit, status

HOST = 'AlliedGunshipAircraft'
BUTTON = 'Command_ToggleAlliedGunshipAircraft'


def mission():
    sample = Path(labpaths.SDK3) / 'Mods' / 'SampleMod' / 'data'
    manifest = (sample / 'Mod.xml').read_text(encoding='utf-8-sig')
    sources = re.findall(r'source="(DATA:SampleMod/Data/[^"]+)"', manifest)
    host_file = f'{HOST}.xml'
    inline = (host_file, 'CommandData.xml')
    includes = '\n'.join(f'<Include type="all" source="{source}"/>'
                         for source in sources if source.rsplit('/', 1)[1] not in (*inline, 'AlliedBarracks.xml'))
    # Keep the host and its command visible to the simulator's existing XML readers.
    host, commands = ((sample / file).read_text(encoding='utf-8-sig') for file in inline)
    command_assets = commands.split('<Includes/>', 1)[1].rsplit('</AssetDeclaration>', 1)[0]
    xml = host.replace('</Includes>', includes + '\n</Includes>')
    xml = xml.replace('</AssetDeclaration>', command_assets + '</AssetDeclaration>')
    unit = Unit(HOST, xml, abilities={'toggle': BUTTON}, link=[f'LogicCommand:{BUTTON}'])
    m = Mission(name='CampGunshipX', map=probe_air, units=[unit])
    m.put(HOST, 'air sea S', 600, -150, name='Pressed')
    m.put(HOST, 'air sea S', 600, 150, name='Idle')
    m.waypoint('Pressed goal', 'X48 Pressed goal', 'air sea S', 1250, -150)
    m.waypoint('Idle goal', 'X48 Idle goal', 'air sea S', 1250, 150)
    return m


def a(m):
    t = Test()
    lanes = ((1, 'Pressed'), (2, 'Idle'))
    s8.at(t, 'gunship move', 1, [('MOVE_NAMED_UNIT_TO', name, m.mark(f'{name} goal')) for _, name in lanes])
    for key, secs in (('gunship on', 4), ('gunship off', 10)):
        s8.at(t, key, secs, [('NAMED_USE_COMMANDBUTTON_ABILITY', 'Pressed', BUTTON)])
    s8.total(t, 'CNV_GunshipLive', '活', [(bit, ('NAMED_NOT_DESTROYED', name)) for bit, name in lanes])
    mode = status('GENERIC_TOGGLE_STATE')
    s8.total(t, 'CNV_GunshipMode', '模式', [(bit, ('UNIT_HAS_OBJECT_STATUS', name, mode)) for bit, name in lanes])
    air = status('AIRBORNE_TARGET')
    s8.total(t, 'CNV_GunshipAir', '空', [(bit, ('UNIT_HAS_OBJECT_STATUS', name, air)) for bit, name in lanes])
    t.expect += [('活', 2, '==', 3, 14), ('模式', 2, '==', 0, 3),
                 ('模式', 6, '==', 1, 9), ('模式', 12, '==', 0, 14)]
    s8.watch(t, 15)
    return t


MISSION = {'engine_gunship_x': mission}
CHECKS = {'engine_gunship_x': {'a': a}}
