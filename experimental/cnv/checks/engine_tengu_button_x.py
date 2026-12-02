"""X49: press the named Tengu production button on the stock and Uprising factories.

The SDK button builds one JapanAntiInfantryVehicle for 800 in ten seconds.
Expect the stock factory to debit 800 over construction and produce one
Tengu. The Uprising factory gets a later press in a separate window.
"""
from checks import engine_scripts8 as s8
from maps import island
from model import counted
from parts import Mission, Script, Test

STOCK = 'JapanWarFactory'
UPRISING = 'JapanYurikoWarFactory'
TENGU = 'JapanAntiInfantryVehicle'
BUTTON = 'Command_ConstructJapanAntiInfantryVehicle'
TRANSPORT = 'JapanLightTransportVehicle'
FACTORIES = (('Stock Factory', STOCK), ('Uprising Factory', UPRISING))


def mission():
    m = Mission(name='CampTenguX', map=island, units=[])
    m.put('JapanPowerPlant', 'base power', name='Power')
    for i, (name, template) in enumerate(FACTORIES):
        m.spawns.add(template)
        m.waypoint(name, name, 'base factory', 0, 260 * i)
    m.spawns.add(TENGU)
    return m


def preplaced_mission():
    m = mission()
    m.name = 'CampTenguP'
    m.put(STOCK, 'base factory', name=FACTORIES[0][0])
    m.spawns.add(TRANSPORT)
    return m


def a(m, preplaced=False):
    t, player = Test(), m.player('p1')
    spawned = FACTORIES[1:] if preplaced else FACTORIES
    t.scripts += [
        Script('Test - setup', [], [('MAP_REVEAL_ALL_PERM', player), ('PLAYER_SET_MONEY', player, 3000),
                                    *(('CREATE_NAMED_ON_TEAM_AT_WAYPOINT', name, template, m.team('p1'), m.mark(name))
                                      for name, template in spawned)]),
        Script('Test - money', [], [('SET_PLAYER_MONEY_TO_COUNTER', player, 'CNV_TenguMoney')], once=False),
    ]
    for (name, _), second in zip(FACTORIES, (4, 21)):
        s8.at(t, f'press {name}', second, [('NAMED_USE_COMMANDBUTTON_ABILITY', name, BUTTON)])
    s8.total(t, 'CNV_TenguFactories', '厂', [(1 << i, ('NAMED_NOT_DESTROYED', name))
                                           for i, (name, _) in enumerate(FACTORIES)])
    t.counters += [('CNV_TenguMoney', '资金')]
    counted('CNV_TenguCount', '天狗', t, template=TENGU, player=player, most=3)
    t.expect += [('资金', 2, '==', 3000, 3), ('资金', 17, '==', 2200, 19),
                 ('天狗', 17, '==', 1, 19)]
    if preplaced:
        s8.at(t, 'press stock transport', 25, [
            ('NAMED_USE_COMMANDBUTTON_ABILITY', FACTORIES[0][0], 'Command_ConstructJapanLightTransportVehicle')
        ])
        counted('CNV_TenguTransport', '运输', t, template=TRANSPORT, player=player, most=3)
        t.expect.append(('运输', 34, '==', 1, 37))
    s8.watch(t, 38)
    return t


MISSION = {'engine_tengu_button_x': mission, 'engine_tengu_preplaced_x': preplaced_mission}
CHECKS = {'engine_tengu_button_x': {'a': a},
          'engine_tengu_preplaced_x': {'a': lambda m: a(m, preplaced=True)}}
