"""Compare the stock magnetic singularity with only SqueezeFlingUpdate removed.

The SDK declares a radius of 200 and an infantry kill filter. Predict that
the stock lane moves a living target or kills its infantry, with the removed
lane and the outside tanks staying put. Use later scripted damage on the
outside tanks to verify that the health bit reports a real hit.
"""
from checks import engine_scripts8 as s8
from maps import probe_range
from parts import Mission, Script, Test, Unit, square, status


STOCK = 'MagneticSingularityEffect'
OFF = 'CNXSqueezeOff'
MODULE = 'ModuleTag_SqueezeFlingUpdate'
SITE = 'legs goal'
LANES = (('Stock', STOCK, -400), ('Removed', OFF, 400))
TANK = 'SovietAntiVehicleVehicleTech3'
TARGETS = (('foot', 'SovietAntiInfantryInfantry', -100, 100),
           ('tank', TANK, 100, 100), ('outer', TANK, 0, 255))
SPAWN_FRAME = 450


def mission():
    off = f'''<AssetDeclaration xmlns="uri:ea.com:eala:asset"
                     xmlns:xai="uri:ea.com:eala:asset:instance">
      <Includes><Include type="instance" source="DATA:Soviet/Props/{STOCK}.xml"/></Includes>
      <GameObject id="{OFF}" inheritFrom="{STOCK}">
        <Behaviors><SqueezeFlingUpdate id="{MODULE}" xai:joinAction="Remove"/></Behaviors>
      </GameObject>
    </AssetDeclaration>'''
    m = Mission(name='CampSqueeze', map=probe_range, units=[Unit(OFF, off)])
    m.ext = True
    m.spawns.update((STOCK, OFF))
    for lane, _, offset in LANES:
        for role, template, dx, dy in TARGETS:
            m.put(template, SITE, offset + dx, dy, side='s1', name=f'{lane} {role}')
    return m


def check(m):
    t = Test()
    x, y = m.site(SITE)
    p1, s1 = m.player('p1'), m.player('s1')
    t.scripts.append(Script('Test - make targets quiet enemies', [], [
        ('MAP_REVEAL_ALL_PERM', p1),
        ('PLAYER_RELATES_PLAYER', p1, s1, (0, 0., 'Enemy')),
        ('PLAYER_RELATES_PLAYER', s1, p1, (0, 0., 'Enemy')),
        *[('UNIT_CHANGE_OBJECT_STATUS', f'{lane} {role}', status('NO_ATTACK'), 1)
          for lane, _, _ in LANES for role, _, _, _ in TARGETS],
    ]))
    spawn, outside = [], []
    for i, (lane, template, offset) in enumerate(LANES):
        effect = f'{lane} effect'
        t.waypoints[effect] = x + offset, y
        t.areas[effect] = square(x + offset, y, 76)
        spawn.append(('CREATE_NAMED_ON_TEAM_AT_WAYPOINT', effect, template, m.team('p1'), effect))
        # Five bits per inner target: alive, at start, at centre, airborne, below full HP.
        bits = [(1024, ('NAMED_NOT_DESTROYED', effect))]
        for j, (role, _, dx, dy) in enumerate(TARGETS[:2]):
            name = f'{lane} {role}'
            t.areas[name] = square(x + offset + dx, y + dy, 32)
            conditions = [('NAMED_NOT_DESTROYED', name), ('NAMED_INSIDE_AREA', name, name),
                          ('NAMED_INSIDE_AREA', name, effect),
                          ('UNIT_HAS_OBJECT_STATUS', name, status('AIRBORNE_TARGET')),
                          ('UNIT_HEALTH', name, 0, 100)]
            bits.extend((1 << (5 * j + k), cond) for k, cond in enumerate(conditions))
        s8.total(t, lane, lane, bits)
        name = f'{lane} outer'
        t.areas[name] = square(x + offset, y + 255, 32)
        outside.extend([(1 << (3 * i), ('NAMED_NOT_DESTROYED', name)),
                        (2 << (3 * i), ('NAMED_INSIDE_AREA', name, name)),
                        (4 << (3 * i), ('UNIT_HEALTH', name, 0, 100))])
    s8.total(t, 'Outer', 'Outer', outside)
    s8.frames(t, 'Frame', 'Frame', [])
    t.scripts.extend([
        Script('Test - spawn singularity pair', [('COUNTER', 'Frame', 2, SPAWN_FRAME)], spawn),
        Script('Test - verify health indicator', [('COUNTER', 'Frame', 2, SPAWN_FRAME + 160)],
               [('NAMED_DAMAGE', f'{lane} outer', 100) for lane, _, _ in LANES]),
    ])
    t.expect = [('Stock', 34, '==', 1202, 38), ('Removed', 34, '==', 1123, 38),
                ('Outer', 34, '==', 27, 38), ('Outer', 42, '==', 63, 44)]
    s8.watch(t, 46, every=.25)
    t.bench.insert(0, ('bench_camera', dict(x=x, y=y + 75, look=False)))
    return t


MISSION = {'engine_squeezefling': mission}
CHECKS = {'engine_squeezefling': {'pair': check}}
