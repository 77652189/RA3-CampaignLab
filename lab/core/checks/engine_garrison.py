"""Engine unit test: garrisons (ADR 0019 layer 2; docs/engine/garrison.md) -- who gets into a civilian building, who
owns it, what happens to the passengers when it is hurt, destroyed or contested. Script actions only (the walk to
the door is the AI's: NAMED_GARRISON_SPECIFIC_BUILDING_INSTANTLY).

On the range probe map, six of retail's AM_Apartments_01 (ContestableGarrisonContain, ContainMax 5, infantry only,
neutral and own-player units allowed, enemies and allies not; RequiredClearingObjectStatus CAN_CONTEST_GARRISON;
3000 health), one per lane at '<lane> gun', all the civilians'. Conscripts (SovietAntiInfantryInfantry) in a row
south of each. At IN, ACT and ACT2:

  base     cap      6 of the player's ordered in at IN; ACT one ordered out; ACT2 the rest ordered out
  high     blast    3 in; ACT NAMED_DAMAGE 5000 (the building dies from a hit)
  order    killed   3 in; ACT NAMED_KILL
  removed  worn     3 in; ACT NAMED_DAMAGE 2600 (13 % left); ACT2 NAMED_DAMAGE 200 (under 10 %)
  switch   contest  2 in; ACT an enemy conscript ordered in; ACT2 another enemy conscript, given
                    CAN_CONTEST_GARRISON at the start, ordered in
  low      enemy    1 enemy conscript in at IN; ACT one of the player's ordered in

Counters (four lines fit; "inside" = the lane's conscripts carrying ENCLOSED, ObjectStatusOfContained):
  驻满     cap: inside + 10 if the player owns the building
  伤争敌    worn inside (ones) + contest inside (tens) + enemy-lane inside (hundreds) + 1000 if the enemy owns
           that building
  炸杀     blast inside (ones) + killed inside (tens)
  存活     the blast lane's conscripts alive (ones) + the killed lane's (tens)

The model's answer (RA3-EngineModel ra3model/objects/contain.py, read in RA3 1.13): 驻满 15 / 14 / 0 (five places,
the owner the first passenger's, empty -> the civilians'); 伤争敌 1123 after IN (the enemy refused at ACT, the
player's refused by the enemy's building), 1110 after ACT2 (worn: out under 10 % (REALLYDAMAGED), still in at 13 %;
the contesting one bounces the first passenger and stays out); 炸杀 33 -> 0; 存活 33 -> 3 (a hit that kills ejects
them alive, a script kill kills them).

Bench 11-05 (round 39; the bench's seconds ~1 s ahead of the timers):
  in  CampGarrisonIn_mcp_1105_183705: 驻满 16 (s2-s7), 15 (s8-s13), 0 (s14-); 伤争敌 1123 / 1230 / 1220; 炸杀 33 / 0;
      存活 33 throughout.
  hp  CampGarrisonHp_mcp_1105_183510: 炸楼血 100 -> 0 at s8, 伤楼血 100 -> 13 -> 6; 炸杀, 存活 as above.
So, against the model's first answer: the script's _INSTANTLY entry ignores ContainMax and the relation (six in;
an enemy into the player's building, the player's into the enemy's); the passengers leave at 13 % (ActiveBody's
MaxHealthReallyDamagedPercentage, default 33.3 %, not Generals' 10 %); NAMED_KILL ejects them alive; only the
unit with CAN_CONTEST_GARRISON bounces anyone (the plain enemy stayed beside the player's two; the contesting one
took one out and stayed out). The model was corrected to all of it (RA3-EngineModel contain.py, round 39;
tests/test_objects_bench.py). NAMED_DAMAGE's amount must be an integer: 5000.0 did nothing (health 100 throughout,
run CampGarrisonHp_mcp_1105_183303).
"""
from maps import probe_range
from modkit.model import NOT, status
from modkit.parts import Mission, Script, Test, counted, square

HOUSE, MAN = 'AM_Apartments_01', 'SovietAntiInfantryInfantry'
IN, ACT, ACT2, RUN = 3.0, 9.0, 15.0, 24.0
# lane -> (the player's conscripts, the enemy's conscripts)
LANES = {'base': (6, 0), 'high': (3, 0), 'order': (3, 0), 'removed': (3, 0), 'switch': (2, 2), 'low': (1, 1)}


def _house(lane):
    return f'UNIT - CNV Garrison {lane.title()} House'


def _man(lane, side, k):
    return f'UNIT - CNV Garrison {lane.title()} {side.upper()} {k}'


def mission():
    m = Mission(name='CampGarrison', map=probe_range, units=[], facts={})
    for lane, (ours, theirs) in LANES.items():
        site = f'{lane} gun'
        m.put(HOUSE, site, side='civ', role=f'{lane} house', name=_house(lane))
        for side, n, row in (('p1', ours, -220.0), ('s1', theirs, -300.0)):
            for k in range(n):
                m.put(MAN, site, -150.0 + 60.0 * k, row, side=side, role=f'{lane} {side} {k}',
                      name=_man(lane, side, k))
    return m


def garrison_test(m, hp=False):
    t = Test()
    p1, s1 = m.player('p1'), m.player('s1')
    enclosed = status('ENCLOSED')
    hold = [('UNIT_CHANGE_OBJECT_STATUS', _man(lane, side, k), 'NO_ATTACK', 1)     # no fighting across the lane
            for lane, (ours, theirs) in LANES.items() for side, n in (('p1', ours), ('s1', theirs)) for k in range(n)]
    t.scripts.append(Script('Test - start', [], hold + [
        ('MAP_REVEAL_ALL_PERM', p1),
        ('UNIT_CHANGE_OBJECT_STATUS', _man('switch', 's1', 1), 'CAN_CONTEST_GARRISON', 1),
        ('SET_MILLISECOND_TIMER', 'Test In', IN), ('SET_MILLISECOND_TIMER', 'Test Act', ACT),
        ('SET_MILLISECOND_TIMER', 'Test Act2', ACT2)]))
    go = lambda u, lane: ('NAMED_GARRISON_SPECIFIC_BUILDING_INSTANTLY', u, _house(lane))   # noqa: E731
    out = lambda u: ('NAMED_EXIT_BUILDING', u)                                              # noqa: E731
    at_in = [go(_man(lane, 'p1', k), lane) for lane in ('base', 'high', 'order', 'removed', 'switch')
             for k in range(LANES[lane][0])] + [go(_man('low', 's1', 0), 'low')]
    at_act = [out(_man('base', 'p1', 0)), ('NAMED_DAMAGE', _house('high'), 5000), ('NAMED_KILL', _house('order')),
              ('NAMED_DAMAGE', _house('removed'), 2600), go(_man('switch', 's1', 0), 'switch'),
              go(_man('low', 'p1', 0), 'low')]
    at_act2 = [out(_man('base', 'p1', k)) for k in range(1, 6)] + [
        ('NAMED_DAMAGE', _house('removed'), 200), go(_man('switch', 's1', 1), 'switch')]
    t.scripts += [Script('Test - in', [('TIMER_EXPIRED', 'Test In')], at_in),
                  Script('Test - act', [('TIMER_EXPIRED', 'Test Act')], at_act),
                  Script('Test - act2', [('TIMER_EXPIRED', 'Test Act2')], at_act2)]
    def lane_rows(lane, step, owner=None):
        ours, theirs = LANES[lane]
        rows = [(step, ('UNIT_HAS_OBJECT_STATUS', _man(lane, side, k), enclosed))
                for side, n in (('p1', ours), ('s1', theirs)) for k in range(n)]
        if owner:
            rows.append((step * 10, ('NAMED_OWNED_BY_PLAYER', owner, _house(lane))))
        return rows

    if hp:                              # the hp check: the blast and worn buildings' health instead
        counted('CNV_Garrison_HighHp', '炸楼血', t, health=_house('high'))
        counted('CNV_Garrison_WornHp', '伤楼血', t, health=_house('removed'))
    lines = [] if hp else [('CNV_Garrison_Cap', '驻满', lane_rows('base', 1, p1)),
                           ('CNV_Garrison_Mix', '伤争敌', lane_rows('removed', 1) + lane_rows('switch', 10)
                            + lane_rows('low', 100, s1))]
    for c, label, rows in lines + [('CNV_Garrison_Die', '炸杀', lane_rows('high', 1) + lane_rows('order', 10))]:
        t.counters.append((c, label))
        t.scripts.append(Script(f'Test - {c} zero', [], [('SET_COUNTER', c, 0)], once=False))
        t.scripts += [Script(f'Test - {c} {i}', [cond], [('INCREMENT_COUNTER', step, c)], once=False)
                      for i, (step, cond) in enumerate(rows)]
    c = 'CNV_Garrison_Alive'
    t.counters.append((c, '存活'))
    t.scripts.append(Script(f'Test - {c} zero', [], [('SET_COUNTER', c, 0)], once=False))
    t.scripts += [Script(f'Test - {c} {lane} {k}', [('NAMED_NOT_DESTROYED', _man(lane, 'p1', k))],
                         [('INCREMENT_COUNTER', step, c)], once=False)
                  for lane, step in (('high', 1), ('order', 10)) for k in range(3)]
    # judged loosely here (the bench's seconds run ~1 s ahead of the timers); the side-by-side test holds the rest
    t.expect = [('炸杀' if hp else '驻满', 0, 'ever>=', 11, ACT - 1), ('存活', 0, 'ever>=', 33, IN + 2)]
    t.bench = [('bench_watch', dict(seconds=RUN, every=1, sheet=False, lines=len(t.counters)))]
    return t


DEL_LANES = ('high', 'order', 'removed')


def del_test(m):
    """R3 step X 4 (ADR 0032 5): what becomes of the passengers when their building goes without dying. Three of the
    player's conscripts in at IN in each of three lanes (the house is then the player's: the first passenger's); at
    ACT the high lane's house NAMED_DELETE, the order lane's SELL_OBJECT, the removed lane's left as it is (control).
    2000 money set at the start (a sale pays something if 资金 moves).

      删卖  passengers ENCLOSED: high (ones) + order (tens) + removed (hundreds)
      存活  passengers alive: high (ones) + order (tens)
      楼    high house not destroyed (1) + order house not destroyed (10) + order house SOLD (100) + order house the
            player's (1000)
      资金  the player's money"""
    t = Test()
    p1 = m.player('p1')
    enclosed = status('ENCLOSED')
    hold = [('UNIT_CHANGE_OBJECT_STATUS', _man(lane, 'p1', k), 'NO_ATTACK', 1) for lane in DEL_LANES for k in range(3)]
    t.scripts.append(Script('Test - start', [], hold + [
        ('MAP_REVEAL_ALL_PERM', p1), ('PLAYER_SET_MONEY', p1, 2000),
        ('SET_MILLISECOND_TIMER', 'Test In', IN), ('SET_MILLISECOND_TIMER', 'Test Act', ACT)]))
    t.scripts += [
        Script('Test - in', [('TIMER_EXPIRED', 'Test In')],
               [('NAMED_GARRISON_SPECIFIC_BUILDING_INSTANTLY', _man(lane, 'p1', k), _house(lane))
                for lane in DEL_LANES for k in range(3)]),
        Script('Test - act', [('TIMER_EXPIRED', 'Test Act')],
               [('NAMED_DELETE', _house('high')), ('SELL_OBJECT', _house('order'))])]
    lines = [
        ('CNV_Garrison_Gone', '删卖', [(step, ('UNIT_HAS_OBJECT_STATUS', _man(lane, 'p1', k), enclosed))
                                     for lane, step in zip(DEL_LANES, (1, 10, 100)) for k in range(3)]),
        ('CNV_Garrison_Alive', '存活', [(step, ('NAMED_NOT_DESTROYED', _man(lane, 'p1', k)))
                                      for lane, step in (('high', 1), ('order', 10)) for k in range(3)]),
        ('CNV_Garrison_House', '楼', [(1, ('NAMED_NOT_DESTROYED', _house('high'))),
                                     (10, ('NAMED_NOT_DESTROYED', _house('order'))),
                                     (100, ('UNIT_HAS_OBJECT_STATUS', _house('order'), status('SOLD'))),
                                     (1000, ('NAMED_OWNED_BY_PLAYER', p1, _house('order')))])]
    for c, label, rows in lines:
        t.counters.append((c, label))
        t.scripts.append(Script(f'Test - {c} zero', [], [('SET_COUNTER', c, 0)], once=False))
        t.scripts += [Script(f'Test - {c} {i}', [cond], [('INCREMENT_COUNTER', step, c)], once=False)
                      for i, (step, cond) in enumerate(rows)]
    t.counters.append(('CNV_Garrison_Money', '资金'))
    t.scripts.append(Script('Test - money', [], [('SET_PLAYER_MONEY_TO_COUNTER', p1, 'CNV_Garrison_Money')],
                            once=False))
    t.expect = [('删卖', 0, 'ever>=', 111, ACT - 1)]
    t.bench = [('bench_watch', dict(seconds=RUN - 8.0, every=1, sheet=False, lines=len(t.counters)))]
    return t


PK, PK_GO, PK_RUN = 'AlliedAntiInfantryInfantry', 3.0, 60.0
PK_LANES = ('base', 'high', 'order', 'removed')    # base: riot shields up, walk in; high: the house at 37 %, attack
HELD = PK_LANES[:3]                     # it; order, removed (pkh's controls): the house at 100 %; conscripts outside


def pk_mission():
    """6 peacekeepers (p1) 450 north of a house 5 conscripts (s1) hold, in two lanes (docs/engine/sim-quickstart.md's
    example on the bench). A566: they were south, at y -50 -- off the map, where a garrison order is taken and an
    attack order is not."""
    m = Mission(name='CampPkGar', map=probe_range, units=[], facts={})
    for lane in PK_LANES:
        m.put(HOUSE, f'{lane} gun', side='civ', role=f'{lane} house', name=_house(lane))
        for side, n, tmpl, row in (('s1', 5, MAN, 150.0 if lane in HELD else -300.0), ('p1', 6, PK, 450.0)):
            for k in range(n):
                m.put(tmpl, f'{lane} gun', -125.0 + 50.0 * k, row, side=side, role=f'{lane} {side} {k}',
                      name=_man(lane, side, k))
    return m


def pk_test(m, near=False, out=False):
    """base: at Go each peacekeeper presses its riot shield (CAN_CONTEST_GARRISON), 1 s later
    NAMED_GARRISON_SPECIFIC_BUILDING into the conscripts' house. high: at Go the house UNIT_SET_HEALTH 37 % and the
    peacekeepers NAMED_ATTACK_NAMED it: they knock it under 33.3 %, the conscripts come out; who fires then.
      盾楼  base conscripts inside (ones) + peacekeepers inside (tens) + 100 if s1 owns the house
      盾活  base conscripts alive (ones) + peacekeepers alive (tens)
      打活  high conscripts alive (ones) + peacekeepers alive (tens) + conscripts inside (hundreds)
      打楼血 the high house's health
      打近  (pkh, in place of 盾楼 盾活; its controls also NAMED_ATTACK_NAMED at Go: order on its held house left at
            100 %, removed on conscript 0 standing in the open 750 off) peacekeepers within 200 of their house: high
            (ones) + order (tens); + 100 while the removed lane's conscript 0 lives
      出活  (pko, in place of 盾楼 盾活: at Go the order house UNIT_SET_HEALTH 30 %, its conscripts come out, and its
            peacekeepers MOVE_NAMED_UNIT_TO 100 north of it, then stand idle in each other's range) order conscripts
            alive (ones) + peacekeepers alive (tens) + conscripts inside (hundreds)"""
    t = Test()
    p1, s1 = m.player('p1'), m.player('s1')
    enclosed = status('ENCLOSED')
    t.scripts.append(Script('Test - start', [], [('MAP_REVEAL_ALL_PERM', p1), ('SET_MILLISECOND_TIMER', 'Test Go', PK_GO),
                                                 ('SET_MILLISECOND_TIMER', 'Test In', PK_GO + 1.0)]
                            + [('NAMED_GARRISON_SPECIFIC_BUILDING_INSTANTLY', _man(lane, 's1', k), _house(lane))
                               for lane in HELD for k in range(5)]))
    pks = lambda lane: [_man(lane, 'p1', k) for k in range(6)]                                  # noqa: E731
    controls = [('NAMED_ATTACK_NAMED', u, x) for lane, x in (('order', _house('order')),
                                                              ('removed', _man('removed', 's1', 0))) for u in pks(lane)]
    t.scripts += [
        Script('Test - go', [('TIMER_EXPIRED', 'Test Go')],
               [('NAMED_USE_COMMANDBUTTON_ABILITY', u, 'Command_ToggleRiotShieldSpecialPower') for u in pks('base')]
               + [('UNIT_SET_HEALTH', _house('high'), 37.0)]
               + [('NAMED_ATTACK_NAMED', u, _house('high')) for u in pks('high')] + (controls if near else [])
               + ([('UNIT_SET_HEALTH', _house('order'), float(out))]
                  + [('MOVE_NAMED_UNIT_TO', u, 'PkGar Close') for u in pks('order')] if out else [])),
        Script('Test - in', [('TIMER_EXPIRED', 'Test In')],
               [('NAMED_GARRISON_SPECIFIC_BUILDING', u, _house('base')) for u in pks('base')])]

    def rows(lane, inside, steps):      # steps: {side: step}; inside: ENCLOSED, else alive
        return [(step, ('UNIT_HAS_OBJECT_STATUS', _man(lane, side, k), enclosed) if inside
                 else ('NAMED_NOT_DESTROYED', _man(lane, side, k)))
                for side, step in steps.items() for k in range(5 if side == 's1' else 6)]
    both = {'s1': 1, 'p1': 10}
    lines = [('CNV_PkGar_AtAl', '打活', rows('high', False, both) + rows('high', True, {'s1': 100}))]
    if out:
        t.waypoints['PkGar Close'] = m.site('order gun', 0.0, 100.0)
        lines.append(('CNV_PkGar_OutAl', '出活', rows('order', False, both) + rows('order', True, {'s1': 100})))
    elif near:                          # four counter lines at most: 打近 in place of the base lane's two
        for lane in ('high', 'order'):
            t.areas[f'PkGar Near {lane}'] = square(*m.site(f'{lane} gun'), 200.0)
        lines.append(('CNV_PkGar_AtNr', '打近', [(step, ('NAMED_INSIDE_AREA', _man(lane, 'p1', k), f'PkGar Near {lane}'))
                                                for lane, step in (('high', 1), ('order', 10)) for k in range(6)]
                      + [(100, ('NAMED_NOT_DESTROYED', _man('removed', 's1', 0)))]))
    else:
        lines[:0] = [('CNV_PkGar_ShIn', '盾楼', rows('base', True, both)
                      + [(100, ('NAMED_OWNED_BY_PLAYER', s1, _house('base')))]),
                     ('CNV_PkGar_ShAl', '盾活', rows('base', False, both))]
        t.expect = [('盾活', 0, 'ever>=', 65, PK_GO)]
    for c, label, rs in lines:
        t.counters.append((c, label))
        t.scripts.append(Script(f'Test - {c} zero', [], [('SET_COUNTER', c, 0)], once=False))
        t.scripts += [Script(f'Test - {c} {i}', [cond], [('INCREMENT_COUNTER', step, c)], once=False)
                      for i, (step, cond) in enumerate(rs)]
    counted('CNV_PkGar_AtHp', '打楼血', t, health=_house('high'))
    if out:                             # A564 pkp: does anyone shoot the order house above the line (H3)?
        counted('CNV_PkGar_OutHp', '出楼血', t, health=_house('order'))
    t.bench = [('bench_watch', dict(seconds=PK_RUN, every=1, sheet=False, lines=len(t.counters)))]
    return t


# A564: house or garrison? lane -> (house, passengers NO_ATTACK, attackers' row north of its centre, their side, kind);
# five conscripts of the other side hold the house. A565 PKY: side or kind? (apartments, 450 off). A566: the rows were
# south (y 400 - 450 = -50: off the map for base / high / order, the only lanes that never went), now north
PKX = {'base': (HOUSE, True, 450.0, 'p1', PK), 'high': (HOUSE, False, 200.0, 'p1', PK),
       'order': ('OD_Warehouse01', False, 450.0, 'p1', PK), 'removed': ('OD_Warehouse01', False, 250.0, 'p1', PK)}
PKY = {'base': (HOUSE, False, 450.0, 's1', PK), 'high': (HOUSE, False, 450.0, 'p1', MAN),
       'order': (HOUSE, False, 450.0, 's1', MAN), 'removed': (HOUSE, False, 450.0, 'p1', PK)}


def _foe(side):
    return 's1' if side == 'p1' else 'p1'


def pkx_mission(lanes=PKX, name=None):
    """Per lane a house five conscripts hold and 6 attackers of the other side on a row north of it (PKX / PKY)."""
    m = Mission(name=name or ('CampPkGx' if lanes is PKX else 'CampPkGy'), map=probe_range, units=[], facts={})
    for lane, (house, _, row, atk, kind) in lanes.items():
        m.put(house, f'{lane} gun', side='civ', role=f'{lane} house', name=_house(lane))
        for side, n, tmpl, y in ((_foe(atk), 5, MAN, row + 150.0), (atk, 6, kind, row)):
            for k in range(n):
                m.put(tmpl, f'{lane} gun', -125.0 + 50.0 * k, y, side=side, role=f'{lane} {side} {k}',
                      name=_man(lane, side, k))
    return m


def pkx_test(m, lanes=PKX, counters=True):
    """At the start the conscripts go in (base's NO_ATTACK), at Go every attacker NAMED_ATTACK_NAMED its lane's
    house. 血B 血H 血O 血R: each house's health."""
    t = Test()
    held = [(lane, _man(lane, _foe(v[3]), k), v[1]) for lane, v in lanes.items() for k in range(5)]
    t.scripts.append(Script('Test - start', [], [('MAP_REVEAL_ALL_PERM', m.player('p1')),
                                                 ('SET_MILLISECOND_TIMER', 'Test Go', PK_GO)]
                            + [a for lane, u, mute in held for a in
                               ([('UNIT_CHANGE_OBJECT_STATUS', u, 'NO_ATTACK', 1)] if mute else [])
                               + [('NAMED_GARRISON_SPECIFIC_BUILDING_INSTANTLY', u, _house(lane))]]))
    t.scripts.append(Script('Test - go', [('TIMER_EXPIRED', 'Test Go')],
                            [('NAMED_ATTACK_NAMED', _man(lane, v[3], k), _house(lane)) for lane, v in lanes.items()
                             for k in range(6)]))
    for lane in lanes if counters else ():
        counted(f'CNV_PkGx_Hp{lane[0].upper()}', f'血{lane[0].upper()}', t, health=_house(lane))
    t.bench = [('bench_watch', dict(seconds=40.0, every=1, sheet=False, lines=4))]
    return t


# A569: pk / pkp's fight after the eject in the open -- lane: (peacekeepers, conscripts), 150 apart, all idle
DUEL = {'base': (1, 1), 'high': (6, 5), 'order': (3, 5)}


def duel_mission():
    m = Mission(name='CampPkDuel', map=probe_range, units=[], facts={})
    for lane, row in DUEL.items():
        for side, n, tmpl, y in (('p1', row[0], PK, 200.0), ('s1', row[1], MAN, 350.0)):
            for k in range(n):
                m.put(tmpl, f'{lane} gun', -125.0 + 50.0 * k, y, side=side, role=f'{lane} {side} {k}',
                      name=_man(lane, side, k))
    return m


def duel_test(m):
    """单维 单动: base's peacekeeper's / conscript's health; 六五 三五: high's / order's peacekeepers alive (tens) +
    conscripts alive (ones)."""
    t = Test()
    t.scripts.append(Script('Test - start', [], [('MAP_REVEAL_ALL_PERM', m.player('p1'))]))
    counted('CNV_PkDuel_Pk', '单维', t, health=_man('base', 'p1', 0))
    counted('CNV_PkDuel_Man', '单动', t, health=_man('base', 's1', 0))
    for lane, label in (('high', '六五'), ('order', '三五')):
        c = f'CNV_PkDuel_{lane}'
        t.counters.append((c, label))
        t.scripts.append(Script(f'Test - {c} zero', [], [('SET_COUNTER', c, 0)], once=False))
        t.scripts += [Script(f'Test - {c} {side} {k}', [('NAMED_NOT_DESTROYED', _man(lane, side, k))],
                             [('INCREMENT_COUNTER', step, c)], once=False)
                      for side, step, n in (('p1', 10, DUEL[lane][0]), ('s1', 1, DUEL[lane][1])) for k in range(n)]
    t.bench = [('bench_watch', dict(seconds=30.0, every=1, sheet=False, lines=len(t.counters)))]
    return t


# A569 H5: does an idle infantryman go after an enemy in sight (200) but out of range (150)? lane: (centre distance,
# the conscript NO_ATTACK); one peacekeeper, one conscript
IDLE = {'base': (150.0, False), 'high': (175.0, False), 'order': (195.0, False), 'removed': (195.0, True)}


def idle_mission():
    m = Mission(name='CampPkIdle', map=probe_range, units=[], facts={})
    for lane, (d, _) in IDLE.items():
        for side, tmpl, y in (('p1', PK, 200.0), ('s1', MAN, 200.0 + d)):
            m.put(tmpl, f'{lane} gun', 0.0, y, side=side, role=f'{lane} {side} 0', name=_man(lane, side, 0))
    return m


def idle_test(m):
    """维B 维H 维O 维R: per lane the conscript's health + 1000 while the peacekeeper is hurt."""
    t = Test()
    t.scripts.append(Script('Test - start', [], [('MAP_REVEAL_ALL_PERM', m.player('p1'))]
                            + [('UNIT_CHANGE_OBJECT_STATUS', _man(lane, 's1', 0), 'NO_ATTACK', 1)
                               for lane, (_, mute) in IDLE.items() if mute]))
    for lane in IDLE:
        c = f'CNV_PkIdle_{lane[0].upper()}'
        t.scripts.append(Script(f'Test - {c} zero', [], [('SET_COUNTER', c, 0)], once=False))
        counted(c, f'维{lane[0].upper()}', t, health=_man(lane, 's1', 0))
        t.scripts.append(Script(f'Test - {c} hurt', [('UNIT_HEALTH', _man(lane, 'p1', 0), 0, 100)],
                                [('INCREMENT_COUNTER', 1000, c)], once=False))
    t.bench = [('bench_watch', dict(seconds=30.0, every=1, sheet=False, lines=len(t.counters)))]
    return t


# A570 H7 / H8: after the house they were ordered on empties, who goes after its men? lane: (attackers, men NO_ATTACK)
VOID = {'base': (PK, False), 'high': (PK, True), 'order': ('AlliedAntiVehicleInfantry', False),
        'removed': ('AlliedAntiVehicleInfantry', True)}


def void_mission():
    return pkx_mission({lane: (HOUSE, mute, 450.0, 'p1', kind) for lane, (kind, mute) in VOID.items()}, 'CampPkVoid')


def void_test(m):
    """At the start five conscripts go in (NO_ATTACK where the lane says), at Go the house UNIT_SET_HEALTH 37 % and
    six attackers NAMED_ATTACK_NAMED it. 活B 活H 活O 活R: men alive (ones) + attackers alive (tens) + men inside
    (hundreds)."""
    t = pkx_test(m, {lane: (HOUSE, mute, 450.0, 'p1', kind) for lane, (kind, mute) in VOID.items()}, counters=False)
    t.scripts.append(Script('Test - hurt', [('TIMER_EXPIRED', 'Test Go')],
                            [('UNIT_SET_HEALTH', _house(lane), 37.0) for lane in VOID]))
    enclosed = status('ENCLOSED')
    for lane in VOID:
        c = f'CNV_PkVoid_{lane[0].upper()}'
        t.counters.append((c, f'活{lane[0].upper()}'))
        t.scripts.append(Script(f'Test - {c} zero', [], [('SET_COUNTER', c, 0)], once=False))
        t.scripts += [Script(f'Test - {c} {side} {k} {step}', [cond(_man(lane, side, k))],
                             [('INCREMENT_COUNTER', step, c)], once=False)
                      for side, n, step, cond in (
                          ('s1', 5, 1, lambda u: ('NAMED_NOT_DESTROYED', u)),
                          ('p1', 6, 10, lambda u: ('NAMED_NOT_DESTROYED', u)),
                          ('s1', 5, 100, lambda u: ('UNIT_HAS_OBJECT_STATUS', u, enclosed))) for k in range(n)]
    return t


def voidh_test(m):
    """A572: do the unmuted men shoot the peacekeepers from inside before the eject? 活B 活H as v; 血B 血H: one digit a
    peacekeeper (k-th from the right for the k-th), its health in tenths, as pkg_test."""
    t = void_test(m)
    t.counters = [c for c in t.counters if c[1] in ('活B', '活H')]
    t.scripts = [s for s in t.scripts if not s.name.startswith(('Test - CNV_PkVoid_O', 'Test - CNV_PkVoid_R'))]
    for lane in ('base', 'high'):
        c = f'CNV_PkVoidH_{lane[0].upper()}'
        t.counters.append((c, f'血{lane[0].upper()}'))
        t.scripts.append(Script(f'Test - {c} zero', [], [('SET_COUNTER', c, 0)], once=False))
        t.scripts += [Script(f'Test - {c} {k} {j}', [('UNIT_HEALTH', _man(lane, 'p1', k), 3, 10 * j)],
                             [('INCREMENT_COUNTER', 10 ** k, c)], once=False) for k in range(6) for j in range(1, 10)]
    return t


def voidc_test(m):
    """A572 ③ H23: the B lane after the eject. 帧: logic frames till latches, the eject (a man not ENCLOSED, x 10**6),
    then a man out FIRING_A (x 1000) and a peacekeeper MOVING (x 1; both bench only); 血B as h; 位05 位23: the
    peacekeepers' 20-wide strips off the house's centre, x 1..20 west to east from -200, y 1..20 north from 0: x * 100
    + y, two a counter (x 10000 the first)."""
    t = voidh_test(m)
    t.counters = [c for c in t.counters if c[1] == '血B']
    t.scripts = [s for s in t.scripts if not s.name.startswith(('Test - CNV_PkVoid_', 'Test - CNV_PkVoidH_H'))]
    men, pks = [_man('base', 's1', k) for k in range(5)], [_man('base', 'p1', k) for k in range(6)]
    loose = lambda u: ('UNIT_HAS_OBJECT_STATUS', u, status('ENCLOSED'), NOT)               # noqa: E731
    out = ('FLAG', 'PkC 1000000', 1)
    t.counters.insert(0, ('CNV_PkVoidC_F', '帧'))
    for step, conds in ((10 ** 6, [[('TIMER_EXPIRED', 'Test Go'), loose(u)] for u in men]),
                        (1000, [[out, loose(u), ('UNIT_HAS_MODELCONDITION', u, 'FIRING_A')] for u in men]),
                        (1, [[out, ('UNIT_HAS_MODELCONDITION', u, 'MOVING')] for u in pks])):
        flag = f'PkC {step}'
        t.scripts[0].do.append(('SET_FLAG', flag, 0))
        t.scripts.append(Script(f'Test - pkc tick {step}', [('FLAG', flag, 0)],
                                [('INCREMENT_COUNTER', step, 'CNV_PkVoidC_F')], once=False))
        t.scripts += [Script(f'Test - pkc latch {step} {i}', c, [('SET_FLAG', flag, 1)]) for i, c in enumerate(conds)]
    cx, cy = m.site('base gun')
    for c, pair in (('05', (0, 5)), ('23', (2, 3))):
        name = f'CNV_PkVoidC_{c}'
        t.counters.append((name, f'位{c}'))
        t.scripts.append(Script(f'Test - {name} zero', [], [('SET_COUNTER', name, 0)], once=False))
        for k, scale in zip(pair, (10000, 1)):
            for ax, step in (('X', 100 * scale), ('Y', scale)):
                for b in range(20):
                    lo = 20.0 * b
                    x0, y0, x1, y1 = (cx - 200 + lo, cy, cx - 180 + lo, cy + 400) if ax == 'X' else \
                        (cx - 200, cy + lo, cx + 200, cy + lo + 20)
                    area = f'PkVoidC {ax}{b}'
                    t.areas[area] = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
                    t.scripts.append(Script(f'Test - {name} {k} {ax}{b}', [('NAMED_INSIDE_AREA', pks[k], area)],
                                            [('INCREMENT_COUNTER', step * (b + 1), name)], once=False))
    return t


def voidj_test(m):
    """A572 H25: do the men put out go after the Javelins only once shot at (a) or anyway (b)? v's O lane as it is, R
    the Javelins NO_ATTACK from the eject (a man not ENCLOSED) on. 位O 位R: men 0 (x 10000) and 1, voidc's 20-wide
    strips (x 1..20 from -200, y 1..20 north from 0); 伤O 伤R: men hurt + Javelins hurt x 10 + Javelins alive x 100."""
    t = void_test(m)
    t.counters, t.scripts = [], [s for s in t.scripts if not s.name.startswith('Test - CNV_')]
    loose = lambda u: ('UNIT_HAS_OBJECT_STATUS', u, status('ENCLOSED'), NOT)               # noqa: E731
    jav = [_man('removed', 'p1', k) for k in range(6)]
    t.scripts += [Script(f'Test - pkj mute {k}', [('TIMER_EXPIRED', 'Test Go'), loose(_man('removed', 's1', k))],
                         [('UNIT_CHANGE_OBJECT_STATUS', u, 'NO_ATTACK', 1) for u in jav]) for k in range(5)]
    for lane in ('order', 'removed'):
        cx, cy = m.site(f'{lane} gun')
        name = f'CNV_PkVoidJ_{lane[0].upper()}'
        t.counters.append((name, f'位{lane[0].upper()}'))
        t.scripts.append(Script(f'Test - {name} zero', [], [('SET_COUNTER', name, 0)], once=False))
        for k, scale in ((0, 10000), (1, 1)):
            for ax, step in (('X', 100 * scale), ('Y', scale)):
                for b in range(20):
                    lo = 20.0 * b
                    x0, y0, x1, y1 = (cx - 200 + lo, cy, cx - 180 + lo, cy + 400) if ax == 'X' else \
                        (cx - 200, cy + lo, cx + 200, cy + lo + 20)
                    area = f'PkVoidJ {lane} {ax}{b}'
                    t.areas[area] = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
                    t.scripts.append(Script(f'Test - {name} {k} {ax}{b}', [('NAMED_INSIDE_AREA', _man(lane, 's1', k), area)],
                                            [('INCREMENT_COUNTER', step * (b + 1), name)], once=False))
        hit = f'CNV_PkVoidJ_H{lane[0].upper()}'
        t.counters.append((hit, f'伤{lane[0].upper()}'))
        t.scripts.append(Script(f'Test - {hit} zero', [], [('SET_COUNTER', hit, 0)], once=False))
        rows = [(1, ('UNIT_HEALTH', _man(lane, 's1', k), 0, 100)) for k in range(5)]
        rows += [(s, c(_man(lane, 'p1', k))) for s, c in ((10, lambda u: ('UNIT_HEALTH', u, 0, 100)),
                                                         (100, lambda u: ('NAMED_NOT_DESTROYED', u))) for k in range(6)]
        t.scripts += [Script(f'Test - {hit} {i}', [c], [('INCREMENT_COUNTER', s, hit)], once=False)
                      for i, (s, c) in enumerate(rows)]
    return t


def voidk_test(m):
    """A573 H26 / A575 H26a: who shoots whom in v's O lane after the eject, in logic frames? 帧: frames since the start
    + the eject's frame (a man not ENCLOSED) x 10000; 血M 血J: a digit a man / Javelin (k-th from the right), its
    health in tenths (as voidh); 屋: the house's health in percent."""
    t = void_test(m)
    t.counters, t.scripts = [('CNV_PkVoidK_T', '帧')], [s for s in t.scripts if not s.name.startswith('Test - CNV_')]
    men, jav = [_man('order', 's1', k) for k in range(5)], [_man('order', 'p1', k) for k in range(6)]
    t.scripts[0].do.append(('SET_FLAG', 'PkK out', 0))
    t.scripts += [Script('Test - pkk tick', [], [('INCREMENT_COUNTER', 1, 'CNV_PkVoidK_T')], once=False),
                  Script('Test - pkk eject', [('FLAG', 'PkK out', 0)], [('INCREMENT_COUNTER', 10000, 'CNV_PkVoidK_T')],
                         once=False)]
    t.scripts += [Script(f'Test - pkk out {k}', [('TIMER_EXPIRED', 'Test Go'),
                                                 ('UNIT_HAS_OBJECT_STATUS', u, status('ENCLOSED'), NOT)],
                         [('SET_FLAG', 'PkK out', 1)]) for k, u in enumerate(men)]
    rows = {'M': [(10 ** k, ('UNIT_HEALTH', u, 3, 10 * j)) for k, u in enumerate(men) for j in range(1, 10)],
            'J': [(10 ** k, ('UNIT_HEALTH', u, 3, 10 * j)) for k, u in enumerate(jav) for j in range(1, 10)],
            'H': [(1, ('UNIT_HEALTH', _house('order'), 3, j)) for j in range(1, 101)]}
    for key, label in (('M', '血M'), ('J', '血J'), ('H', '屋')):
        name = f'CNV_PkVoidK_{key}'
        t.counters.append((name, label))
        t.scripts.append(Script(f'Test - {name} zero', [], [('SET_COUNTER', name, 0)], once=False))
        t.scripts += [Script(f'Test - {name} {i}', [c], [('INCREMENT_COUNTER', s, name)], once=False)
                      for i, (s, c) in enumerate(rows[key])]
    return t


# A573 H26b: how fast do Javelins kill a man 150 off? lane -> (Javelins, the man muted, the Javelins ordered, his side,
# his template); JAVX: is it his owner's AI or his kind?
JAV = {'base': (1, True, False, 's1', MAN), 'high': (1, True, True, 's1', MAN), 'order': (3, True, False, 's1', MAN),
       'removed': (1, False, False, 's1', MAN)}
JAVX = {'base': (1, True, False, 's2', MAN), 'high': (1, True, False, 's1', 'SovietAntiInfantryVehicle'),
        'order': (1, True, False, 's1', 'SovietAntiVehicleInfantry')}


def jav_mission(rows=JAV, name='CampPkJav'):
    m = Mission(name=name, map=probe_range, units=[], facts={})
    for lane, (n, _, _, side, tmpl) in rows.items():
        m.put(tmpl, f'{lane} gun', 0.0, 350.0, side=side, role=f'{lane} s1 0', name=_man(lane, 's1', 0))
        for k in range(n):
            m.put('AlliedAntiVehicleInfantry', f'{lane} gun', -50.0 + 50.0 * k if n > 1 else 0.0, 200.0, side='p1',
                  role=f'{lane} p1 {k}', name=_man(lane, 'p1', k))
    return m


def jav_test(m, frames=False, rows=JAV):
    """血B 血H 血O 血R: the man's health in percent (R: + the Javelin's x 1000); frames: 帧 (logic frames since the
    start: the bench's s is wall clock, ~5.6 frames a second with these 400 scripts) in place of 血H."""
    t = Test()
    t.scripts.append(Script('Test - start', [], [('MAP_REVEAL_ALL_PERM', m.player('p1'))] + [
        ('UNIT_CHANGE_OBJECT_STATUS', _man(lane, 's1', 0), 'NO_ATTACK', 1) for lane, r in rows.items() if r[1]] + [
        ('NAMED_ATTACK_NAMED', _man(lane, 'p1', k), _man(lane, 's1', 0))
        for lane, r in rows.items() if r[2] for k in range(r[0])]))
    if frames:
        t.counters.append(('CNV_PkJav_F', '帧'))
        t.scripts.append(Script('Test - CNV_PkJav_F', [], [('INCREMENT_COUNTER', 1, 'CNV_PkJav_F')], once=False))
    for lane in [lane for lane in rows if not (frames and rows is JAV and lane == 'high')]:
        c = f'CNV_PkJav_{lane[0].upper()}'
        t.counters.append((c, f'血{lane[0].upper()}'))
        t.scripts.append(Script(f'Test - {c} zero', [], [('SET_COUNTER', c, 0)], once=False))
        units = [(1, _man(lane, 's1', 0))] + ([(1000, _man(lane, 'p1', 0))] if lane == 'removed' else [])
        t.scripts += [Script(f'Test - {c} {s} {j}', [('UNIT_HEALTH', u, 3, j)], [('INCREMENT_COUNTER', s, c)], once=False)
                      for s, u in units for j in range(1, 101)]
    t.bench = [('bench_watch', dict(seconds=30.0, every=1, sheet=False, lines=4))]
    return t


# A572 H25b: how far off the back do men put out go after idle Javelins? lane -> the Javelins' row north of the centre
BACK_ROW = {'base': 200.0, 'high': 230.0, 'order': 260.0, 'removed': 300.0}


def back_mission():
    m = Mission(name='CampPkBack', map=probe_range, units=[], facts={})
    for lane, row in BACK_ROW.items():
        m.put(HOUSE, f'{lane} gun', side='civ', role=f'{lane} house', name=_house(lane))
        for side, n, tmpl, y in (('s1', 5, MAN, -150.0), ('p1', 6, 'AlliedAntiVehicleInfantry', row)):
            for k in range(n):
                m.put(tmpl, f'{lane} gun', -125.0 + 50.0 * k, y, side=side, role=f'{lane} {side} {k}',
                      name=_man(lane, side, k))
    return m


def back_test(m):
    """Five conscripts (s1) NO_ATTACK (no fire from inside; gone once out) in an apartment at 37 %, six Javelins
    NO_ATTACK on a row north of it (BACK_ROW), no orders; at Go NAMED_DAMAGE 300 puts the men out (a set health alone
    does not: A564 pko). 追B 追H 追O 追R: man k a digit (x 10**k), 0 under 40 north of the centre, +1 each
    20 past it (9: past 200), + Javelins alive x 100000. Only the near rows chased: the sight's reach (b1); all: they
    step toward them first (b3); the nearest first, the rest after: they follow (b2)."""
    t = Test()
    men = {lane: [_man(lane, 's1', k) for k in range(5)] for lane in BACK_ROW}
    t.scripts.append(Script('Test - start', [], [('MAP_REVEAL_ALL_PERM', m.player('p1')),
                                                 ('SET_MILLISECOND_TIMER', 'Test Go', PK_GO)]
                            + [('UNIT_CHANGE_OBJECT_STATUS', u, 'NO_ATTACK', 1)
                               for lane in BACK_ROW for u in men[lane] + [_man(lane, 'p1', k) for k in range(6)]]
                            + [a for lane in BACK_ROW for a in
                               [('NAMED_GARRISON_SPECIFIC_BUILDING_INSTANTLY', u, _house(lane)) for u in men[lane]]
                               + [('UNIT_SET_HEALTH', _house(lane), 37.0)]]))
    t.scripts.append(Script('Test - go', [('TIMER_EXPIRED', 'Test Go')],
                            [('NAMED_DAMAGE', _house(lane), 300) for lane in BACK_ROW]))
    for lane in BACK_ROW:
        cx, cy = m.site(f'{lane} gun')
        c = f'CNV_PkBack_{lane[0].upper()}'
        t.counters.append((c, f'追{lane[0].upper()}'))
        t.scripts.append(Script(f'Test - {c} zero', [], [('SET_COUNTER', c, 0)], once=False))
        for j in range(9):
            area = f'PkBack {lane} {j}'
            y0 = cy + 40.0 + 20.0 * j
            t.areas[area] = [(cx - 300, y0), (cx + 300, y0), (cx + 300, cy + 500), (cx - 300, cy + 500)]
            t.scripts += [Script(f'Test - {c} {k} {j}', [('NAMED_INSIDE_AREA', u, area)],
                                 [('INCREMENT_COUNTER', 10 ** k, c)], once=False) for k, u in enumerate(men[lane])]
        t.scripts += [Script(f'Test - {c} jav {k}', [('NAMED_NOT_DESTROYED', _man(lane, 'p1', k))],
                             [('INCREMENT_COUNTER', 100000, c)], once=False) for k in range(6)]
    t.bench = [('bench_watch', dict(seconds=30.0, every=1, sheet=False, lines=4))]
    return t


def pkf_test(m):
    """A571 ③ H17: pkp in logic frames. Each counter counts every frame by each step until its latch: the first of
    the order lane's peacekeepers to show it (走火 MOVING 1000 / FIRING_A 1; bench only, the simulator has neither),
    伤 the order house under 50 % (1000) / a peacekeeper under 100 % (1), 近 within 190 (10**6) / 150 (1000) /
    120 (1) of the house centre (square areas), and 出楼血."""
    t, pks, house = pk_test(m, out=50), [_man('order', 'p1', k) for k in range(6)], _house('order')
    t.counters, t.scripts = [], [s for s in t.scripts if not s.name.startswith('Test - CNV_')]
    latches = {'走火': [(1000, lambda u: ('UNIT_HAS_MODELCONDITION', u, 'MOVING')),
                       (1, lambda u: ('UNIT_HAS_MODELCONDITION', u, 'FIRING_A'))],
               '伤': [(1000, None), (1, lambda u: ('UNIT_HEALTH', u, 0, 100))],
               '近': [(10 ** 6, 190.0), (1000, 150.0), (1, 120.0)]}
    for c, (label, steps) in enumerate(latches.items()):
        t.counters.append((f'CNV_PkF_{c}', label))
        for step, how in steps:
            flag = f'PkF {c} {step}'
            t.scripts[0].do.append(('SET_FLAG', flag, 0))
            t.scripts.append(Script(f'Test - pkf tick {c} {step}', [('FLAG', flag, 0)],
                                    [('INCREMENT_COUNTER', step, f'CNV_PkF_{c}')], once=False))
            if how is None:
                conds = [('UNIT_HEALTH', house, 0, 50)]
            elif isinstance(how, float):
                t.areas[f'PkF Near {how:.0f}'] = square(*m.site('order gun'), how)
                conds = [('NAMED_INSIDE_AREA', u, f'PkF Near {how:.0f}') for u in pks]
            else:
                conds = [how(u) for u in pks]
            t.scripts += [Script(f'Test - pkf latch {c} {step} {i}', [cond], [('SET_FLAG', flag, 1)])
                          for i, cond in enumerate(conds)]
    t.counters.append(('CNV_PkGar_OutHp', '出楼血'))
    return t


def pkg_test(m):
    """A571 ③ H18: pkp's peacekeepers' health each second. 维血: one digit a peacekeeper of the order lane (k-th
    digit from the right for the k-th), its health in tenths (0 dead .. 9 at 90 % or more); with 出活 and 出楼血."""
    t = pk_test(m, out=50)
    gone = ('Test - CNV_PkGar_AtAl', 'Test - count CNV_PkGar_AtHp')
    t.counters = [('CNV_PkG_Hp', '维血')] + [c for c in t.counters if c[0] in ('CNV_PkGar_OutAl', 'CNV_PkGar_OutHp')]
    t.scripts = [s for s in t.scripts if not s.name.startswith(gone)]
    t.scripts.append(Script('Test - pkg zero', [], [('SET_COUNTER', 'CNV_PkG_Hp', 0)], once=False))
    t.scripts += [Script(f'Test - pkg {k} {j}', [('UNIT_HEALTH', _man('order', 'p1', k), 3, 10 * j)],
                         [('INCREMENT_COUNTER', 10 ** k, 'CNV_PkG_Hp')], once=False)
                  for k in range(6) for j in range(1, 10)]
    t.bench = [('bench_watch', dict(seconds=PK_RUN, every=1, sheet=False, lines=3))]
    return t


# A571 ③ H18a: does each passenger take the foe nearest its own seat? lane: (west, east) peacekeepers' (dx, dy) off
# the house five conscripts hold, standing; base: west nearer by centre, high: east, order: west alone
SEAT = {'base': ((-150.0, 200.0), (150.0, 210.0)), 'high': ((-150.0, 210.0), (150.0, 200.0)),
        'order': ((-150.0, 200.0),)}


def seat_mission():
    m = Mission(name='CampPkSeat', map=probe_range, units=[], facts={})
    for lane, spots in SEAT.items():
        m.put(HOUSE, f'{lane} gun', side='civ', role=f'{lane} house', name=_house(lane))
        for k in range(5):
            m.put(MAN, f'{lane} gun', -100.0 + 50.0 * k, -300.0, side='s1', role=f'{lane} s1 {k}', name=_man(lane, 's1', k))
        for k, (dx, dy) in enumerate(spots):
            m.put(PK, f'{lane} gun', dx, dy, side='p1', role=f'{lane} p1 {k}', name=_man(lane, 'p1', k))
    return m


def seat_test(m):
    """At the start the conscripts go in. 分B 分H: west's health in 5 % steps x 100 + east's (20 = 100 %, 0 dead);
    单O: order's lone peacekeeper's health."""
    t = Test()
    t.scripts.append(Script('Test - start', [], [('MAP_REVEAL_ALL_PERM', m.player('p1'))]
                            + [('NAMED_GARRISON_SPECIFIC_BUILDING_INSTANTLY', _man(lane, 's1', k), _house(lane))
                               for lane in SEAT for k in range(5)]))
    for lane in ('base', 'high'):
        c = f'CNV_PkSeat_{lane[0].upper()}'
        t.counters.append((c, f'分{lane[0].upper()}'))
        t.scripts.append(Script(f'Test - {c} zero', [], [('SET_COUNTER', c, 0)], once=False))
        t.scripts += [Script(f'Test - {c} {k} {j}', [('UNIT_HEALTH', _man(lane, 'p1', k), 3, 5 * j)],
                             [('INCREMENT_COUNTER', step, c)], once=False)
                      for k, step in ((0, 100), (1, 1)) for j in range(1, 21)]
    counted('CNV_PkSeat_O', '单O', t, health=_man('order', 'p1', 0))
    t.bench = [('bench_watch', dict(seconds=30.0, every=1, sheet=False, lines=3))]
    return t


# A571 #15: which way do men put out of a house step? lane: (the Javelins' (dx, dy) off the house -- None: none, the
# house UNIT_SET_HEALTH 30 % at Go --, the men's (dx, dy) before they go in); o: attackers south / north / east,
# men north / south / north; w: attackers south, men west / east / south; attackers west, men north
OUT = {'o': {'base': ((0.0, -350.0), (0.0, 250.0)), 'high': ((0.0, 400.0), (0.0, -250.0)),
             'order': ((400.0, 0.0), (0.0, 250.0)), 'removed': (None, (0.0, 250.0))},
       'w': {'base': ((0.0, -350.0), (-250.0, 0.0)), 'high': ((0.0, -350.0), (250.0, 0.0)),
             'order': ((0.0, -350.0), (0.0, -250.0)), 'removed': ((-400.0, 0.0), (0.0, 250.0))}}
OUT_AT = (0.0, 300.0)


def out_mission(v='o'):
    m = Mission(name='CampPkOut' + ('' if v == 'o' else v.upper()), map=probe_range, units=[], facts={})
    for lane, (off, (mx, my)) in OUT[v].items():
        m.put(HOUSE, f'{lane} gun', *OUT_AT, side='civ', role=f'{lane} house', name=_house(lane))
        for k in range(5):
            along = -100.0 + 50.0 * k
            m.put(MAN, f'{lane} gun', OUT_AT[0] + mx + (0.0 if mx else along), OUT_AT[1] + my + (along if mx else 0.0),
                  side='s2', role=f'{lane} s2 {k}', name=_man(lane, 's2', k))
        for k in range(6 if off else 0):
            along = -125.0 + 50.0 * k
            dx, dy = (off[0] + along, off[1]) if off[0] == 0 else (off[0], along)
            m.put('AlliedAntiVehicleInfantry', f'{lane} gun', OUT_AT[0] + dx, OUT_AT[1] + dy, side='p1',
                  role=f'{lane} p1 {k}', name=_man(lane, 'p1', k))
    return m


def out_test(m, v='o'):
    """At the start Soviet_2's (no AI) five go in NO_ATTACK; at Go the house UNIT_SET_HEALTH 37 % and the Javelins
    NAMED_ATTACK_NAMED it (no attackers: 30 %). 散B 散H 散O 散R: the five men north of the centre by more than 30
    (x 1000), south (x 100), east (x 10), west (x 1), + 10000 each within the square of half-side 100."""
    t, lanes = Test(), {lane: off for lane, (off, _) in OUT[v].items()}
    men = {lane: [_man(lane, 's2', k) for k in range(5)] for lane in lanes}
    t.scripts.append(Script('Test - start', [], [('MAP_REVEAL_ALL_PERM', m.player('p1')),
                                                 ('SET_MILLISECOND_TIMER', 'Test Go', PK_GO)]
                            + [a for lane in lanes for u in men[lane] for a in
                               (('UNIT_CHANGE_OBJECT_STATUS', u, 'NO_ATTACK', 1),
                                ('NAMED_GARRISON_SPECIFIC_BUILDING_INSTANTLY', u, _house(lane)))]))
    t.scripts.append(Script('Test - go', [('TIMER_EXPIRED', 'Test Go')],
                            [('UNIT_SET_HEALTH', _house(lane), 37.0 if off else 30.0) for lane, off in lanes.items()]
                            + [('NAMED_ATTACK_NAMED', _man(lane, 'p1', k), _house(lane))
                               for lane, off in lanes.items() if off for k in range(6)]))
    for lane in lanes:
        cx, cy = m.site(f'{lane} gun', *OUT_AT)
        boxes = {1000: (cx - 400, cy + 30, cx + 400, cy + 400), 100: (cx - 400, cy - 400, cx + 400, cy - 30),
                 10: (cx + 30, cy - 400, cx + 400, cy + 400), 1: (cx - 400, cy - 400, cx - 30, cy + 400),
                 10000: (cx - 100, cy - 100, cx + 100, cy + 100)}
        c = f'CNV_PkOut_{lane[0].upper()}'
        t.counters.append((c, f'散{lane[0].upper()}'))
        t.scripts.append(Script(f'Test - {c} zero', [], [('SET_COUNTER', c, 0)], once=False))
        for step, (x0, y0, x1, y1) in boxes.items():
            area = f'PkOut {lane} {step}'
            t.areas[area] = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
            t.scripts += [Script(f'Test - {c} {step} {k}', [('NAMED_INSIDE_AREA', u, area)],
                                 [('INCREMENT_COUNTER', step, c)], once=False) for k, u in enumerate(men[lane])]
    t.bench = [('bench_watch', dict(seconds=30.0, every=1, sheet=False, lines=4))]
    return t


def outx_test(m):
    """o's lanes, read finer: 位0 位2 (high's men 0 and 2) 位B (base's man 0): the 20-wide strip it stands in, x * 100
    + y (11 = 0..20 off the centre, as a1clr p); 伤: men hurt, high (ones) + base (tens), + Javelins alive, high
    (x 100) + base (x 1000) -- do the men step off only when shot at?"""
    t = out_test(m)
    t.counters, t.scripts = [], [s for s in t.scripts if not s.name.startswith('Test - CNV_')]
    for c, (lane, k) in enumerate((('high', 0), ('high', 2), ('base', 0))):
        name, (cx, cy) = f'CNV_PkOutX_{c}', m.site(f'{lane} gun', *OUT_AT)
        t.counters.append((name, f'位{"02B"[c]}'))
        t.scripts.append(Script(f'Test - {name} zero', [], [('SET_COUNTER', name, 0)], once=False))
        for ax, step in (('X', 100), ('Y', 1)):
            for b in range(20):
                lo = -200.0 + 20.0 * b
                x0, y0, x1, y1 = (cx + lo, cy - 200, cx + lo + 20, cy + 200) if ax == 'X' else \
                    (cx - 200, cy + lo, cx + 200, cy + lo + 20)
                area = f'PkOutX {lane} {ax}{b}'
                t.areas[area] = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
                t.scripts.append(Script(f'Test - {name} {ax}{b}', [('NAMED_INSIDE_AREA', _man(lane, 's2', k), area)],
                                        [('INCREMENT_COUNTER', step * (b + 1), name)], once=False))
    rows = [(s, ('UNIT_HEALTH', _man(lane, 's2', k), 0, 100)) for lane, s in (('high', 1), ('base', 10)) for k in range(5)]
    rows += [(s, ('NAMED_NOT_DESTROYED', _man(lane, 'p1', k))) for lane, s in (('high', 100), ('base', 1000))
             for k in range(6)]
    t.counters.append(('CNV_PkOutX_Hit', '伤'))
    t.scripts.append(Script('Test - CNV_PkOutX_Hit zero', [], [('SET_COUNTER', 'CNV_PkOutX_Hit', 0)], once=False))
    t.scripts += [Script(f'Test - CNV_PkOutX_Hit {i}', [cond], [('INCREMENT_COUNTER', s, 'CNV_PkOutX_Hit')], once=False)
                  for i, (s, cond) in enumerate(rows)]
    return t


def outy_test(m):
    """A572 (side by side how?): the base lane's five men each read: the 10-wide strip it stands in off the house's
    centre, x * 100 + y (11 = 0..10 east / north), outx_test's 位 finer; 位01 位23: man 0 (1) x 10000 + man 1 (3), 位4."""
    t = out_test(m)
    t.counters, t.scripts = [], [s for s in t.scripts if not s.name.startswith('Test - CNV_')]
    cx, cy = m.site('base gun', *OUT_AT)
    for k in range(5):
        name, scale = f'CNV_PkOutY_{k // 2}', 10000 if k % 2 == 0 and k < 4 else 1
        if scale > 1 or k == 4:
            t.counters.append((name, '位' + ('01', '23', '4')[k // 2]))
            t.scripts.append(Script(f'Test - {name} zero', [], [('SET_COUNTER', name, 0)], once=False))
        for ax, step in (('X', 100 * scale), ('Y', scale)):
            for b in range(20):
                lo = -100.0 + 10.0 * b
                x0, y0, x1, y1 = (cx + lo, cy - 200, cx + lo + 10, cy + 200) if ax == 'X' else \
                    (cx - 200, cy + lo, cx + 200, cy + lo + 10)
                area = f'PkOutY {ax}{b}'
                t.areas[area] = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
                t.scripts.append(Script(f'Test - CNV_PkOutY {k} {ax}{b}', [('NAMED_INSIDE_AREA', _man('base', 's2', k), area)],
                                        [('INCREMENT_COUNTER', step * (b + 1), name)], once=False))
    return t


# A572 H24: off what do attackers on a house stop -- its box or its circle, for the peacekeeper's shotgun (dealt at
# its own position) or for the house? lane: (house, attackers); five muted conscripts hold it, at 100 % throughout
STOP = {'base': (HOUSE, PK), 'high': ('OD_Warehouse01', PK), 'order': (HOUSE, 'AlliedAntiVehicleInfantry'),
        'removed': ('OD_Warehouse01', 'AlliedAntiVehicleInfantry')}


# A572 H24 narrowed: which of the compound Geometries are circles? An enemy (s1) Allied power plant (five Shapes side by
# side), a Kremlin artillery dome (two stacked); garrisonable, held as STOP's: CCHouse03, ST_Theater_02 (side by side)
PLANT = {'base': ('AlliedPowerPlant', PK), 'high': ('CCHouse03', PK), 'order': ('KR_ArtilleryDome', PK),
         'removed': ('ST_Theater_02', PK)}
# and Hammers (aipullpctlo, aicrush1: 4 Hammers on a power plant 12 peacekeepers ring): the plant, the warehouse's one
# box, an Allied construction yard (four Shapes), the apartment
HAMMER = 'SovietAntiVehicleVehicleTech1'
TANK = {'base': ('AlliedPowerPlant', HAMMER), 'high': ('OD_Warehouse01', HAMMER),
        'order': ('AlliedConstructionYard', HAMMER), 'removed': (HOUSE, HAMMER)}
HELD_ONLY = ('CCHouse03', 'ST_Theater_02', 'OD_Warehouse01', HOUSE)


def stop_mission(lanes=STOP, name='CampPkStop'):
    m = pkx_mission({lane: (house, True, 450.0, 'p1', kind) for lane, (house, kind) in lanes.items()
                     if lanes is STOP or house in HELD_ONLY}, name)
    for lane, (house, kind) in lanes.items() if lanes is not STOP else ():
        if house not in HELD_ONLY:
            m.put(house, f'{lane} gun', side='s1', role=f'{lane} house', name=_house(lane))
            for k in range(6):
                m.put(kind, f'{lane} gun', -125.0 + 50.0 * k, 450.0, side='p1', role=f'{lane} p1 {k}',
                      name=_man(lane, 'p1', k))
    return m


def stop_test(m, lanes=STOP):
    """At Go six attackers 450 north NAMED_ATTACK_NAMED the house. 停B 停H 停O 停R: the 10-wide strip north of the
    house's centre attacker 2 stands in x 100 + attacker 0's (1 = 100..110, 30 = 390..400; 0 elsewhere)."""
    t = pkx_test(m, {lane: (house, True, 450.0, 'p1', kind) for lane, (house, kind) in lanes.items()
                     if lanes is STOP or house in HELD_ONLY}, counters=False)
    t.scripts += [Script('Test - go s1', [('TIMER_EXPIRED', 'Test Go')], [
        ('NAMED_ATTACK_NAMED', _man(lane, 'p1', k), _house(lane)) for lane, (house, _) in lanes.items()
        if house not in HELD_ONLY for k in range(6)])] if lanes is not STOP else []
    for lane in lanes:
        cx, cy = m.site(f'{lane} gun')
        c = f'CNV_PkStop_{lane[0].upper()}'
        t.counters.append((c, f'停{lane[0].upper()}'))
        t.scripts.append(Script(f'Test - {c} zero', [], [('SET_COUNTER', c, 0)], once=False))
        for b in range(30):
            area = f'PkStop {lane} {b}'
            y0 = cy + 100.0 + 10.0 * b
            t.areas[area] = [(cx - 200, y0), (cx + 200, y0), (cx + 200, y0 + 10), (cx - 200, y0 + 10)]
            t.scripts += [Script(f'Test - {c} {k} {b}', [('NAMED_INSIDE_AREA', _man(lane, 'p1', k), area)],
                                 [('INCREMENT_COUNTER', step * (b + 1), c)], once=False) for k, step in ((2, 100), (0, 1))]
    t.bench = [('bench_watch', dict(seconds=25.0, every=1, sheet=False, lines=4))]
    return t


MISSION = {'engine_garrison': mission, 'engine_pkstop': stop_mission, 'engine_pkplant': lambda: stop_mission(PLANT, 'CampPkPlant'),
           'engine_pktank': lambda: stop_mission(TANK, 'CampPkTank'),
'engine_pkseat': seat_mission, 'engine_pkout': out_mission,
           'engine_pkoutw': lambda: out_mission('w'),'engine_pkvoid': void_mission, 'engine_pkback': back_mission, 'engine_pkjav': jav_mission,
           'engine_pkjavx': lambda: jav_mission(JAVX, 'CampPkJavx'),
           'engine_pkgar': pk_mission, 'engine_pkgx': pkx_mission,
           'engine_pkgy': lambda: pkx_mission(PKY), 'engine_pkduel': duel_mission, 'engine_pkidle': idle_mission}
CHECKS = {'engine_garrison': {'in': garrison_test,      # the mod's name CampGarrisonIn: 15 characters at most
                              'hp': lambda m: garrison_test(m, hp=True),
                              'del': del_test},       # R3 step X 4: CampGarrisonDel
          'engine_pkgar': {'pk': pk_test,             # A563: CampPkGarPk
                           'pkh': lambda m: pk_test(m, near=True),
                           'pko': lambda m: pk_test(m, out=30),
                           'pkp': lambda m: pk_test(m, out=50),       # A564 H3: the house at 50 %
                           'pkf': pkf_test,                           # A571 ③ H17: pkp in logic frames
                           'pkg': pkg_test},                          # A571 ③ H18: pkp's peacekeepers' health
          'engine_pkgx': {'x': pkx_test},            # A564 H1/H3: CampPkGxX
          'engine_pkgy': {'y': lambda m: pkx_test(m, PKY)},   # A565 side or kind: CampPkGyY
          'engine_pkduel': {'d': duel_test},                  # A569: CampPkDuelD
          'engine_pkidle': {'i': idle_test},                  # A569 H5: CampPkIdleI
          'engine_pkseat': {'s': seat_test},                  # A571 ③ H18a: CampPkSeatS
          'engine_pkout': {'o': out_test, 'x': outx_test, 'y': outy_test},   # A571 #15, A572: CampPkOutO / X / Y
          'engine_pkoutw': {'w': lambda m: out_test(m, 'w')},  # A571 #15: CampPkOutWW
          'engine_pkstop': {'s': stop_test},                  # A572 H24: CampPkStopS
          'engine_pkplant': {'p': lambda m: stop_test(m, PLANT)},   # A572 H24 narrowed: CampPkPlantP
          'engine_pktank': {'t': lambda m: stop_test(m, TANK)},     # A572 H24c, Hammers: CampPkTankT
          'engine_pkback': {'b': back_test},                  # A572 H25b: CampPkBackB
          'engine_pkjav': {'j': jav_test, 'f': lambda m: jav_test(m, True)},   # A573 H26b: CampPkJavJ / F
          'engine_pkjavx': {'x': lambda m: jav_test(m, True, JAVX)},             # A573 H26b: CampPkJavxX
          'engine_pkvoid': {'v': void_test, 'h': voidh_test, 'c': voidc_test, 'j': voidj_test, 'f': voidk_test}}              # A570 H7 / H8: CampPkVoidV
