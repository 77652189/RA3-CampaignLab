"""X49: press the named Tengu production button on the stock and Uprising factories.

The SDK button builds one JapanAntiInfantryVehicle for 800 in ten seconds.
Expect the stock factory to debit 800 over construction and produce one
Tengu. The Uprising factory gets a later press in a separate window.
"""
from modkit import benchscript as s8
from maps import island
from modkit.model import counted
from modkit.parts import Mission, Script, Test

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


TSUNAMI = 'JapanAntiVehicleVehicleTech1'
TSUNAMI_BUTTON = 'Command_ConstructJapanAntiVehicleVehicleTech1'
FACTORY_TECH2 = 'Upgrade_JapanWarFactoryTech2'


def tsunami_mission():
    m = preplaced_mission()
    m.name = 'CampTsunamiX'
    m.spawns.add(TSUNAMI)
    return m


def tsunami(m, press_again=True):
    """X50: the SDK Tsunami costs 1000 and needs the factory's Tech 2 upgrade.

    Press the same button on the same preplaced stock factory before and after
    granting Tech 2. The no-second-press control tests whether the first
    press leaves an order waiting for Tech 2.
    """
    t, player = Test(), m.player('p1')
    factory = FACTORIES[0][0]
    press = ('NAMED_USE_COMMANDBUTTON_ABILITY', factory, TSUNAMI_BUTTON)
    t.scripts += [
        Script('Test - setup', [], [('MAP_REVEAL_ALL_PERM', player), ('PLAYER_SET_MONEY', player, 3000)]),
        Script('Test - money', [], [('SET_PLAYER_MONEY_TO_COUNTER', player, 'CNV_TenguMoney')], once=False),
    ]
    s8.at(t, 'press at tech one', 4, [press])
    s8.at(t, 'grant tech two', 21, [('NAMED_RECEIVE_UPGRADE', FACTORY_TECH2, factory)])
    if press_again:
        s8.at(t, 'press at tech two', 25, [press])
    t.counters.append(('CNV_TenguMoney', '资金'))
    counted('CNV_Tsunami', '海啸', t, template=TSUNAMI, player=player, most=2)
    t.expect += [('资金', 17, '==', 3000, 19), ('海啸', 17, '==', 0, 19),
                 ('资金', 38, '==', 2000 if press_again else 3000, 40),
                 ('海啸', 38, '==', 1 if press_again else 0, 40)]
    s8.watch(t, 42)
    return t


WAVE_FORCE = 'JapanAntiStructureVehicle'
KING_ONI = 'JapanAntiVehicleVehicleTech3'
FACTORY_TECH3 = 'Upgrade_JapanWarFactoryTech3'


def wave_force_mission():
    m = preplaced_mission()
    m.name = 'CampWaveForceX'
    m.spawns.add(WAVE_FORCE)
    return m


def king_oni_mission():
    m = preplaced_mission()
    m.name = 'CampKingOniX'
    m.spawns.add(KING_ONI)
    return m


def wave_force(m, tech_three=True):
    """X51: SDK Wave-Force Artillery costs 1800, takes 15s and needs Tech 3.

    Both runs press twice on a preplaced Tech 2 factory. Grant Tech 3 only
    in the treatment before the second press. Expect one unit only there.
    """
    return _tech_three_production(m, WAVE_FORCE, '波能', 1800, 43, tech_three)


def king_oni(m, tech_three=True):
    """X52: the SDK King Oni requires Tech 3, costs 2000, and takes 20s."""
    return _tech_three_production(m, KING_ONI, '鬼王', 2000, 49, tech_three)


def _tech_three_production(m, template, label, cost, settled, tech_three):
    t, player = Test(), m.player('p1')
    factory = FACTORIES[0][0]
    press = ('NAMED_USE_COMMANDBUTTON_ABILITY', factory, 'Command_Construct' + template)
    t.scripts += [
        Script('Test - setup', [], [('MAP_REVEAL_ALL_PERM', player), ('PLAYER_SET_MONEY', player, 3000),
                                    ('NAMED_RECEIVE_UPGRADE', FACTORY_TECH2, factory)]),
        Script('Test - money', [], [('SET_PLAYER_MONEY_TO_COUNTER', player, 'CNV_TenguMoney')], once=False),
    ]
    s8.at(t, 'press at tech two', 4, [press])
    if tech_three:
        s8.at(t, 'grant tech three', 21, [('NAMED_RECEIVE_UPGRADE', FACTORY_TECH3, factory)])
    s8.at(t, 'press again', 25, [press])
    t.counters.append(('CNV_TenguMoney', '资金'))
    counter = 'CNV_WaveForce' if template == WAVE_FORCE else 'CNV_KingOni'
    counted(counter, label, t, template=template, player=player, most=2)
    t.expect += [('资金', 17, '==', 3000, 19), (label, 17, '==', 0, 19),
                 ('资金', settled, '==', 3000 - cost if tech_three else 3000, settled + 2),
                 (label, settled, '==', int(tech_three), settled + 2)]
    s8.watch(t, settled + 4)
    return t


SENTINEL = 'JapanSentinelVehicle'


def sentinel_mission():
    m = preplaced_mission()
    m.name = 'CampSentinelX'
    m.waypoint('sentinel', 'Sentinel Spawn', 'base factory', 0, 520)
    return m


def sentinel(m):
    """X54: probe the original factory and product with a working factory control.

    The 1.12 SDK does not define the Sentinel production command. Check
    whether the original factory and product can spawn. The preplaced
    stock factory should spend 500 and produce one transport.
    """
    t, player = Test(), m.player('p1')
    stock, (factory, template) = FACTORIES[0][0], FACTORIES[1]
    t.scripts += [
        Script('Test - setup', [], [('MAP_REVEAL_ALL_PERM', player), ('PLAYER_SET_MONEY', player, 3000),
                                    ('CREATE_NAMED_ON_TEAM_AT_WAYPOINT', factory, template,
                                     m.team('p1'), m.mark(factory)),
                                    ('CREATE_NAMED_ON_TEAM_AT_WAYPOINT', 'Sentinel Spawn', SENTINEL,
                                     m.team('p1'), m.mark('sentinel'))]),
        Script('Test - money', [], [('SET_PLAYER_MONEY_TO_COUNTER', player, 'CNV_TenguMoney')], once=False),
    ]
    s8.at(t, 'press stock transport', 4, [
        ('NAMED_USE_COMMANDBUTTON_ABILITY', stock, 'Command_ConstructJapanLightTransportVehicle')
    ])
    s8.total(t, 'CNV_SentinelAlive', '存活', [(1 << i, ('NAMED_NOT_DESTROYED', name))
                                           for i, name in enumerate((stock, factory, 'Sentinel Spawn'))])
    t.counters.append(('CNV_TenguMoney', '资金'))
    counted('CNV_TenguTransport', '运输', t, template=TRANSPORT, player=player, most=3)
    t.expect += [('资金', 2, '==', 3000, 3), ('资金', 13, '==', 2500, 15), ('运输', 13, '==', 1, 15)]
    s8.watch(t, 19)
    return t


MISSION = {'engine_tengu_button_x': mission, 'engine_tengu_preplaced_x': preplaced_mission,
           'engine_tsunami_button_x': tsunami_mission, 'engine_wave_force_x': wave_force_mission,
           'engine_king_oni_x': king_oni_mission, 'engine_sentinel_prod_x': sentinel_mission}
CHECKS = {'engine_tengu_button_x': {'a': a},
          'engine_tengu_preplaced_x': {'a': lambda m: a(m, preplaced=True)},
          'engine_tsunami_button_x': {'a': tsunami, 'b': lambda m: tsunami(m, press_again=False)},
          'engine_wave_force_x': {'a': wave_force, 'b': lambda m: wave_force(m, tech_three=False)},
          'engine_king_oni_x': {'a': king_oni, 'b': lambda m: king_oni(m, tech_three=False)},
          'engine_sentinel_prod_x': {'a': sentinel}}
