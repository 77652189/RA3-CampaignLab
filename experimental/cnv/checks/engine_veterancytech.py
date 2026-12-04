"""Capture a neutral Veteran Academy and order one Peacekeeper from a preplaced barracks.

The SDK maps one academy to Upgrade_ProductionVeterancy_VETERAN. Predict that
both the retail academy and the module-removed clone change owner and consume
the engineer, but only the retail academy gives the recruit veteran rank.

The loss checks then order a second recruit from the same barracks. Predict
that the living academy is required again at production, so only the control
gives the second recruit veteran rank. Clear the first recruit from the exit
yard in both checks so the player's rank counter identifies each recruit alone.

The transfer checks predict that the next recruits follow the living academy's
current owner, with a funded barracks and a fresh order on each side.

2026-12-03, 3+0 ownership, s24–36 (relations/owners/recruits/ranks):
share_triple:a, mutual allies: 3/13/3/63.
share_triple:b, mutual enemies: 12/13/3/21.
share_triple:c, one-way friendship from academy owner: 9/13/3/63.
share_triple:d, one-way friendship from recruit owner: 6/13/3/21.
2026-12-03, 4+0 ownership, s24–36:
share_quad:a, mutual allies: 3/29/3/63.
share_quad:b, mutual enemies: 12/29/3/21.
share_quad:c, academy owner sets friendship (s24–36): 9/29/3/63.
share_quad:d, receiver sets friendship (s24–36): 6/29/3/21.
2026-12-03, 3+1 ownership, s24–36:
split_quad:a, mutual allies: 3/29/3/63.
split_quad:b, mutual enemies: 12/29/3/23.
2026-12-03, 2+2 ownership, s24–36:
balanced_quad:a, mutual allies: 3/29/3/63.
balanced_quad:b, mutual enemies: 12/29/3/15.
balanced_quad:c, academy owner friendly: 9/29/3/63.
balanced_quad:d, receiver friendly: 6/29/3/63.
2026-12-04, take:b, mutual friends: s1–7 2/0/0/7, s8–23 1/0/0/7,
s24–36 1/1/1/7 (ownership/recruit/rank/engineer and friendship bits).
2026-12-04, take:c, receiver alone sets Friend: s1–8 2/0/0/7, s9–23 1/0/0/7,
s24–36 1/1/1/7 (ownership/recruit/rank/engineer and directional relation bits).
2026-12-04, take:d, giver alone sets Friend: s1–7 2/0/0/7, s8–23 1/0/0/7, s24–36 1/1/1/7.
2026-12-04, mixed:a, preowned plus first transfer: s1–8 1/0/0/1, s9–23 3/0/0/1,
s24–36 3/1/3/1 (ownership/recruit/rank/engineer).
2026-12-04, mixed:c, both academies lost: s53–67 3/1/1, s76–90 10/0/0,
s91–103 10/1/0 (academy/recruit/rank).
2026-12-04, mixed_off:d, module-removed transfer: s8–13 5/0/0, s14–23 3/0/0, s24–36 3/1/0.
2026-12-04, mixed_swap:d, module-removed preowned: s9–13 5/0/0, s15–23 3/0/0, s24–36 3/1/0.
"""
from math import pi
from types import SimpleNamespace

from checks import engine_scripts8 as s8
from checks.engine_objectbatch import clone, remove
from maps import island, probe_range
from parts import Mission, Obj, Script, Test, square


HOST = 'VeterancyTechStructure'
OFF = 'CNXVeterancyTechOff'
RECRUIT = 'AlliedAntiInfantryInfantry'
RANK = 'Upgrade_Veterancy_VETERAN'
GRANT = 'Upgrade_ProductionVeterancy_VETERAN'


def academy_without_veterancy():
    academy = clone(f'Neutral/Structures/{HOST}.xml', HOST, OFF)
    remove(academy, 'CaptureAndGiveUpgradeBehavior')
    return academy


def mission(enabled, name=None, barracks_angle=None, academy_side='neutral'):
    units = [] if enabled else [academy_without_veterancy()]
    probe_map = SimpleNamespace(**vars(probe_range))
    probe_map.PLAYERS = {**probe_range.PLAYERS, **island.NEUTRAL}
    m = Mission(name=name or ('CampVetTechOn' if enabled else 'CampVetTechOff'), map=probe_map, units=units)
    m.put(HOST if enabled else OFF, 'switch gun', side=academy_side, name='Academy')
    m.put('AlliedEngineer', 'switch gun', 0, -180, name='Academy engineer')
    m.put('AlliedBarracks', 'base gun', name='Academy barracks', angle=barracks_angle)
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


# Mixed ownership loss scenes: removal before the first order or before a third order.
MIXED_LOSS_SCENES = {
    'b': {},
    'c': {'lose_last': True},
    'd': {'lose_before_order': True},
}
MIXED_BEFORE_ORDER_SCENES = {
    'engine_veterancytech_mixed_off': {'name': 'CampVetOffLoss', 'second_academy': OFF},
    'engine_veterancytech_mixed_swap': {'name': 'CampVetSwap', 'enabled': False},
}


def loss_check(m, destroy, transfer=None, lose_last=False, lose_before_order=False):
    p = m.player()
    t = Test()
    x, y = m.site('base gun')
    # The west-facing barracks' exit and rally point are inside, its centre outside.
    t.areas['Exit yard'] = [(x - 260, y - 120), (x - 10, y - 120),
                           (x - 10, y + 120), (x - 260, y + 120)]
    owned = ('NAMED_OWNED_BY_PLAYER', p, 'Academy')
    lost_academy = transfer or 'Academy'
    lost_owned = ('NAMED_OWNED_BY_PLAYER', p, lost_academy)
    destroyed = ('NAMED_DESTROYED', lost_academy)

    def count(comparison, n):
        return ('PLAYER_HAS_COMPARISON_UNIT_TYPE_IN_TRIGGER_AREA', p, comparison, n, RECRUIT, 'Exit yard')

    order = ('NAMED_USE_COMMANDBUTTON_ABILITY', 'Academy barracks', 'Command_Construct' + RECRUIT)
    clear = [('UNIT_KILL_ALL_IN_AREA', p, 'Exit yard')]
    if destroy:
        clear.append(('NAMED_KILL', lost_academy))
    first = [owned]
    second = [destroyed] if destroy else [owned]
    if transfer:
        first.extend([lost_owned, ('TIMER_EXPIRED', 'Order first')])
        second.extend([owned, ('COUNTER', 'AcademyRank', 2, 0)])
    clear_first = [('TIMER_EXPIRED', 'Clear first'), count(2, 1)]
    if lose_before_order:
        clear_first = [('TIMER_EXPIRED', 'Clear first'), owned, lost_owned]
        first = [owned, destroyed, count(2, 0), ('COUNTER', 'AcademyRank', 2, 0),
                 ('TIMER_EXPIRED', 'Order first')]
    t.scripts = [Script('Test - reveal and fund', [], [
        ('MAP_REVEAL_ALL_PERM', p), ('PLAYER_SET_MONEY', p, 2000)]),
        Script('Test - order first', first, [order]),
        Script('Test - clear first', clear_first, clear)]
    timers = [('SET_MILLISECOND_TIMER', 'Clear first', 35.0 if transfer else 25.0),
              ('SET_MILLISECOND_TIMER', 'Order second', 49.0 if transfer else 39.0)]
    if lose_before_order:
        timers = [('SET_MILLISECOND_TIMER', 'Clear first', 16.0)]
    else:
        t.scripts.append(Script('Test - order second', [('TIMER_EXPIRED', 'Order second'), count(2, 0),
                                                       *second], [order]))
    academy_bits = [(1, owned), (2, destroyed)]
    rank_bits = [(1, ('PLAYER_HAS_NUM_UNITS_WITH_UPGRADE', p, 1, RANK))]
    if transfer:
        s8.at(t, 'transfer', 10.0, [('NAMED_TRANSFER_OWNERSHIP_PLAYER', transfer, p)])
        timers.append(('SET_MILLISECOND_TIMER', 'Order first', 20.0))
        academy_bits.append((4, lost_owned))
        rank_bits.extend((1 << i, ('PLAYER_HAS_NUM_UNITS_WITH_UPGRADE', p, 1, 'Upgrade_Veterancy_' + rank))
                         for i, rank in enumerate(('ELITE', 'HEROIC'), start=1))
    else:
        s8.at(t, 'capture', 10.0, [('NAMED_GARRISON_SPECIFIC_BUILDING', 'Academy engineer', 'Academy')])
    if lose_last:
        last_destroyed = ('NAMED_DESTROYED', 'Academy')
        academy_bits.append((8, last_destroyed))
        timers.extend([('SET_MILLISECOND_TIMER', 'Clear second', 70.0),
                       ('SET_MILLISECOND_TIMER', 'Order third', 87.0)])
        t.scripts.extend([
            Script('Test - clear second', [('TIMER_EXPIRED', 'Clear second'), count(2, 1), owned],
                   [('UNIT_KILL_ALL_IN_AREA', p, 'Exit yard'), ('NAMED_KILL', 'Academy')]),
            Script('Test - order third', [('TIMER_EXPIRED', 'Order third'), destroyed, last_destroyed,
                                          count(2, 0), ('COUNTER', 'AcademyRank', 2, 0)], [order]),
        ])
    t.scripts.append(Script('Test - loss timers', [], timers))
    s8.total(t, 'AcademyState', '学院', academy_bits)
    s8.total(t, 'AcademyRecruit', '出兵', [(1, count(3, 1)), (1, count(3, 2))])
    s8.total(t, 'AcademyRank', '军衔', rank_bits)
    if lose_before_order:
        t.expect = [('学院', 3, '==', 1, 8), ('学院', 12, '==', 5, 14),
                    ('学院', 18, '==', 3, 20), ('出兵', 18, '==', 0, 20), ('军衔', 18, '==', 0, 20),
                    ('学院', 29, '==', 3, 34), ('出兵', 29, '==', 1, 34)]
        s8.watch(t, 35)
        return t
    start, stop = (28, 31) if transfer else (21, 23)
    empty_start, empty_stop = (44, 46) if transfer else (34, 37)
    second_start, second_stop = (57, 62) if transfer else (47, 52)
    t.expect = [('学院', start, '==', 5 if transfer else 1, stop),
                ('出兵', start, '==', 1, stop), ('军衔', start, '==', 3 if transfer else 1, stop),
                ('出兵', empty_start, '==', 0, empty_stop), ('军衔', empty_start, '==', 0, empty_stop),
                ('学院', second_start, '==', 3 if transfer else (2 if destroy else 1), second_stop),
                ('出兵', second_start, '==', 1, second_stop)]
    if transfer:
        t.expect.extend([('学院', 3, '==', 1, 8), ('学院', empty_start, '==', 3, empty_stop)])
    if lose_last:
        t.expect.extend([('军衔', second_start, '==', 1, second_stop),
                         ('学院', 81, '==', 10, 85), ('出兵', 81, '==', 0, 85),
                         ('军衔', 81, '==', 0, 85), ('学院', 95, '==', 10, 100),
                         ('出兵', 95, '==', 1, 100)])
    s8.watch(t, 102 if lose_last else second_stop + 1)
    return t


def transfer_mission(name='CampVetOwner'):
    m = mission(True, name=name, barracks_angle=pi)
    m.put('AlliedBarracks', 'high gun', side='s1', name='Receiver barracks', angle=pi)
    m.put('AlliedPowerPlant', 'power 2', side='s1', name='Receiver power')
    return m


def sharing_mission(split=0, name=None):
    m = transfer_mission(name or {0: 'CampVetShare', 2: 'CampVetSplit', 3: 'CampVetSplit3'}[split])
    if split:
        for label, pad in SHARING_PADS[:split - 1]:
            m.put(HOST, pad, side='neutral', name=f'{label} academy')
    m.put('AlliedEngineer', 'order gun', -45, 0, name='Owner observer')
    m.put('AlliedEngineer', 'order gun', 45, 0, side='s1', name='Receiver observer')
    return m


# Diplomacy from the academy owner and from the receiver, respectively.
SCENES = {
    'a': (True, True),
    'b': (False, False),
    'c': (True, False),
    'd': (False, True),
}

# Explicit relations before the named transfer, from giver and receiver respectively.
TAKE_SCENES = {'a': None, 'b': ('Friend', 'Friend'), 'c': ('Enemy', 'Friend'),
               'd': ('Friend', 'Enemy'), 'e': ('Neutral', 'Neutral'), 'f': ('Neutral', 'Friend'),
               'g': ('Friend', 'Neutral'), 'h': ('Neutral', 'Enemy'), 'i': ('Enemy', 'Neutral')}


def sharing_check(m, owner_friendly, receiver_friendly, *, flip_during_order=False,
                  split=0, receiver_academies=('Second',)):
    """Read both diplomatic directions around one recruit order per player."""
    p, receiver = m.player(), m.player('s1')
    sides = [(p, 'base gun', 'Academy barracks'), (receiver, 'high gun', 'Receiver barracks')]
    t = Test()
    for _, site, barracks in sides:
        t.areas[barracks] = square(*m.site(site), 300)
    friend = (2, 0.0, 'Friend')
    enemy = (0, 0.0, 'Enemy')
    relation_bits = (1 if owner_friendly else 4) | (2 if receiver_friendly else 8)
    owned = ('NAMED_OWNED_BY_PLAYER', p, 'Academy')
    ownership = [owned]
    if split:
        ownership.extend(('NAMED_OWNED_BY_PLAYER', receiver if label in receiver_academies else p,
                          f'{label} academy') for label, _ in SHARING_PADS[:split - 1])
    t.scripts = [Script('Test - fund and set relations', [], [
        ('PLAYER_SET_MONEY', p, 2000), ('PLAYER_SET_MONEY', receiver, 2000),
        ('PLAYER_RELATES_PLAYER', p, receiver, friend if owner_friendly else enemy),
        ('PLAYER_RELATES_PLAYER', receiver, p, friend if receiver_friendly else enemy)]),
        Script('Test - order both recruits', [('TIMER_EXPIRED', 'Order both'), *ownership], [
            ('NAMED_USE_COMMANDBUTTON_ABILITY', barracks, 'Command_Construct' + RECRUIT)
            for _, _, barracks in sides])]
    s8.at(t, 'capture', 10.0, [('NAMED_GARRISON_SPECIFIC_BUILDING', 'Academy engineer', 'Academy')])
    if split:
        s8.at(t, 'transfer', 10.0, [('NAMED_TRANSFER_OWNERSHIP_PLAYER', academy, player)
                                   for _, player, academy in ownership[1:]])
    t.scripts.append(Script('Test - production timer', [], [('SET_MILLISECOND_TIMER', 'Order both', 20.0)]))
    academy_state = [(1, owned), (2, ('NAMED_OWNED_BY_PLAYER', receiver, 'Academy'))]
    academy_state.extend((4 << i, cond) for i, cond in enumerate(ownership[1:]))
    if flip_during_order:
        wallet = 'ReceiverWallet'
        pending = ('Order in progress', 1)
        t.scripts.extend([
            Script('Test - read receiver balance', [], [('SET_PLAYER_MONEY_TO_COUNTER', receiver, wallet)],
                   once=False),
            Script('Test - diplomacy timer', [], [('SET_MILLISECOND_TIMER', 'Check order', 22.0)]),
            Script('Test - flip after accepted order', [
                ('TIMER_EXPIRED', 'Check order'), owned, ('COUNTER', wallet, 0, 2000),
                ('PLAYER_HAS_COMPARISON_UNIT_TYPE_IN_TRIGGER_AREA', receiver, 2, 0, RECRUIT,
                 'Receiver barracks'),
            ], [('SET_FLAG', *pending), ('PLAYER_RELATES_PLAYER', p, receiver, enemy if owner_friendly else friend)]),
        ])
        academy_state.append((4, ('FLAG', *pending)))
    s8.total(t, 'AcademyRelations', '关系', [
        (1, ('ENEMY_SIGHTED', 'Owner observer', 'Friend', receiver)),
        (2, ('ENEMY_SIGHTED', 'Receiver observer', 'Friend', p)),
        (4, ('ENEMY_SIGHTED', 'Owner observer', 'Enemy', receiver)),
        (8, ('ENEMY_SIGHTED', 'Receiver observer', 'Enemy', p))])
    s8.total(t, 'AcademyOwner', '学院', academy_state)
    s8.total(t, 'AcademyRecruit', '出兵', [
        (1 << i, ('PLAYER_HAS_COMPARISON_UNIT_TYPE_IN_TRIGGER_AREA', player, 2, 1, RECRUIT, barracks))
        for i, (player, _, barracks) in enumerate(sides)])
    ranks = [
        (1, ('PLAYER_HAS_NUM_UNITS_WITH_UPGRADE', p, 1, RANK)),
        (2, ('PLAYER_HAS_NUM_UNITS_WITH_UPGRADE', receiver, 1, RANK))]
    if split:
        ranks.extend((4 << i, ('PLAYER_HAS_NUM_UNITS_WITH_UPGRADE', player, 1, 'Upgrade_Veterancy_ELITE'))
                     for i, (player, _, _) in enumerate(sides))
    if split >= 3:
        ranks.extend((16 << i, ('PLAYER_HAS_NUM_UNITS_WITH_UPGRADE', player, 1, 'Upgrade_Veterancy_HEROIC'))
                     for i, (player, _, _) in enumerate(sides))
    s8.total(t, 'AcademyRank', '军衔', ranks)
    t.expect = [('关系', 16, '==', relation_bits, 20),
                ('学院', 16, '==', 1, 34), ('出兵', 16, '==', 0, 20),
                ('出兵', 29, '==', 3, 34), ('军衔', 29, '==', 3 if owner_friendly else 1, 34)]
    if flip_during_order:
        t.expect = [('关系', 16, '==', relation_bits, 20), ('学院', 16, '==', 1, 20),
                    ('关系', 23, '==', relation_bits ^ 5, 24), ('学院', 23, '==', 5, 34),
                    ('出兵', 23, '==', 0, 24), ('出兵', 29, '==', 3, 34)]
    if split:
        owner_bits = (1 << (split + 1)) - 3  # All academy bits except the receiver's first-academy bit.
        t.expect = [('关系', 16, '==', relation_bits, 34), ('学院', 16, '==', owner_bits, 34),
                    ('出兵', 16, '==', 0, 20), ('出兵', 29, '==', 3, 34)]
    s8.watch(t, 35)
    return t


def transfer_check(m, transfer):
    p, receiver = m.player(), m.player('s1')
    owner = receiver if transfer else p
    t = Test()
    sides = [(p, 'base gun', 'Academy barracks'), (receiver, 'high gun', 'Receiver barracks')]
    for player, site, barracks in sides:
        x, y = m.site(site)
        t.areas[barracks] = [(x - 260, y - 120), (x - 10, y - 120),
                            (x - 10, y + 120), (x - 260, y + 120)]

    def count(player, area, comparison, n):
        return ('PLAYER_HAS_COMPARISON_UNIT_TYPE_IN_TRIGGER_AREA', player, comparison, n, RECRUIT, area)

    def owns(player):
        return ('NAMED_OWNED_BY_PLAYER', player, 'Academy')

    orders = [('NAMED_USE_COMMANDBUTTON_ABILITY', barracks, 'Command_Construct' + RECRUIT)
              for _, _, barracks in sides]
    t.scripts = [Script('Test - fund both barracks', [], [('PLAYER_SET_MONEY', player, 2000)
                                                        for player, _, _ in sides]),
                 Script('Test - order first', [owns(p)], [orders[0]]),
                 Script('Test - clear first', [('TIMER_EXPIRED', 'Clear first'),
                                               count(p, 'Academy barracks', 2, 1)],
                        [('UNIT_KILL_ALL_IN_AREA', p, 'Academy barracks')]),
                 Script('Test - order after clear', [('TIMER_EXPIRED', 'Order next'), owns(owner),
                                                     count(p, 'Academy barracks', 2, 0)], orders),
                 Script('Test - production timers', [], [('SET_MILLISECOND_TIMER', 'Clear first', 25.0),
                                                          ('SET_MILLISECOND_TIMER', 'Order next', 39.0)])]
    s8.at(t, 'capture', 10.0, [('NAMED_GARRISON_SPECIFIC_BUILDING', 'Academy engineer', 'Academy')])
    if transfer:
        s8.at(t, 'transfer', 30.0, [('NAMED_TRANSFER_OWNERSHIP_PLAYER', 'Academy', receiver)])
    s8.total(t, 'AcademyOwner', '学院', [(1, owns(p)), (2, owns(receiver))])
    s8.total(t, 'AcademyRecruit', '出兵', [(1, count(p, 'Academy barracks', 2, 1)),
                                        (2, count(receiver, 'Receiver barracks', 2, 1))])
    s8.total(t, 'AcademyRank', '军衔', [(1, ('PLAYER_HAS_NUM_UNITS_WITH_UPGRADE', p, 1, RANK)),
                                     (2, ('PLAYER_HAS_NUM_UNITS_WITH_UPGRADE', receiver, 1, RANK))])
    t.expect = [('学院', 21, '==', 1, 23), ('出兵', 21, '==', 1, 23), ('军衔', 21, '==', 1, 23),
                ('出兵', 34, '==', 0, 37), ('军衔', 34, '==', 0, 37),
                ('学院', 47, '==', 2 if transfer else 1, 52), ('出兵', 47, '==', 3, 52)]
    s8.watch(t, 53)
    return t


def queued_transfer_check(m, transfer):
    """The exit-time model predicts a veteran only when the academy stays."""
    p, receiver = m.player(), m.player('s1')
    t = Test()
    x, y = m.site('base gun')
    t.areas['Exit yard'] = [(x - 260, y - 120), (x - 10, y - 120),
                           (x - 10, y + 120), (x - 260, y + 120)]
    owned = ('NAMED_OWNED_BY_PLAYER', p, 'Academy')
    received = ('NAMED_OWNED_BY_PLAYER', receiver, 'Academy')
    recruit = ('PLAYER_HAS_COMPARISON_UNIT_TYPE_IN_TRIGGER_AREA', p, 2, 1, RECRUIT, 'Exit yard')
    empty = ('PLAYER_HAS_COMPARISON_UNIT_TYPE_IN_TRIGGER_AREA', p, 2, 0, RECRUIT, 'Exit yard')
    wallet = 'AcademyWallet'
    t.scripts = [Script('Test - fund barracks', [], [('PLAYER_SET_MONEY', p, 2000)]),
                 Script('Test - read balance', [], [('SET_PLAYER_MONEY_TO_COUNTER', p, wallet)], once=False),
                 Script('Test - order recruit', [owned, ('TIMER_EXPIRED', 'Order recruit')], [
                     ('NAMED_USE_COMMANDBUTTON_ABILITY', 'Academy barracks', 'Command_Construct' + RECRUIT)]),
                 Script('Test - order timer', [], [('SET_MILLISECOND_TIMER', 'Order recruit', 20.0),
                                                   ('SET_MILLISECOND_TIMER', 'Check order', 22.0)])]
    s8.at(t, 'capture', 10.0, [('NAMED_GARRISON_SPECIFIC_BUILDING', 'Academy engineer', 'Academy')])
    actions = [('SET_FLAG', 'Order in progress', 1)]
    if transfer:
        actions.append(('NAMED_TRANSFER_OWNERSHIP_PLAYER', 'Academy', receiver))
    t.scripts.append(Script('Test - observe accepted order', [
        ('TIMER_EXPIRED', 'Check order'), owned, empty, ('COUNTER', wallet, 0, 2000)], actions))
    s8.total(t, 'AcademyOwner', '学院', [(1, owned), (2, received), (4, ('FLAG', 'Order in progress', 1))])
    s8.total(t, 'AcademyRecruit', '出兵', [(1, recruit)])
    s8.total(t, 'AcademyRank', '军衔', [(1, ('PLAYER_HAS_NUM_UNITS_WITH_UPGRADE', p, 1, RANK))])
    t.counters.append((wallet, '资金'))
    t.expect = [('学院', 29, '==', 6 if transfer else 5, 34), ('出兵', 29, '==', 1, 34)]
    s8.watch(t, 35)
    return t


ACADEMY_PADS = (('Second', 'low gun'), ('Third', 'removed gun'), ('Fourth', 'high gun'))
SHARING_PADS = (*ACADEMY_PADS[:2], ('Fourth', 'order at 450'))


def multiple_mission(count=2, *, academy_side='neutral', name=None, second_academy=HOST, enabled=True):
    name = name or {2: 'CampVetMulti', 3: 'CampVetTriple', 4: 'CampVetQuad'}[count]
    m = mission(enabled, name=name, barracks_angle=pi, academy_side=academy_side)
    if enabled and second_academy == OFF:
        m.units.append(academy_without_veterancy())
    for label, pad in ACADEMY_PADS[:count - 1]:
        m.put(second_academy if label == 'Second' else HOST, pad, side='neutral', name=f'{label} academy')
        m.put('AlliedEngineer', pad, 0, -180, name=f'{label} engineer')
    return m


def multiple_check(m, owned_count, count=2, preowned=False, transfer=None, other_owned=False,
                   relations=None):
    """Compare captures with initial ownership or script transfer."""
    p = m.player()
    t = Test()
    t.areas['Recruit yard'] = square(*m.site('base gun'), 300)
    labels = [label for label, _ in ACADEMY_PADS[:count - 1]]
    academies = ['Academy', *(f'{label} academy' for label in labels)]
    owned = [('NAMED_OWNED_BY_PLAYER', p, academy) for academy in academies]
    t.scripts = [Script('Test - fund barracks', [], [('PLAYER_SET_MONEY', p, 2000)]),
                 Script('Test - order recruit', [('TIMER_EXPIRED', 'Order recruit'),
                                                 *owned[:owned_count]], [
                     ('NAMED_USE_COMMANDBUTTON_ABILITY', 'Academy barracks', 'Command_Construct' + RECRUIT)]),
                 Script('Test - order timer', [], [('SET_MILLISECOND_TIMER', 'Order recruit', 20.0)])]
    engineers = ['Academy engineer', *(f'{label} engineer' for label in labels)]
    stages = ['capture', *(f'capture {label.lower()}' for label in labels)]
    if relations:
        giver = m.player('s1')
        observer = 'Academy giver observer'
        giver_relation, receiver_relation = relations
        t.objects.append(Obj('AlliedEngineer', *m.site('switch gun', 90, -180),
                             side='s1', name=observer, site='switch gun'))
        relation = {'Enemy': (0, 0.0, 'Enemy'), 'Neutral': (1, 0.0, 'Neutral'),
                    'Friend': (2, 0.0, 'Friend')}
        t.scripts.append(Script('Test - set transfer relations', [], [
            ('PLAYER_RELATES_PLAYER', giver, p, relation[giver_relation]),
            ('PLAYER_RELATES_PLAYER', p, giver, relation[receiver_relation]),
        ]))
    if transfer:
        s8.at(t, 'transfer', 10.0, [('NAMED_TRANSFER_OWNERSHIP_PLAYER', transfer, p)])
    elif not preowned:
        for stage, academy, engineer in zip(stages, academies[:owned_count], engineers):
            s8.at(t, stage, 10.0, [('NAMED_GARRISON_SPECIFIC_BUILDING', engineer, academy)])
    owner_bits = [(1 << i, cond) for i, cond in enumerate(owned)]
    if other_owned:
        owner_bits.append((1 << count, ('NAMED_OWNED_BY_PLAYER', m.player('s1'), 'Academy')))
    s8.total(t, 'AcademyOwner', '学院', owner_bits)
    s8.total(t, 'AcademyRecruit', '出兵', [
        (1, ('PLAYER_HAS_COMPARISON_UNIT_TYPE_IN_TRIGGER_AREA', p, 2, 1, RECRUIT, 'Recruit yard'))])
    s8.total(t, 'AcademyRank', '军衔', [
        (1 << i, ('PLAYER_HAS_NUM_UNITS_WITH_UPGRADE', p, 1, 'Upgrade_Veterancy_' + rank))
        for i, rank in enumerate(('VETERAN', 'ELITE', 'HEROIC'))])
    if transfer:
        witness = [(1, ('NAMED_NOT_DESTROYED', engineers[academies.index(transfer)]))]
        if relations:
            witness += [(2, ('ENEMY_SIGHTED', observer, giver_relation, p)),
                        (4, ('ENEMY_SIGHTED', engineers[0], receiver_relation, giver))]
        s8.total(t, 'AcademyEngineer', '见证' if relations else '工程师', witness)
    t.expect = [('学院', 16, '==', (1 << owned_count) - 1, 34), ('出兵', 29, '==', 1, 34)]
    if count == 1 or preowned:
        t.expect.append(('学院', 3, '==', 2 if other_owned else int(preowned), 8))
    if relations:
        t.expect.append(('见证', 3, '==', 7, 8))
    s8.watch(t, 35)
    return t


MISSION = {'engine_veterancytech_on': lambda: mission(True),
           'engine_veterancytech_off': lambda: mission(False),
           'engine_veterancytech_sharing': sharing_mission,
           'engine_veterancytech_split': lambda: sharing_mission(split=2),
           'engine_veterancytech_split_triple': lambda: sharing_mission(split=3),
           'engine_veterancytech_split_quad': lambda: sharing_mission(split=4, name='CampVetSplit4'),
           'engine_veterancytech_balanced_quad': lambda: sharing_mission(split=4, name='CampVetEven4'),
           'engine_veterancytech_share_pair': lambda: sharing_mission(split=2, name='CampVetShare2'),
           'engine_veterancytech_share_triple': lambda: sharing_mission(split=3, name='CampVetShare3'),
           'engine_veterancytech_share_quad': lambda: sharing_mission(split=4, name='CampVetShare4'),
           'engine_veterancytech_transfer': transfer_mission,
           'engine_veterancytech_queued': lambda: mission(True, name='CampVetQueued', barracks_angle=pi),
           'engine_veterancytech_multiple': multiple_mission,
           'engine_veterancytech_mixed': lambda: multiple_mission(academy_side='p1', name='CampVetMixed'),
            **{key: (lambda scene=scene: multiple_mission(academy_side='p1', **scene))
               for key, scene in MIXED_BEFORE_ORDER_SCENES.items()},
           'engine_veterancytech_triple': lambda: multiple_mission(3),
           'engine_veterancytech_quad': lambda: multiple_mission(4),
           'engine_veterancytech_stock': lambda: mission(True, name='CampVetStock', barracks_angle=pi),
           'engine_veterancytech_owned': lambda: mission(True, name='CampVetOwned', barracks_angle=pi,
                                                        academy_side='p1'),
           'engine_veterancytech_take': lambda: mission(True, name='CampVetTake', barracks_angle=pi,
                                                        academy_side='s1'),
           'engine_veterancytech_loss': lambda: mission(True, name='CampVetLoss', barracks_angle=pi)}
CHECKS = {'engine_veterancytech_on': {'a': lambda m: check(m, True)},
          'engine_veterancytech_off': {'a': lambda m: check(m, False)},
          'engine_veterancytech_sharing': {'a': lambda m: sharing_check(m, True, True),
                                           'b': lambda m: sharing_check(m, False, False),
                                           'c': lambda m: sharing_check(m, True, False),
                                           'd': lambda m: sharing_check(m, False, True),
                                           'e': lambda m: sharing_check(m, True, True, flip_during_order=True),
                                           'f': lambda m: sharing_check(m, False, True, flip_during_order=True)},
          'engine_veterancytech_split': {'a': lambda m: sharing_check(m, True, True, split=2),
                                         'b': lambda m: sharing_check(m, False, False, split=2),
                                         'c': lambda m: sharing_check(m, True, False, split=2),
                                         'd': lambda m: sharing_check(m, False, True, split=2)},
          'engine_veterancytech_split_triple': {
              v: (lambda m, relations=relations: sharing_check(m, *relations, split=3))
              for v, relations in SCENES.items()},
          'engine_veterancytech_split_quad': {
              v: (lambda m, relations=relations: sharing_check(m, *relations, split=4))
              for v, relations in SCENES.items()},
          'engine_veterancytech_balanced_quad': {
              v: (lambda m, relations=relations: sharing_check(m, *relations, split=4,
                                                              receiver_academies=('Second', 'Fourth')))
              for v, relations in SCENES.items()},
          'engine_veterancytech_share_pair': {
              v: (lambda m, relations=relations: sharing_check(m, *relations, split=2, receiver_academies=()))
              for v, relations in SCENES.items()},
          'engine_veterancytech_share_triple': {
              v: (lambda m, relations=relations: sharing_check(m, *relations, split=3, receiver_academies=()))
              for v, relations in SCENES.items()},
          'engine_veterancytech_share_quad': {
              v: (lambda m, relations=relations: sharing_check(m, *relations, split=4, receiver_academies=()))
              for v, relations in SCENES.items()},
          'engine_veterancytech_transfer': {'a': lambda m: transfer_check(m, False),
                                            'b': lambda m: transfer_check(m, True)},
          'engine_veterancytech_queued': {'a': lambda m: queued_transfer_check(m, False),
                                         'b': lambda m: queued_transfer_check(m, True)},
          'engine_veterancytech_multiple': {'a': lambda m: multiple_check(m, 1),
                                           'b': lambda m: multiple_check(m, 2)},
          'engine_veterancytech_mixed': {
              'a': lambda m: multiple_check(m, 2, preowned=True, transfer='Second academy'),
              **{v: (lambda m, scene=scene: loss_check(m, True, transfer='Second academy', **scene))
                 for v, scene in MIXED_LOSS_SCENES.items()}},
          **{key: {'d': lambda m: loss_check(m, True, transfer='Second academy', **MIXED_LOSS_SCENES['d'])}
             for key in MIXED_BEFORE_ORDER_SCENES},
          'engine_veterancytech_triple': {'a': lambda m: multiple_check(m, 2, count=3),
                                         'b': lambda m: multiple_check(m, 3, count=3)},
          'engine_veterancytech_quad': {'a': lambda m: multiple_check(m, 3, count=4),
                                       'b': lambda m: multiple_check(m, 4, count=4)},
          'engine_veterancytech_stock': {'a': lambda m: multiple_check(m, 1, count=1),
                                          'b': lambda m: multiple_check(m, 1, count=1, transfer='Academy')},
          'engine_veterancytech_owned': {'a': lambda m: multiple_check(m, 1, count=1, preowned=True)},
          'engine_veterancytech_take': {
              v: (lambda m, relations=relations: multiple_check(m, 1, count=1, transfer='Academy',
                                                               other_owned=True, relations=relations))
              for v, relations in TAKE_SCENES.items()},
          'engine_veterancytech_loss': {'a': lambda m: loss_check(m, False),
                                       'b': lambda m: loss_check(m, True)}}
