"""Compare the stock all-zero RandomCrate with a renamed copy and forced rewards.

Predict that clicked crates disappear and scripted walkers leave their controls
standing. The SDK describes a unit-crate fallback at zero. Compare the
Peacekeeper, Javelin and Guardian rewards under that fallback and at UnitCrateChance=100.

Heal a (12-04, s40.13–63.33): the collector and same-owner Guardian fill;
the mutually allied and hostile Guardians at 70 stay at half health.
Heal d (12-04, s40.53–63.4): same-owner Guardians at 70/95/105 read 100/50/50%.
Heal e (12-04, s40.67–63.8): moving the 95 Guardian toward the approach changes its reading to 100%.
Veterancy d (12-04, s40.47–63.2): 40 promotes, east 45 and south 55 stay veterans.
Veterancy e (12-04, s40.73–63.53): the 45 witness promotes when placed on the approach side.
Veterancy g (12-04, s40.27–62.93): both one-way friends stay veterans; the same-owner witness promotes.
"""
from modkit.parts import Script, counted, kindof, square
from checks import engine_healcrate as crates
from checks.engine_objectbatch import clone


STOCK = 'RandomCrate'
RENAMED = 'CNVXRandomZero'
MONEY = 'CNVXRandomMoney'
UNIT = 'CNVXRandomUnit'
HEAL = 'CNVXRandomHeal'
# Extra witnesses (name, owner, offset from crate), and whether to set mutual alliance.
HEAL_SCENES = {
    'h': ((('Heal enemy', 's2', 0, -70),), False),
    'a': ((('Heal enemy', 's2', 0, -70), ('Heal second owner', 's1', 70, 0)), True),
    'd': ((('Heal distance 95', 'p1', 95, 0), ('Heal distance 105', 'p1', 0, -105)), False),
    'e': ((('Heal distance 95', 'p1', -76, -57), ('Heal distance 105', 'p1', 0, -105)), False),
}
VETERANCY = 'CNVXRandomVet'
# Extra witnesses (name, owner, offset from crate), rank mask, and directed relations.
VET_SCENES = {
    'a': ((), 3, ()),
    'd': ((('Vet distance 45', 'p1', 45, 0), ('Vet distance 55', 'p1', 0, -55)), 163, ()),
    'e': ((('Vet distance 45', 'p1', -36, -27), ('Vet distance 55', 'p1', 0, -55)), 147, ()),
    'f': ((('Vet friend', 's1', -32, 24), ('Vet enemy', 's2', -32, -24)), 163,
          (('Friend', 'Friend'), ('Enemy', 'Enemy'))),
    'g': ((('Vet outgoing friend', 's1', -32, 24), ('Vet incoming friend', 's2', -32, -24)), 163,
          (('Friend', 'Neutral'), ('Neutral', 'Friend'))),
}
BOMB = 'CNVXRandomBomb'
SHROUD = 'CNVXRandomShroud'
ATTRIBUTE_SCENES = {
    # Build, crate template, guaranteed USER_1 marker.
    'c': ('CampAttrCtrl', 'CNVXAttrControl', True),
    'r': ('CampRandAttr', 'CNVXRandomAttr', False),
}
JAVELIN = 'AlliedAntiVehicleInfantry'
# Reward checks vary the collector's template or the human player's faction.
SCENES = {'r': (crates.MAN, None), 'j': (JAVELIN, None), 's': (JAVELIN, 'Soviet'), 'v': (crates.TANK, None)}
SOVIET_REWARDS = ((32, 'SovietAntiInfantryInfantry'), (64, 'SovietAntiVehicleInfantry'))


def mission(name='CampRandCrate', template=STOCK, chance=None):
    m = crates.pickup_mission(name, template)
    if template == VETERANCY:
        m.put(crates.MAN, 'switch gun', 0, 40, side='p1', role='near', name='near')
    if template != STOCK:
        crate = clone('Neutral/Crates/RandomCrate.xml', STOCK, template)
        if chance:
            zero = f'{chance}="0.0"'
            assert crate.xml.count(zero) == 1
            crate.xml = crate.xml.replace(zero, f'{chance}="100.0"', 1)
        m.units.append(crate)
    return m


def healing(m, variant):
    """The forced heal reward should fill the collector and nearby same-owner unit.

    In h and a, both base witnesses start at 50% and sit 70 from the crate. The enemy should stay
    at 50%, and the pickup area should gain no same-owner Peacekeeper. In a,
    also measure a second owner's unit at 70 and verify the mutual alliance
    separately from health. The current model predicts it stays at 50%.
    In d and e, measure same-owner tanks at 70, 95 and 105. Only the bearing of
    the 95 tank changes. The inferred range of 100 predicts that the collector
    and the first two tanks fill in both scenes.
    """
    t = crates.pickup(m)
    collector = m.role('switch man').name
    extras, allied = HEAL_SCENES[variant]
    tanks = [('Heal ally', 'p1', 0, 70), *extras]
    relations = []
    if allied:
        p1, s1, s2 = (m.player(side) for side in ('p1', 's1', 's2'))
        friend, enemy = (2, 0.0, 'Friend'), (0, 0.0, 'Enemy')
        for source, target, relation in ((p1, s1, friend), (s1, p1, friend), (p1, s2, enemy), (s2, p1, enemy)):
            t.scripts[0].do.append(('PLAYER_RELATES_PLAYER', source, target, relation))
        relations = [
            (32, ('UNIT_HEALTH', 'Heal second owner', 2, 100)),
            (64, ('UNIT_HEALTH', 'Heal second owner', 2, 50)),
            (128, ('ENEMY_SIGHTED', collector, 'Friend', s1)),
            (256, ('ENEMY_SIGHTED', 'Heal second owner', 'Friend', p1)),
            (512, ('ENEMY_SIGHTED', collector, 'Enemy', s2)),
        ]
    for name, side, dx, dy in tanks:
        m.put(crates.TANK, 'switch gun', dx, dy, side=side, name=name)
    hurt = []
    for name in (collector, *(name for name, *_ in tanks)):
        hurt.extend([('UNIT_SET_HEALTH', name, 50.0), ('UNIT_CHANGE_OBJECT_STATUS', name, 'NO_ATTACK', 1)])
    t.scripts.extend([
        Script('Test - Heal hurt', [], hurt),
        Script('Test - Heal collector', [], [('SET_UNIT_HEALTH_PERCENTAGE_TO_COUNTER', collector, 'HealOwn')], once=False),
    ])
    t.counters.append(('HealOwn', '拾取血量'))
    if variant in ('d', 'e'):
        # The HUD fits four counters. Bits 0–2 are 100% and bits 3–5 are 50%, in distance order.
        crates.s8.total(t, 'HealWitness', '旁证', [
            (1 << (bit + index), ('UNIT_HEALTH', name, 2, health))
            for bit, health in ((0, 100), (3, 50))
            for index, (name, *_) in enumerate(tanks)
        ])
        t.expect.extend([('拾取血量', 0, 'ever==', 100), ('旁证', 0, 'ever==', 56)])
        crates.pickup_view(m, t)
        return t
    area = 'X crate pickup'
    t.areas[area] = square(*m.site('switch gun'), 160)
    crates.s8.total(t, 'HealWitness', '旁证', [
        (1, ('UNIT_HEALTH', 'Heal ally', 2, 100)),
        (2, ('UNIT_HEALTH', 'Heal enemy', 2, 100)),
        (4, ('PLAYER_HAS_COMPARISON_UNIT_TYPE_IN_TRIGGER_AREA', m.player('p1'), 3, 2, crates.MAN, area)),
        (8, ('UNIT_HEALTH', 'Heal ally', 2, 50)),
        (16, ('UNIT_HEALTH', 'Heal enemy', 2, 50)),
    ] + relations)
    t.expect.extend([('拾取血量', 0, 'ever==', 100),
                     ('旁证', 0, 'ever==', 984 if relations else 17)])
    if relations:
        t.expect.append(('旁证', 0, 'ever==', 977))
    crates.pickup_view(m, t)
    return t


def veterancy(m, variant):
    """Compare distance or owner while keeping a same-owner witness 40 units from the crate.

    In f and g the same-owner veteran should promote while the other owners'
    veterans stay at 80%. Check each directed relation separately in the HUD.
    """
    witnesses, ranks, relations = VET_SCENES[variant]
    for name, side, dx, dy in witnesses:
        m.put(crates.MAN, 'switch gun', dx, dy, side=side, role=name, name=name)
    names = [name for name, *_ in witnesses]
    if not relations:
        return crates.veterancy_pickup(m, names, expected_ranks=ranks)

    collector = m.role('switch man').name
    p1 = m.player('p1')
    setup, controls = [], []
    relation_values = {'Enemy': 0, 'Neutral': 1, 'Friend': 2}
    for index, ((name, side, *_), (outgoing, incoming)) in enumerate(zip(witnesses, relations)):
        other = m.player(side)
        setup += [('PLAYER_RELATES_PLAYER', p1, other, (relation_values[outgoing], 0., outgoing)),
                  ('PLAYER_RELATES_PLAYER', other, p1, (relation_values[incoming], 0., incoming))]
        controls += [(256 << (2 * index), ('ENEMY_SIGHTED', collector, outgoing, other)),
                     (512 << (2 * index), ('ENEMY_SIGHTED', name, incoming, p1))]
    setup += [('UNIT_CHANGE_OBJECT_STATUS', m.role(role).name, 'NO_ATTACK', 1)
              for role in ('switch man', 'low man', 'near', *names)]
    relation_mask = sum(bit for bit, _ in controls)
    t = crates.veterancy_pickup(m, names, expected_ranks=ranks + relation_mask, controls=controls)
    t.scripts[0].do.extend(setup)
    t.expect.append(('旁证', 0, 'ever==', relation_mask))
    return t


def bomb(m):
    """Predict consumption and possible pickup damage, with no damage from the scripted crossing.

    The SDK supplies no damage or range. Observe the collector and equidistant Guardians
    independently. An isolated Guardian takes script damage to verify the witness counter.
    """
    t = crates.pickup(m)
    collector = m.role('switch man').name
    witnesses = []
    walker = m.role('low man').name
    disarm = [collector, walker]
    # The three extra tanks probe a farther distance and whether a high-health target survives.
    for bit, name, lane, side, dy in (
        (1, 'Bomb ally', 'switch', 'p1', 40),
        (2, 'Bomb enemy', 'switch', 's2', -40),
        (4, 'Bomb calibration', 'low', 'p1', 70),
        (512, 'Bomb far ally', 'switch', 'p1', 120),
        (1024, 'Bomb far enemy', 'switch', 's2', -120),
    ):
        m.put(crates.TANK, lane + ' gun', 0, dy, side=side, name=name)
        disarm.append(name)
        witnesses.extend([(bit, ('UNIT_HEALTH', name, 0, 100)), (bit * 16, ('NAMED_DESTROYED', name))])
    heavy = 'Bomb heavy'
    m.put('SovietAntiVehicleVehicleTech3', 'switch gun', 50, 0, side='p1', name=heavy)
    disarm.append(heavy)
    witnesses.extend([(2048, ('UNIT_HEALTH', heavy, 0, 100)), (32768, ('NAMED_DESTROYED', heavy))])
    witnesses.extend([(8, ('UNIT_HEALTH', walker, 0, 100)), (128, ('NAMED_DESTROYED', walker)),
                      (256, ('NAMED_DESTROYED', collector))])
    t.counters.append(('BombOwn', '拾取血量'))
    t.scripts.extend([
        Script('Test - bomb disarm', [], [('UNIT_CHANGE_OBJECT_STATUS', name, 'NO_ATTACK', 1) for name in disarm]),
        Script('Test - bomb collector', [('NAMED_NOT_DESTROYED', collector)],
               [('SET_UNIT_HEALTH_PERCENTAGE_TO_COUNTER', collector, 'BombOwn')], once=False),
        Script('Test - bomb heavy health', [],
               [('SET_UNIT_HEALTH_PERCENTAGE_TO_COUNTER', 'Bomb heavy', 'BombHeavyHP')], once=False),
    ])
    crates.s8.total(t, 'BombWitness', '旁证', witnesses)
    crates.s8.at(t, 'bomb calibration', 7., [('NAMED_DAMAGE', 'Bomb calibration', 100)])
    t.expect.append(('旁证', 0, 'ever==', 4))
    crates.pickup_view(m, t)
    return t


def check(m):
    t = crates.pickup(m)
    for side, label, counter in [('p1', '玩家资金', 'CashOwn'), ('s2', '对手资金', 'CashOther')]:
        t.counters.append((counter, label))
        t.scripts.append(Script(f'Test - {counter}', [],
                                [('SET_PLAYER_MONEY_TO_COUNTER', m.player(side), counter)], once=False))
    t.expect.append(('对手资金', 0, '==', 0))
    crates.pickup_view(m, t)
    return t


def shroud(m):
    """Read local sight, a remote witness, and an independent scripted reveal."""
    t = crates.pickup(m)
    p1 = m.player('p1')
    t.scripts[0].do.remove(('MAP_REVEAL_ALL_PERM', p1))
    x, y = m.site('switch gun')
    witnesses = (('Shroud near', -65, -95), ('Shroud far', 700, -400),
                 ('Shroud calibration', -700, 450), ('Shroud southwest', -1500, -2900),
                 ('Shroud northeast', 2600, 1100))
    for name, dx, dy in witnesses:
        m.put(crates.TANK, 'switch gun', dx, dy, side='s2', name=name)
    units = [name for name, _, _ in witnesses] + [m.role(lane + ' man').name for lane in ('switch', 'low')]
    t.scripts.append(Script('Test - shroud disarm', [], [
        ('UNIT_CHANGE_OBJECT_STATUS', name, 'NO_ATTACK', 1) for name in units]))
    t.waypoints['Shroud calibration'] = (x - 700, y + 450)
    crates.s8.at(t, 'shroud calibration', 7., [
        ('MAP_REVEAL_PERMANENTLY_AT_WAYPOINT', 'Shroud calibration', 90., p1, 'X crate calibration')])
    crates.s8.total(t, 'ShroudSeen', '可见位', [
        (1 << bit, ('NAMED_DISCOVERED', p1, name)) for bit, (name, _, _) in enumerate(witnesses)])
    t.expect.extend([('可见位', 0, 'ever==', bits) for bits in (1, 5, 31)])
    crates.pickup_view(m, t)
    return t


def attribute_mission(variant):
    name, template, marked = ATTRIBUTE_SCENES[variant]
    if not marked:
        return mission(name, template, 'AttributeCrateChance')
    m = crates.pickup_mission(name, template)
    box = clone('Neutral/Crates/AttributeCrate.xml', 'AttributeCrate', template)
    box.xml = box.xml.replace('<AttributeCrateCollide', '<AttributeCrateCollide AttributeModifier="CNVXAttrMarker"')
    box.xml = box.xml.replace('</AssetDeclaration>',
                              '<AttributeModifier id="CNVXAttrMarker" Duration="20s" ModelConditionsSet="USER_1" />'
                              '</AssetDeclaration>')
    m.units.append(box)
    return m


def attribute(m, variant):
    """Calibrate a named modifier marker, then probe the random arm for the stock damage protection."""
    t = crates.pickup(m)
    names = [m.role(lane + ' man').name for lane in ('switch', 'low')]
    near = 'Attribute neighbor'
    m.put(crates.MAN, 'switch gun', 0, 65, side='p1', name=near)
    names.append(near)
    damage = [('NAMED_DAMAGE', name, 20) for name in names]
    restore = [('UNIT_SET_HEALTH', name, 100.) for name in names]
    crates.s8.at(t, 'attribute baseline hit', 7., damage)
    crates.s8.at(t, 'attribute baseline heal', 10., restore)
    crate = m.role('switch cash').name
    marked = ATTRIBUTE_SCENES[variant][2]
    if not marked:
        # Script damage can bypass protection. Match two live weapon sources at the pickup.
        shooters = ['Attribute shooter ' + str(i) for i in range(2)]
        for shooter, dy in zip(shooters, (0, 65)):
            m.put('SovietAntiInfantryInfantry', 'switch gun', 125, dy, side='s2', name=shooter)
        t.scripts.append(Script('Test - attribute hold fire', [], [
            ('UNIT_CHANGE_OBJECT_STATUS', name, 'NO_ATTACK', 1) for name in names + shooters]))
        damage = [('UNIT_CHANGE_OBJECT_STATUS', shooter, 'NO_ATTACK', 0) for shooter in shooters]
        damage += [('NAMED_ATTACK_NAMED', shooter, target) for shooter, target in zip(shooters, (names[0], near))]
        damage.append(('SET_MILLISECOND_TIMER', 'Attribute cease fire', 3.))
        t.scripts.append(Script('Test - attribute cease fire',
                                [('NAMED_DESTROYED', crate), ('TIMER_EXPIRED', 'Attribute cease fire')], [
            ('UNIT_CHANGE_OBJECT_STATUS', name, 'NO_ATTACK', 1) for name in shooters]))
    t.scripts.append(Script('Test - attribute pickup hit', [('NAMED_DESTROYED', crate)], damage))
    wear = [(1 << bit, ('UNIT_HAS_MODELCONDITION', name, 'USER_1')) for bit, name in enumerate(names)]
    if not marked:
        area = 'X attribute pickup'
        t.areas[area] = square(*m.site('switch gun'), 160)
        wear.append((8, ('PLAYER_HAS_COMPARISON_UNIT_TYPE_IN_TRIGGER_AREA',
                         m.player('p1'), 3, 3, crates.MAN, area)))
    crates.s8.total(t, 'AttributeWear', '属性位', wear)
    crates.s8.total(t, 'AttributeHealth', '满血位', [
        (1 << bit, ('UNIT_HEALTH', name, 2, 100)) for bit, name in enumerate(names)])
    t.expect.extend([('满血位', 0, 'ever==', bits) for bits in (7, 0)])
    if marked:
        t.expect.append(('属性位', 0, 'ever==', 1))
    else:
        t.expect.extend([('属性位', 0, '==', 0), ('满血位', 0, 'ever==', 2)])
    crates.pickup_view(m, t)
    if not marked:
        tool, watch = t.bench[0]
        t.bench[0] = tool, dict(watch, seconds=5.)
    return t


def reward(m, variant):
    """Count the reward beside the right-click collector; v tests a Guardian Tank."""
    collector, faction = SCENES[variant]
    if faction:
        m.sides['p1'] = {'playerFaction': f'PlayerTemplate:{faction}'}
    unit = m.role('switch man')
    m.find(unit.name).template = unit.template = collector
    t = crates.pickup(m)
    pickup, control = 'X crate pickup', 'X crate control'
    for area, lane in ((pickup, 'switch'), (control, 'low')):
        t.areas[area] = square(*m.site(lane + ' gun'), 160)
    infantry = kindof('INFANTRY')
    counted('X Crate Infantry', '拾取步兵', t, area=pickup, kind=infantry, player=m.player('p1'), most=4)
    if collector == crates.TANK:
        t.areas['X crate approach'] = square(*m.site('switch gun'), 55)
        witnesses = [(1, ('NAMED_NOT_DESTROYED', unit.name)),
                     (2, ('NAMED_INSIDE_AREA', unit.name, 'X crate approach'))]
        # The low two bits track the named tank. Each met threshold adds four to the count code.
        witnesses += [(4, ('PLAYER_HAS_COMPARISON_UNIT_TYPE_IN_TRIGGER_AREA', m.player('p1'), 3, n, collector, pickup))
                      for n in (1, 2, 3)]
        crates.s8.total(t, 'X Crate Vehicles', '拾取车位', witnesses)
        t.expect.append(('拾取车位', 0, 'ever==', 11))
        crates.pickup_view(m, t)
        return t
    peacekeepers_needed = 2 if collector == crates.MAN else 1
    owners = [(bit, ('PLAYER_HAS_COMPARISON_UNIT_TYPE_IN_TRIGGER_AREA', player, 3, minimum, crates.MAN, pickup))
              for bit, player, minimum in ((1, m.player('p1'), peacekeepers_needed), (2, m.player('s2'), 1),
                                           (4, '<All Players>', peacekeepers_needed))]
    owners.append((8, ('PLAYER_HAS_COMPARISON_UNIT_KIND_IN_TRIGGER_AREA', m.player('p1'), 3, 2, infantry, control)))
    if collector == JAVELIN:
        owners.append((16, ('PLAYER_HAS_COMPARISON_UNIT_TYPE_IN_TRIGGER_AREA', m.player('p1'), 3, 2, JAVELIN, pickup)))
    if faction == 'Soviet':
        m.spawns.update(template for _, template in SOVIET_REWARDS)
        owners.extend((bit, ('PLAYER_HAS_COMPARISON_UNIT_TYPE_IN_TRIGGER_AREA', m.player('p1'), 3, 1, template, pickup))
                      for bit, template in SOVIET_REWARDS)
    crates.s8.total(t, 'X Crate Reward', '奖励位', owners)
    template = m.role('switch cash').template
    unit_reward = template in (STOCK, RENAMED, UNIT)
    if template != UNIT or collector == crates.MAN:
        t.expect.append(('拾取步兵', 0, 'ever==', 2 if unit_reward else 1))
    if collector == crates.MAN:
        t.expect.append(('奖励位', 0, 'ever==', 5 if unit_reward else 0))
    crates.pickup_view(m, t)
    return t


MISSION = {'engine_randomcrate': mission,
           'engine_randomcrate_zero': lambda: mission('CampRandZero', RENAMED),
           'engine_randomcrate_money': lambda: mission('CampRandMoney', MONEY, 'MoneyCrateChance'),
           'engine_randomcrate_unit': lambda: mission('CampRandUnit', UNIT, 'UnitCrateChance'),
           'engine_randomcrate_heal': lambda: mission('CampRandHeal', HEAL, 'HealCrateChance'),
           'engine_randomcrate_vet': lambda: mission('CampRandVet', VETERANCY, 'VeterancyCrateChance'),
           'engine_randomcrate_bomb': lambda: mission('CampRandBomb', BOMB, 'BombCrateChance'),
           'engine_randomcrate_shroud': lambda: mission('CampRandShroud', SHROUD, 'ShroudCrateChance')}
MISSION.update({f'engine_randomcrate_attr_{v}': (lambda v=v: attribute_mission(v)) for v in ATTRIBUTE_SCENES})
CHECKS = {build: {'a': check, **{v: (lambda m, v=v: reward(m, v)) for v in SCENES
                                 if v == 'r' or build == 'engine_randomcrate'}}
          for build in ('engine_randomcrate', 'engine_randomcrate_money')}
CHECKS['engine_randomcrate_unit'] = {v: (lambda m, v=v: reward(m, v)) for v in ('j', 'r', 'v')}
CHECKS['engine_randomcrate_zero'] = {v: (lambda m, v=v: reward(m, v)) for v in ('j', 'r', 'v')}
CHECKS['engine_randomcrate_heal'] = {v: (lambda m, v=v: healing(m, v)) for v in HEAL_SCENES}
CHECKS['engine_randomcrate_vet'] = {v: (lambda m, v=v: veterancy(m, v)) for v in VET_SCENES}
CHECKS['engine_randomcrate_bomb'] = {'a': bomb}
CHECKS['engine_randomcrate_shroud'] = {'a': shroud}
CHECKS.update({f'engine_randomcrate_attr_{v}': {v: (lambda m, v=v: attribute(m, v))} for v in ATTRIBUTE_SCENES})
