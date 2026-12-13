"""A1 (coord 11-28; docs/design/flow/mechanics.md 占点计数 / 燃烧瓶清楼): two design promises, on the range probe map with
retail's civilian AM_Apartments_01 (ContestableGarrisonContain, 5 infantry, the owner its first passenger's, empty ->
the civilians': engine_garrison in).

  pts  seven houses ('Plant 1'..'Plant 7'), each a man south of it, everyone NO_ATTACK. A script total each frame
       (zero, then +1 per house NAMED_OWNED_BY_PLAYER) for the player and s1; at 3 s the player's into 1 2 3, 6 s
       s1's into 6 7, 9 s the player's into 4, 12 s the player's out of 1 (NAMED_EXIT_BUILDING), 15 s s1's in 7
       killed inside (NAMED_KILL), 18 s the player's into 5.
         我占 / 敌占   the totals;  到四   a once script on 我占 >= 4;  够数帧   frames with 我占 >= 4.
       Predicted (engine_garrison: the owner follows the first passenger, the house the civilians' when empty):
       3 0 / 3 2 / 4 2 1 / 3 2 1 (45 frames) / 3 1 / 4 1 1.
  mol  five lanes, a house with three of the player's Peacekeepers put in at the start (NO_ATTACK; 150 health), one
       conscript (SovietAntiInfantryInfantry) 170 south of it, healed back every frame:
         base     s1's, Molotov toggled at 1 s (Command_ToggleMolotovCocktailSpecialPower), NAMED_ATTACK_NAMED at 4 s
         high     s1's, no toggle, the same order (the AK47)
         order    s1's, toggled, no order
         removed  s1's, nothing (does Soviet_1 toggle it itself?)
         switch   Soviet_2's (no AI), nothing
       Digits base 1, high 10, order 100, removed 1000, switch 10000:
         屋内 passengers ENCLOSED;  存活 passengers alive;  切换 the conscript has ANTI_GARRISON;  归属 the house is
         the player's.
       Predicted from the data: the Molotov (AttackRange 200, PreAttackDelay 0.25 s, ClipReloadTime 1.0-1.2 s) lands
       a DamageContainedNugget 50 EXPLOSIVE BURNED on ONE infantry passenger (MaxUnitsToDamage 1), and 15 in a radius
       15 on the house: the passengers die inside one at a time (not thrown out alive: 屋内 == 存活), the house the
       civilians' when the last dies; the AK47 has no contained damage (high stays 3). The toggle's SkirmishAiInfo
       ToggleHint TOGGLE_WEAPON is the AI micro manager's (work/re/l/l4_toggle.md): a unit in no AI team is not
       toggled (removed / switch stay 0) -- INFERRED, the run tells. Bench: as predicted, see AI below.
"""
from maps import probe_range
from modkit.model import status
from modkit.parts import Mission, Script, Test

HOUSE, ALLY, SOV = 'AM_Apartments_01', 'AlliedAntiInfantryInfantry', 'SovietAntiInfantryInfantry'
MOLOTOV = 'Command_ToggleMolotovCocktailSpecialPower'
SPOTS = [('base', 0), ('high', 0), ('order', 0), ('removed', 0), ('switch', 0), ('low', 0), ('base', 600)]
P_STEPS = ((3, 'in', 'p1', (1, 2, 3)), (6, 'in', 's1', (6, 7)), (9, 'in', 'p1', (4,)), (12, 'out', 'p1', (1,)),
           (15, 'kill', 's1', (7,)), (18, 'in', 'p1', (5,)))
M_LANES = {'base': ('s1', True, True), 'high': ('s1', False, True), 'order': ('s1', True, False),
           'removed': ('s1', False, False), 'switch': ('s2', False, False)}
RUN = {'pts': 24.0, 'mol': 45.0}


def _plant(k):
    return f'UNIT - CNV A1Hold Plant {k}'


def _house(lane):
    return f'UNIT - CNV A1Hold House {lane}'


def mission():
    m = Mission(name='CampA1Hold', map=probe_range, units=[], facts={})
    for k, (lane, dx) in enumerate(SPOTS, 1):              # pts
        m.put(HOUSE, lane + ' gun', dx, 1200.0, side='civ', role=f'plant {k}', name=_plant(k))
        for side, x in (('p1', -40.0), ('s1', 40.0)):
            m.put(ALLY if side == 'p1' else SOV, lane + ' gun', dx + x, 1000.0, side=side, role=f'pman {side} {k}',
                  name=f'{_plant(k)} {side}')
    for lane, (side, _, _) in M_LANES.items():             # mol
        m.put(HOUSE, lane + ' gun', 0.0, 300.0, side='civ', role=f'house {lane}', name=_house(lane))
        for j in range(3):
            m.put(ALLY, lane + ' gun', -60.0 + 60.0 * j, 520.0, role=f'pk {lane} {j}', name=f'{_house(lane)} PK {j}')
        m.put(SOV, lane + ' gun', 0.0, 130.0, side=side, role=f'thrower {lane}', name=f'{_house(lane)} Thrower')
    return m


def _total(t, counter, label, rows):
    """counter = sum of the steps whose condition holds this frame (zeroed first)."""
    t.counters.append((counter, label))
    t.scripts.append(Script(f'Test - {counter} zero', [], [('SET_COUNTER', counter, 0)], once=False))
    t.scripts += [Script(f'Test - {counter} {i}', [c], [('INCREMENT_COUNTER', n, counter)], once=False)
                  for i, (n, c) in enumerate(rows)]


def _drop(m, names):
    return [('NAMED_DELETE', n) for n in names]


def pts_test(m):
    t = Test()
    p1, s1 = m.player('p1'), m.player('s1')
    men = [f'{_plant(k)} {s}' for k in range(1, 8) for s in ('p1', 's1')]
    mol = [n for lane in M_LANES for n in [_house(lane), f'{_house(lane)} Thrower']
           + [f'{_house(lane)} PK {j}' for j in range(3)]]
    start = [('MAP_REVEAL_ALL_PERM', p1)] + [('UNIT_CHANGE_OBJECT_STATUS', n, 'NO_ATTACK', 1) for n in men]
    start += _drop(m, mol) + [('SET_MILLISECOND_TIMER', f'Test At {s}', float(s)) for s, *_ in P_STEPS]
    t.scripts.append(Script('Test - start', [], start))
    for s, what, side, ks in P_STEPS:
        do = {'in': lambda k: ('NAMED_GARRISON_SPECIFIC_BUILDING_INSTANTLY', f'{_plant(k)} {side}', _plant(k)),
              'out': lambda k: ('NAMED_EXIT_BUILDING', f'{_plant(k)} {side}'),
              'kill': lambda k: ('NAMED_KILL', f'{_plant(k)} {side}')}[what]
        t.scripts.append(Script(f'Test - at {s}', [('TIMER_EXPIRED', f'Test At {s}')], [do(k) for k in ks]))
    for counter, label, who in (('CNV_A1H_Ours', '我占', p1), ('CNV_A1H_Theirs', '敌占', s1)):
        _total(t, counter, label, [(1, ('NAMED_OWNED_BY_PLAYER', who, _plant(k))) for k in range(1, 8)])
    four = ('COUNTER', 'CNV_A1H_Ours', 3, 4)
    t.counters += [('CNV_A1H_Four', '到四'), ('CNV_A1H_Held', '够数帧')]
    t.scripts += [Script('Test - four', [four], [('INCREMENT_COUNTER', 1, 'CNV_A1H_Four')]),
                  Script('Test - held', [four], [('INCREMENT_COUNTER', 1, 'CNV_A1H_Held')], once=False)]
    t.expect = [('我占', 0, 'ever>=', 4, RUN['pts'])]
    t.bench = [('bench_watch', dict(seconds=RUN['pts'], every=1, sheet=False, lines=4))]
    return t


def mol_test(m, plan=None):
    plan = plan or {lane: (tog, order) for lane, (_, tog, order) in M_LANES.items()}
    t = Test()
    p1 = m.player('p1')
    pts = [n for k in range(1, 8) for n in (_plant(k), f'{_plant(k)} p1', f'{_plant(k)} s1')]
    pks = {lane: [f'{_house(lane)} PK {j}' for j in range(3)] for lane in M_LANES}
    start = [('MAP_REVEAL_ALL_PERM', p1), ('SET_MILLISECOND_TIMER', 'Test Toggle', 1.0),
             ('SET_MILLISECOND_TIMER', 'Test Order', 4.0)] + _drop(m, pts)
    start += [a for lane in M_LANES for n in pks[lane]
              for a in (('UNIT_CHANGE_OBJECT_STATUS', n, 'NO_ATTACK', 1),
                        ('NAMED_GARRISON_SPECIFIC_BUILDING_INSTANTLY', n, _house(lane)))]
    t.scripts.append(Script('Test - start', [], start))
    t.scripts.append(Script('Test - toggle', [('TIMER_EXPIRED', 'Test Toggle')],
                            [('NAMED_USE_COMMANDBUTTON_ABILITY', f'{_house(lane)} Thrower', MOLOTOV)
                             for lane, (tog, _) in plan.items() if tog]))
    t.scripts.append(Script('Test - order', [('TIMER_EXPIRED', 'Test Order')],
                            [('NAMED_ATTACK_NAMED', f'{_house(lane)} Thrower', _house(lane))
                             for lane, (_, order) in plan.items() if order]))
    for lane in M_LANES:
        me = f'{_house(lane)} Thrower'
        t.scripts.append(Script(f'Test - heal {lane}', [('UNIT_HEALTH', me, 0, 100)], [('UNIT_SET_HEALTH', me, 100.0)],
                                once=False))
    step = {lane: 10 ** i for i, lane in enumerate(M_LANES)}
    _total(t, 'CNV_A1H_In', '屋内', [(step[lane], ('UNIT_HAS_OBJECT_STATUS', n, status('ENCLOSED')))
                                    for lane in M_LANES for n in pks[lane]])
    _total(t, 'CNV_A1H_Alive', '存活', [(step[lane], ('NAMED_NOT_DESTROYED', n)) for lane in M_LANES for n in pks[lane]])
    _total(t, 'CNV_A1H_Anti', '切换', [(step[lane], ('UNIT_HAS_OBJECT_STATUS', f'{_house(lane)} Thrower',
                                                     status('ANTI_GARRISON'))) for lane in M_LANES])
    _total(t, 'CNV_A1H_Owner', '归属', [(step[lane], ('NAMED_OWNED_BY_PLAYER', p1, _house(lane))) for lane in M_LANES])
    t.expect = [('屋内', 0, 'ever>=', 1, RUN['mol'])]
    t.bench = [('bench_watch', dict(seconds=RUN['mol'], every=1, sheet=False, lines=4))]
    return t


CLR = {'jav': ('base', 'AlliedAntiVehicleInfantry', True), 'pk': ('high', ALLY, True),
       'duel': ('order', 'AlliedAntiVehicleInfantry', False)}       # lane: (pad, the three attackers, inside silenced)


def clr_mission():
    """clr (A472, A1's dock warehouse): per lane an OD_Warehouse01 (BaseCivilianStructureMedium: 3000 health,
    StructureArmor ROCKET 150 % GUN 50 %) with two of Soviet_2's (no AI) conscripts put in at the start, three
    attackers 200 south told NAMED_ATTACK_NAMED at 2 s: jav three Javelins, pk three Peacekeepers (the two inside
    NO_ATTACK in both), duel three Javelins against a garrison free to fire. 人 (four counter lines only): passengers
    ENCLOSED (jav 1, pk 10, duel 100) + passengers alive (1000, 10000, 100000) + duel attackers alive (1000000);
    血J 血P 血D the houses' health percent.
    Predicted from the data: a Javelin 46.9 dps ROCKET x 150 % -> three take 2000 (to the 33.3 % REALLYDAMAGED line)
    in ~9.5 s, both out alive at once (DamagePercentToUnits none), the house the civilians' then and the order dropped
    (A462: a civilian house is not attacked unforced), ~33 % left; Peacekeepers 26.1 dps GUN x 50 % -> ~51 s; duel:
    the garrison's 254 outranges the Javelin's 175 -- who wins is the sim's fight model (A466: 16/s a conscript)."""
    return _warehouses('CampA1Clr', [(lane, pad, who, 200.0) for lane, (pad, who, _) in CLR.items()])


def _warehouses(name, lanes):
    """Per lane (lane, pad, attacker, distance): an OD_Warehouse01, two of Soviet_2's conscripts by it, three
    attackers `distance` south of its centre."""
    m = Mission(name=name, map=probe_range, units=[], facts={})
    for lane, pad, who, far in lanes:
        m.put('OD_Warehouse01', pad + ' gun', 0.0, 1700.0, side='civ', role=f'wh {lane}', name=_house(lane))
        for j in range(2):
            m.put(SOV, pad + ' gun', -40.0 + 80.0 * j, 1950.0, side='s2', role=f'in {lane} {j}',
                  name=f'{_house(lane)} In {j}')
        for j in range(3):
            m.put(who, pad + ' gun', -60.0 + 60.0 * j, 1700.0 - far, role=f'at {lane} {j}', name=f'{_house(lane)} At {j}')
    return m


def clr_test(m, jav=False, pos=False):
    t = Test()
    p1 = m.player('p1')
    ins = {lane: [f'{_house(lane)} In {j}' for j in range(2)] for lane in CLR}
    ats = {lane: [f'{_house(lane)} At {j}' for j in range(3)] for lane in CLR}
    start = [('MAP_REVEAL_ALL_PERM', p1), ('SET_MILLISECOND_TIMER', 'Test Order', 2.0)]
    start += [a for lane, (_, _, mute) in CLR.items() for n in ins[lane]
              for a in ([('UNIT_CHANGE_OBJECT_STATUS', n, 'NO_ATTACK', 1)] if mute else [])
              + [('NAMED_GARRISON_SPECIFIC_BUILDING_INSTANTLY', n, _house(lane))]]
    t.scripts.append(Script('Test - start', [], start))
    t.scripts.append(Script('Test - order', [('TIMER_EXPIRED', 'Test Order')],
                            [('NAMED_ATTACK_NAMED', n, _house(lane)) for lane in CLR for n in ats[lane]]))
    t.bench = [('bench_watch', dict(seconds=RUN['clr'], every=1, sheet=False, lines=4))]
    if pos:                             # A571 H14: where the jav lane's two come out -- 20-wide strips off the house
        cx, cy = m.site(CLR['jav'][0] + ' gun', 0.0, 1700.0)      # centre, x 1..20 from -200, y 1..15 from -200
        for k, n in enumerate(ins['jav']):
            for ax, bands in (('X', 20), ('Y', 15)):
                c = f'CNV_A1C_{ax}{k}'
                t.counters.append((c, f'{ax}{k}'))
                t.scripts.append(Script(f'Test - {c} zero', [], [('SET_COUNTER', c, 0)], once=False))
                for b in range(bands):
                    lo = -200.0 + 20.0 * b
                    box = (cx + lo, cy - 200, cx + lo + 20, cy + 200) if ax == 'X' else \
                        (cx - 200, cy + lo, cx + 200, cy + lo + 20)
                    area = f'CNV A1C {ax}{b}'
                    t.areas[area] = [(box[0], box[1]), (box[2], box[1]), (box[2], box[3]), (box[0], box[3])]
                    t.scripts.append(Script(f'Test - {c} {b}', [('NAMED_INSIDE_AREA', n, area)],
                                            [('SET_COUNTER', c, b + 1)], once=False))
        t.expect = [('X0', 0, 'ever>=', 1, RUN['clr'])]
        return t
    step = {lane: 10 ** i for i, lane in enumerate(CLR)}
    _total(t, 'CNV_A1C_Men', '人', [(step[lane], ('UNIT_HAS_OBJECT_STATUS', n, status('ENCLOSED')))
                                   for lane in CLR for n in ins[lane]]
           + [(1000 * step[lane], ('NAMED_NOT_DESTROYED', n)) for lane in CLR for n in ins[lane]]
           + [(10 ** 6, ('NAMED_NOT_DESTROYED', n)) for n in ats['duel']])
    hp = [(f'CNV_A1C_Hp{k}', f'血{k[0].upper()}') for k in CLR][:2 if jav else 3]
    t.counters += hp
    if jav:                             # A570 clj: 血D's line for the jav lane's Javelins alive
        _total(t, 'CNV_A1C_JavAt', '标活', [(1, ('NAMED_NOT_DESTROYED', n)) for n in ats['jav']])
    t.scripts.append(Script('Test - hp', [], [('SET_UNIT_HEALTH_PERCENTAGE_TO_COUNTER', _house(lane), c)
                                              for lane, (c, _) in zip(CLR, hp)], once=False))
    t.expect = [('人', 0, 'ever>=', 1, RUN['clr'])]
    return t


GAR = {'g150': ('base', 150.0, False), 'g250': ('high', 250.0, False), 'g200': ('order', 200.0, True)}


def gar_mission():
    """gar (A472b: clr's duel, whom the garrison shoots and from when): two of Soviet_2's conscripts put in a warehouse
    at the start, free to fire; three Javelins 150 / 250 south NO_ATTACK, or 200 south ordered on the house at 2 s
    (clr duel). 满150 满250 满200: each Javelin j's frames at full health (the frame it is first hit) x 1000**j;
    活: the Javelins alive, digit 3k + j (lanes 150 250 200, ones first).
    Predicted from the data (SovietAntiInfantryInfantry's AK, garrisoned 16/s on a Javelin, A466; Javelin 100
    health): first hit at frame ~1 (the garrison idle-acquires a foe in reach at once), one Javelin down per ~3 s
    (6.25 s if the two take one each); 250 is in reach from the south seats (~95 off the centre)."""
    return _warehouses('CampA1Fire', [(lane, pad, 'AlliedAntiVehicleInfantry', far)
                                     for lane, (pad, far, _) in GAR.items()])


def gar_test(m):
    t = Test()
    ats = {lane: [f'{_house(lane)} At {j}' for j in range(3)] for lane in GAR}
    start = [('MAP_REVEAL_ALL_PERM', m.player('p1')), ('SET_MILLISECOND_TIMER', 'Test Order', 2.0)]
    start += [('NAMED_GARRISON_SPECIFIC_BUILDING_INSTANTLY', f'{_house(lane)} In {j}', _house(lane))
              for lane in GAR for j in range(2)]
    start += [('UNIT_CHANGE_OBJECT_STATUS', n, 'NO_ATTACK', 1) for lane, (*_, fight) in GAR.items() if not fight
              for n in ats[lane]]
    t.scripts.append(Script('Test - start', [], start))
    t.scripts.append(Script('Test - order', [('TIMER_EXPIRED', 'Test Order')],
                            [('NAMED_ATTACK_NAMED', n, _house(lane)) for lane, (*_, fight) in GAR.items() if fight
                             for n in ats[lane]]))
    for k, lane in enumerate(GAR):
        c = f'CNV_A1G_Full{k}'
        t.counters.append((c, f'满{lane[1:]}'))
        t.scripts += [Script(f'Test - {c} {j}', [('UNIT_HEALTH', n, 3, 100)], [('INCREMENT_COUNTER', 1000 ** j, c)],
                             once=False) for j, n in enumerate(ats[lane])]
    _total(t, 'CNV_A1G_Alive', '活', [(10 ** (3 * k + j), ('NAMED_NOT_DESTROYED', n))
                                     for k, lane in enumerate(GAR) for j, n in enumerate(ats[lane])])
    t.expect = [('活', 0, 'ever>=', 1, RUN['gar'])]
    t.bench = [('bench_watch', dict(seconds=RUN['gar'], every=1, sheet=False, lines=4))]
    return t


IDLE = {'jav': ('base', 'AlliedAntiVehicleInfantry', False), 'con': ('high', SOV, False),
        'mute': ('order', 'AlliedAntiVehicleInfantry', True)}


def idle_mission():
    """idle (A485, A1's P1: do the player's standing infantry take an enemy-garrisoned house by themselves?): gar's
    warehouse with two of Soviet_2's conscripts put in; three of the player's units 150 south, never ordered: jav
    Javelins, con conscripts (A1's recruits), mute Javelins with the two inside NO_ATTACK. 血J 血C 血M the houses'
    health percent, 活 the attackers alive (digit lane x 3 + j).
    Predicted from the data (every one AutoAcquireEnemiesWhenIdle YES, no ATTACK_BUILDINGS; Generals'
    PartitionFilterRejectBuildings lets an idle unit take a structure that can attack): jav and con take the house as
    the garrison opens up (jav ~7 %/s till they die), mute leaves its silent house alone (100 %)."""
    return _warehouses('CampA1Idle', [(lane, pad, who, 150.0) for lane, (pad, who, _) in IDLE.items()])


def idle_test(m):
    t = Test()
    ats = {lane: [f'{_house(lane)} At {j}' for j in range(3)] for lane in IDLE}
    start = [('MAP_REVEAL_ALL_PERM', m.player('p1'))]
    start += [a for lane, (*_, mute) in IDLE.items() for j in range(2) for a in
              ([('UNIT_CHANGE_OBJECT_STATUS', f'{_house(lane)} In {j}', 'NO_ATTACK', 1)] if mute else [])
              + [('NAMED_GARRISON_SPECIFIC_BUILDING_INSTANTLY', f'{_house(lane)} In {j}', _house(lane))]]
    t.scripts.append(Script('Test - start', [], start))
    hp = [(f'CNV_A1I_Hp{k}', f'血{k[0].upper()}') for k in IDLE]
    t.counters += hp
    t.scripts.append(Script('Test - hp', [], [('SET_UNIT_HEALTH_PERCENTAGE_TO_COUNTER', _house(lane), c)
                                              for lane, (c, _) in zip(IDLE, hp)], once=False))
    _total(t, 'CNV_A1I_Alive', '活', [(10 ** (3 * k + j), ('NAMED_NOT_DESTROYED', n))
                                     for k, lane in enumerate(IDLE) for j, n in enumerate(ats[lane])])
    t.expect = [('活', 0, 'ever>=', 1, RUN['idle'])]
    t.bench = [('bench_watch', dict(seconds=RUN['idle'], every=1, sheet=False, lines=4))]
    return t


JAV, STOP_BANDS = 'AlliedAntiVehicleInfantry', range(180, 421, 5)
# lane -> (pad, attacker, its way in, its side, its distance off the centre, the two inside NO_ATTACK)
STOP = {'s': ('base', SOV, (0.0, -1.0), 's2', 420, True), 'e': ('high', SOV, (1.0, 0.0), 's2', 420, True),
        'j': ('order', JAV, (0.0, -1.0), 's2', 420, True)}
# A565 stq: stp's j lane (r) once more and one thing changed a lane -- s1's (s), 450 off (d), the two inside firing (m)
STQ = {'r': ('base', JAV, (0.0, -1.0), 's2', 420, True), 's': ('high', JAV, (0.0, -1.0), 's1', 420, True),
       'd': ('order', JAV, (0.0, -1.0), 's2', 450, True), 'm': ('removed', JAV, (0.0, -1.0), 's2', 420, False)}
# A566 str: the j lane with one more thing changed -- a Peacekeeper (p), an untoggled conscript (c), five of the
# player's conscripts inside (g), six Javelins (n). Optional columns: attackers, inside, how many, Molotov toggled
STR = {'p': ('base', ALLY, (0.0, -1.0), 's2', 420, True),
       'c': ('high', SOV, (0.0, -1.0), 's2', 420, True, 1, ALLY, 2, False),
       'g': ('order', JAV, (0.0, -1.0), 's2', 420, True, 1, SOV, 5),
       'n': ('removed', JAV, (0.0, -1.0), 's2', 420, True, 6)}


def _row(v):
    """(pad, who, way, side, off, mute, attackers, inside, how many inside, toggled) with the defaults filled."""
    return v + (1, ALLY, 2, v[1] == SOV)[len(v) - 6:]


def stop_mission(lanes=STOP):
    """stp (A486, a1:hold: where does a thrower stand to hit a warehouse?): per lane an OD_Warehouse01 (Box 55 x 95,
    circle 109.8) with two of the player's Peacekeepers put in NO_ATTACK, one attacker 420 off its centre ordered on it
    at 3 s: s a Soviet_2 conscript Molotov-toggled at 1 s from the south, e the same from the east, j a Javelin from
    the south. 停S 停E 停J: 5 x the bands 'off <= d' (d 180..420 step 5) it stands in, so off ~ 425 - value.
    Predicted (sim: centre gap less both circles, range.in_range): s / e ~ 200 + 110 + the man's radius off (no side
    differs); the box (the gap to the shape) would give e ~55 and s ~15 nearer."""
    m = Mission(name={id(STOP): 'CampA1Stop', id(STQ): 'CampA1Stq'}.get(id(lanes), 'CampA1Str'), map=probe_range,
                units=[], facts={})
    for lane, v in lanes.items():
        pad, who, (ux, uy), side, off, _, men, inside, held, _ = _row(v)
        m.put('OD_Warehouse01', pad + ' gun', 0.0, 1700.0, side='civ', role=f'wh {lane}', name=_house(lane))
        for j in range(held):
            m.put(inside, pad + ' gun', -40.0 * (held - 1) + 80.0 * j, 1950.0, role=f'in {lane} {j}',
                  name=f'{_house(lane)} In {j}')
        for k in range(men):    # a row across the way, the first (counted) on its line
            m.put(who, pad + ' gun', off * ux + 50.0 * k * uy, 1700.0 + off * uy + 50.0 * k * ux, side=side,
                  role=f'at {lane} {k}', name=f'{_house(lane)} At' + (f' {k}' if k else ''))
    return m


def stop_test(m, lanes=STOP):
    t = Test()
    ins = [f'{_house(lane)} In {j}' for lane in lanes for j in range(_row(lanes[lane])[8])]
    start = [('MAP_REVEAL_ALL_PERM', m.player('p1')), ('SET_MILLISECOND_TIMER', 'Test Toggle', 1.0),
             ('SET_MILLISECOND_TIMER', 'Test Order', 3.0)]
    start += [a for n in ins for a in ((('UNIT_CHANGE_OBJECT_STATUS', n, 'NO_ATTACK', 1),)
                                       if lanes[n[-6]][5] else ()) + (('NAMED_GARRISON_SPECIFIC_BUILDING_INSTANTLY', n,
                                                                       n.rsplit(' In ', 1)[0]),)]
    t.scripts.append(Script('Test - start', [], start))
    t.scripts.append(Script('Test - toggle', [('TIMER_EXPIRED', 'Test Toggle')],
                            [('NAMED_USE_COMMANDBUTTON_ABILITY', f'{_house(k)} At', MOLOTOV) for k in lanes
                             if _row(lanes[k])[9]]))
    t.scripts.append(Script('Test - order', [('TIMER_EXPIRED', 'Test Order')],
                            [('NAMED_ATTACK_NAMED', f'{_house(k)} At' + (f' {j}' if j else ''), _house(k))
                             for k in lanes for j in range(_row(lanes[k])[6])]))
    for lane, (pad, _, (ux, uy), *_) in lanes.items():
        x0, y0 = probe_range.LANES[pad][0], probe_range.LANES[pad][1] + 1700.0
        bands = []
        for d in STOP_BANDS:        # the strip from the centre out to d along the lane's axis, 120 wide
            area = f'Test Stop {lane} {d}'
            ends = [(x0 + d * ux - 60.0 * uy, y0 + d * uy - 60.0 * ux), (x0 + 60.0 * uy, y0 + 60.0 * ux)]
            (ax, ay), (bx, by) = ends
            t.areas[area] = [(min(ax, bx), min(ay, by)), (max(ax, bx), min(ay, by)), (max(ax, bx), max(ay, by)),
                             (min(ax, bx), max(ay, by))]
            bands.append((5, ('NAMED_INSIDE_AREA', f'{_house(lane)} At', area)))
        _total(t, f'CNV_A1S_{lane}', f'停{lane.upper()}', bands)
    if lanes is STOP:                   # four lines at most: stq's fourth lane in its place
        _total(t, 'CNV_A1S_In', '屋内', [(10 ** (i // 2), ('UNIT_HAS_OBJECT_STATUS', n, status('ENCLOSED')))
                                        for i, n in enumerate(ins)])
        t.expect = [('屋内', 0, 'ever>=', 1, RUN['stp'])]
    t.bench = [('bench_watch', dict(seconds=RUN['stp'], every=1, sheet=False, lines=4))]
    return t


PICK = {'jav': ('base', 'AlliedAntiVehicleInfantry', 140.0, 165.0), 'pk': ('high', ALLY, 110.0, 135.0),
        'gar': ('order', ALLY, 200.0, 250.0)}


def pick_mission():
    """pri (A487, a1:hold's second wave: an enemy-garrisoned house nearer by centre than a foe on foot -- which goes
    first?): per lane an OD_Warehouse01 (Box 55 x 95) with two of Soviet_2's conscripts put in NO_ATTACK, one more of
    Soviet_2's NO_ATTACK outside (the foe), the player's units never ordered. jav: a Javelin `near` south of the
    house's centre, the foe `far` east of the Javelin; pk: a Peacekeeper the same (reach 145); gar (A1's P1 by
    wash_house): three Peacekeepers put in the player's own warehouse `near` east, the foe `far` south of that one.
    血J 血P 血G the enemy houses' health percent; 兵: per foe (jav ones, pk tens, gar hundreds) alive + at full health.
    Predicted (sim: target.picks takes the nearest by centre; A485: an idle unit takes an occupied house): every lane
    shoots the house first (~7 %/s a Javelin), the foe left at 100 till the house is cleared; a priority for foes on
    foot (or the nearest by gap to the shape) would take the foe first."""
    m = Mission(name='CampA1Pick', map=probe_range, units=[], facts={})
    for lane, (pad, who, near, far) in PICK.items():
        m.put('OD_Warehouse01', pad + ' gun', 0.0, 1700.0, side='civ', role=f'wh {lane}', name=_house(lane))
        for j in range(2):
            m.put(SOV, pad + ' gun', -40.0 + 80.0 * j, 1950.0, side='s2', role=f'in {lane} {j}',
                  name=f'{_house(lane)} In {j}')
        if lane == 'gar':
            m.put('OD_Warehouse01', pad + ' gun', near, 1700.0, side='civ', role='own gar', name=_house('own'))
            m.put(SOV, pad + ' gun', near, 1700.0 - far, side='s2', role='foe gar', name=f'{_house(lane)} Foe')
            for j in range(3):
                m.put(who, pad + ' gun', near - 60.0 + 60.0 * j, 1950.0, role=f'at {lane} {j}',
                      name=f'{_house(lane)} At {j}')
        else:
            m.put(who, pad + ' gun', 0.0, 1700.0 - near, role=f'at {lane}', name=f'{_house(lane)} At 0')
            m.put(SOV, pad + ' gun', far, 1700.0 - near, side='s2', role=f'foe {lane}', name=f'{_house(lane)} Foe')
    return m


def pick_test(m, ret=False):
    """ret (does a shot-at unit turn on whoever hurts it? AIData MaxRetaliateDistance 410, RetaliateFriendsRadius 120;
    the sim has no such rule): the same, the foes free to fire -- the Molotov in gar burns the player's passengers."""
    t = Test()
    ins = [(f'{_house(lane)} In {j}', _house(lane)) for lane in PICK for j in range(2)]
    start = [('MAP_REVEAL_ALL_PERM', m.player('p1'))]
    start += [a for n, h in ins for a in (('UNIT_CHANGE_OBJECT_STATUS', n, 'NO_ATTACK', 1),
                                          ('NAMED_GARRISON_SPECIFIC_BUILDING_INSTANTLY', n, h))]
    start += [('UNIT_CHANGE_OBJECT_STATUS', f'{_house(lane)} Foe', 'NO_ATTACK', 1) for lane in PICK if not ret]
    start += [('NAMED_GARRISON_SPECIFIC_BUILDING_INSTANTLY', f'{_house("gar")} At {j}', _house('own')) for j in range(3)]
    if ret:     # the foes fight: jav / pk's AK takes the man by itself, gar's is toggled at 1 s and sent on the house at 3 s
        foe = f'{_house("gar")} Foe'
        t.scripts.append(Script('Test - arm', [('TIMER_EXPIRED', 'Test Toggle')],
                                [('NAMED_USE_COMMANDBUTTON_ABILITY', foe, MOLOTOV)]))
        t.scripts.append(Script('Test - send', [('TIMER_EXPIRED', 'Test Order')],
                                [('NAMED_ATTACK_NAMED', foe, _house('own'))]))
        start += [('SET_MILLISECOND_TIMER', 'Test Toggle', 1.0), ('SET_MILLISECOND_TIMER', 'Test Order', 3.0)]
    t.scripts.append(Script('Test - start', [], start))
    hp = [(f'CNV_A1P_Hp{k}', f'血{k[0].upper()}', _house(k)) for k in PICK]
    t.counters += [(c, label) for c, label, _ in hp]
    t.scripts.append(Script('Test - hp', [], [('SET_UNIT_HEALTH_PERCENTAGE_TO_COUNTER', n, c) for c, _, n in hp],
                            once=False))
    _total(t, 'CNV_A1P_Foe', '兵', [(10 ** k, c) for k, lane in enumerate(PICK) for c in
                                   (('NAMED_NOT_DESTROYED', f'{_house(lane)} Foe'),
                                    ('UNIT_HEALTH', f'{_house(lane)} Foe', 3, 100))])
    t.expect = [('血G', 0, 'ever>=', 1, RUN['pri'])]
    t.bench = [('bench_watch', dict(seconds=RUN['pri'], every=1, sheet=False, lines=4))]
    return t


RUN['clr'], RUN['gar'], RUN['idle'], RUN['stp'], RUN['pri'] = 75.0, 30.0, 30.0, 20.0, 30.0
MISSION = {'engine_a1hold': mission, 'engine_a1clr': clr_mission, 'engine_a1fire': gar_mission,
           'engine_a1idle': idle_mission, 'engine_a1stop': stop_mission, 'engine_a1pick': pick_mission,
           'engine_a1stq': lambda: stop_mission(STQ), 'engine_a1str': lambda: stop_mission(STR)}
# ai: three of s1's untoggled ordered (does Soviet_1's AI pick the Molotov for an order?), Soviet_2's toggled ordered.
# Bench 11-28 (A431; a swapped run too, CampA1HoldSwp: the lane does not matter): mol and ai, every toggled conscript
# (ordered or not, s1's or s2's) burns its house's three out one at a time, a death about every 6 s (3 x 50), all dead
# inside by ~16 s after the order, the house the civilians' then; 屋内 drops ~2 s before 存活 (the dying body). No
# untoggled one does (the AK47 only; s1's AI toggles nobody in 45 s): mol 33030 33030 101 11010, ai 03330 03330 10001
# 01110 from s19. Toggled and idle (mol order) attacks the house by itself. The simulator agrees on the shot clock
# (A432: the warhead's contained nugget reaches the weapon; an ANTI_GARRISON shooter takes an occupied house idle).
AI = {'base': (True, True), 'high': (False, True), 'order': (False, True), 'removed': (False, True),
      'switch': (True, True)}
CHECKS = {'engine_a1hold': {'pts': pts_test, 'mol': mol_test, 'ai': lambda m: mol_test(m, AI)},
          'engine_a1clr': {'clr': clr_test, 'j': lambda m: clr_test(m, jav=True),
                           'p': lambda m: clr_test(m, pos=True)},       # A571 H14: CampA1ClrP
          'engine_a1fire': {'gar': gar_test}, 'engine_a1idle': {'idl': idle_test},
          'engine_a1stop': {'stp': stop_test}, 'engine_a1stq': {'q': lambda m: stop_test(m, STQ)},  # A565 CampA1StqQ
          'engine_a1str': {'r': lambda m: stop_test(m, STR)},  # A566 CampA1StrR
          'engine_a1pick': {'pri': pick_test, 'ret': lambda m: pick_test(m, True)}}
