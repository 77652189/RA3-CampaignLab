"""Capture a neutral power plant with and without DistributeEnergyToAlliesBehavior.

SDK: the neutral plant supplies 500; each Tesla Coil needs 75. Predict both
plants power their captor's coil, and only the stock plant powers the allied
coil. The one-way probes measured supply only when the captor set the other
player to Friend. Finally create an ordinary plant for the ally as a firing control.
"""
import re
from types import SimpleNamespace

from checks import engine_scripts8 as s8
from checks.engine_objectbatch import clone
from maps import island, probe_range
from parts import Mission, Script, Test


HOST = 'NeutralPowerPlant'
OFF = 'CNXAlliedPowerOff'
PLANT = 'SovietPowerPlant'

# Captor's relation, other player's relation, measured power and targets at s30–35.
FRIEND = (2, 0., 'Friend')
NEUTRAL = (1, 0., 'Neutral')
SCENES = {
    'a': (FRIEND, FRIEND, 3, 0),
    'off': (FRIEND, FRIEND, 1, 2),
    'out': (FRIEND, NEUTRAL, 3, 0),
    'in': (NEUTRAL, FRIEND, 1, 2),
}


def mission(enabled):
    units = []
    if not enabled:
        plant = clone(f'Neutral/Structures/{HOST}.xml', HOST, OFF)
        plant.xml, count = re.subn(r'<DistributeEnergyToAlliesBehavior\s+id="ModuleTag_DistributeEnergyToAllies"\s*/>',
                                   '', plant.xml)
        assert count == 1
        units.append(plant)
    probe_map = SimpleNamespace(**vars(probe_range))
    probe_map.PLAYERS = {**probe_range.PLAYERS, **island.NEUTRAL}
    m = Mission(name='CampAllyPwOn' if enabled else 'CampAllyPwOff', map=probe_map, units=units)
    m.put(HOST if enabled else OFF, 'switch gun', side='neutral', name='Neutral plant')
    m.put('AlliedEngineer', 'switch gun', 0, -220, name='Plant engineer')
    for side, lane in (('p1', 'base'), ('s1', 'high')):
        m.put('SovietBaseDefenseAdvanced', f'{lane} gun', side=side, name=f'{side} coil')
        m.put('AlliedAntiVehicleVehicleTech1', f'{lane} gun', 0, 175, side='s2', name=f'{side} target')
    m.waypoint('ally plant', 'Ally power pad', 'power 1')
    m.spawns.add(PLANT)
    return m


def check(m, scene):
    outgoing, incoming, power, targets = SCENES[scene]
    p, ally, enemy = (m.player(side) for side in ('p1', 's1', 's2'))
    t = Test()
    t.scripts = [Script('Test - relations and targets', [], [
        ('MAP_REVEAL_ALL_PERM', p),
        ('PLAYER_RELATES_PLAYER', p, ally, outgoing),
        ('PLAYER_RELATES_PLAYER', ally, p, incoming),
        *[('PLAYER_RELATES_PLAYER', a, b, (0, 0., 'Enemy'))
          for a, b in ((p, enemy), (enemy, p), (ally, enemy), (enemy, ally))],
        *[('UNIT_CHANGE_OBJECT_STATUS', f'{side} target', 'NO_ATTACK', 1) for side in ('p1', 's1')],
    ])]
    s8.at(t, 'capture', 10.0, [('NAMED_GARRISON_SPECIFIC_BUILDING', 'Plant engineer', 'Neutral plant')])
    s8.at(t, 'ally plant', 42.0, [('CREATE_NAMED_ON_TEAM_AT_WAYPOINT', 'Ally plant', PLANT, m.team('s1'),
                                  'Ally power pad')])
    s8.total(t, 'AllyPowerCapture', '占领', [
        (1, ('NAMED_OWNED_BY_PLAYER', p, 'Neutral plant')), (2, ('NAMED_NOT_DESTROYED', 'Plant engineer'))])
    s8.total(t, 'AllyPowerSupply', '供电', [(1, ('PLAYER_HAS_POWER', p)), (2, ('PLAYER_HAS_POWER', ally))])
    s8.total(t, 'AllyPowerTargets', '靶车', [
        (1, ('NAMED_NOT_DESTROYED', 'p1 target')), (2, ('NAMED_NOT_DESTROYED', 's1 target'))])
    s8.total(t, 'AllyPowerControl', '对照', [
        (1, ('NAMED_NOT_DESTROYED', 'Ally plant')), (2, ('NAMED_NOT_DESTROYED', 'p1 coil')),
        (4, ('NAMED_NOT_DESTROYED', 's1 coil'))])
    t.expect = [('占领', 3, '==', 2, 6), ('供电', 3, '==', 0, 6), ('靶车', 3, '==', 3, 6),
                ('占领', 30, '==', 1, 36), ('供电', 30, '==', power, 36),
                ('靶车', 30, '==', targets, 36), ('对照', 30, '==', 6, 36),
                ('供电', 74, '==', 3, 80), ('靶车', 74, '==', 0, 80), ('对照', 74, '==', 7, 80)]
    s8.watch(t, 82)
    return t


MISSION = {'engine_alliedpower_on': lambda: mission(True), 'engine_alliedpower_off': lambda: mission(False)}
CHECKS = {'engine_alliedpower_on': {v: (lambda m, v=v: check(m, v)) for v in SCENES if v != 'off'},
          'engine_alliedpower_off': {'a': lambda m: check(m, 'off')}}
