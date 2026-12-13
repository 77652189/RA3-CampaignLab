"""Drop one balloon per lane from the stock 350-unit launch height.

Predict both lanes spawn a balloon, then only the stock balloon disappears
and damages its target. The roof should make the stock balloon die earlier.
"""
import re
from pathlib import Path

import labpaths
from checks import engine_bombardarea as bombard
from modkit import benchscript as s8
from maps import probe_range
from modkit.parts import Mission, Script, Test, Unit, counted, square


OFF = 'CNXHeightOff'
PROJECTILE = 'Japan/Props/JapanBalloonBombProjectile.xml'
SCENES = {
    'engine_heightdie': ('CampHeightFlat', bombard.TARGET),
    'engine_heightdie_roof': ('CampHeightRoof', 'SovietPowerPlant'),
}


def asset(xml, tag, name):
    return re.search(rf'<{tag}\s+id="{name}".*?</{tag}>', xml, re.S).group()


def mission(scene):
    sage = Path(labpaths.SDK3) / 'SageXML'
    source = (sage / PROJECTILE).read_text(encoding='ascii')
    balloon = asset(source, 'GameObject', bombard.BALLOON).replace(f'"{bombard.BALLOON}"', f'"{OFF}"', 1)
    balloon, edits = re.subn(r'\s*<HeightDieUpdate\b[^>]*/>', '', balloon)
    assert edits == 1
    units = [Unit(OFF, source[:source.index('<GameObject')] + balloon + '\n</AssetDeclaration>')]
    source = (sage / 'Japan/Props/BalloonBombEffect.xml').read_text(encoding='ascii')
    base = asset(source, 'GameObject', 'BaseBalloonBombEffect')
    base = re.sub(r'(<TimeDelayRange\s+Low=")[^"]+("\s+High=")[^"]+', r'\g<1>1s\g<2>1s', base)
    base = base.replace('MaxShots="6"', 'MaxShots="1"').replace('High="50"', 'High="0"')
    weapon_id = 'JapanBalloonBombDropWeapon'
    ocl_id = 'OCL_JapanBalloonBomb'
    weapon = asset((sage / 'GlobalData/Weapon.xml').read_text(encoding='utf-8'), 'WeaponTemplate', weapon_id)
    ocl = asset((sage / 'GlobalData/ObjectCreationLists.xml').read_text(encoding='utf-8'), 'ObjectCreationList', ocl_id)
    m = Mission(name=SCENES[scene][0], map=probe_range, units=units,
                ext=True, ext_logs=('units0to375',))
    for lane, payload in (('stock', bombard.BALLOON), ('off', OFF)):
        beacon = 'CNXHeightDrop' + lane
        drop = base.replace('BaseBalloonBombEffect', beacon).replace(weapon_id, beacon + 'Weapon')
        shot = weapon.replace(weapon_id, beacon + 'Weapon').replace(ocl_id, beacon + 'OCL')
        spawn = ocl.replace(ocl_id, beacon + 'OCL').replace(f'>{bombard.BALLOON}<', f'>{payload}<')
        xml = source[:source.index('<GameObject')] + '\n'.join((drop, shot, spawn, '</AssetDeclaration>'))
        units.append(Unit(beacon, xml, link=[f'WeaponTemplate:{beacon}Weapon', f'ObjectCreationList:{beacon}OCL']))
        m.spawns.update((beacon, payload))
    return m


def check(m, scene):
    t = Test()
    _, target_template = SCENES[scene]
    setup = [('MAP_REVEAL_ALL_PERM', m.player('p1'))]
    drops = []
    for lane, site, template in (('stock', 'base gun', bombard.BALLOON), ('off', 'high gun', OFF)):
        x, y = m.site(site)
        target = lane + ' target'
        m.put(target_template, site, side='s1', name=target)
        setup.append(('UNIT_CHANGE_OBJECT_STATUS', target, 'NO_ATTACK', 1))
        t.waypoints[lane] = x, y
        t.areas[lane] = square(x, y, 100)
        drops.append(('CREATE_NAMED_ON_TEAM_AT_WAYPOINT', lane + ' beacon', 'CNXHeightDrop' + lane,
                      m.team('p1'), lane))
        counted(lane, lane + ' balloon', t, template=template, area=lane, most=2)
        counted(target, lane + ' HP', t, health=target)
    t.scripts.insert(0, Script('Test - height drop setup', [], setup))
    s8.at(t, 'height drops', 3.0, drops)
    t.expect = [('stock balloon', 3, 'ever>=', 1, 16), ('off balloon', 3, 'ever>=', 1, 16),
                ('stock balloon', 16, '==', 0, 24), ('off balloon', 16, '==', 1, 24),
                ('stock HP', 16, 'ever<=', 99, 24), ('off HP', 3, '==', 100, 24)]
    s8.watch(t, 29, every=.25)
    return t


MISSION = {scene: (lambda scene=scene: mission(scene)) for scene in SCENES}
CHECKS = {scene: {'a': (lambda m, scene=scene: check(m, scene))} for scene in SCENES}
