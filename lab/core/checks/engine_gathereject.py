"""Compare the vacuum effect with and without GatherEjectUpdate.

The stock lane pulls its named infantry and tank to the centre. The second
lane tests whether they move when only the gather module is removed.
"""
from modkit import benchscript as s8
from maps import probe_range
from modkit.parts import Mission, Script, Test, Unit, square, status


STOCK = 'VacuumBombEffect'
OFF = 'CNXVacuumOff'
SITE = 'legs goal'
LANES = (('Stock', STOCK, -400), ('Removed', OFF, 400))
FOOT = 'SovietAntiInfantryInfantry'
TANK = 'SovietAntiVehicleVehicleTech3'
TARGETS = (('foot', FOOT, -100, 100), ('tank', TANK, 100, 100),
           ('outer', TANK, 0, 255))
SPAWN_FRAME = 450


def mission():
    off = Unit(OFF, f'''<AssetDeclaration xmlns="uri:ea.com:eala:asset"
                      xmlns:xai="uri:ea.com:eala:asset:instance">
      <Includes><Include type="instance" source="DATA:Soviet/Props/VacuumBombEffect.xml"/></Includes>
      <GameObject id="{OFF}" inheritFrom="{STOCK}">
        <Behaviors><GatherEjectUpdate id="GatherEjectUpdate" xai:joinAction="Remove"/></Behaviors>
      </GameObject>
    </AssetDeclaration>''')
    m = Mission(name='CampVacuum', map=probe_range, units=[off])
    m.ext = True
    m.spawns.update((STOCK, OFF))
    for lane, _, offset in LANES:
        for role, template, dx, dy in TARGETS:
            m.put(template, SITE, offset + dx, dy, name=f'{lane} {role}')
    return m


def check(m):
    t = Test()
    x, y = m.site(SITE)
    t.scripts.append(Script('Test - reveal vacuum lanes', [], [('MAP_REVEAL_ALL_PERM', m.player('p1'))]))
    spawn, cleanup, outer = [], [], []
    for i, (lane, template, offset) in enumerate(LANES):
        effect = f'{lane} effect'
        t.waypoints[effect] = x + offset, y
        t.areas[effect] = square(x + offset, y, 76)
        spawn.append(('CREATE_NAMED_ON_TEAM_AT_WAYPOINT', effect, template, m.team('p1'), effect))
        cleanup.append(('NAMED_DELETE', effect))
        # Five bits per target: alive, at start, at centre, airborne, below full HP.
        bits = [(1024, ('NAMED_NOT_DESTROYED', effect))]
        for j, (role, _, dx, dy) in enumerate(TARGETS[:2]):
            name = f'{lane} {role}'
            t.areas[name] = square(x + offset + dx, y + dy, 32)
            conditions = [('NAMED_NOT_DESTROYED', name), ('NAMED_INSIDE_AREA', name, name),
                          ('NAMED_INSIDE_AREA', name, effect),
                          ('UNIT_HAS_OBJECT_STATUS', name, status('AIRBORNE_TARGET')),
                          ('UNIT_HEALTH', name, 0, 100)]
            bits += [(1 << (5 * j + k), cond) for k, cond in enumerate(conditions)]
            bits.append((2048 << j, ('UNIT_HAS_MODELCONDITION', name, 'SUCKED_UP_HIGH')))
        s8.total(t, lane, lane, bits)
        name = f'{lane} outer'
        t.areas[name] = square(x + offset, y + 255, 32)
        outer.extend([(1 << (3 * i), ('NAMED_NOT_DESTROYED', name)),
                      (2 << (3 * i), ('NAMED_INSIDE_AREA', name, name)),
                      (4 << (3 * i), ('UNIT_HEALTH', name, 0, 100))])
    s8.total(t, 'Outer', 'Outer', outer)
    s8.frames(t, 'Frame', 'Frame', [])
    t.scripts += [Script('Test - spawn vacuum pair', [('COUNTER', 'Frame', 2, SPAWN_FRAME)], spawn),
                  Script('Test - cap both effect lifetimes', [('COUNTER', 'Frame', 2, SPAWN_FRAME + 124)], cleanup)]
    t.expect = [('Stock', 31, '==', 1189, 34), ('Removed', 31, '==', 1123, 34),
                ('Outer', 31, '==', 27, 34)]
    s8.watch(t, 38, every=.25)
    t.bench.insert(0, ('bench_camera', dict(x=x, y=y + 75, look=False)))
    return t


MISSION = {'engine_gathereject': mission}
CHECKS = {'engine_gathereject': {'late': check}}
