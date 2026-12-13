"""Move one OCL-bound parasite along each lane, with only the trail module removed in one.

Predict both hosts are irradiated and reach their goals. Only the near target
beside the stock host's path should lose health. Later scripted hits test
whether both outside targets can report damage.
"""
from modkit import benchscript as s8
from checks.engine_attackassist import tower, _sub1
from maps import probe_range
from modkit.parts import Mission, Script, Test, Unit, square, status


STOCK = 'IrradiatedTargetDamageDealer'
OFF = 'CNXTrailOff'
SITE = 'legs goal'
LANES = (('Stock', STOCK, -400), ('Removed', OFF, 400))
HOST = 'AlliedAntiInfantryVehicle'
FOOT = 'SovietAntiInfantryInfantry'


def launcher(lane, payload):
    name = 'CNXTrail' + lane
    gun = tower(name)
    weapon, ocl = name + 'Weapon', name + 'OCL'
    assets = f'''
      <WeaponTemplate id="{weapon}" AttackRange="350" WeaponSpeed="999999"
          RadiusDamageAffects="ENEMIES" RequiredAntiMask="ANTI_GROUND ANTI_STRUCTURE ANTI_WATER ANTI_SUBMERGED"
          AcceptableAimDelta="180d" ClipSize="1" AutoReloadsClip="AUTO">
        <PreAttackDelay MinSeconds="1s" MaxSeconds="1s"/>
        <FiringDuration MinSeconds="1.5s" MaxSeconds="1.5s"/>
        <ClipReloadTime MinSeconds="60s" MaxSeconds="60s"/>
        <Nuggets>
          <DamageNugget Damage="25" DamageType="MAGIC" DeathType="NORMAL"/>
          <WeaponOCLNugget WeaponOCL="{ocl}" TargetAsPrimaryObject="true"/>
        </Nuggets>
      </WeaponTemplate>
      <ObjectCreationList id="{ocl}">
        <CreateObject Options="ATTACH_TO_SOURCE"><CreateObject>{payload}</CreateObject></CreateObject>
      </ObjectCreationList>'''
    gun.xml = _sub1(gun.xml, 'Template="AlliedBaseDefenseAdvancedPrismCannon"', f'Template="{weapon}"')
    gun.xml = _sub1(gun.xml, '</AssetDeclaration>', assets + '</AssetDeclaration>')
    gun.link += [f'WeaponTemplate:{weapon}', f'ObjectCreationList:{ocl}']
    return gun


def mission():
    off = Unit(OFF, f'''<AssetDeclaration xmlns="uri:ea.com:eala:asset"
                      xmlns:xai="uri:ea.com:eala:asset:instance">
      <Includes><Include type="instance" source="DATA:Soviet/Props/{STOCK}.xml"/></Includes>
      <GameObject id="{OFF}" inheritFrom="{STOCK}">
        <Behaviors><LineSegmentDamageUpdate id="ModuleTag_LineSegmentDamageUpdate" xai:joinAction="Remove"/></Behaviors>
      </GameObject>
    </AssetDeclaration>''')
    m = Mission(name='CampTrail', map=probe_range, units=[off])
    m.ext = True
    m.spawns.update((STOCK, OFF))
    for lane, payload, offset in LANES:
        gun = launcher(lane, payload)
        m.units.append(gun)
        m.put('AlliedPowerPlant', SITE, offset + 120, -330, side='p1', name=f'{lane} power')
        m.put('CNXTrail' + lane, SITE, offset, -330, side='p1', name=f'{lane} gun')
        m.put(HOST, SITE, offset, -130, side='s1', name=f'{lane} host')
        m.put(FOOT, SITE, offset + 21, 25, side='s1', name=f'{lane} near')
        m.put(FOOT, SITE, offset + 90, 25, side='s1', name=f'{lane} outside')
    return m


def check(m):
    t = Test()
    x, y = m.site(SITE)
    p1, s1 = m.player('p1'), m.player('s1')
    setup = [('MAP_REVEAL_ALL_PERM', p1),
             ('PLAYER_SET_BASE_POWER', p1, 1000),
             ('PLAYER_RELATES_PLAYER', p1, s1, (0, 0., 'Enemy')),
             ('PLAYER_RELATES_PLAYER', s1, p1, (0, 0., 'Enemy'))]
    fire, move, verify = [], [], []
    for lane, _, offset in LANES:
        gun, host, near, outside = (f'{lane} {role}' for role in ('gun', 'host', 'near', 'outside'))
        setup.extend(('UNIT_CHANGE_OBJECT_STATUS', name, status('NO_ATTACK'), 1)
                     for name in (gun, host, near, outside))
        fire += [('UNIT_CHANGE_OBJECT_STATUS', gun, status('NO_ATTACK'), 0), ('NAMED_ATTACK_NAMED', gun, host)]
        t.waypoints[host] = x + offset, y + 145
        t.areas[host] = square(*t.waypoints[host], 38)
        crossing = f'{lane} crossing'
        t.areas[crossing] = square(x + offset, y + 25, 22)
        t.scripts.append(Script(f'Test - {crossing}', [('NAMED_INSIDE_AREA', host, crossing)],
                                [('SET_FLAG', crossing, 1)]))
        move += [('UNIT_CHANGE_OBJECT_STATUS', gun, status('NO_ATTACK'), 1), ('MOVE_NAMED_UNIT_TO', host, host)]
        verify.append(('NAMED_DAMAGE', outside, 20))
        s8.total(t, lane, lane, [
            (1, ('NAMED_NOT_DESTROYED', host)), (2, ('NAMED_NOT_DESTROYED', near)),
            (4, ('NAMED_NOT_DESTROYED', outside)), (8, ('UNIT_HAS_OBJECT_STATUS', host, status('IRRADIATED'))),
            (16, ('NAMED_INSIDE_AREA', host, host)), (32, ('UNIT_HEALTH', near, 0, 100)),
            (64, ('UNIT_HEALTH', outside, 0, 100)), (128, ('UNIT_HEALTH', host, 0, 100)),
            (256, ('FLAG', crossing, 1)),
        ])
    t.scripts.append(Script('Test - set up trail hosts', [], setup))
    s8.frames(t, 'Frame', 'Frame', [])
    for label, frame, actions in [('bind', 55, fire), ('cross', 180, move), ('verify outside', 455, verify)]:
        t.scripts.append(Script(f'Test - {label}', [('COUNTER', 'Frame', 2, frame)], actions))
    s8.watch(t, 40, every=.25)
    t.bench.insert(0, ('bench_camera', dict(x=x, y=y, look=False)))
    return t


MISSION = {'engine_linesegment': mission}
CHECKS = {'engine_linesegment': {'pair': check}}
