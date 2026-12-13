"""Compare the stock magnetic singularity with only SqueezeFlingUpdate removed.

The SDK declares a radius of 200 and an infantry kill filter. Predict that
the stock lane moves a living target or kills its infantry, with the removed
lane and the outside tanks staying put. Use later scripted damage on the
outside tanks to verify that the health bit reports a real hit.
The distance scene gives both inner slots identical tanks at 170 and 240
units to test the SDK's declared 200-unit range independently of unit type.
The iron-curtain scene puts identical tanks at the same distance and tests
whether the declared UNDER_IRON_CURTAIN exclusion leaves the protected tank in place.
12-04 distance: stock mask 1123 at f487, 1059 at f492–506, 1187 at
f511–598, and 163 after expiry; the removed lane stayed at its start.
"""
from modkit import benchscript as s8
from maps import probe_range
from modkit.parts import Mission, Script, Test, Unit, square, status


STOCK = 'MagneticSingularityEffect'
OFF = 'CNXSqueezeOff'
MODULE = 'ModuleTag_SqueezeFlingUpdate'
SITE = 'legs goal'
LANES = (('Stock', STOCK, -400), ('Removed', OFF, 400))
TANK = 'SovietAntiVehicleVehicleTech3'
SCENES = {
    # Build: mod prefix, two targets (role, template, x, y), first target's status, stock mask after the pull.
    'engine_squeezefling': ('CampSqueeze', ('foot', 'SovietAntiInfantryInfantry', -100, 100),
                            ('tank', TANK, 100, 100), None, 1202),
    'engine_squeezedist': ('CampSqDist', ('far', TANK, -240, 0), ('near', TANK, 170, 0), None, 1187),
    'engine_squeezeiron': ('CampSqIron', ('protected', TANK, -170, 0), ('plain', TANK, 170, 0),
                           'UNDER_IRON_CURTAIN', 3235),
}
OUTER = ('outer', TANK, 0, 255)
SPAWN_FRAME = 450


def mission(scene):
    mod, first, second, _, _ = SCENES[scene]
    off = f'''<AssetDeclaration xmlns="uri:ea.com:eala:asset"
                     xmlns:xai="uri:ea.com:eala:asset:instance">
      <Includes><Include type="instance" source="DATA:Soviet/Props/{STOCK}.xml"/></Includes>
      <GameObject id="{OFF}" inheritFrom="{STOCK}">
        <Behaviors><SqueezeFlingUpdate id="{MODULE}" xai:joinAction="Remove"/></Behaviors>
      </GameObject>
    </AssetDeclaration>'''
    m = Mission(name=mod, map=probe_range, units=[Unit(OFF, off)])
    m.ext = True
    m.spawns.update((STOCK, OFF))
    for lane, _, offset in LANES:
        for role, template, dx, dy in (first, second, OUTER):
            m.put(template, SITE, offset + dx, dy, side='s1', name=f'{lane} {role}')
    return m


def check(m, scene):
    _, first, second, first_status, stock_mask = SCENES[scene]
    t = Test()
    x, y = m.site(SITE)
    p1, s1 = m.player('p1'), m.player('s1')
    status_bit = 2048 if first_status else 0
    t.scripts.append(Script('Test - make targets quiet enemies', [], [
        ('MAP_REVEAL_ALL_PERM', p1),
        ('PLAYER_RELATES_PLAYER', p1, s1, (0, 0., 'Enemy')),
        ('PLAYER_RELATES_PLAYER', s1, p1, (0, 0., 'Enemy')),
        *[('UNIT_CHANGE_OBJECT_STATUS', f'{lane} {role}', status('NO_ATTACK'), 1)
          for lane, _, _ in LANES for role, _, _, _ in (first, second, OUTER)],
        *[('UNIT_CHANGE_OBJECT_STATUS', f'{lane} {first[0]}', status(first_status), 1)
          for lane, _, _ in LANES if first_status],
    ]))
    spawn, outside = [], []
    for i, (lane, template, offset) in enumerate(LANES):
        effect = f'{lane} effect'
        t.waypoints[effect] = x + offset, y
        t.areas[effect] = square(x + offset, y, 76)
        spawn.append(('CREATE_NAMED_ON_TEAM_AT_WAYPOINT', effect, template, m.team('p1'), effect))
        # Five bits per watched target: alive, at start, at centre, airborne, below full HP.
        bits = [(1024, ('NAMED_NOT_DESTROYED', effect))]
        if first_status:
            bits.append((status_bit, ('UNIT_HAS_OBJECT_STATUS', f'{lane} {first[0]}', status(first_status))))
        for j, (role, _, dx, dy) in enumerate((first, second)):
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
    # The status comparison needs a settled sample, independent of the pull's transit time.
    stock_op = 'ever==' if first_status else '=='
    t.expect = [('Stock', 34, stock_op, stock_mask, 38), ('Removed', 34, '==', 1123 + status_bit, 38),
                ('Outer', 34, '==', 27, 38), ('Outer', 42, '==', 63, 44)]
    s8.watch(t, 46, every=.25)
    t.bench.insert(0, ('bench_camera', dict(x=x, y=y + 75, look=False)))
    return t


MISSION = {scene: (lambda scene=scene: mission(scene)) for scene in SCENES}
CHECKS = {scene: {'pair': (lambda m, scene=scene: check(m, scene))} for scene in SCENES}
