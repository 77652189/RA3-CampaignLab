"""Compare one retail Mirage shot with a shot from a modified scatter node.

The node's WeaponScatterEffectUpdate and cannon are identical in both lanes.
Prediction from the XML: splash HP agrees, but a scatter beam on the modified
node outlasts the retail beam (a, 3 s vs 0.5 s), or disappears when the module
is removed (b). Count nodes to distinguish a visual timeout from object removal.
"""
import re
from pathlib import Path

import labpaths
from maps import probe_range
from parts import Mission, Script, Test, Unit, counted, kindof, square


MIRAGE = 'AlliedAntiVehicleVehicleTech3'
CANNON = MIRAGE + 'PrismCannon'
BASE = MIRAGE + 'CannonNodeBase'
NODE = MIRAGE + 'CannonNodeRegular'
OCL = 'OCL_' + NODE
TARGET = 'JapanAntiVehicleVehicleTech1'


def clone(remove):
    custom = 'CNV_ModScatter' if remove else 'CNV_LongScatter'
    sage = Path(labpaths.SDK3) / 'SageXML'
    xml = (sage / 'Allied/Units' / (MIRAGE + '.xml')).read_text(encoding='utf-8')
    xml = xml.replace(f'"{MIRAGE}"', f'"{custom}"').replace(f'"{CANNON}"', f'"{custom}Weapon"')
    source = (sage / 'Allied/Props' / (MIRAGE + 'CannonNode.xml')).read_text(encoding='utf-8')
    base, node = (re.search(rf'<GameObject\s+id="{key}".*?</GameObject>', source, re.S).group()
                  for key in (BASE, NODE))
    base = base.replace(BASE, custom + 'Base')
    if remove:
        base, edits = re.subn(r'\s*<LaserScatterUpdate\b[^>]*/>', '', base)
        assert edits == 1
    else:
        assert base.count('LaserLifetime="0.5s"') == 1
        base = base.replace('LaserLifetime="0.5s"', 'LaserLifetime="3s"')
    node = node.replace(BASE, custom + 'Base').replace(NODE, custom + 'Node')
    source = (sage / 'GlobalData/Weapon.xml').read_text(encoding='utf-8')
    weapon = re.search(rf'<WeaponTemplate\s+id="{CANNON}".*?</WeaponTemplate>', source, re.S).group()
    weapon = weapon.replace(CANNON, custom + 'Weapon').replace(OCL, custom + 'OCL')
    source = (sage / 'GlobalData/ObjectCreationLists.xml').read_text(encoding='utf-8')
    ocl = re.search(rf'<ObjectCreationList\s+id="{OCL}".*?</ObjectCreationList>', source, re.S).group()
    ocl = ocl.replace(OCL, custom + 'OCL').replace(NODE, custom + 'Node')
    xml = xml.replace('</AssetDeclaration>', '\n'.join((base, node, weapon, ocl, '</AssetDeclaration>')))
    return Unit(custom, xml, link=[f'WeaponTemplate:{custom}Weapon', f'ObjectCreationList:{custom}OCL',
                                   f'GameObject:{custom}Node'])


def mission():
    return Mission(name='CampLaserScat', map=probe_range, units=[], facts={})


def check(m, remove=False):
    m.ext = True
    modified = clone(remove)
    m.units.append(modified)
    t = Test()
    p1 = m.player('p1')
    x, y = m.site('base gun')
    t.waypoints['Scatter view'] = x, y + 85
    setup = [('MAP_REVEAL_ALL_PERM', p1), ('MOVE_CAMERA_TO', 'Scatter view', 0.5, 0.0, 1.0, 1.0),
             ('SET_MILLISECOND_TIMER', 'Scatter fire', 5.0), ('SET_MILLISECOND_TIMER', 'Scatter cease', 6.5)]
    fire, cease = [], []
    variant = 'off' if remove else 'long'
    for lane, dx, attacker, node in (('retail', -155, MIRAGE, NODE),
                                     (variant, 155, modified.id, modified.id + 'Node')):
        gun, aim, splash = (f'UNIT - Scatter {lane} {role}' for role in ('gun', 'aim', 'splash'))
        for key, name, dy, side in ((attacker, gun, 0, 'p1'), (TARGET, aim, 90, 's1'),
                                    (TARGET, splash, 165, 's1')):
            m.put(key, 'base gun', dx, dy, side=side, role=name, name=name)
            setup.append(('UNIT_CHANGE_OBJECT_STATUS', name, 'NO_ATTACK', 1))
        fire += [('UNIT_CHANGE_OBJECT_STATUS', gun, 'NO_ATTACK', 0), ('NAMED_ATTACK_NAMED', gun, aim)]
        cease.append(('UNIT_CHANGE_OBJECT_STATUS', gun, 'NO_ATTACK', 1))
        counter = 'Scatter ' + lane
        m.spawns.add(node)
        t.areas[counter] = square(x + dx, y + 125, 95)
        counted(counter, lane + ' nodes', t, kind=kindof('INERT'), area=counter, player=p1, most=8)
        counted(counter + ' HP', lane + ' splash HP', t, health=splash)
    t.scripts[:0] = [Script('Test - scatter setup', [], setup),
                    Script('Test - scatter fire', [('TIMER_EXPIRED', 'Scatter fire')], fire),
                    Script('Test - scatter cease', [('TIMER_EXPIRED', 'Scatter cease')], cease)]
    t.expect = [(lane + ' splash HP', 0, 'ever<=', 99, 11) for lane in ('retail', variant)]
    t.bench = [('bench_watch', dict(seconds=11, every=.25, sheet=False, lines=len(t.counters)))]
    return t


MISSION = {'engine_laserscatter': mission}
CHECKS = {'engine_laserscatter': {'a': check, 'b': lambda m: check(m, remove=True)}}
