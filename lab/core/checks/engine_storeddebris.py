"""Compare rank-one Orbital Refuse after Magnetic Satellite and with an empty store."""
from modkit import benchscript as s8
from maps import probe_range
from modkit.parts import Mission, Script, Test, square, status


SITE = 'pace goal'
LIFT = 'SpecialPowerMagneticSatelliteLvl3'
DROP = 'SpecialPowerOrbitalRefuse_Rank1'
DEBRIS = 'OrbitalRefuseRandomDebris'
TARGET = 'Impact center'


def mission(name):
    m = Mission(name=name, map=probe_range, units=[])
    m.ext = True
    m.spawns.add(DEBRIS)
    m.put('SovietConstructionYard', SITE, 0, 850, role='yard')
    m.put('AlliedAntiVehicleVehicleTech1', SITE, -450, 0, side='s1', name='Store tank')
    m.put('AlliedBaseDefense', SITE, side='s1', name=TARGET)
    m.waypoint('lift', 'Pickup point', SITE, -450, 0)
    m.waypoint('drop', 'Impact point', SITE)
    return m


def check(m, stocked):
    t = Test()
    p1, s1 = m.player('p1'), m.player('s1')
    x, y = m.point('drop')
    t.areas['Impact area'] = square(x, y, 220)
    t.scripts.append(Script('Test - setup', [], [('MAP_REVEAL_ALL_PERM', p1)] + [
        ('UNIT_CHANGE_OBJECT_STATUS', name, status('NO_ATTACK'), 1) for name in ('Store tank', TARGET)
    ]))
    s8.frames(t, 'Frame', '帧数', [])
    t.scripts.append(Script('Test - tank lifted', [('UNIT_HAS_MODELCONDITION', 'Store tank', 'SUCKED_UP_HIGH')],
                            [('SET_FLAG', 'Tank lifted', 1)]))
    t.scripts.append(Script('Test - drop seen', [('PLAYER_TRIGGERED_SPECIAL_POWER', p1, DROP)],
                            [('SET_FLAG', 'Drop seen', 1)]))
    s8.total(t, 'Evidence', '状态', [
        (1, ('NAMED_NOT_DESTROYED', 'Store tank')),
        (2, ('FLAG', 'Tank lifted', 1)),
        (4, ('FLAG', 'Drop seen', 1)),
        (8, ('PLAYER_HAS_COMPARISON_UNIT_TYPE_IN_TRIGGER_AREA', p1, 3, 1, DEBRIS, 'Impact area')),
        (16, ('PLAYER_HAS_COMPARISON_UNIT_TYPE_IN_TRIGGER_AREA', s1, 3, 1, DEBRIS, 'Impact area')),
    ])
    t.counters.append(('Fragments', '碎片'))
    t.scripts.append(Script('Test - debris count', [],
                            [('SET_PLAYER_OWNERSHIP_OF_TYPE_COUNTER', DEBRIS, p1, 'Fragments')], once=False))
    t.counters.append(('Target HP', '靶血'))
    t.scripts.append(Script('Test - target HP', [],
                            [('SET_UNIT_HEALTH_PERCENTAGE_TO_COUNTER', TARGET, 'Target HP')], once=False))
    if stocked:
        t.scripts.append(Script('Test - fill store', [('COUNTER', 'Frame', 2, 75)],
                                [('PLAYER_FIRE_SPECIAL_POWER_AT_WAYPOINT', p1, LIFT, m.mark('lift'))]))
    t.scripts.append(Script('Test - orbital drop', [('COUNTER', 'Frame', 2, 250)],
                            [('PLAYER_FIRE_SPECIAL_POWER_AT_WAYPOINT', p1, DROP, m.mark('drop'))]))
    s8.watch(t, 23, every=.4)
    t.bench.insert(0, ('bench_camera', dict(x=x, y=y, look=False)))
    return t


MISSION = {
    'engine_storeddebris': lambda: mission('CampDebrisFull'),
    'engine_emptydebris': lambda: mission('CampDebrisDry'),
}
CHECKS = {
    'engine_storeddebris': {'a': lambda m: check(m, stocked=True)},
    'engine_emptydebris': {'a': lambda m: check(m, stocked=False)},
}
