"""Capture a neutral power plant with and without DistributeEnergyToAlliesBehavior.

SDK: the neutral plant supplies 500; each Tesla Coil needs 75. Predict both
plants power their captor's coil, and only the stock plant powers the allied
coil. The one-way probes measured supply only when the captor set the other
player to Friend. Six and seven allied coils bracket the delivered power.
Late ordinary plants give the allied coil a positive firing control in the
static scenes. The relation-change scenes isolate each direction mid-game.
With two 300-demand recipients, predict that both have power if each gets
its own full grant, and only the eligible recipient does in the control.
2026-12-03, s13–49 (capture / power / coil count): six 1/7/661;
seven 1/3/761. Both recipients are eligible in these scenes.
With stock 50-demand cranes, both allies have power at 500/500 demand (7);
only the first ally and the captor have power at 500/525 demand (3).
"""
import re
from types import SimpleNamespace

from modkit import benchscript as s8
from checks.engine_objectbatch import clone
from maps import island, probe_range
from modkit.parts import Mission, Script, Test


HOST = 'NeutralPowerPlant'
OFF = 'CNXAlliedPowerOff'
PLANT = 'SovietPowerPlant'
CRANE = 'SovietCrane'  # Stock demand: 50.

# Initial relations, ally coils, expected power and targets, switch, (relation to s2, its coils).
FRIEND = (2, 0., 'Friend')
NEUTRAL = (1, 0., 'Neutral')
SCENES = {
    'a': (FRIEND, FRIEND, 1, 3, 0, (), None),
    'off': (FRIEND, FRIEND, 1, 1, 2, (), None),
    'out': (FRIEND, NEUTRAL, 1, 3, 0, (), None),
    'in': (NEUTRAL, FRIEND, 1, 1, 2, (), None),
    'p6': (FRIEND, NEUTRAL, 6, 3, 0, (), None),
    'p7': (FRIEND, NEUTRAL, 7, 1, 2, (), None),
    'cut': (FRIEND, FRIEND, 1, 3, 0, ('p1', 's1'), None),
    'rev': (FRIEND, FRIEND, 1, 3, 0, ('s1', 'p1'), None),
    'both': (FRIEND, NEUTRAL, 4, 7, 0, (), (FRIEND, 4)),
    'one': (FRIEND, NEUTRAL, 4, 3, 0, (), (NEUTRAL, 4)),
    'six': (FRIEND, NEUTRAL, 6, 7, 0, (), (FRIEND, 6)),
    'seven': (FRIEND, NEUTRAL, 6, 3, 0, (), (FRIEND, 7)),
    'equal': (FRIEND, NEUTRAL, 6, 7, 0, (), (FRIEND, 6)),
    'over': (FRIEND, NEUTRAL, 6, 3, 0, (), (FRIEND, 7)),
}
CRANE_LANES = {'s1': 'high gun', 's2': 'low gun'}
EXTRA_LOADS = {'equal': ('s1', 's2'), 'over': ('s1',)}


def mission(enabled, coils=1, *, third_coils=0, loads=()):
    units = []
    if not enabled:
        plant = clone(f'Neutral/Structures/{HOST}.xml', HOST, OFF)
        plant.xml, count = re.subn(r'<DistributeEnergyToAlliesBehavior\s+id="ModuleTag_DistributeEnergyToAllies"\s*/>',
                                   '', plant.xml)
        assert count == 1
        units.append(plant)
    probe_map = SimpleNamespace(**vars(probe_range))
    probe_map.PLAYERS = {**probe_range.PLAYERS, **island.NEUTRAL}
    name = f'CampAllyPw{coils}' if coils > 1 else ('CampAllyPwOn' if enabled else 'CampAllyPwOff')
    if third_coils:
        name = 'CAllyPwTwo' if coils == 4 else f'CAllyPw{coils}{third_coils}'
    if loads:
        name = f'CAllyLoad{third_coils}'
    m = Mission(name=name, map=probe_map, units=units)
    m.put(HOST if enabled else OFF, 'switch gun', side='neutral', name='Neutral plant')
    m.put('AlliedEngineer', 'switch gun', 0, -220, name='Plant engineer')
    if third_coils:
        for side, lane, count in (('p1', 'base', 1), ('s1', 'high', coils), ('s2', 'low', third_coils)):
            for i in range(count):
                m.put('SovietBaseDefenseAdvanced', f'{lane} gun', i % 2 * 300, i // 2 * 400,
                      side=side, name=f'{side} coil {i}')
        for side in loads:
            m.put(CRANE, CRANE_LANES[side], -350, 400, side=side, name=f'{side} load')
        return m
    for side, lane in (('p1', 'base'), ('s1', 'high')):
        m.put('SovietBaseDefenseAdvanced', f'{lane} gun', side=side, name=f'{side} coil')
        m.put('AlliedAntiVehicleVehicleTech1', f'{lane} gun', 0, 175, side='s2', name=f'{side} target')
    for i in range(coils - 1):
        m.put('SovietBaseDefenseAdvanced', 'order gun', (i % 3 - 1) * 300, (i // 3) * 400,
              side='s1', name=f's1 extra coil {i + 1}')
    m.waypoint('ally plant', 'Ally power pad', 'power 1')
    if coils > 1:
        for i in range(1, 6):
            m.waypoint(f'ally plant {i}', f'Ally power pad {i}', f'power {1 + i % 3}', 0, (i // 3) * 400)
    m.spawns.add(PLANT)
    return m


def check(m, scene, *, balance=False):
    outgoing, incoming, coils, power, targets, switch, second = SCENES[scene]
    p, ally, third = (m.player(side) for side in ('p1', 's1', 's2'))
    t = Test()
    setup = [
        ('MAP_REVEAL_ALL_PERM', p),
        ('PLAYER_RELATES_PLAYER', p, ally, outgoing),
        ('PLAYER_RELATES_PLAYER', ally, p, incoming),
    ]
    if second is None:
        setup += [('PLAYER_RELATES_PLAYER', a, b, (0, 0., 'Enemy'))
                  for a, b in ((p, third), (third, p), (ally, third), (third, ally))]
        setup += [('UNIT_CHANGE_OBJECT_STATUS', f'{side} target', 'NO_ATTACK', 1) for side in ('p1', 's1')]
    else:
        third_relation, third_coils = second
        setup += [('PLAYER_RELATES_PLAYER', a, b, relation) for a, b, relation in
                  ((p, third, third_relation), (third, p, NEUTRAL), (ally, third, NEUTRAL), (third, ally, NEUTRAL))]
    t.scripts = [Script('Test - relations and targets', [], setup)]
    s8.at(t, 'capture', 10.0, [('NAMED_GARRISON_SPECIFIC_BUILDING', 'Plant engineer', 'Neutral plant')])
    if second is not None:
        s8.total(t, 'AllyPowerCapture', '占领', [
            (1, ('NAMED_OWNED_BY_PLAYER', p, 'Neutral plant')), (2, ('NAMED_NOT_DESTROYED', 'Plant engineer'))])
        s8.total(t, 'AllyPowerSupply', '供电',
                 [(bit, ('PLAYER_HAS_POWER', player)) for bit, player in ((1, p), (2, ally), (4, third))])
        s8.total(t, 'AllyPowerControl', '炮塔', [
            (weight, ('NAMED_OWNED_BY_PLAYER', m.player(side), f'{side} coil {i}'))
            for side, weight, count in (('p1', 1, 1), ('s1', 10, coils), ('s2', 100, third_coils))
            for i in range(count)
        ])
        count = 1 + 10 * coils + 100 * third_coils
        t.expect = [('占领', 3, '==', 2, 6), ('供电', 3, '==', 0, 6), ('炮塔', 3, '==', count, 6),
                    ('占领', 30, '==', 1, 46), ('供电', 30, '==', power, 46), ('炮塔', 30, '==', count, 46)]
        if scene in EXTRA_LOADS:
            loads = EXTRA_LOADS[scene]
            owners = {'s1': 1, 's2': 2}
            ownership = [
                (owners[side], ('NAMED_OWNED_BY_PLAYER', m.player(side), f'{side} load')) for side in loads
            ]
            if balance:
                # Four HUD rows: keep crane owners in the units digit and encode each player's balance above it.
                # Balance digits: negative 1, zero 2, positive 4; the fifth digit flags exactly 425 for the captor.
                comparisons = [
                    (place * bit, ('PLAYER_EXCESS_POWER_COMPARE_VALUE', player, op, 0))
                    for place, player in ((10, p), (100, ally), (1000, third))
                    for bit, op in ((1, 0), (2, 2), (4, 4))
                ]
                comparisons.append((10000, ('PLAYER_EXCESS_POWER_COMPARE_VALUE', p, 2, 425)))
                s8.total(t, 'AllyPowerLoad', '余额', ownership + comparisons)
            else:
                s8.total(t, 'AllyPowerLoad', '起重机', ownership)
                mask = sum(owners[side] for side in loads)
                t.expect += [('起重机', 3, '==', mask, 6), ('起重机', 30, '==', mask, 46)]
        s8.watch(t, 48)
        return t
    plant_pads = [] if switch else [('Ally plant', 'Ally power pad')]
    if coils > 1:
        plant_pads += [(f'Ally plant {i}', f'Ally power pad {i}') for i in range(1, 6)]
    if switch:
        source, target = (m.player(side) for side in switch)
        s8.at(t, 'neutral relation', 42.0, [('PLAYER_RELATES_PLAYER', source, target, NEUTRAL)])
        s8.at(t, 'restore relation', 62.0, [('PLAYER_RELATES_PLAYER', source, target, FRIEND)])
    else:
        s8.at(t, 'ally plant', 42.0, [('CREATE_NAMED_ON_TEAM_AT_WAYPOINT', name, PLANT, m.team('s1'), pad)
                                      for name, pad in plant_pads])
    s8.total(t, 'AllyPowerCapture', '占领', [
        (1, ('NAMED_OWNED_BY_PLAYER', p, 'Neutral plant')), (2, ('NAMED_NOT_DESTROYED', 'Plant engineer'))])
    s8.total(t, 'AllyPowerSupply', '供电', [(1, ('PLAYER_HAS_POWER', p)), (2, ('PLAYER_HAS_POWER', ally))])
    s8.total(t, 'AllyPowerTargets', '靶车', [
        (1, ('NAMED_NOT_DESTROYED', 'p1 target')), (2, ('NAMED_NOT_DESTROYED', 's1 target'))])
    # Keep four HUD rows. Tens count extra allied coils; hundreds count extra plants.
    s8.total(t, 'AllyPowerControl', '对照', [
        *[(1, ('NAMED_NOT_DESTROYED', name)) for name, _ in plant_pads[:1]],
        (2, ('NAMED_NOT_DESTROYED', 'p1 coil')),
        (4, ('NAMED_NOT_DESTROYED', 's1 coil')),
        *[(10, ('NAMED_OWNED_BY_PLAYER', ally, f's1 extra coil {i}')) for i in range(1, coils)],
        *[(100, ('NAMED_OWNED_BY_PLAYER', ally, name)) for name, _ in plant_pads[1:]],
    ])
    control = 6 + 10 * (coils - 1)
    late_control = control if switch else control + 1 + 100 * (len(plant_pads) - 1)
    t.expect = [('占领', 3, '==', 2, 6), ('供电', 3, '==', 0, 6), ('靶车', 3, '==', 3, 6),
                ('占领', 30, '==', 1, 36), ('供电', 30, '==', power, 36),
                ('靶车', 30, '==', targets, 36), ('对照', 30, '==', control, 36),
                ('供电', 74, '==', 3, 80), ('靶车', 74, '==', 0, 80), ('对照', 74, '==', late_control, 80)]
    if coils > 1:
        t.expect.append(('对照', 3, '==', control, 6))
    if switch:
        t.expect += [('占领', 52, '==', 1, 58), ('供电', 52, '==', 3, 58),
                     ('对照', 52, '==', control, 58), ('占领', 74, '==', 1, 80)]
    s8.watch(t, 82)
    return t


MISSION = {'engine_alliedpower_on': lambda: mission(True), 'engine_alliedpower_off': lambda: mission(False)}
CHECKS = {'engine_alliedpower_on': {v: (lambda m, v=v: check(m, v)) for v in ('a', 'out', 'in', 'cut', 'rev')},
          'engine_alliedpower_off': {'a': lambda m: check(m, 'off')}}
for _scene, (_, _, _coils, _, _, _, _second) in SCENES.items():
    if _second is not None:
        _third_coils = _second[1]
        _build = 'engine_alliedpower_two' if _coils == 4 else f'engine_alliedpower_{_coils}{_third_coils}'
        _loads = EXTRA_LOADS.get(_scene, ())
        if _loads:
            _build = f'engine_alliedpower_{_scene}'
        MISSION[_build] = lambda coils=_coils, third_coils=_third_coils, loads=_loads: mission(
            True, coils, third_coils=third_coils, loads=loads)
        CHECKS.setdefault(_build, {})[_scene] = lambda m, scene=_scene: check(m, scene)
    elif _coils > 1:
        _build = f'engine_alliedpower_{_scene}'
        MISSION[_build] = lambda coils=_coils: mission(True, coils)
        CHECKS[_build] = {'a': lambda m, scene=_scene: check(m, scene)}
CHECKS['engine_alliedpower_equal']['bal'] = lambda m: check(m, 'equal', balance=True)
