"""Capture a neutral Veteran Academy and order one Peacekeeper from a preplaced barracks.

The SDK maps one academy to Upgrade_ProductionVeterancy_VETERAN. Predict that
both the retail academy and the module-removed clone change owner and consume
the engineer, but only the retail academy gives the recruit veteran rank.
"""
from types import SimpleNamespace

from checks import engine_scripts8 as s8
from checks.engine_objectbatch import clone, remove
from maps import island, probe_range
from parts import Mission, Script, Test, square


HOST = 'VeterancyTechStructure'
OFF = 'CNXVeterancyTechOff'
RECRUIT = 'AlliedAntiInfantryInfantry'
RANK = 'Upgrade_Veterancy_VETERAN'
GRANT = 'Upgrade_ProductionVeterancy_VETERAN'


def mission(enabled):
    units = []
    if not enabled:
        academy = clone(f'Neutral/Structures/{HOST}.xml', HOST, OFF)
        remove(academy, 'CaptureAndGiveUpgradeBehavior')
        units.append(academy)
    probe_map = SimpleNamespace(**vars(probe_range))
    probe_map.PLAYERS = {**probe_range.PLAYERS, **island.NEUTRAL}
    m = Mission(name='CampVetTechOn' if enabled else 'CampVetTechOff', map=probe_map, units=units)
    m.put(HOST if enabled else OFF, 'switch gun', side='neutral', name='Academy')
    m.put('AlliedEngineer', 'switch gun', 0, -180, name='Academy engineer')
    m.put('AlliedBarracks', 'base gun', name='Academy barracks')
    m.put('AlliedPowerPlant', 'power 1', name='Academy power')
    m.spawns.add(RECRUIT)
    return m


def check(m, enabled):
    p = m.player()
    t = Test()
    t.areas['Recruit yard'] = square(*m.site('base gun'), 300)
    owned = ('NAMED_OWNED_BY_PLAYER', p, 'Academy')
    t.scripts = [Script('Test - reveal and fund', [], [
        ('MAP_REVEAL_ALL_PERM', p), ('PLAYER_SET_MONEY', p, 2000)]),
        Script('Test - recruit', [owned], [
            ('NAMED_USE_COMMANDBUTTON_ABILITY', 'Academy barracks', 'Command_Construct' + RECRUIT)])]
    s8.at(t, 'capture', 10.0, [('NAMED_GARRISON_SPECIFIC_BUILDING', 'Academy engineer', 'Academy')])
    s8.total(t, 'AcademyOwner', '占领', [(1, owned), (2, ('NAMED_NOT_DESTROYED', 'Academy engineer'))])
    s8.total(t, 'AcademyRecruit', '出兵', [
        (1, ('PLAYER_HAS_COMPARISON_UNIT_TYPE_IN_TRIGGER_AREA', p, 3, 1, RECRUIT, 'Recruit yard'))])
    s8.total(t, 'AcademyRank', '军衔', [(1, ('PLAYER_HAS_NUM_UNITS_WITH_UPGRADE', p, 1, RANK))])
    s8.total(t, 'AcademyGrant', '生产升级', [(1, ('PLAYER_HAS_NUM_UNITS_WITH_UPGRADE', p, 1, GRANT))])
    t.expect = [('占领', 22, '==', 1, 30), ('出兵', 22, '==', 1, 30), ('军衔', 22, '==', int(enabled), 30)]
    s8.watch(t, 32)
    return t


MISSION = {'engine_veterancytech_on': lambda: mission(True),
           'engine_veterancytech_off': lambda: mission(False)}
CHECKS = {'engine_veterancytech_on': {'a': lambda m: check(m, True)},
          'engine_veterancytech_off': {'a': lambda m: check(m, False)}}
