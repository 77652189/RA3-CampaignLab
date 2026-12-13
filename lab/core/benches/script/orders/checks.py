"""Script orders checks and inline scenes."""
from functools import cache
from types import SimpleNamespace


def ally():
    """Ally tests (benches/script/orders/scenes.py#ally). Counted: truck 1 is the ally's (NAMED_OWNED_BY_PLAYER; 0 once it reached the
    exit, where the convoy deletes it), the batches (latched 1 once truck 1 is on the road at approach 1 while truck 2
    still stands at the convoy start -- all at once they leave it within a second or two of each other), truck 3's and
    the player's own tank's health (both start at 50 %).

    Bench 2026-10-27 (no tank yet): the trucks went one by one, 25 s apart (on the road 1, then 2, then 1 as the first got
    off at the exit, then 2 again); the depot left truck 3 at 50 %.

    mended: the player's repair depot mends their own tank (it works); truck 3 -- the ally's -- the question.
    unmended: no depot -- both stay at 50 % (nothing else mends them: the control).
    """
    from modkit.parts import Script, Test, counted, square

    RUN = 90.0


    def setup(m):
        t = Test()
        t.scripts.append(Script('Test - reveal', [], [('MAP_REVEAL_ALL_PERM', m.player('p1'))]))
        trucks = [m.role(f'truck {j}').name for j in (1, 2, 3)]
        tank = m.role('own tank').name
        for n in (trucks[2], tank):
            m.find(n).props['objectInitialHealth'] = 50
        ally = m.player(m.cast['truck 1'].side)
        counted('Test Ally', '1号车归盟友', t, owner=trucks[0], player=ally)
        t.areas['Test Approach'] = square(*m.site('approach 1'), 150.0)
        t.areas['Test Start'] = square(*m.site('convoy start'), 100.0)
        t.counters.append(('Test Batches', '分批了'))
        t.scripts += [Script('Test - batches zero', [], [('SET_COUNTER', 'Test Batches', 0)]),
                      Script('Test - batches', [('NAMED_INSIDE_AREA', trucks[0], 'Test Approach'),
                                                ('NAMED_INSIDE_AREA', trucks[1], 'Test Start')],
                             [('SET_COUNTER', 'Test Batches', 1)])]
        counted('Test Truck 3', '3号车血量', t, health=trucks[2])
        counted('Test Own', '自己坦克血量', t, health=tank)
        t.bench = [('bench_watch', dict(seconds=RUN, every=3, sheet=False, lines=len(t.counters)))]
        return t


    def mended(m):
        t = setup(m)
        t.expect += [('1号车归盟友', 1, 'ever==', 1), ('分批了', 1, 'ever==', 1), ('自己坦克血量', 1, 'ever>=', 90),
                     ('3号车血量', 1, 'ever>=', 90)]
        return t


    def unmended(m):
        t = setup(m)
        t.expect += [('1号车归盟友', 1, 'ever==', 1), ('3号车血量', 1, '<=', 55), ('自己坦克血量', 1, '<=', 55)]
        return t


    # the checks per build (core/modkit/registry.py): build name -> {check name: check(mission) -> Test}
    CHECKS = {
        'ally': {'mended': mended},
        'ally_bare': {'unmended': unmended},
    }
    return dict(CHECKS=CHECKS)


def engine_acts():
    """Retail-campaign actions, batch 1 (round 211; the gaps of `inventory_retail.py --part 脚本动作`, the program read in
    work/re/d/d115_script_semantics.md 10, 11, 13, 18-20, 23). Mission on maps/probe_border.py (level ground, every place
    absolute, as benches/script/control/checks.py#engine_conds); enemy crews on Soviet_4 (a crew on Soviet_1 / 2 / 3 has nobody). Each act on a
    slot of its own (SLOT: clear of probe_range's lanes and start, 800 apart -- beyond a Guardian's sight -- the pair's
    second 150 east). What the simulator predicts is in brackets.

      flow    money: Player_1 and Soviet_5 made allies both ways at the start, both sharing (PLAYER_TOGGLE_RESOURCE_SHARING
              1), all money 0; PLAYER_GIVE_MONEY(Player_1, 1001) at 3 s, (Soviet_5, 1000) at 6 s; Soviet_5 stops sharing at
              9 s; (Player_1, 1000) at 12 s.
              reveal: Soviet_4's 'hide' and 'hide 2' far from every unit of the player's; SHROUD_REVEAL_TO_ALL on 'hide'
              at SWITCH_AT.
              no-AI: the player's 'bait' (SKIRMISH_AI_DO_NOT_ATTACK at the start) and 'bait 2' (without), both NO_ATTACK,
              each 150 from an idle Soviet_4 Guardian of its own.
              autoacquire: the player's crews Sieger and Idler (a Guardian each) 150 from a Soviet_4 power plant each;
              TEAM_ALLOW_AI_AUTOACQUIRE(Sieger, 1) at SWITCH_AT.
              force: the player's 'gunner' and 'friend' (NO_ATTACK) 150 apart; NAMED_ATTACK_NAMED(gunner, friend) at 2 s,
              NAMED_FORCE_ATTACK_NAMED(gunner, friend) at 8 s.
              disable: the player's crew Stuck (one Guardian): NAMED_SET_DISABLED(stuck, EMP, 1) at the start, a move into
              the area SA (300 east) at 2 s, NAMED_SET_DISABLED(stuck, EMP, 0) at 8 s.
              stance: the player's crews Calm / Calm2 / Calm3 (a Guardian each) 150 from Soviet_4's 'mark 1 / 2 / 3'
              (NO_ATTACK): Calm TEAM_SET_STANCE 3 (HOLD_FIRE) at the start, 0 at 12 s; Calm2 nothing; Calm3 the same by
              UNIT_SET_STANCE (benched in round 1xx, docs/engine/stance.md).
              甲钱 / 乙钱 = Player_1's / Soviet_5's money; 友血 = friend's health %
              旗 (every frame) = 1 TEAM_DISCOVERED(Player_1, Hide) 2 NAMED_ATTACKED_BY_OBJECTTYPE(bait, Guardian)
                4 (bait 2, Guardian) 8 (plant 1, Guardian) 16 (plant 2, Guardian) 32 TEAM_INSIDE_AREA_PARTIALLY(Stuck, SA, 0)
                64 NAMED_ATTACKED_BY_OBJECTTYPE(mark 1, Guardian) 128 (mark 2, ...) 256 (mark 3, ...)
                512 TEAM_DISCOVERED(Player_1, Hide2)
              [simulator before this round: 旗 134 from s1 (the hunters' and Calm2's fire), 142 from s7 (plant 1 after the
              switch, INFERRED: the switch lets a structure be taken too), 174 s11 (Stuck in), 494 s13 (Calm, Calm3 fire
              after stance 0), 360 s16 / 40 s28 (the NO_ATTACK ones dead); 友血 falling from s3 (the plain attack fires on
              its own side); money 1001 / 1000 / 2001 (GIVE_MONEY not shared, INFERRED); hide never discovered (d115 18:
              the bit only redraws)]
      BENCH 11-13 (round 211, run_queue; tests/test_simbench.py test_acts_flow_as_the_bench): 甲钱 / 乙钱 / 友血 / 旗
        s1-s4 1001 0 100 134 | s5-s6 1001 1000 100 143 | s7-s8 1001 1000 86 143 | s9 1001 1000 72 175 | s10 2001 1000 72
        175 | s11-s12 2001 1000 58 495 | s13 .. s24 falling to 3 (friend dead, its counter kept), 361 from s14 | s25-s31 41.
        The bench's seconds run 1-2 s ahead of the scripts' timers. Against the prediction: SHROUD_REVEAL_TO_ALL makes the
        far 'hide' discovered by the player from the second it is set (旗&1; 'hide 2' never: &512), not only redrawn; the
        plain NAMED_ATTACK_NAMED on one of its own side fires nothing (友血 100 until the force attack at 8 s). The rest as
        predicted. The simulator fixed to both (simcond TEAM_DISCOVERED, Sim.order_attack). A first run with
        the Calm row off the map's 5000 border and rows across probe_range's lanes read nothing usable (dropped).
    """
    from maps import probe_border
    from modkit.parts import Mission, Script, Test, square, status
    from modkit import benchscript as s8

    TANK, PLANT = 'AlliedAntiVehicleVehicleTech1', 'SovietPowerPlant'
    O = (1300.0, 4300.0)                            # probe_border's 'stop row'
    RUN = {'flow': 30.0}
    SLOT = {'bait': (600.0, 4000.0), 'bait 2': (1400.0, 4000.0), 'sieger': (2200.0, 4000.0), 'idler': (3000.0, 4000.0),
            'force': (3800.0, 4000.0), 'stuck': (600.0, 4700.0), 'calm': (1400.0, 4700.0), 'calm 2': (2200.0, 4700.0),
            'calm 3': (3000.0, 4700.0)}
    GAP = 150.0
    HIDE, HIDE2 = (4500.0, 3000.0), (4500.0, 2200.0)
    SA = (SLOT['stuck'][0] + 300.0, SLOT['stuck'][1])
    SWITCH_AT = 6.0


    def _n(part):
        return f'UNIT - CNV Act {part.title()}'


    def _put(m, template, x, y, **kw):
        m.put(template, 'stop row', x - O[0], y - O[1], **kw)


    def mission():
        m = Mission(name='CampActs', map=probe_border, units=[], facts={})
        m.spawns |= {TANK, PLANT}

        def unit(role, side, template, x, y, crew=None):
            props = {'originalOwner': m.crew(crew, side=side)} if crew else {}
            _put(m, template, x, y, side=side, angle=0.0 if side == 'p1' else 3.1416, name=_n(role), role=role,
                 props=props)

        unit('hide', 's4', TANK, *HIDE, crew='Hide')
        unit('hide 2', 's4', TANK, *HIDE2, crew='Hide2')
        for k, role in enumerate(('bait', 'bait 2'), 1):
            x, y = SLOT[role]
            unit(role, 'p1', TANK, x, y)
            unit(f'hunter {k}', 's4', TANK, x + GAP, y)
        for k, (crew, role) in enumerate((('Sieger', 'sieger'), ('Idler', 'idler')), 1):
            x, y = SLOT[role]
            unit(role, 'p1', TANK, x, y, crew=crew)
            unit(f'plant {k}', 's4', PLANT, x + GAP + 60.0, y)
        x, y = SLOT['force']
        unit('gunner', 'p1', TANK, x, y)
        unit('friend', 'p1', TANK, x + GAP, y)
        unit('stuck', 'p1', TANK, *SLOT['stuck'], crew='Stuck')
        m.waypoint('stuck to', 'Test Act Stuck To', 'stop row', SA[0] - O[0], SA[1] - O[1])
        for k, (crew, role) in enumerate((('Calm', 'calm'), ('Calm2', 'calm 2'), ('Calm3', 'calm 3')), 1):
            x, y = SLOT[role]
            unit(role, 'p1', TANK, x, y, crew=crew)
            unit(f'mark {k}', 's4', TANK, x + GAP, y)
        return m


    def flow(m):
        t = Test()
        p1, s5 = m.player(), m.player('s5')
        name = lambda r: m.role(r).name                                                     # noqa: E731
        na = status('NO_ATTACK')
        t.areas['Test Act SA'] = square(*SA, 100.0)
        t.scripts.append(Script('Test - Act start', [], [
            ('PLAYER_RELATES_PLAYER', p1, s5, (2, 0.0, 'Friend')), ('PLAYER_RELATES_PLAYER', s5, p1, (2, 0.0, 'Friend')),
            ('PLAYER_TOGGLE_RESOURCE_SHARING', p1, 1), ('PLAYER_TOGGLE_RESOURCE_SHARING', s5, 1),
            ('PLAYER_SET_MONEY', p1, 0), ('PLAYER_SET_MONEY', s5, 0),
            *[('UNIT_CHANGE_OBJECT_STATUS', name(r), na, 1)
              for r in ('bait', 'bait 2', 'friend', 'mark 1', 'mark 2', 'mark 3', 'hide', 'hide 2')],
            ('UNIT_CHANGE_OBJECT_STATUS', name('bait'), status('SKIRMISH_AI_DO_NOT_ATTACK'), 1),
            ('NAMED_SET_DISABLED', name('stuck'), 'EMP', 1),
            ('TEAM_SET_STANCE', m.teams['Calm'], 3), ('UNIT_SET_STANCE', name('calm 3'), 3)]))
        s8.at(t, 'two', 2.0, [('NAMED_ATTACK_NAMED', name('gunner'), name('friend')),
                              ('MOVE_NAMED_UNIT_TO', name('stuck'), m.mark('stuck to'))])
        s8.at(t, 'switch', SWITCH_AT, [('UNIT_CHANGE_OBJECT_STATUS', name('hide'), status('SHROUD_REVEAL_TO_ALL'), 1),
                                       ('TEAM_ALLOW_AI_AUTOACQUIRE', m.teams['Sieger'], 1)])
        s8.at(t, 'give1', 3.0, [('PLAYER_GIVE_MONEY', p1, 1001)])
        s8.at(t, 'give2', 6.0, [('PLAYER_GIVE_MONEY', s5, 1000)])
        s8.at(t, 'eight', 8.0, [('NAMED_FORCE_ATTACK_NAMED', name('gunner'), name('friend')),
                                ('NAMED_SET_DISABLED', name('stuck'), 'EMP', 0)])
        s8.at(t, 'unshare', 9.0, [('PLAYER_TOGGLE_RESOURCE_SHARING', s5, 0)])
        s8.at(t, 'twelve', 12.0, [('PLAYER_GIVE_MONEY', p1, 1000), ('TEAM_SET_STANCE', m.teams['Calm'], 0),
                                  ('UNIT_SET_STANCE', name('calm 3'), 0)])
        for counter, label, player in (('CNV_Act_M1', '甲钱', p1), ('CNV_Act_M5', '乙钱', s5)):
            t.counters.append((counter, label))
            t.scripts.append(Script(f'Test - {counter}', [], [('SET_PLAYER_MONEY_TO_COUNTER', player, counter)],
                                    once=False))
        t.counters.append(('CNV_Act_HP', '友血'))
        t.scripts.append(Script('Test - CNV_Act_HP', [], [('SET_UNIT_HEALTH_PERCENTAGE_TO_COUNTER', name('friend'),
                                                           'CNV_Act_HP')], once=False))
        s8.total(t, 'CNV_Act_Flags', '旗', [
            (1, ('TEAM_DISCOVERED', p1, m.teams['Hide'])),
            (2, ('NAMED_ATTACKED_BY_OBJECTTYPE', name('bait'), TANK)),
            (4, ('NAMED_ATTACKED_BY_OBJECTTYPE', name('bait 2'), TANK)),
            (8, ('NAMED_ATTACKED_BY_OBJECTTYPE', name('plant 1'), TANK)),
            (16, ('NAMED_ATTACKED_BY_OBJECTTYPE', name('plant 2'), TANK)),
            (32, ('TEAM_INSIDE_AREA_PARTIALLY', m.teams['Stuck'], 'Test Act SA', 0)),
            (64, ('NAMED_ATTACKED_BY_OBJECTTYPE', name('mark 1'), TANK)),
            (128, ('NAMED_ATTACKED_BY_OBJECTTYPE', name('mark 2'), TANK)),
            (256, ('NAMED_ATTACKED_BY_OBJECTTYPE', name('mark 3'), TANK)),
            (512, ('TEAM_DISCOVERED', p1, m.teams['Hide2']))])
        s8.watch(t, RUN['flow'])
        return t


    MISSION = {'engine_acts': mission}
    CHECKS = {'engine_acts': {'flow': flow}}
    return dict(MISSION=MISSION, CHECKS=CHECKS)


def engine_acts10():
    """Retail-campaign actions, batch 10 (round 221): unit ability buttons pressed by a script, all in one run.
    Mission on maps/probe_border.py ('stop row' offsets as checks/engine_transport.py), everyone the player's, holding
    fire (NO_ATTACK). LOAD (1 s): the crews put in by TEAM_GARRISON_SPECIFIC_BUILDING_INSTANTLY (round 152: the room,
    the relation skipped). PRESS (3 s), MOVE (5 s). What the data predicts is in brackets.
      EJ  SovietSupportBomber_S07 (a01's intro bombers; TransportContain 5 INFANTRY, EjectPassengersSpecialAbilityUpdate
          Height 150, TimePerPassenger 1.25 s, Radius 0) + crew TEJ of 3 conscripts. PRESS:
          NAMED_USE_COMMANDBUTTON_ABILITY Command_ActivateEjectPassengersSpecialPowerUntargeted (75 uses).
          [one out every 1.25 s where the bomber is: in 3 -> 0 by ~7 s]
      EV  SovietAntiGroundAircraft (Twinblade; TransportContain 5) + crew TEV of 3. PRESS: NAMED_USE_COMMANDBUTTON_ABILITY
          Command_SovietAntiGroundAircraftEvacuate (LogicCommand Type EVACUATE, no power; s09's Hinds, 43 uses).
          [lands where it is, all out: timing not in the data]
      SH  JapanAntiVehicleInfantry (Tankbuster). PRESS: Command_ToggleSpiderHole (41 uses; the second ToggleState:
          IMMOBILE_ALLOW_ROTATE NO_ATTACK IMMUNE_TO_BARK IN_SPIDER_HOLE). MOVE 400 east ('far SH'); 9 s: press again;
          10 s: MOVE again. [in the hole 3 s - 9 s, no move while in it; at far SH ~4 s after the second move]
      TB  crew TB = one Bullfrog (SovietAntiAirShip), its passengers crew TBP of 3. PRESS:
          TEAM_USE_COMMANDBUTTON_ABILITY_AT_WAYPOINT(TB, Command_ActivateEjectPassengersSpecialPower, far TB 500 east)
          (51 uses: a05's MCVs, j01 / j02's Bullfrogs, j09's leaps). [as round 152's J: 3 in -> 3 at far TB]
      TT / TP  Tengu (JapanAntiInfantryVehicle) pressed Command_JAIV_Transform (38 uses) / not pressed;
      VT / VP  VX (JapanAntiAirVehicleTech1) pressed Command_JAAVT1_Transform (48 uses) / not pressed. MOVE all four
          1200 east. [TRANSFORMATION_TOGGLE_STATE from the press (round 51); LocomotorSet SUPERSONIC: Tengu 200 against
          100 on the ground, VX 120 against 85 -> TT there ~6 s after the move, TP ~12, VT ~10, VP ~14]
    Counters:
      弹 = EJ in (ENCLOSED) + 10 x EJ out (alive, not ENCLOSED) + 100 x EV in + 1000 x EV out
      队 = TB passengers in + 10 x at far TB
      到 = first time inside its far square (kept): TT + 10 x TP + 100 x VT + 1000 x VP
      态 = TT TRANSFORMATION_TOGGLE_STATE + 10 x VT's + 100 x SH IN_SPIDER_HOLE + 1000 x SH at far SH
      [predicted: 弹 3030 before LOAD, 303 after, 0 -> 30 (EJ out) by ~8 s, EV out -> 3000 sometime; 队 3 -> 30 by ~8 s;
       到 0 -> 1 (~11 s) -> 101 (~15) -> 111 (~17) -> 1111 (~19); 态 0 -> 111 at 3 s -> 11 at 9 s -> 1011 by ~14 s]
      The simulator before round 221: the Twinblade's men never ENCLOSED and never let out, no untargeted eject, the team
      button unknown (队 3 throughout), the transformed ones no faster (TT = TP 13 s).
      BENCH 11-14 (round 221, run_queue; CampActsBtnAll_mcp_1114_043143; tests/test_simbench.py
        test_acts_btn_all_as_the_bench; bench row s_k = mission k + 2): s1 303 3 0 0 | s2 312 1 0 111 | s3 3021 0 0 111 |
        s4 3030 20 0 111 | s5-s6 3030 30 0 111 | s7-s8 3030 30 0 11 | s9-s10 3030 30 1 11 | s11 3030 30 101 11 |
        s12-s14 3030 30 111 1011 | s15-s25 3030 30 1111 1011.
        EJ as predicted (one out every 1.25 s from the press). EV: the men ENCLOSED inside (the XML's ObjectStatusOfContained
        says UNSELECTABLE NO_ATTACK only), all three out together 1-2 s after the press (simgarrison.EVACUATE_DELAY 1.5,
        INFERRED). TB as round 152's J. SH as predicted: the order given in the hole did not move it. TT s9 / VT s11 /
        TP s12 / VP s15: the SUPERSONIC locomotors (simunits.locomotor_of). The simulator after: 弹 / 队 / 态 the same
        every row from s2, 到 within 1 s.
    """
    from maps import probe_border
    from modkit.parts import Mission, Script, Test, square, status
    from modkit import benchscript as s8

    MAN, FROG = 'SovietAntiInfantryInfantry', 'SovietAntiAirShip'
    BOMBER, BLADE = 'SovietSupportBomber_S07', 'SovietAntiGroundAircraft'
    BUSTER, TENGU, VX = 'JapanAntiVehicleInfantry', 'JapanAntiInfantryVehicle', 'JapanAntiAirVehicleTech1'
    O = (1300.0, 4300.0)                            # probe_border's 'stop row'
    # row -> (template, x, y, crew size)
    ROWS = {'EJ': (BOMBER, 700.0, 3900.0, 3), 'EV': (BLADE, 700.0, 4100.0, 3), 'SH': (BUSTER, 700.0, 4300.0, 0),
            'TB': (FROG, 700.0, 4500.0, 3), 'TT': (TENGU, 2200.0, 3900.0, 0), 'TP': (TENGU, 2200.0, 4100.0, 0),
            'VT': (VX, 2200.0, 4300.0, 0), 'VP': (VX, 2200.0, 4500.0, 0)}
    FAR = {'SH': 400.0, 'TB': 500.0, 'TT': 1200.0, 'TP': 1200.0, 'VT': 1200.0, 'VP': 1200.0}
    FAR_R = 200.0
    LOAD, PRESS, MOVE, RUN = 1.0, 3.0, 5.0, 24.0


    def _n(part):
        return f'UNIT - CNV A10 {part}'


    def mission(rows=ROWS, name='CampActsBtn'):
        m = Mission(name=name, map=probe_border, units=[], facts={})
        m.spawns |= {MAN} | {tmpl for tmpl, *_ in rows.values()}
        for row, (tmpl, x, y, n) in rows.items():
            props = {'originalOwner': m.crew('TB')} if row == 'TB' else {}
            m.put(tmpl, 'stop row', x - O[0], y - O[1], angle=0.0, name=_n(row), role=row.lower(), props=props)
            if n:
                c = m.crew(('TBP' if row == 'TB' else f'T{row}'))
                for k in range(n):
                    m.put(MAN, 'stop row', x - 100.0 + 40.0 * k - O[0], y - 90.0 - O[1], angle=0.0,
                          name=_n(f'{row} {k}'), role=f'{row.lower()} {k}', props={'originalOwner': c})
            if row in FAR:
                m.waypoint(f'far {row}', f'CNV A10 Far {row}', 'stop row', x + FAR[row] - O[0], y - O[1])
        return m


    def _men(row):
        return [_n(f'{row} {k}') for k in range({**ROWS, **MARINE}[row][3])]


    def _in(row, w):
        return [(w, ('UNIT_HAS_OBJECT_STATUS', u, status('ENCLOSED'))) for u in _men(row)]


    def all_(m):
        t = Test()
        hold = [('UNIT_CHANGE_OBJECT_STATUS', u, status('NO_ATTACK'), 1) for row in ROWS for u in [_n(row)] + _men(row)]
        s8.at(t, 'hold', 0.1, hold + [('MAP_REVEAL_ALL_PERM', m.player('p1'))])
        s8.at(t, 'load', LOAD, [('TEAM_GARRISON_SPECIFIC_BUILDING_INSTANTLY', m.teams[c], _n(row))
                                for c, row in (('TEJ', 'EJ'), ('TEV', 'EV'), ('TBP', 'TB'))])
        s8.at(t, 'press', PRESS, [
            ('NAMED_USE_COMMANDBUTTON_ABILITY', _n('EJ'), 'Command_ActivateEjectPassengersSpecialPowerUntargeted'),
            ('NAMED_USE_COMMANDBUTTON_ABILITY', _n('EV'), 'Command_SovietAntiGroundAircraftEvacuate'),
            ('NAMED_USE_COMMANDBUTTON_ABILITY', _n('SH'), 'Command_ToggleSpiderHole'),
            ('TEAM_USE_COMMANDBUTTON_ABILITY_AT_WAYPOINT', m.teams['TB'], 'Command_ActivateEjectPassengersSpecialPower',
             m.mark('far TB')),
            ('NAMED_USE_COMMANDBUTTON_ABILITY', _n('TT'), 'Command_JAIV_Transform'),
            ('NAMED_USE_COMMANDBUTTON_ABILITY', _n('VT'), 'Command_JAAVT1_Transform')])
        s8.at(t, 'move', MOVE, [('MOVE_NAMED_UNIT_TO', _n(r), m.mark(f'far {r}')) for r in ('SH', 'TT', 'TP', 'VT', 'VP')])
        s8.at(t, 'out', 9.0, [('NAMED_USE_COMMANDBUTTON_ABILITY', _n('SH'), 'Command_ToggleSpiderHole')])
        s8.at(t, 'again', 10.0, [('MOVE_NAMED_UNIT_TO', _n('SH'), m.mark('far SH'))])
        area = {}
        for row in FAR:
            area[row] = f'Test A10 Far {row}'
            t.areas[area[row]] = square(*m.point(f'far {row}'), FAR_R)
        out = lambda row, w: [(w, ('UNIT_HAS_OBJECT_STATUS', u, status('ENCLOSED'), 'NOT')) for u in _men(row)]  # noqa
        s8.total(t, 'CNV_A10_Out', '弹', _in('EJ', 1) + out('EJ', 10) + _in('EV', 100) + out('EV', 1000))
        s8.total(t, 'CNV_A10_Team', '队', _in('TB', 1) + [(10, ('NAMED_INSIDE_AREA', u, area['TB'])) for u in _men('TB')])
        t.counters.append(('CNV_A10_There', '到'))
        t.scripts += [Script(f'Test - A10 there {r}', [('NAMED_INSIDE_AREA', _n(r), area[r])],
                             [('INCREMENT_COUNTER', w, 'CNV_A10_There')])
                      for r, w in (('TT', 1), ('TP', 10), ('VT', 100), ('VP', 1000))]
        s8.total(t, 'CNV_A10_State', '态', [
            (1, ('UNIT_HAS_OBJECT_STATUS', _n('TT'), status('TRANSFORMATION_TOGGLE_STATE'))),
            (10, ('UNIT_HAS_OBJECT_STATUS', _n('VT'), status('TRANSFORMATION_TOGGLE_STATE'))),
            (100, ('UNIT_HAS_OBJECT_STATUS', _n('SH'), status('IN_SPIDER_HOLE'))),
            (1000, ('NAMED_INSIDE_AREA', _n('SH'), area['SH']))])
        s8.watch(t, RUN)
        return t


    # engine_marine (A327, retail a06: TEAM_GARRISON_SPECIFIC_BUILDING_INSTANTLY puts the president's team in Marine One,
    # NAMED_USE_COMMANDBUTTON_ABILITY Command_Evacuate at the airbase): AlliedMarine1 (TransportContain 5, its CommandSet's
    # Command_Evacuate, Type EVACUATE) and 3 men loaded at LOAD, pressed at PRESS. 弹 = in (ENCLOSED) + 10 x out.
    MARINE = {'MO': ('AlliedMarine1', 700.0, 4100.0, 3)}


    def marine(m):
        t = Test()
        s8.at(t, 'hold', 0.1, [('MAP_REVEAL_ALL_PERM', m.player('p1'))])
        s8.at(t, 'load', LOAD, [('TEAM_GARRISON_SPECIFIC_BUILDING_INSTANTLY', m.teams['TMO'], _n('MO'))])
        s8.at(t, 'press', PRESS, [('NAMED_USE_COMMANDBUTTON_ABILITY', _n('MO'), 'Command_Evacuate')])
        out = [(10, ('UNIT_HAS_OBJECT_STATUS', u, status('ENCLOSED'), 'NOT')) for u in _men('MO')]
        s8.total(t, 'CNV_A10_Marine', '弹', _in('MO', 1) + out)
        s8.frames(t, 'CNV_A10_Frame', '逻辑帧', [])
        s8.watch(t, 12.0, .5)
        return t


    MISSION = {'engine_acts_btn': mission, 'engine_marine': lambda: mission(MARINE, 'CampMarine')}
    CHECKS = {'engine_acts_btn': {'all': all_}, 'engine_marine': {'a': marine}}
    return dict(MISSION=MISSION, CHECKS=CHECKS)


def engine_acts11():
    """Retail-campaign actions, batch 11 (round 223): toggle and evacuate buttons pressed by a script, all in one run.
    Mission on maps/probe_border.py ('stop row' offsets as benches/script/orders/checks.py#engine_acts10), everyone the player's, holding fire
    (NO_ATTACK). LOAD (1 s): the crews put in by TEAM_GARRISON_SPECIFIC_BUILDING_INSTANTLY. PRESS (3 s): every button
    below, the two Kirovs told to MOVE 450 east; BACK (15 s): the toggles pressed again. What the data predicts is in
    brackets.
      DE  JapanLightTransportVehicle (Sudden transport; TransportContain 5 INFANTRY) + crew TDE of 3 conscripts.
          NAMED_USE_COMMANDBUTTON_ABILITY Command_DisguisedEvacuate (LogicCommand Type EVACUATE; j01 / y01, 33 uses).
          [all out where it is, as the Twinblade's EVACUATE: 1-2 s]
      CV  ST_building05 (ContestableGarrisonContain 8) + crew TCV of 3. Command_CivilianStructureEvacuate (EVACUATE; a09's
          Leningrad blocks, 8 uses). [all out]
      JB  JapanBaseDefense pressed Command_JapanBaseDefenseToggleBinaryWeapon (a04 / j-levels, 25 uses: its CommandSet's
          one button; ToggleStatusSpecialAbilityUpdate PackTime 2 s, the second ToggleState GENERIC_TOGGLE_STATE);
      JW  another pressed Command_ToggleBinaryWeapon (a04, 6 uses: the Sickle's button, no module for it here).
          [JB GENERIC_TOGGLE_STATE 3 s - 15 s; JW never. Placed, not built: StructureUnpackUpdate (15 s; the campaign
          override 30 s) may hold the first press -- not known]
      AP  SovietAntiVehicleVehicleTech3 (Apocalypse) Command_ToggleHarpoonSpecialPower (a08, 9 uses). [GENERIC 3-15 s]
      MA  A08_SpecialMirageTank / MT AlliedAntiVehicleVehicleTech3, Command_ToggleMirageField (a08, 7 uses).
          [MA NON_AUTOACQUIRABLE, MT BROADCASTING_INVISIBILITY, 3 s - 15 s]
      KV  SovietBomberAircraft (Kirov) Command_ToggleAfterburners (a09, 12 uses); KP the same, not pressed. [KV GENERIC_
          TOGGLE_STATE + SHROUD_REVEAL_TO_ALL 3-15 s; SwitchLocomotorUpdate NORMAL_UPGRADED 55 against 30 -> KV there
          ~11 s, KP ~18 s; LoseHealthUpdate 200 / s of 6000 while GENERIC: 100 % -> 60 % at 15 s]
    Counters:
      门 = DE men in (ENCLOSED) + 10 x DE men out (alive, not ENCLOSED) + 100 x CV in + 1000 x CV out
      态 = JB GENERIC_TOGGLE_STATE + 10 x JW's + 100 x AP's + 1000 x KV's
      幻 = MA NON_AUTOACQUIRABLE + 10 x MT BROADCASTING_INVISIBILITY + 100 x KV SHROUD_REVEAL_TO_ALL
           + 1000 x KV inside its far square + 2000 x KP inside its
      血 = KV's health %
      [predicted: 门 3030 -> 303 (LOAD) -> 3030 by ~5 s; 态 0 -> 1101 (3 s) -> 0 (15 s); 幻 0 -> 111 (3 s) -> 1111
       (~11 s) -> 1000 (15 s) -> 3000 (~18 s); 血 100 -> 60 (3-15 s)]
      The simulator before round 223: EVACUATE out 1.5 s after the press everywhere, JB toggled, no health lost.
      BENCH 11-14 (round 223, run_queue; CampActsTglAll_mcp_1114_065941; tests/test_simbench.py
        test_acts_tgl_all_as_the_bench; bench row s_k = mission k + 2): s1 303 0 0 100 | s2 3030 1100 111 97 |
        s3 .. 93 | s4 90 | s5 87 | s6 83 | s7 80 | s8 77 | s9 73 | s10 70 | s11 67 | s12 63 | s13 3030 1100 111 60 |
        s14-s24 3030 0 3000 60 | s25 3030 0 3000 61.
        DE / CV: all out within a second of the press (simgarrison.evacuate: only an aircraft waits to land). AP, KV, MA, MT
        as predicted, off by the second press. KV: 200 a second while GENERIC_TOGGLE_STATE (simunits.lose_health), but no
        faster: both Kirovs in their squares s13-s14 (pressed in the frame before its MOVE: standing, see kab). JB: no press
        taken -- the player has no power plant (tower below). s25 61: the Kirov's own heal starting (not tested).
      tower (engine_acts_twr:t, CampActsTwrT): the player has a SovietPowerPlant. BENCH 11-14 塔 s1-s33 1 | s34-s46 11:
        J1's press at 3 s toggles it (a placed tower is not held by its StructureUnpackUpdate), J2's at 35 s too, J3's
        Command_ToggleBinaryWeapon never (no module for that power). So all's JB was short of power (Sim.toggle_press:
        a POWERED structure short of power takes no toggle).
    """
    from maps import probe_border
    from modkit.parts import Mission, Script, Test, square, status
    from modkit import benchscript as s8

    MAN = 'SovietAntiInfantryInfantry'
    O = (1300.0, 4300.0)                            # probe_border's 'stop row'
    # row -> (template, x, y, crew size)
    ROWS = {'DE': ('JapanLightTransportVehicle', 700.0, 3900.0, 3), 'CV': ('ST_building05', 3300.0, 4100.0, 3),
            'JB': ('JapanBaseDefense', 700.0, 4300.0, 0), 'JW': ('JapanBaseDefense', 1100.0, 4300.0, 0),
            'AP': ('SovietAntiVehicleVehicleTech3', 1500.0, 3900.0, 0),
            'MA': ('A08_SpecialMirageTank', 1500.0, 4300.0, 0), 'MT': ('AlliedAntiVehicleVehicleTech3', 1500.0, 4600.0, 0),
            'KV': ('SovietBomberAircraft', 2200.0, 3900.0, 0), 'KP': ('SovietBomberAircraft', 2200.0, 4400.0, 0)}
    CREW_DY = {'DE': -90.0, 'CV': 250.0}
    FAR, FAR_R = 450.0, 100.0
    PRESSES = {'DE': 'Command_DisguisedEvacuate', 'CV': 'Command_CivilianStructureEvacuate',
               'JB': 'Command_JapanBaseDefenseToggleBinaryWeapon', 'JW': 'Command_ToggleBinaryWeapon',
               'AP': 'Command_ToggleHarpoonSpecialPower', 'MA': 'Command_ToggleMirageField',
               'MT': 'Command_ToggleMirageField', 'KV': 'Command_ToggleAfterburners'}
    BACK = ('JB', 'AP', 'MA', 'MT', 'KV')
    LOAD, PRESS, AGAIN, RUN = 1.0, 3.0, 15.0, 24.0


    def _n(part):
        return f'UNIT - CNV A11 {part}'


    def mission():
        m = Mission(name='CampActsTgl', map=probe_border, units=[], facts={})
        m.spawns |= {MAN} | {r[0] for r in ROWS.values()}
        for row, (tmpl, x, y, n) in ROWS.items():
            m.put(tmpl, 'stop row', x - O[0], y - O[1], angle=0.0, name=_n(row), role=row.lower())
            if n:
                c = m.crew(f'T{row}')
                for k in range(n):
                    m.put(MAN, 'stop row', x - 100.0 + 40.0 * k - O[0], y + CREW_DY[row] - O[1], angle=0.0,
                          name=_n(f'{row} {k}'), role=f'{row.lower()} {k}', props={'originalOwner': c})
            if row in ('KV', 'KP'):
                m.waypoint(f'far {row}', f'CNV A11 Far {row}', 'stop row', x + FAR - O[0], y - O[1])
        return m


    def _men(row):
        return [_n(f'{row} {k}') for k in range(ROWS[row][3])]


    def _bit(row, bit):
        return ('UNIT_HAS_OBJECT_STATUS', _n(row), status(bit))


    def all_(m):
        t = Test()
        hold = [('UNIT_CHANGE_OBJECT_STATUS', u, status('NO_ATTACK'), 1) for row in ROWS for u in [_n(row)] + _men(row)]
        s8.at(t, 'hold', 0.1, hold + [('MAP_REVEAL_ALL_PERM', m.player('p1'))])
        s8.at(t, 'load', LOAD, [('TEAM_GARRISON_SPECIFIC_BUILDING_INSTANTLY', m.teams[f'T{row}'], _n(row))
                                for row in ('DE', 'CV')])
        s8.at(t, 'press', PRESS, [('NAMED_USE_COMMANDBUTTON_ABILITY', _n(r), b) for r, b in PRESSES.items()] +
              [('MOVE_NAMED_UNIT_TO', _n(r), m.mark(f'far {r}')) for r in ('KV', 'KP')])
        s8.at(t, 'back', AGAIN, [('NAMED_USE_COMMANDBUTTON_ABILITY', _n(r), PRESSES[r]) for r in BACK])
        area = {}
        for row in ('KV', 'KP'):
            area[row] = f'Test A11 Far {row}'
            t.areas[area[row]] = square(*m.point(f'far {row}'), FAR_R)
        inn = lambda row, w: [(w, ('UNIT_HAS_OBJECT_STATUS', u, status('ENCLOSED'))) for u in _men(row)]  # noqa
        out = lambda row, w: [(w, ('UNIT_HAS_OBJECT_STATUS', u, status('ENCLOSED'), 'NOT')) for u in _men(row)]  # noqa
        s8.total(t, 'CNV_A11_Out', '门', inn('DE', 1) + out('DE', 10) + inn('CV', 100) + out('CV', 1000))
        s8.total(t, 'CNV_A11_State', '态', [(1, _bit('JB', 'GENERIC_TOGGLE_STATE')), (10, _bit('JW', 'GENERIC_TOGGLE_STATE')),
                                            (100, _bit('AP', 'GENERIC_TOGGLE_STATE')),
                                            (1000, _bit('KV', 'GENERIC_TOGGLE_STATE'))])
        s8.total(t, 'CNV_A11_More', '幻', [(1, _bit('MA', 'NON_AUTOACQUIRABLE')), (10, _bit('MT', 'BROADCASTING_INVISIBILITY')),
                                           (100, _bit('KV', 'SHROUD_REVEAL_TO_ALL')),
                                           (1000, ('NAMED_INSIDE_AREA', _n('KV'), area['KV'])),
                                           (2000, ('NAMED_INSIDE_AREA', _n('KP'), area['KP']))])
        t.counters.append(('CNV_A11_HP', '血'))
        t.scripts.append(Script('Test - A11 hp', [], [('SET_UNIT_HEALTH_PERCENTAGE_TO_COUNTER', _n('KV'), 'CNV_A11_HP')],
                                once=False))
        s8.watch(t, RUN)
        return t


    TOWERS = {'J1': 700.0, 'J2': 1100.0, 'J3': 1500.0}


    def tower_mission():
        """tower: the player has a SovietPowerPlant (no unpack) this time; three JapanBaseDefense, J1 pressed its button at
        3 s, J2 at 35 s, J3 pressed Command_ToggleBinaryWeapon at 35 s."""
        m = Mission(name='CampActsTwr', map=probe_border, units=[], facts={})
        m.spawns |= {'JapanBaseDefense', 'SovietPowerPlant'}
        m.put('SovietPowerPlant', 'stop row', 2600.0 - O[0], 4300.0 - O[1], angle=0.0, name=_n('PP'), role='pp')
        for row, x in TOWERS.items():
            m.put('JapanBaseDefense', 'stop row', x - O[0], 4300.0 - O[1], angle=0.0, name=_n(row), role=row.lower())
        return m


    def tower(m):
        t = Test()
        s8.at(t, 'hold', 0.1, [('UNIT_CHANGE_OBJECT_STATUS', _n(r), status('NO_ATTACK'), 1) for r in TOWERS] +
              [('MAP_REVEAL_ALL_PERM', m.player('p1'))])
        s8.at(t, 'early', PRESS, [('NAMED_USE_COMMANDBUTTON_ABILITY', _n('J1'), PRESSES['JB'])])
        s8.at(t, 'late', 35.0, [('NAMED_USE_COMMANDBUTTON_ABILITY', _n('J2'), PRESSES['JB']),
                                ('NAMED_USE_COMMANDBUTTON_ABILITY', _n('J3'), PRESSES['JW'])])
        s8.total(t, 'CNV_A11_Tower', '塔', [(w, _bit(r, 'GENERIC_TOGGLE_STATE'))
                                           for r, w in (('J1', 1), ('J2', 10), ('J3', 100))])
        s8.watch(t, 40.0)
        return t


    # Round 284: Command_ToggleDeployWeapon (s03, 5 uses): the Ore Collector's gun (ToggleStatusSpecialAbilityUpdate, the
    # second state GENERIC_TOGGLE_STATE + WEAPONSTATE_ONE = JapanMinerGun). Two empty miners of the player, an s4 conscript
    # (NO_ATTACK) 150 east of each; JM pressed at 3 s and again at 12 s, JC never.
    MINERS = {'JM': (700.0, 4900.0), 'JC': (2200.0, 4900.0)}


    def miner_mission():
        m = Mission(name='CampActsJmn', map=probe_border, units=[], facts={})
        m.spawns |= {'JapanMiner', MAN}
        for row, (x, y) in MINERS.items():
            m.put('JapanMiner', 'stop row', x - O[0], y - O[1], angle=0.0, name=_n(row), role=row.lower())
            m.put(MAN, 'stop row', x + 150.0 - O[0], y - O[1], side='s4', angle=3.1416, name=_n(f'{row} man'),
                  role=f'{row.lower()} man')
        return m


    def miner(m):
        """态 = JM GENERIC_TOGGLE_STATE 1 + JC 10; 血M / 血C = the conscript beside JM / JC, health %."""
        t = Test()
        s8.at(t, 'hold', 0.1, [('UNIT_CHANGE_OBJECT_STATUS', _n(f'{r} man'), status('NO_ATTACK'), 1) for r in MINERS])
        s8.at(t, 'on', PRESS, [('NAMED_USE_COMMANDBUTTON_ABILITY', _n('JM'), 'Command_ToggleDeployWeapon')])
        s8.at(t, 'off', 12.0, [('NAMED_USE_COMMANDBUTTON_ABILITY', _n('JM'), 'Command_ToggleDeployWeapon')])
        s8.total(t, 'CNV_A11_Gun', '态', [(1, _bit('JM', 'GENERIC_TOGGLE_STATE')), (10, _bit('JC', 'GENERIC_TOGGLE_STATE'))])
        for r, lab in (('JM', '血M'), ('JC', '血C')):
            t.counters.append((f'CNV_A11_{r}', lab))
            t.scripts.append(Script(f'Test - A11 {r} man', [], [('SET_UNIT_HEALTH_PERCENTAGE_TO_COUNTER', _n(f'{r} man'),
                                                                  f'CNV_A11_{r}')], once=False))
        s8.watch(t, 20.0)
        return t


    # Round 312: Command_ActivateDisguiseSpecialPower on the Sudden transport (j01 'Transports-Disguise', 2 uses: pressed, then
    # NAMED_ATTACK_NAMED an enemy Bullfrog). The button's power is SpecialPower_InfantryDisguise (the spy's); the transport's
    # SpecialPower module is SpecialPower_JapanLightTransportVehicleDisguise, fired by its Disguiser weapon. Three transports,
    # an s4 Bullfrog (NO_ATTACK) 300 east of each; at 3 s DP is pressed, DA pressed + told to attack its boat, DC only told to
    # attack. 装 = DISGUISED: DP 1 + DA 10 + DC 100. [DP never; DA as DC, ~1 s (UnpackTime) after the order]
    # BENCH 11-22 (CampActsDsgD_mcp_1122_181357; bench row s_k = mission k + 2): 装 0 s1-s2, 110 s3-s13, as predicted.
    DISGUISERS = {'DP': 3900.0, 'DA': 4300.0, 'DC': 4700.0}
    DISGUISE = 'Command_ActivateDisguiseSpecialPower'


    def disguise_mission():
        m = Mission(name='CampActsDsg', map=probe_border, units=[], facts={})
        m.spawns |= {'JapanLightTransportVehicle', 'SovietAntiAirShip'}
        for row, y in DISGUISERS.items():
            m.put('JapanLightTransportVehicle', 'stop row', 700.0 - O[0], y - O[1], angle=0.0, name=_n(row), role=row.lower())
            m.put('SovietAntiAirShip', 'stop row', 1000.0 - O[0], y - O[1], side='s4', angle=3.1416, name=_n(f'{row} boat'),
                  role=f'{row.lower()} boat')
        return m


    def disguise(m):
        t = Test()
        s8.at(t, 'hold', 0.1, [('UNIT_CHANGE_OBJECT_STATUS', _n(f'{r} boat'), status('NO_ATTACK'), 1) for r in DISGUISERS] +
              [('MAP_REVEAL_ALL_PERM', m.player('p1'))])
        s8.at(t, 'press', PRESS, [('NAMED_USE_COMMANDBUTTON_ABILITY', _n(r), DISGUISE) for r in ('DP', 'DA')] +
              [('NAMED_ATTACK_NAMED', _n(r), _n(f'{r} boat')) for r in ('DA', 'DC')])
        s8.total(t, 'CNV_A11_Dsg', '装', [(w, ('UNIT_HAS_MODELCONDITION', _n(r), 'DISGUISED'))
                                         for r, w in (('DP', 1), ('DA', 10), ('DC', 100))])
        s8.watch(t, 12.0)
        return t


    # Round 313: NAMED_USE_COMMANDBUTTON_ABILITY_AT_WAYPOINT Command_SovietAntiGroundAircraftEvacuate (a05 'HotSpot04-
    # ExitAtReactor', 2 uses: the Twinblade with its engineer, moved to the spot, pressed at it on arrival). Two Twinblades,
    # each loaded (1 s) with three conscripts; at 3 s WF is pressed at a point 600 east, WH at its own spot.
    # 门 = WF in 1 + WF out 10 + WH in 100 + WH out 1000; 到 = WF in its far square 1 + 10 x each WF man in it.
    # [WF flies there, lands, all out there; WH out where it is, 1-2 s] BENCH 11-22 (CampActsEvaW_mcp_1122_182849; bench
    # row s_k = mission k + 2): 门 303 s1-s2, 3030 s3-s21, 到 0: both out where they stood, the waypoint ignored.
    EVAC = {'WF': 600.0, 'WH': 0.0}


    def evac_mission():
        m = Mission(name='CampActsEva', map=probe_border, units=[], facts={})
        m.spawns |= {'SovietAntiGroundAircraft', MAN}
        for row, y in (('WF', 3900.0), ('WH', 4500.0)):
            m.put('SovietAntiGroundAircraft', 'stop row', 700.0 - O[0], y - O[1], angle=0.0, name=_n(row), role=row.lower())
            c = m.crew(f'T{row}')
            for k in range(3):
                m.put(MAN, 'stop row', 600.0 + 40.0 * k - O[0], y - 90.0 - O[1], angle=0.0, name=_n(f'{row} {k}'),
                      role=f'{row.lower()} {k}', props={'originalOwner': c})
            m.waypoint(f'to {row}', f'CNV A11 To {row}', 'stop row', 700.0 + EVAC[row] - O[0], y - O[1])
        return m


    def evac(m):
        t = Test()
        men = {r: [_n(f'{r} {k}') for k in range(3)] for r in EVAC}
        s8.at(t, 'hold', 0.1, [('UNIT_CHANGE_OBJECT_STATUS', u, status('NO_ATTACK'), 1) for r in EVAC
                               for u in [_n(r)] + men[r]] + [('MAP_REVEAL_ALL_PERM', m.player('p1'))])
        s8.at(t, 'load', LOAD, [('TEAM_GARRISON_SPECIFIC_BUILDING_INSTANTLY', m.teams[f'T{r}'], _n(r)) for r in EVAC])
        s8.at(t, 'press', PRESS, [('NAMED_USE_COMMANDBUTTON_ABILITY_AT_WAYPOINT', _n(r),
                                   'Command_SovietAntiGroundAircraftEvacuate', m.mark(f'to {r}')) for r in EVAC])
        t.areas['Test A11 To WF'] = square(*m.point('to WF'), 100.0)
        enc = lambda u, w, *no: (w, ('UNIT_HAS_OBJECT_STATUS', u, status('ENCLOSED'), *no))  # noqa
        s8.total(t, 'CNV_A11_Eva', '门', [enc(u, w * k, *no) for r, k in (('WF', 1), ('WH', 100)) for u in men[r]
                                         for w, no in ((1, ()), (10, ('NOT',)))])
        s8.total(t, 'CNV_A11_EvaTo', '到', [(w, ('NAMED_INSIDE_AREA', u, 'Test A11 To WF'))
                                           for u, w in [(_n('WF'), 1)] + [(u, 10) for u in men['WF']]])
        s8.watch(t, 20.0)
        return t


    # Round 314: NAMED_USE_COMMANDBUTTON_ABILITY_ON_NAMED Command_AlliedSupportAircraftShrinkRay (a09 'Introduction - Shrink
    # Sequence 01/02', 2 uses: an Allied01 Cryocopter pressed on an Allied01 MCV ~500 off, then NAMED_DELETE in the same
    # script). The button (NEED_TARGET_ENEMY_OBJECT NEED_TARGET_NEUTRAL_OBJECT) fires WeaponFireSpecialAbilityUpdate's
    # AlliedSupportAircraftShrinkRay (StartAbilityRange 300, UnpackTime 0): AttributeMod_..ShrinkRay 20 s, SHRINK_EFFECT +
    # SHRUNK. Cryocopters 500 west of MCVs: SD pressed on its own MCV and deleted (a09's), SK the same kept, SE on an s4 MCV.
    # 缩 = MCV SHRINK_EFFECT: SD 1 + SK 10 + SE 100; 状 = the same with SHRUNK. [SE ~5 s - ~25 s; SD / SK never (an own
    # target, and SD gone before it flies)] BENCH 11-22 (CampActsShrS; bench row s_k = mission k + 2): 缩 状 0 s1-s2, 110
    # s3-s22, 0 s23-s31: SK and SE shrunk 2 s after the press for 20 s, SD never -- an own MCV is taken, a deleted copter fires
    # nothing (so a09's MCVs are never shrunk).
    SHRINK = {'SD': (3900.0, 'p1'), 'SK': (4300.0, 'p1'), 'SE': (4700.0, 's4')}


    def shrink_mission():
        m = Mission(name='CampActsShr', map=probe_border, units=[], facts={})
        m.spawns |= {'AlliedSupportAircraft', 'AlliedMCV'}
        for row, (y, side) in SHRINK.items():
            m.put('AlliedSupportAircraft', 'stop row', 700.0 - O[0], y - O[1], angle=0.0, name=_n(row), role=row.lower())
            m.put('AlliedMCV', 'stop row', 1200.0 - O[0], y - O[1], side=side, angle=3.1416, name=_n(f'{row} mcv'),
                  role=f'{row.lower()} mcv')
        return m


    def shrink(m):
        t = Test()
        s8.at(t, 'hold', 0.1, [('MAP_REVEAL_ALL_PERM', m.player('p1'))])
        s8.at(t, 'press', PRESS, [('NAMED_USE_COMMANDBUTTON_ABILITY_ON_NAMED', _n(r), 'Command_AlliedSupportAircraftShrinkRay',
                                   _n(f'{r} mcv')) for r in SHRINK] + [('NAMED_DELETE', _n('SD'))])
        for counter, label, cond in (('CNV_A11_Shr', '缩', lambda u: ('UNIT_HAS_MODELCONDITION', u, 'SHRINK_EFFECT')),
                                     ('CNV_A11_ShrS', '状', lambda u: ('UNIT_HAS_OBJECT_STATUS', u, status('SHRUNK')))):
            s8.total(t, counter, label, [(w, cond(_n(f'{r} mcv'))) for r, w in (('SD', 1), ('SK', 10), ('SE', 100))])
        s8.watch(t, 30.0)
        return t


    # SwitchLocomotorUpdate (SovietBomberAircraft, the Kirov's afterburners: NORMAL_UPGRADED 55 against NORMAL 30,
    # UpdatePeriod 1 s, MinimumHealth 10 %). all's KV got the press and its MOVE in one frame and was no faster than KP.
    # kab: four Kirovs sent 900 east (the far square's edge 800 off): KS pressed and moved at 3 s (all's KV again), KL
    # pressed at 3 s and moved at 4.5 s, KM moved at 3 s and pressed at 4.5 s (RECONSTITUTE_STORED_COMMAND), KP moved at
    # 3 s, not pressed; pressed off at 22 s. [30 a second: there at ~30 s; 55: ~18 s (KL ~19 s)]
    # r: KS as k's KM; KL the same, sent there again at 8 s; KM pressed at 3 s standing, moved at 4.5 s, pressed off at
    # 8 s and on again at 9 s on its way; KP as k's.
    KIROVS = {'KS': 3850.0, 'KL': 4150.0, 'KM': 4450.0, 'KP': 4750.0}
    KX, KFAR = 1500.0, 900.0
    BURN = 'Command_ToggleAfterburners'
    KAB = {'k': {3.0: [('KS', BURN), ('KL', BURN), ('KS', 'go'), ('KM', 'go'), ('KP', 'go')],
                 4.5: [('KL', 'go'), ('KM', BURN)], 22.0: [('KS', BURN), ('KL', BURN), ('KM', BURN)]},
           'r': {3.0: [('KM', BURN), ('KS', 'go'), ('KL', 'go'), ('KP', 'go')], 4.5: [('KS', BURN), ('KL', BURN), ('KM', 'go')],
                 8.0: [('KL', 'go'), ('KM', BURN)], 9.0: [('KM', BURN)], 22.0: [('KS', BURN), ('KL', BURN), ('KM', BURN)]}}


    def kirov_mission():
        m = Mission(name='CampActsKab', map=probe_border, units=[], facts={})
        m.spawns |= {'SovietBomberAircraft'}
        for row, y in KIROVS.items():
            m.put('SovietBomberAircraft', 'stop row', KX - O[0], y - O[1], angle=0.0, name=_n(row), role=row.lower())
            for part, dx in (('half', KFAR / 2), ('far', KFAR)):
                m.waypoint(f'{part} {row}', f'CNV A11 {part.title()} {row}', 'stop row', KX + dx - O[0], y - O[1])
        return m


    def kirov(m, plan='k'):
        t = Test()
        s8.at(t, 'hold', 0.1, [('UNIT_CHANGE_OBJECT_STATUS', _n(r), status('NO_ATTACK'), 1) for r in KIROVS] +
              [('MAP_REVEAL_ALL_PERM', m.player('p1'))])
        for secs, acts in KAB[plan].items():
            s8.at(t, f'kab {int(secs * 10)}', secs, [('MOVE_NAMED_UNIT_TO', _n(r), m.mark(f'far {r}')) if a == 'go' else
                                           ('NAMED_USE_COMMANDBUTTON_ABILITY', _n(r), a) for r, a in acts])
        weights = {'KS': 1, 'KL': 10, 'KM': 100, 'KP': 1000}
        for part, counter, label in (('half', 'CNV_A11_Half', '半'), ('far', 'CNV_A11_Far', '到')):
            parts = []
            for r, w in weights.items():
                t.areas[f'Test A11 {part} {r}'] = square(*m.point(f'{part} {r}'), FAR_R)
                parts.append((w, ('NAMED_INSIDE_AREA', _n(r), f'Test A11 {part} {r}')))
            s8.total(t, counter, label, parts)
        s8.total(t, 'CNV_A11_Burn', '态', [(w, _bit(r, 'GENERIC_TOGGLE_STATE')) for r, w in weights.items()])
        s8.watch(t, 34.0)
        return t


    MISSION = {'engine_acts_tgl': mission, 'engine_acts_twr': tower_mission, 'engine_acts_jmn': miner_mission,
               'engine_acts_dsg': disguise_mission, 'engine_acts_eva': evac_mission, 'engine_acts_shr': shrink_mission,
               'engine_acts_kab': kirov_mission}
    CHECKS = {'engine_acts_kab': {'k': kirov, 'r': lambda m: kirov(m, 'r')},'engine_acts_tgl': {'all': all_}, 'engine_acts_twr': {'t': tower}, 'engine_acts_jmn': {'g': miner},
              'engine_acts_dsg': {'d': disguise}, 'engine_acts_eva': {'w': evac}, 'engine_acts_shr': {'s': shrink}}
    return dict(MISSION=MISSION, CHECKS=CHECKS)


@cache
def engine_acts12():
    """Retail-campaign actions, batch 12 (round 224): the ability buttons left after batch 11, pressed by a script, one run.
    Mission on maps/probe_border.py ('stop row' offsets as benches/script/orders/checks.py#engine_acts11), the player's units and three enemy
    conscripts (s4), everyone holding fire (NO_ATTACK). PRESS (3 s): every button below; what the data predicts is in
    brackets (15 logic frames a second).
      SB  JapanInfiltrationInfantry (shinobi) Command_SmokeBombSpecialPower (j07's ninjas, 19 uses): ActivateModule-
          SpecialPower, AttributeModifier_SmokeBomb on self (NON_AUTOACQUIRABLE, 10 s); its SpecialAbilityUpdate sets
          UNATTACKABLE while packing (PackTime 0.5 s). [NON_AUTOACQUIRABLE 3 s - 13 s, UNATTACKABLE 3 s - 3.5 s]
      EA  JapanAntiVehicleVehicleTech1 (Tsunami) Command_ToggleEnergizedArmorSpecialPower (a07's fleet, 14 uses):
          AttributeModifier ..EnergizedArmor, 10 s: GENERIC_TOGGLE_STATE, SPEED 125 %, ARMOR 50 %; EP the same, not
          pressed. Both told to MOVE 600 east at the press. [EA GENERIC 3 s - 13 s; speed 75 -> EP there ~8 s after the
          press, EA ~6.4 s]
      RB  SovietScoutInfantry (bear) Command_ActivateRoarSpecialPower (a01, 7 uses); RN another bear, the same button
          _ON_NAMED its conscript (a01's intro, 6 uses; TargetType NONE). Weapon SovietScoutInfantryRoar: ParalyzeNugget
          EMP radius 100, 10 s, enemy INFANTRY -- the dog's bark's shape (engine_wfire bark). Enemy conscripts C1 60 north
          of RB, C2 60 north of RN, C3 200 north of RB; all three sent 300 further north 0.3 s after the press.
          [C1 / C2 held ~150 frames (10 s), C3 walks at once]
      LP  SovietAntiInfantryVehicle (Sickle) NAMED_USE_COMMANDBUTTON_ABILITY_AT_WAYPOINT Command_ActivateLeapSpecialPower
          (a08 / s02, 8 uses) 250 east: WeaponFireSpecialAbilityUpdate UnpackTime 0.5 s, weapon ProjectileSelf at 300 a
          second; LQ another Sickle told to MOVE 250 east. [LP there ~1.5 s after the press, LQ on its wheels later]
      BD  CAMP_PowerStore_AlliedBomberDrop NAMED_USE_COMMANDBUTTON_ABILITY_AT_WAYPOINT Command_CAMPAlliedBomberDrop2 (j04,
          28 uses) at a spot 400 north of it: OCLSpecialPower CREATE_AT_EDGE_NEAR_SOURCE, two CAMP_AlliedBomberAircraft_
          Infantry_1 (offset x -70 / +70) fly to the spot and fire SpecialPower_EjectPassengers: each 3 Allied GIs + 2
          Javelins. [some seconds' flight from the north edge, then 6 GIs + 4 Javelins of the player round the spot]
    Counters:
      技 = SB NON_AUTOACQUIRABLE + 10 x SB UNATTACKABLE + 100 x EA GENERIC_TOGGLE_STATE + 1000 x EA in its far square
           + 2000 x EP in its
      吼 = C1 in its start square + 10 x C2 + 100 x C3
      跳 = LP in its leap square + 10 x LQ in its square
      兵 = the player's AlliedAntiInfantryInfantry round the spot (0-6) + 10 x AlliedAntiVehicleInfantry (0-4)
      [predicted: 技 0 -> 111 (3 s) -> 101 (3.5 s) -> 3101 (~9.4 s) -> 3101 / 2000 + 1001 (~11 s) -> 3000 (13 s);
       吼 111 -> 011 by 3.5 s, the held ones out ~13 s; 跳 0 -> 1 (~4.5 s) -> 11 (LQ later); 兵 0 -> 46]
      The simulator before round 224: none of SB / EA / LP / BD did anything; both bears held their conscripts.
      BENCH 11-14 (round 224, run_queue; CampActsMixAll_mcp_1114_075347; tests/test_simbench.py
        test_acts_mix_all_as_the_bench; bench row s_k = mission k + 2): s1 0 111 0 0 | s2 101 1 0 0 | s3-s6 101 1 11 0 |
        s7 1101 1 11 0 | s8-s10 3101 1 11 0 | s11 3000 1 11 0 | s12-s25 3000 0 11 0.
        SB / EA: the self modifier on ~10 s (simunits.self_module_power, Sim.self_power_press; the 0.5 s UNATTACKABLE fell
        between readings: INFERRED); EA there a reading before EP (SPEED 125 %). RB held C1 10 s (the bark's shape); RN's
        _ON_NAMED roar held nobody (TargetType NONE: the simulator takes it as refused, INFERRED). LP in its square by s3
        (unpack 0.5 s + 250 at 300 a second: Sim.leap_press), LQ drove there as fast (not telling). BD: nobody round the
        spot in 22 s -- not explained (inventory NOTES), the simulator does nothing either.
    """
    from pathlib import Path

    import labpaths
    from maps import probe_border
    from modkit.parts import Mission, Script, Test, Unit, kindof, square, status
    from modkit import benchscript as s8

    MAN = 'SovietAntiInfantryInfantry'
    O = (1300.0, 4300.0)                            # probe_border's 'stop row'
    # row -> (template, x, y, side)
    ROWS = {'SB': ('JapanInfiltrationInfantry', 700.0, 3900.0, 'p1'),
            'EA': ('JapanAntiVehicleVehicleTech1', 700.0, 4300.0, 'p1'),
            'EP': ('JapanAntiVehicleVehicleTech1', 700.0, 4600.0, 'p1'),
            'RB': ('SovietScoutInfantry', 1900.0, 3900.0, 'p1'), 'RN': ('SovietScoutInfantry', 2300.0, 3900.0, 'p1'),
            'C1': (MAN, 1900.0, 3960.0, 's4'), 'C2': (MAN, 2300.0, 3960.0, 's4'), 'C3': (MAN, 1900.0, 4100.0, 's4'),
            'LP': ('SovietAntiInfantryVehicle', 2900.0, 3900.0, 'p1'),
            'LQ': ('SovietAntiInfantryVehicle', 2900.0, 4200.0, 'p1'),
            'BD': ('CAMP_PowerStore_AlliedBomberDrop', 2400.0, 4300.0, 'p1')}
    FAR = {'EA': 600.0, 'EP': 600.0, 'LP': 250.0, 'LQ': 250.0}
    SPOT = (2400.0, 4700.0)
    GI, JAV = 'AlliedAntiInfantryInfantry', 'AlliedAntiVehicleInfantry'
    ROAR = 'Command_ActivateRoarSpecialPower'
    PRESS, AWAY, RUN = 3.0, 3.3, 24.0


    def _n(part):
        return f'UNIT - CNV A12 {part}'


    def mission():
        m = Mission(name='CampActsMix', map=probe_border, units=[], facts={})
        m.spawns |= {r[0] for r in ROWS.values()} | {'CAMP_AlliedBomberAircraft_Infantry_1', GI, JAV}
        for row, (tmpl, x, y, side) in ROWS.items():
            m.put(tmpl, 'stop row', x - O[0], y - O[1], side=side, angle=0.0, name=_n(row), role=row.lower())
            if row in FAR:
                m.waypoint(f'far {row}', f'CNV A12 Far {row}', 'stop row', x + FAR[row] - O[0], y - O[1])
            if row.startswith('C'):
                m.waypoint(f'away {row}', f'CNV A12 Away {row}', 'stop row', x - O[0], y + 300.0 - O[1])
        m.waypoint('spot', 'CNV A12 Drop', 'stop row', SPOT[0] - O[0], SPOT[1] - O[1])
        return m


    def _bit(row, bit):
        return ('UNIT_HAS_OBJECT_STATUS', _n(row), status(bit))


    def all_(m):
        t = Test()
        hold = [('UNIT_CHANGE_OBJECT_STATUS', _n(r), status('NO_ATTACK'), 1) for r in ROWS if r != 'BD']
        s8.at(t, 'hold', 0.1, hold + [('MAP_REVEAL_ALL_PERM', m.player('p1'))])
        s8.at(t, 'press', PRESS, [
            ('NAMED_USE_COMMANDBUTTON_ABILITY', _n('SB'), 'Command_SmokeBombSpecialPower'),
            ('NAMED_USE_COMMANDBUTTON_ABILITY', _n('EA'), 'Command_ToggleEnergizedArmorSpecialPower'),
            ('MOVE_NAMED_UNIT_TO', _n('EA'), m.mark('far EA')), ('MOVE_NAMED_UNIT_TO', _n('EP'), m.mark('far EP')),
            ('NAMED_USE_COMMANDBUTTON_ABILITY', _n('RB'), ROAR),
            ('NAMED_USE_COMMANDBUTTON_ABILITY_ON_NAMED', _n('RN'), ROAR, _n('C2')),
            ('NAMED_USE_COMMANDBUTTON_ABILITY_AT_WAYPOINT', _n('LP'), 'Command_ActivateLeapSpecialPower',
             m.mark('far LP')),
            ('MOVE_NAMED_UNIT_TO', _n('LQ'), m.mark('far LQ')),
            ('NAMED_USE_COMMANDBUTTON_ABILITY_AT_WAYPOINT', _n('BD'), 'Command_CAMPAlliedBomberDrop2', m.mark('spot'))])
        s8.at(t, 'away', AWAY, [('MOVE_NAMED_UNIT_TO', _n(c), m.mark(f'away {c}')) for c in ('C1', 'C2', 'C3')])
        area = {}
        for row in FAR:
            area[row] = f'Test A12 Far {row}'
            t.areas[area[row]] = square(*m.point(f'far {row}'), 80.0)
        for row in ('C1', 'C2', 'C3'):
            area[row] = f'Test A12 Start {row}'
            t.areas[area[row]] = square(ROWS[row][1], ROWS[row][2], 30.0)
        t.areas['Test A12 Drop'] = square(*SPOT, 400.0)
        inside = lambda row: ('NAMED_INSIDE_AREA', _n(row), area[row])  # noqa: E731
        s8.total(t, 'CNV_A12_Abil', '技', [(1, _bit('SB', 'NON_AUTOACQUIRABLE')), (10, _bit('SB', 'UNATTACKABLE')),
                                           (100, _bit('EA', 'GENERIC_TOGGLE_STATE')), (1000, inside('EA')),
                                           (2000, inside('EP'))])
        s8.total(t, 'CNV_A12_Roar', '吼', [(1, inside('C1')), (10, inside('C2')), (100, inside('C3'))])
        s8.total(t, 'CNV_A12_Leap', '跳', [(1, inside('LP')), (10, inside('LQ'))])
        p1 = m.player('p1')
        s8.total(t, 'CNV_A12_Drop', '兵', [(w, ('PLAYER_HAS_COMPARISON_UNIT_TYPE_IN_TRIGGER_AREA', p1, 3, k, tmpl,
                                                 'Test A12 Drop'))
                                           for tmpl, w, top in ((GI, 1, 6), (JAV, 10, 4)) for k in range(1, top + 1)])
        s8.watch(t, RUN)
        return t


    BOMBER = 'CAMP_AlliedBomberAircraft_Infantry_1'
    # the drop (round 225): store -> (x, y, side, its spot); the retail stores are all a computer player's (j04 Allied01,
    # j05 Allied04, j07 Allies01, s08 Allies02, s09 Allies01 / 03, ep01 Allied03), round 224's was the human player's
    DROPS = {'DP': (2400.0, 4300.0, 'p1', (2400.0, 4700.0)), 'DS': (3600.0, 4000.0, 's4', (3600.0, 4700.0)),
             'DA': (1200.0, 4000.0, 's5', (1200.0, 4700.0))}
    LATE = 12.0
    # hypothesis D (round 266): the retail stores stand on / past the map's edge (s08 (1338, -157), ep01 (-303, 666));
    # probe_range's level ground runs -300 .. 5300, the border 0 .. 5000
    EDGE = {'DP': (2400.0, 4950.0, 'p1', (2400.0, 4300.0)), 'DS': (3600.0, -157.0, 's4', (3600.0, 700.0)),
            'DA': (-250.0, 2900.0, 's5', (600.0, 2900.0))}


    def drop_mission(allied=False, edge=False, entry=False):
        """engine_acts_drop: s4 / s5 as the map has them (Soviet); engine_acts_ally: both PlayerTemplate:Allies (the
        retail stores' owners are all Allied players); engine_acts_dropx: engine_acts_drop with ra3ext logging the hits of
        the private entry set 'bomberdrop' (D179: the special power's fire and the OCL's create, inject.py kind 'entry')."""
        m = Mission(name='CampActsEdg' if edge else 'CampActsAlly' if allied else 'CampActsDrX' if entry
                    else 'CampActsDrop', map=probe_border, units=[], facts={})
        if entry:
            m.ext, m.ext_logs = True, ('entrybomberdrop',)
        if allied:
            for side in ('s4', 's5'):
                m.sides[side] = dict(m.sides.get(side, {}), playerFaction='PlayerTemplate:Allies')
        m.spawns |= {'CAMP_PowerStore_AlliedBomberDrop', BOMBER, GI, JAV}
        for row, (x, y, side, (sx, sy)) in (EDGE if edge else DROPS).items():
            m.put('CAMP_PowerStore_AlliedBomberDrop', 'stop row', x - O[0], y - O[1], side=side, angle=0.0, name=_n(row),
                  role=row.lower())
            m.waypoint(f'spot {row}', f'CNV A12 Spot {row}', 'stop row', sx - O[0], sy - O[1])
        return m


    def own(m):
        """Three stores, each its own owner and spot (400-700 north), one hypothesis each:
          DP (p1)  Command_CAMPAlliedBomberDrop2 at 3 s and again at 12 s (ReloadTime 0) -- a start-of-game gate?
          DS (s4)  NAMED_FIRE_SPECIAL_POWER_AT_WAYPOINT specialpowercampalliedbomberdrop2 at 12 s (j04's other way)
          DA (s5)  UNIT_AI_TRANSFER 1 at 0.1 s (j04's setup), the button at 12 s
        Counters:
          机 = the player's bombers anywhere (0-2) + 10 x s4's + 100 x s5's
          兵 / 敌 / 援 = GIs round DP's / DS's / DA's spot (0-6) + 10 x Javelins (0-4)
        BENCH 11-14 (round 225, run_queue), every counter 0 every second, in all five runs -- nothing came:
          1 engine_acts_mix:all keep (MCP): the camera on the spot and the store at 29-35 s: the store drawn (the player's
            colour), no bomber, no GI, the minimap's units unchanged s3-s12; the store cannot be selected (no hand press)
          2 engine_acts_drop (first form: DP p1 / DS s4, the button at 3 s): 0 0 0
          3 engine_acts_drop:own as here (3 s + 12 s, by name, AI-transferred): 0 0 0 0
          4 engine_acts_ally:own (s4 / s5 PlayerTemplate:Allies): 0 0 0 0
          5 engine_acts_drop:own + DP's NAMED_SET_SPECIAL_POWER_COUNTDOWN 0 at 0.1 s (engine_super's "0 makes it ready"):
            0 0 0 0
        Ruled out: the owner (human / computer, Soviet / Allied), the time (3 s / 12 s), the action (button / by name),
        the AI transfer, the countdown. Not explained (work/re/handoff.md round 225's table).
        Explained 11-16 (D180): the build left CAMP_AlliedBomberAircraft_Infantry_1 out of the mod's stream, the OCL found
        no template and made nothing. BENCH 11-17 (round 272, run_queue; CampActsDropOwn_mcp_1117_*), the build fixed
        (mapxml.map_xml made= includes a spawned retail template's file type="all", make_campnew7.spawn_names links it):
          机 兵 敌 援  s1 0 0 0 0 | s2-s12 0 46 0 0 | s13-s31 0 46 46 46 -- every store drops a full load (6 GIs +
          4 Javelins) at its spot, DP after the first press, DS / DA after 12 s; 机 stays 0 (the bombers not counted
          in Test A12 Whole at any whole second: gone at once, or the comparison does not see them -- open)."""
        return _own(m, DROPS)


    def edge(m):
        """Hypothesis D: own's three presses with the stores on the map's edge / past it (EDGE: DP at y 4950 inside the
        border, DS at y -157 as s08's, DA at x -250 as ep01's), each spot 650-850 inside.
        BENCH 11-16 (round 266, run_queue; CampActsEdgEdge_mcp_1116_081513): 机 兵 敌 援 0 0 0 0 every second s1-s39 --
        no bomber, no GI. D ruled out: where the store stands is not the gate either."""
        return _own(m, EDGE)


    def when(m):
        """own's presses, counted by the frame (four counters fit): 帧 = frames run; 到 / 满 / 近 = frames with >= 1 of DP's
        GIs in its 400 square / its full load (6 GIs + 4 Javelins) there / >= 1 GI within 150 of the spot. A frame-counted
        difference (帧 - 到) is the first frame the GIs are in, whatever second the screen is read at. [data: the
        bombers start at the edge nearest the store (CREATE_AT_EDGE_NEAR_SOURCE, here y 5000, 300 north of the spot),
        eject 5 each, 0.25 s a passenger, ignoring the target (IgnoreTargetLocation): the first GI ~1 s after the press
        (frame ~60), the load 1.25 s later, near the spot if they fly there first]
        BENCH 11-21 (round 275, engine_acts_drop:at, CampActsDropAt_mcp_1121_062451): 帧 - 到 = 52 at every reading, 到 = 满
        (all ten at once, 7 frames after the press), 帧 - 近 = 83: the square's south side is the store's line, the load
        riding its bombers from the store crosses it (air); within 150 of the spot 38 frames after the press. Readings data."""
        t = _presses(m, DROPS)
        t.areas['Test A12 Near DP'] = square(*DROPS['DP'][3], 150.0)
        s8.frames(t, 'CNV_A12_Frame', '帧', [])
        s8.frames(t, 'CNV_A12_In', '到', [_has(m, 'p1', GI, 1, 'Test A12 Spot DP')])
        s8.frames(t, 'CNV_A12_Full', '满', [_has(m, 'p1', GI, 6, 'Test A12 Spot DP'),
                                            _has(m, 'p1', JAV, 4, 'Test A12 Spot DP')])
        s8.frames(t, 'CNV_A12_Near', '近', [_has(m, 'p1', GI, 1, 'Test A12 Near DP')])
        s8.watch(t, 20.0)
        return t


    def air(m):
        """Where the load is first seen: own's presses, by the frame -- 店 = frames with >= 1 of DP's GIs within 120 of its
        store, 近 = within 150 of its spot, 机 = >= 1 of the player's bombers anywhere.
        BENCH 11-21 (round 276, CampActsDropAir_mcp_1121_071630): 店 from the press's frame (45) for 26 frames, 帧 - 近 =
        83, 机 0 every frame -- the bombers made at the store, the load counted in them. Readings data."""
        t = _presses(m, DROPS)
        t.areas['Test A12 Store DP'] = square(*DROPS['DP'][:2], 120.0)
        t.areas['Test A12 Near DP'] = square(*DROPS['DP'][3], 150.0)
        s8.frames(t, 'CNV_A12_Frame', '帧', [])
        s8.frames(t, 'CNV_A12_Store', '店', [_has(m, 'p1', GI, 1, 'Test A12 Store DP')])
        s8.frames(t, 'CNV_A12_Near', '近', [_has(m, 'p1', GI, 1, 'Test A12 Near DP')])
        s8.frames(t, 'CNV_A12_Bomb', '机', [_has(m, 'p1', BOMBER, 1, 'Test A12 Whole')])
        s8.watch(t, 12.0, every=0.5)
        return t


    GI_KINDS = 'SELECTABLE CAN_ATTACK CAN_CAST_REFLECTIONS INFANTRY SCORE'
    # life: copies of the GI, one KindOf bit of the bomber's each -> (its KindOf, its weight in 类)
    KINDS = {'CNVA12Sum': (GI_KINDS + ' SUMMONED', 1), 'CNVA12Uns': (GI_KINDS.replace('SELECTABLE ', ''), 10),
             'CNVA12Ign': (GI_KINDS + ' IGNORES_SELECT_ALL', 100), 'CNVA12Noc': (GI_KINDS + ' NO_COLLIDE', 1000)}


    def life(m):
        """The bomber's life and the bit that keeps it out of the area count: DP's press alone at 3 s, by the frame --
        帧 = frames run, 机 = frames the player owns >= 1 bomber (PLAYER_HAS_OBJECT_COMPARISON), 见 = now: 1 that
        comparison + 10 a bomber in Test A12 Whole completely built (_COMPLETELY_BUILT) + 100 an AIRCRAFT there (the kind
        area count), 类 = now: KINDS' copies of the GI in their square, each by the plain type area count (1 +SUMMONED,
        10 -SELECTABLE, 100 +IGNORES_SELECT_ALL, 1000 +NO_COLLIDE).
        [data: the eject's RunOffMapWhenDone + RunOffMapBehavior (RequiresSpecificTrigger, FlyingOffMap, no waypoint
        named): the bomber flies off after its last passenger; review mm #3: which bit keeps it out of the count]
        BENCH 11-21 (round 279, CampActsDropAge_mcp_1121_102723): 类 1101 (-SELECTABLE the one left out), 机 0, 见 100
        frames 52-128 then 0 (gone from Whole by 135). Readings data."""
        gi = (Path(labpaths.SDK3) / 'SageXML' / 'Allied' / 'Units' / f'{GI}.xml').read_text(encoding='utf-8-sig')
        assert gi.count(f'KindOf="{GI_KINDS}"') == 1
        for k, (ident, (kinds, _w)) in enumerate(KINDS.items()):
            m.units.append(Unit(ident, gi.replace(f'"{GI}"', f'"{ident}"').replace(GI_KINDS, kinds)))
            m.put(ident, 'stop row', 500.0 + 60.0 * k - O[0], 3400.0 - O[1], role=ident.lower(), name=_n(ident))
        t = Test()
        s8.at(t, 'reveal', 0.1, [('MAP_REVEAL_ALL_PERM', m.player('p1')),
                                 ('NAMED_SET_SPECIAL_POWER_COUNTDOWN', _n('DP'), 'SpecialPowerCAMPAlliedBomberDrop2', 0)])
        s8.at(t, 'press', PRESS, [('NAMED_USE_COMMANDBUTTON_ABILITY_AT_WAYPOINT', _n('DP'), 'Command_CAMPAlliedBomberDrop2',
                                   m.mark('spot DP'))])
        whole, p1 = 'Test A12 Whole', m.player('p1')
        t.areas[whole] = square(2500.0, 2500.0, 2800.0)
        t.areas['Test A12 Kinds'] = square(590.0, 3400.0, 150.0)
        owns = ('PLAYER_HAS_OBJECT_COMPARISON', p1, 3, 1, BOMBER)
        s8.frames(t, 'CNV_A12_Frame', '帧', [])
        s8.frames(t, 'CNV_A12_Life', '机', [owns])
        s8.total(t, 'CNV_A12_Seen', '见', [
            (1, owns), (10, ('PLAYER_HAS_COMPARISON_UNIT_TYPE_IN_TRIGGER_AREA_COMPLETELY_BUILT', p1, 3, 1, BOMBER, whole)),
            (100, ('PLAYER_HAS_COMPARISON_UNIT_KIND_IN_TRIGGER_AREA', p1, 3, 1, kindof('AIRCRAFT'), whole))])
        s8.total(t, 'CNV_A12_Kind', '类', [(w, _has(m, 'p1', ident, 1, 'Test A12 Kinds')) for ident, (_k, w) in KINDS.items()])
        s8.watch(t, 24.0, every=0.5)
        return t


    def far(m):
        """age's two mismatches told apart (round 351): a store DM far from the edge (spot (2500, 1400): north edge 3600
        off), its press alone at 3 s; age's GI copies; a CAMP bomber put on the map (PB, west corner); a conscript with
        CLONED (the count chain's unknown status bit, work/re ra3-script-reference E7-3, if the xsd's order holds) and a bear
        with DO_NOT_SCORE, both set at 0.1 s. 帧 = frames run, 见 = frames with >= 2 AIRCRAFT in Test A12 Whole (PB + a
        drop bomber), 类 = now: the copies by PLAYER_HAS_OBJECT_COMPARISON (weights as age), 机 = now: that comparison
        of PB 1 + the conscript 10 + the bear 100 + 1000 the conscript reads CLONED.
        [见 ~80 frames as age's (52-128) if the bomber stops counting at its flee; ~3600 / speed more if at the edge]"""
        life(m)
        m.spawns |= {MAN, 'SovietScoutInfantry'}
        m.put('CAMP_PowerStore_AlliedBomberDrop', 'stop row', 2500.0 - O[0], 1000.0 - O[1], name=_n('DM'), role='dm')
        m.waypoint('spot DM', 'CNV A12 Spot DM', 'stop row', 2500.0 - O[0], 1400.0 - O[1])
        for row, tmpl, x in (('PB', BOMBER, 200.0), ('CL', MAN, 300.0), ('NS', 'SovietScoutInfantry', 360.0)):
            m.put(tmpl, 'stop row', x - O[0], 2500.0 - O[1], name=_n(row), role=row.lower())
        t, p1 = Test(), m.player('p1')
        s8.at(t, 'reveal', 0.1, [('MAP_REVEAL_ALL_PERM', p1), ('UNIT_CHANGE_OBJECT_STATUS', _n('CL'), status('CLONED'), 1),
                                 ('UNIT_CHANGE_OBJECT_STATUS', _n('NS'), status('DO_NOT_SCORE'), 1),
                                 ('NAMED_SET_SPECIAL_POWER_COUNTDOWN', _n('DM'), 'SpecialPowerCAMPAlliedBomberDrop2', 0)])
        s8.at(t, 'press', PRESS, [('NAMED_USE_COMMANDBUTTON_ABILITY_AT_WAYPOINT', _n('DM'), 'Command_CAMPAlliedBomberDrop2',
                                   m.mark('spot DM'))])
        whole = 'Test A12 Whole'
        t.areas[whole] = square(2500.0, 2500.0, 2800.0)
        t.areas['Test A12 Kinds'] = square(590.0, 3400.0, 150.0)
        owns = lambda tmpl: ('PLAYER_HAS_OBJECT_COMPARISON', p1, 3, 1, tmpl)  # noqa: E731
        s8.frames(t, 'CNV_A12_Frame', '帧', [])
        s8.frames(t, 'CNV_A12_Seen', '见', [('PLAYER_HAS_COMPARISON_UNIT_KIND_IN_TRIGGER_AREA', p1, 3, 2, kindof('AIRCRAFT'),
                                             whole)])
        s8.total(t, 'CNV_A12_Kind', '类', [(w, owns(ident)) for ident, (_k, w) in KINDS.items()])
        s8.total(t, 'CNV_A12_Life', '机', [(1, owns(BOMBER)), (10, owns(MAN)), (100, owns('SovietScoutInfantry')),
                                           (1000, _bit('CL', 'CLONED'))])
        s8.watch(t, 24.0, every=0.5)
        return t


    def fly(m, ways=False):
        """agx's flight off told apart (round 352): a store DW (4300, 2500) pressed alone at 3 s at a spot 400 west of it,
        so the bombers face west (age / agx north); agx's CL conscript (CLONED), no PB. 帧 = frames run, 中 = frames with
        >= 1 AIRCRAFT in a band 1000-2000 west of the spot (x 1900 .. 2900): 1000 / the flight's speed, 外 = frames with
        >= 1 AIRCRAFT west of x 900 (to -3300; the level ground ends at -300): removed at x = 900 - 外 x speed, 型 = now:
        SET_PLAYER_OWNERSHIP_OF_TYPE_COUNTER of age's -SELECTABLE GI copy 1 + the CLONED conscript 10 + the +SUMMONED copy
        100, + 1000 the conscript reads CLONED.
        [data (l2_runoffmap): the flee goes facing x 1000 = x 2900 and the ground rule removes it 3 frames after (中 a
        few, 外 0); flying on west: 中 1000 / v, 外 > 0; 型 1100 if E7-2's chain skips as PLAYER_HAS_OBJECT_COMPARISON]"""
        life(m)
        m.spawns |= {MAN}
        m.put('CAMP_PowerStore_AlliedBomberDrop', 'stop row', 4300.0 - O[0], 2500.0 - O[1], name=_n('DW'), role='dw')
        m.waypoint('spot DW', 'CNV A12 Spot DW', 'stop row', 3900.0 - O[0], 2500.0 - O[1])
        m.put(MAN, 'stop row', 300.0 - O[0], 2500.0 - O[1], name=_n('CL'), role='cl')
        t, p1 = Test(), m.player('p1')
        s8.at(t, 'reveal', 0.1, [('MAP_REVEAL_ALL_PERM', p1), ('UNIT_CHANGE_OBJECT_STATUS', _n('CL'), status('CLONED'), 1),
                                 ('NAMED_SET_SPECIAL_POWER_COUNTDOWN', _n('DW'), 'SpecialPowerCAMPAlliedBomberDrop2', 0)])
        s8.at(t, 'press', PRESS, [('NAMED_USE_COMMANDBUTTON_ABILITY_AT_WAYPOINT', _n('DW'), 'Command_CAMPAlliedBomberDrop2',
                                   m.mark('spot DW'))])
        t.areas['Test A12 Mid'] = [(1900.0, 1300.0), (2900.0, 1300.0), (2900.0, 3700.0), (1900.0, 3700.0)]
        t.areas['Test A12 Out'] = [(-3300.0, 1300.0), (900.0, 1300.0), (900.0, 3700.0), (-3300.0, 3700.0)]
        air = lambda area: [('PLAYER_HAS_COMPARISON_UNIT_KIND_IN_TRIGGER_AREA', p1, 3, 1, kindof('AIRCRAFT'), area)]  # noqa
        s8.frames(t, 'CNV_A12_Frame', '帧', [])
        if ways:
            return _ways(m, t, air)
        s8.frames(t, 'CNV_A12_Mid', '中', air('Test A12 Mid'))
        s8.frames(t, 'CNV_A12_Out', '外', air('Test A12 Out'))
        owns = (('CNV_A12_OwnU', 'CNVA12Uns', 1), ('CNV_A12_OwnC', MAN, 10), ('CNV_A12_OwnS', 'CNVA12Sum', 100))
        t.scripts += [Script(f'Test - {c} set', [], [('SET_PLAYER_OWNERSHIP_OF_TYPE_COUNTER', tmpl, p1, c)], once=False)
                      for c, tmpl, _w in owns]
        s8.total(t, 'CNV_A12_Own', '型', [(w, ('COUNTER', c, 3, 1)) for c, _t, w in owns] + [(1000, _bit('CL', 'CLONED'))])
        s8.watch(t, 24.0, every=0.5)
        return t


    def _ways(m, t, air):
        """flx: fly's press, which way the bombers go -- 向 = now: >= 1 AIRCRAFT north of the spot (y > 2900) 1, south
        (y < 2100) 10, east (x > 4500, to 8300) 100, west (x < 3500) 1000; 兵 = now: DW's GIs round the spot (0-6) + 10 x
        its Javelins (0-4); 久 = frames with >= 1 AIRCRAFT in Test A12 Whole (the level ground).
        [the nearest edge to the store (east, 700): 向 100 after the unload; along the facing (fly read no): 1000]"""
        for side, box in (('N', (-3300, 2900, 8300, 8300)), ('S', (-3300, -3300, 8300, 2100)),
                          ('E', (4500, -3300, 8300, 8300)), ('W', (-3300, -3300, 3500, 8300))):
            x0, y0, x1, y1 = map(float, box)
            t.areas[f'Test A12 Way {side}'] = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
        s8.total(t, 'CNV_A12_Way', '向', [(w, air(f'Test A12 Way {s}')[0]) for s, w in (('N', 1), ('S', 10), ('E', 100),
                                                                                      ('W', 1000))])
        t.areas['Test A12 Spot DW'] = square(3900.0, 2500.0, 400.0)
        s8.total(t, 'CNV_A12_DropW', '兵', [(w, _has(m, 'p1', tmpl, k, 'Test A12 Spot DW'))
                                           for tmpl, w, top in ((GI, 1, 6), (JAV, 10, 4)) for k in range(1, top + 1)])
        t.areas['Test A12 Whole'] = square(2500.0, 2500.0, 2800.0)
        s8.frames(t, 'CNV_A12_Long', '久', air('Test A12 Whole'))
        s8.watch(t, 24.0, every=0.5)
        return t


    def one(m):
        """Command_CAMPAlliedBomberDrop1 (j05, 3 uses; its stores Allied04's): DP's (p1) and the AI-handed DA's (s5) at
        PRESS. The store's other OCLSpecialPower, OCL_CAMPAlliedBomberDrop1: four bombers (x / y +-35) to Drop2's two.
        兵 / 援 = GIs round DP's / DA's spot (0-12) + 10 x Javelins (0-8). [data: 92 92 a reading after the press]"""
        t = Test()
        s8.at(t, 'reveal', 0.1, [('MAP_REVEAL_ALL_PERM', m.player('p1')), ('UNIT_AI_TRANSFER', _n('DA'), 1)])
        s8.at(t, 'press', PRESS, [('NAMED_USE_COMMANDBUTTON_ABILITY_AT_WAYPOINT', _n(r), 'Command_CAMPAlliedBomberDrop1',
                                   m.mark(f'spot {r}')) for r in ('DP', 'DA')])
        for r, counter, label in (('DP', 'CNV_A12_DropP', '兵'), ('DA', 'CNV_A12_DropA', '援')):
            t.areas[f'Test A12 Spot {r}'] = square(*DROPS[r][3], 400.0)
            s8.total(t, counter, label, [(w, _has(m, DROPS[r][2], tmpl, k, f'Test A12 Spot {r}'))
                                         for tmpl, w, top in ((GI, 1, 12), (JAV, 10, 8)) for k in range(1, top + 1)])
        s8.watch(t, 12.0)
        return t


    def _has(m, side, tmpl, k, area):
        return 'PLAYER_HAS_COMPARISON_UNIT_TYPE_IN_TRIGGER_AREA', m.player(side), 3, k, tmpl, area


    def _own(m, drops):
        t = _presses(m, drops)
        s8.total(t, 'CNV_A12_Bomb', '机', [(w, _has(m, side, BOMBER, k, 'Test A12 Whole'))
                                           for side, w in (('p1', 1), ('s4', 10), ('s5', 100)) for k in (1, 2)])
        for r, counter, label in (('DP', 'CNV_A12_DropP', '兵'), ('DS', 'CNV_A12_DropS', '敌'),
                                  ('DA', 'CNV_A12_DropA', '援')):
            side = drops[r][2]
            s8.total(t, counter, label, [(w, _has(m, side, tmpl, k, f'Test A12 Spot {r}'))
                                         for tmpl, w, top in ((GI, 1, 6), (JAV, 10, 4)) for k in range(1, top + 1)])
        s8.watch(t, 30.0)
        return t


    def _presses(m, drops):
        t = Test()
        s8.at(t, 'reveal', 0.1, [('MAP_REVEAL_ALL_PERM', m.player('p1')), ('UNIT_AI_TRANSFER', _n('DA'), 1),
                                 ('NAMED_SET_SPECIAL_POWER_COUNTDOWN', _n('DP'), 'SpecialPowerCAMPAlliedBomberDrop2', 0)])
        button = lambda r: ('NAMED_USE_COMMANDBUTTON_ABILITY_AT_WAYPOINT', _n(r), 'Command_CAMPAlliedBomberDrop2',  # noqa
                            m.mark(f'spot {r}'))
        s8.at(t, 'press', PRESS, [button('DP')])
        s8.at(t, 'late', LATE, [button('DP'), button('DA'),
                                ('NAMED_FIRE_SPECIAL_POWER_AT_WAYPOINT', _n('DS'), 'SpecialPowerCAMPAlliedBomberDrop2',
                                 m.mark('spot DS'))])
        t.areas['Test A12 Whole'] = square(2500.0, 2500.0, 2800.0)
        for r, (_x, _y, _side, spot) in drops.items():
            t.areas[f'Test A12 Spot {r}'] = square(*spot, 400.0)
        return t


    MISSION = {'engine_acts_mix': mission, 'engine_acts_drop': drop_mission,
               'engine_acts_ally': lambda: drop_mission(allied=True), 'engine_acts_edge': lambda: drop_mission(edge=True),
               'engine_acts_dropx': lambda: drop_mission(entry=True)}
    CHECKS = {'engine_acts_mix': {'all': all_}, 'engine_acts_drop': {'own': own, 'at': when, 'air': air, 'age': life, 'agx': far, 'fly': fly, 'flx': lambda m: fly(m, True),
                                           'one': one},
              'engine_acts_ally': {'own': own},
              'engine_acts_edge': {'edge': edge}, 'engine_acts_dropx': {'own': own}}
    return dict(MISSION=MISSION, CHECKS=CHECKS, shared=SimpleNamespace(
        BOMBER=BOMBER, drop_mission=drop_mission, own=own))


def engine_acts13():
    """Retail-campaign actions, batch 13 (round 226): the dolphin's jump (water), the bear's roar _ON_NAMED once more, and
    whether the campaign bomber drop's press counts as cast at all -- one run. Mission on maps/probe_air.py: the dolphins in
    its sea trench (x 2160..2440 full depth, y 3050..3550), the rest on the flat east of 'air B'; everyone but the stores
    holding fire (NO_ATTACK). PRESS (3 s); what the data predicts in brackets (15 logic frames a second).
      DJ  AlliedAntiNavalScout (dolphin) NAMED_USE_COMMANDBUTTON_ABILITY_AT_WAYPOINT Command_ActivateJumpSpecialPower 250
          north (a04's intro, 8 uses): WeaponFireSpecialAbilityUpdate, UnpackTime 0, StartAbilityRange 300, weapon
          AlliedAntiNavalScoutJumpWeapon ProjectileSelf at 160 a second -- the Sickle's leap's shape (Sim.leap_press);
          DQ another dolphin told to MOVE 250 north. [DJ there ~1.6 s after the press]
      RN  SovietScoutInfantry (bear) the roar _ON_NAMED its conscript C2 60 north (round 224: held nobody, but C2 was sent
          away 0.3 s after the press); RF another bear, the same _ON_NAMED C4 300 north (does the bear walk over?); RB a
          third, the roar pressed plainly, C1 60 north (the control). The conscripts (s4) stand till PRESS + 5 s, then are
          sent 300 further north. [C1 held to ~13 s; C2 / C4 walk at 8 s if the object order is refused]
      DP  CAMP_PowerStore_AlliedBomberDrop (the player's) and DS (s4's): the button Command_CAMPAlliedBomberDrop2 at a spot
          400 north at PRESS, NAMED_FIRE_SPECIAL_POWER_AT_WAYPOINT SpecialPowerCAMPAlliedBomberDrop2 at LATE (12 s).
          Hypothesis E (round 225's table): does PLAYER_TRIGGERED_SPECIAL_POWER see the press? [engine_super: it sees a
          building's cast for a frame or so]
    Counters:
      跳 = DJ in its jump square + 10 x DQ in its square
      吼 = C1 in its start square + 10 x C2 + 100 x C4 + 1000 x RF within 120 of C4's start
      放 = frames PLAYER_TRIGGERED_SPECIAL_POWER(p1, the drop) + 100 x (s4, the drop) + 10 000 x (p1, SpecialPower_Roar)
      机 = the player's bombers anywhere (0-2) + 10 x s4's + 100 x the player's GIs round DP's spot >= 1 + 1000 x s4's
      BENCH 11-14 (round 226, run_queue; CampActsWetAll_mcp_1114_091622; tests/test_simbench.py
        test_acts_wet_all_as_the_bench; bench row s_k = simulator k + 1): s1-s2 0 111 0 0 | s3 0 111 10101 0 |
        s4 11 111 20101 0 | s5-s6 11 1111 20101 0 | s7-s11 11 1111 30101 0 | s12 11 1111 30202 0 | s13 11 1110 30202 0 |
        s14-s16 11 1100 30202 0 | s17-s27 11 1000 30202 0.
        DJ / DQ: both in their squares by s4 (the jump as Sim.leap_press; the swimmer as fast: not telling). The roar
        _ON_NAMED does go off: RF walked up to C4 (1000 at s5), cast s7; RN cast s4, a reading after RB's s3; C2 / C4 held
        10 s like C1 (round 224's "nobody held" was C2 sent away at 3.3 s: held outside its square). Each cast seen once by
        PLAYER_TRIGGERED_SPECIAL_POWER (10 000). The drop: both stores' button seen cast at the press (1 / 100), the
        by-name casts at 12 s once more (s12) -- the press counts, and still no bomber, no GI (机 0): what fails is the
        OCL's creation (CREATE_AT_EDGE_NEAR_SOURCE), not the press; left inferred (inventory NOTES).
    """
    from maps import probe_air
    from modkit.parts import Mission, Script, Test, counted, square, status
    from modkit import benchscript as s8

    MAN = 'SovietAntiInfantryInfantry'
    BEAR = 'SovietScoutInfantry'
    DOLPHIN = 'AlliedAntiNavalScout'
    STORE = 'CAMP_PowerStore_AlliedBomberDrop'
    BOMBER = 'CAMP_AlliedBomberAircraft_Infantry_1'
    GI = 'AlliedAntiInfantryInfantry'
    DROP_POWER = 'SpecialPowerCAMPAlliedBomberDrop2'
    ROAR = 'Command_ActivateRoarSpecialPower'
    ROAR_POWER = 'SpecialPower_Roar'
    JUMP = 'Command_ActivateJumpSpecialPower'
    LAND, SEA = 'air B', 'air sea S'
    # row -> (template, x, y, side, site)
    ROWS = {'DJ': (DOLPHIN, 2400.0, 3120.0, 'p1', SEA), 'DQ': (DOLPHIN, 2200.0, 3120.0, 'p1', SEA),
            'RB': (BEAR, 4400.0, 2000.0, 'p1', LAND), 'C1': (MAN, 4400.0, 2060.0, 's4', LAND),
            'RN': (BEAR, 3400.0, 2000.0, 'p1', LAND), 'C2': (MAN, 3400.0, 2060.0, 's4', LAND),
            'RF': (BEAR, 3900.0, 2000.0, 'p1', LAND), 'C4': (MAN, 3900.0, 2300.0, 's4', LAND),
            'DP': (STORE, 3400.0, 2700.0, 'p1', LAND), 'DS': (STORE, 4400.0, 2700.0, 's4', LAND)}
    JUMPS = {'DJ': 250.0, 'DQ': 250.0}                 # north
    SPOT = 400.0                                       # a store's spot, north of it
    PRESS, LATE, RUN = 3.0, 12.0, 26.0
    AWAY = PRESS + 5.0


    def _n(part):
        return f'UNIT - CNV A13 {part}'


    def mission():
        m = Mission(name='CampActsWet', map=probe_air, units=[], facts={})
        m.spawns |= {r[0] for r in ROWS.values()} | {BOMBER, GI, 'AlliedAntiVehicleInfantry'}
        for row, (tmpl, x, y, side, site) in ROWS.items():
            o = probe_air.SITES[site]
            m.put(tmpl, site, x - o.x, y - o.y, side=side, angle=0.0, name=_n(row), role=row.lower())
            if row in JUMPS:
                m.waypoint(f'jump {row}', f'CNV A13 Jump {row}', site, x - o.x, y + JUMPS[row] - o.y)
            if row.startswith('C'):
                m.waypoint(f'away {row}', f'CNV A13 Away {row}', site, x - o.x, y + 300.0 - o.y)
            if row in ('DP', 'DS'):
                m.waypoint(f'spot {row}', f'CNV A13 Spot {row}', site, x - o.x, y + SPOT - o.y)
        return m


    def all_(m):
        t = Test()
        hold = [('UNIT_CHANGE_OBJECT_STATUS', _n(r), status('NO_ATTACK'), 1) for r in ROWS if r not in ('DP', 'DS')]
        s8.at(t, 'hold', 0.1, hold + [('MAP_REVEAL_ALL_PERM', m.player('p1'))])
        s8.at(t, 'press', PRESS, [
            ('NAMED_USE_COMMANDBUTTON_ABILITY_AT_WAYPOINT', _n('DJ'), JUMP, m.mark('jump DJ')),
            ('MOVE_NAMED_UNIT_TO', _n('DQ'), m.mark('jump DQ')),
            ('NAMED_USE_COMMANDBUTTON_ABILITY', _n('RB'), ROAR),
            ('NAMED_USE_COMMANDBUTTON_ABILITY_ON_NAMED', _n('RN'), ROAR, _n('C2')),
            ('NAMED_USE_COMMANDBUTTON_ABILITY_ON_NAMED', _n('RF'), ROAR, _n('C4')),
            ('NAMED_USE_COMMANDBUTTON_ABILITY_AT_WAYPOINT', _n('DP'), 'Command_CAMPAlliedBomberDrop2', m.mark('spot DP')),
            ('NAMED_USE_COMMANDBUTTON_ABILITY_AT_WAYPOINT', _n('DS'), 'Command_CAMPAlliedBomberDrop2', m.mark('spot DS'))])
        s8.at(t, 'away', AWAY, [('MOVE_NAMED_UNIT_TO', _n(c), m.mark(f'away {c}')) for c in ('C1', 'C2', 'C4')])
        s8.at(t, 'late', LATE, [('NAMED_FIRE_SPECIAL_POWER_AT_WAYPOINT', _n(r), DROP_POWER, m.mark(f'spot {r}'))
                                for r in ('DP', 'DS')])
        area = {}
        for row in JUMPS:
            area[row] = f'Test A13 Jump {row}'
            t.areas[area[row]] = square(*m.point(f'jump {row}'), 60.0)
        for row in ('C1', 'C2', 'C4'):
            area[row] = f'Test A13 Start {row}'
            t.areas[area[row]] = square(ROWS[row][1], ROWS[row][2], 30.0)
        area['RF'] = 'Test A13 Near C4'
        t.areas[area['RF']] = square(ROWS['C4'][1], ROWS['C4'][2], 120.0)
        t.areas['Test A13 Whole'] = square(2500.0, 2500.0, 2500.0)
        for r in ('DP', 'DS'):
            t.areas[f'Test A13 Spot {r}'] = square(*m.point(f'spot {r}'), 400.0)
        inside = lambda row: ('NAMED_INSIDE_AREA', _n(row), area[row])  # noqa: E731
        s8.total(t, 'CNV_A13_Jump', '跳', [(1, inside('DJ')), (10, inside('DQ'))])
        s8.total(t, 'CNV_A13_Roar', '吼', [(1, inside('C1')), (10, inside('C2')), (100, inside('C4')),
                                           (1000, inside('RF'))])
        p1, s4 = m.player('p1'), m.player('s4')
        t.counters.append(('CNV_A13_Cast', '放'))       # only added to: a cast is seen for a frame or so
        for who, power, w in ((p1, DROP_POWER, 1), (s4, DROP_POWER, 100), (p1, ROAR_POWER, 10000)):
            t.scripts.append(Script(f'Test - A13 cast {w}', [('PLAYER_TRIGGERED_SPECIAL_POWER', who, power)],
                                    [('INCREMENT_COUNTER', w, 'CNV_A13_Cast')], once=False))
        has = lambda who, tmpl, k, a: ('PLAYER_HAS_COMPARISON_UNIT_TYPE_IN_TRIGGER_AREA', who, 3, k, tmpl, a)  # noqa
        s8.total(t, 'CNV_A13_Bomb', '机', [(1, has(p1, BOMBER, 1, 'Test A13 Whole')),
                                           (1, has(p1, BOMBER, 2, 'Test A13 Whole')),
                                           (10, has(s4, BOMBER, 1, 'Test A13 Whole')),
                                           (10, has(s4, BOMBER, 2, 'Test A13 Whole')),
                                           (100, has(p1, GI, 1, 'Test A13 Spot DP')),
                                           (1000, has(s4, GI, 1, 'Test A13 Spot DS'))])
        s8.watch(t, RUN)
        return t


    WING = 'JapanAntiAirShip'                          # the Sea-Wing: on the water, Command_JAAS_Transform takes it up
    WINGS = {'WT': 2200.0, 'WB': 2300.0, 'WP': 2400.0}  # x in the trench, all at y 3200
    SHORE = 650.0                                      # each one's land point, north of it (y 3850: past the bank)
    BACK = PRESS + 3.0


    def wing_mission():
        """Round 278 (j05's AAS -> AVA, 7 uses): WT pressed at PRESS, WB at PRESS and again at BACK, WP never; all three
        MOVEd to their land point a second after BACK. [the second ToggleState: TRANSFORMATION_TOGGLE_STATE, LocomotorSet
        SUPERSONIC 150, the JetAIUpdate: WT flies over the bank (~650 at 150); WB / WP on the water locomotor stay put]"""
        m = Mission(name='CampActsWing', map=probe_air, units=[], facts={})
        m.spawns |= {WING}
        o = probe_air.SITES[SEA]
        for row, x in WINGS.items():
            m.put(WING, SEA, x - o.x, 3200.0 - o.y, angle=1.5708, name=_n(row), role=row.lower())
            m.waypoint(f'shore {row}', f'CNV A13 Shore {row}', SEA, x - o.x, 3200.0 + SHORE - o.y)
            m.waypoint(f'home {row}', f'CNV A13 Home {row}', SEA, x - o.x, 3200.0 - o.y)
        return m


    def wing(m):
        """态 = WT TRANSFORMATION_TOGGLE_STATE + 10 x WB's + 100 x WT AIRBORNE_TARGET + 1000 x WB's;
        岸 = WT in its land square (100) + 10 x WB + 100 x WP."""
        t = Test()
        s8.at(t, 'hold', 0.1, [('UNIT_CHANGE_OBJECT_STATUS', _n(r), status('NO_ATTACK'), 1) for r in WINGS] +
              [('MAP_REVEAL_ALL_PERM', m.player('p1'))])
        s8.at(t, 'press', PRESS, [('NAMED_USE_COMMANDBUTTON_ABILITY', _n(r), 'Command_JAAS_Transform') for r in ('WT', 'WB')])
        s8.at(t, 'back', BACK, [('NAMED_USE_COMMANDBUTTON_ABILITY', _n('WB'), 'Command_JAAS_Transform')])
        s8.at(t, 'move', BACK + 1.0, [('MOVE_NAMED_UNIT_TO', _n(r), m.mark(f'shore {r}')) for r in WINGS])
        for r in WINGS:
            t.areas[f'Test A13 Shore {r}'] = square(*m.point(f'shore {r}'), 100.0)
        has = lambda r, bit: ('UNIT_HAS_OBJECT_STATUS', _n(r), status(bit))  # noqa: E731
        s8.total(t, 'CNV_A13_Wing', '态', [(1, has('WT', 'TRANSFORMATION_TOGGLE_STATE')),
                                           (10, has('WB', 'TRANSFORMATION_TOGGLE_STATE')),
                                           (100, has('WT', 'AIRBORNE_TARGET')), (1000, has('WB', 'AIRBORNE_TARGET'))])
        s8.total(t, 'CNV_A13_Shore', '岸', [(w, ('NAMED_INSIDE_AREA', _n(r), f'Test A13 Shore {r}'))
                                            for r, w in (('WT', 1), ('WB', 10), ('WP', 100))])
        s8.watch(t, 18.0)
        return t


    def wing_land(m):
        """Round 345: up at PRESS, both over the bank to their land points, WT pressed back at 12 s over land (WB not);
        at 18 s both MOVEd to their start on the water. 态 as wing; 岸 = WT on its land point + 10 x WB's + 100 x WT
        back at its start (the trench, 100)."""
        t = Test()
        s8.at(t, 'hold', 0.1, [('UNIT_CHANGE_OBJECT_STATUS', _n(r), status('NO_ATTACK'), 1) for r in WINGS] +
              [('MAP_REVEAL_ALL_PERM', m.player('p1'))])
        s8.at(t, 'press', PRESS, [('NAMED_USE_COMMANDBUTTON_ABILITY', _n(r), 'Command_JAAS_Transform') for r in ('WT', 'WB')])
        s8.at(t, 'move', PRESS + 1.0, [('MOVE_NAMED_UNIT_TO', _n(r), m.mark(f'shore {r}')) for r in ('WT', 'WB')])
        s8.at(t, 'back', 12.0, [('NAMED_USE_COMMANDBUTTON_ABILITY', _n('WT'), 'Command_JAAS_Transform')])
        s8.at(t, 'home', 18.0, [('MOVE_NAMED_UNIT_TO', _n(r), m.mark(f'home {r}')) for r in ('WT', 'WB')])
        for r in ('WT', 'WB'):
            t.areas[f'Test A13 Shore {r}'] = square(*m.point(f'shore {r}'), 100.0)
        t.areas['Test A13 Home WT'] = square(*m.point('home WT'), 100.0)
        has = lambda r, bit: ('UNIT_HAS_OBJECT_STATUS', _n(r), status(bit))  # noqa: E731
        s8.total(t, 'CNV_A13_Wing', '态', [(1, has('WT', 'TRANSFORMATION_TOGGLE_STATE')),
                                           (10, has('WB', 'TRANSFORMATION_TOGGLE_STATE')),
                                           (100, has('WT', 'AIRBORNE_TARGET')), (1000, has('WB', 'AIRBORNE_TARGET'))])
        s8.total(t, 'CNV_A13_Shore', '岸', [(1, ('NAMED_INSIDE_AREA', _n('WT'), 'Test A13 Shore WT')),
                                            (10, ('NAMED_INSIDE_AREA', _n('WB'), 'Test A13 Shore WB')),
                                            (100, ('NAMED_INSIDE_AREA', _n('WT'), 'Test A13 Home WT'))])
        s8.watch(t, 30.0)
        return t


    # Round 320: TEAM_PARTIAL_USE_COMMANDBUTTON(percent, team, button) (j05 'Rocket Angels Setup', 2 uses, both 100 %:
    # Command_ToggleLockDownGunSpecialPower, the Rocket Angel's ToggleStatusSpecialAbilityUpdate, its second state
    # GENERIC_TOGGLE_STATE + USER_6). Four teams of the player's Rocket Angels on the flat east of 'air B', pressed at 3 s:
    # PA 3 at 100, PB 4 at 50, PC 3 at 50, PD 3 at 1 (floor / round / ceiling: PC 1 / 2 / 2, PD 0 / 0 / 1). A team's
    # counter = 10^k for its k-th member (placement order) in GENERIC_TOGGLE_STATE: which members, not only how many.
    ANGEL = 'JapanAntiVehicleInfantryTech3'
    PARTS = {'PA': (100.0, 3, 2000.0, '甲'), 'PB': (50.0, 4, 2150.0, '乙'), 'PC': (50.0, 3, 2300.0, '丙'),
             'PD': (1.0, 3, 2450.0, '丁')}


    def partial_mission():
        m = Mission(name='CampActsRkt', map=probe_air, units=[], facts={})
        m.spawns |= {ANGEL}
        o = probe_air.SITES[LAND]
        for row, (_, n, y, _) in PARTS.items():
            c = m.crew(f'T{row}')
            for k in range(n):
                m.put(ANGEL, LAND, 3400.0 + 60.0 * k - o.x, y - o.y, angle=0.0, name=_n(f'{row} {k}'),
                      role=f'{row.lower()} {k}', props={'originalOwner': c})
        return m


    def partial(m):
        t = Test()
        s8.at(t, 'press', PRESS, [('TEAM_PARTIAL_USE_COMMANDBUTTON', pct, m.teams[f'T{row}'],
                                   'Command_ToggleLockDownGunSpecialPower') for row, (pct, *_) in PARTS.items()])
        for row, (_, n, _, lab) in PARTS.items():
            s8.total(t, f'CNV_A13_{row}', lab, [(10 ** k, ('UNIT_HAS_OBJECT_STATUS', _n(f'{row} {k}'),
                                                           status('GENERIC_TOGGLE_STATE'))) for k in range(n)])
        s8.watch(t, 10.0)
        return t


    # Round 321: TEAM_IS_ATTACKED_AND_CANNOT_RETALIATE_ANY(team) (j04 'Japan02 - Counter Update', 2 uses, on teams of
    # statues and harbour buildings). Each target alone on a team of the player's, its attacker s4's, told at 1 s
    # NAMED_ATTACK_NAMED: TU / TD an MCV (unarmed) by a conscript -- at GONE TU's attacker holds fire and walks 700
    # north, TD's is deleted; TR a peacekeeper by a conscript (it shoots back); TA a Guardian by a Twinblade (it cannot
    # hit air); TS j04's statue by a conscript (no AI). 还 = the bit of each team the condition holds for; 血 = TU's MCV
    # health + 1000 x TS's statue's (both hit at all).
    MCV, STATUE, HELI = 'AlliedMCV', 'TH_EmperorFlagpoleStatue', 'SovietAntiGroundAircraft'
    HITS = {'TU': (MCV, MAN, 3000.0, 2000.0, 1), 'TD': (MCV, MAN, 3600.0, 2000.0, 2),
            'TR': ('AlliedAntiInfantryInfantry', MAN, 4200.0, 2000.0, 4), 'TA': ('AlliedAntiVehicleVehicleTech1', HELI,
            3900.0, 2700.0, 8), 'TS': (STATUE, MAN, 4500.0, 2700.0, 16)}
    GONE = 8.0


    def hit_mission():
        m = Mission(name='CampActsRet', map=probe_air, units=[], facts={})
        m.spawns |= {MCV, STATUE, HELI, MAN, 'AlliedAntiInfantryInfantry', 'AlliedAntiVehicleVehicleTech1'}
        o = probe_air.SITES[LAND]
        for row, (tmpl, foe, x, y, _) in HITS.items():
            m.put(tmpl, LAND, x - o.x, y - o.y, angle=0.0, name=_n(row), role=row.lower(),
                  props={'originalOwner': m.crew(row)})
            m.put(foe, LAND, x - o.x, y + 150.0 - o.y, side='s4', angle=3.1416, name=_n(f'{row} foe'), role=f'{row} foe')
        m.waypoint('away', 'CNV A13 Away TU', LAND, 3000.0 - o.x, 2700.0 - o.y)
        return m


    def hit(m):
        t = Test()
        s8.at(t, 'hit', 1.0, [('NAMED_ATTACK_NAMED', _n(f'{r} foe'), _n(r)) for r in HITS])
        s8.at(t, 'gone', GONE, [('UNIT_CHANGE_OBJECT_STATUS', _n('TU foe'), status('NO_ATTACK'), 1),
                                ('MOVE_NAMED_UNIT_TO', _n('TU foe'), m.mark('away')), ('NAMED_DELETE', _n('TD foe'))])
        s8.total(t, 'CNV_A13_Ret', '还', [(w, ('TEAM_IS_ATTACKED_AND_CANNOT_RETALIATE_ANY', m.teams[r]))
                                          for r, (*_, w) in HITS.items()])
        counted('CNV_A13_HpU', '基地车血', t, health=_n('TU'))
        counted('CNV_A13_HpS', '雕像血', t, health=_n('TS'))
        s8.watch(t, 20.0)
        return t


    MISSION = {'engine_acts_wet': mission, 'engine_acts_wing': wing_mission, 'engine_acts_rkt': partial_mission,
               'engine_acts_ret': hit_mission}
    CHECKS = {'engine_acts_wet': {'all': all_}, 'engine_acts_wing': {'all': wing, 'lnd': wing_land}, 'engine_acts_rkt': {'p': partial},
              'engine_acts_ret': {'r': hit}}
    return dict(MISSION=MISSION, CHECKS=CHECKS)


def engine_acts3():
    """Retail-campaign actions, batch 3 (round 213; the gaps of `inventory_retail.py --part 脚本动作`). Mission on
    maps/probe_border.py as benches/script/orders/checks.py#engine_acts (its SLOT places, clear of probe_range's lanes and start); enemies on
    Soviet_4. Nobody here is an enemy unit, so nobody fires unless told. What the simulator predicts is in brackets.

      tel     teleport: crew Tel (three tanks, 60 apart) MOVE_TEAM_TO 'tel go' (400 east) at 1 s, TEAM_TELEPORT_TO_WAYPOINT
                   'tel to' (700 south of where they stood) at 2 s.
              garrison: crew Gar (six conscripts) TEAM_GARRISON_SPECIFIC_BUILDING the player's Bullfrog 'gfrog' (five
                   places, 300 east) at 2 s.
              ref: crew RefT (one conscript 'refm' at M); the player's tanks 'refb' (named, 250 west of M), crew CA's
                   unnamed one (300 east), crew CC's unnamed one (400 south); TEAM_SET_PLAYERS_NEAREST_UNIT_OF_TYPE_TO_
                   REFERENCE(tank, RefT, ref) at 3 s and 6 s, NAMED_DELETE(ref) at 4 s and 7 s.
              acquire: the player's 'aaq' and 'aaq0' (tanks) 210 from a Soviet_4 power plant each; UNIT_ALLOW_AI_AUTOACQUIRE
                   (aaq, 1) at 2 s.
              cap: PLAYER_SET_MONEY(Player_1, 1000) at the start; PLAYER_SET_MONEY_CAP 3000 at 2 s; PLAYER_GIVE_MONEY 5000 at
                   3 s; cap 500 at 5 s; PLAYER_SET_MONEY 10000 at 7 s; cap 0 at 9 s; give 100 at 10 s; set 20000 at 12 s.
              钱 = Player_1's money
              位 (every frame) = Tel's tanks in 'tel to' (ones) + in 'tel go' (tens) + Gar's men ENCLOSED (hundreds)
              旗 (every frame) = 1 refb alive 2 CA has units 4 CC has units 8 NAMED_ATTACKED_BY_OBJECTTYPE(aplant, tank)
                16 (aplant0, tank)
              [simulator, INFERRED: 位 0 -> 3 at 2 s (teleported, the move dropped as UNIT_TELEPORT_TO_WAYPOINT's) -> 503
              (five walk in, the room asked as NAMED_GARRISON_SPECIFIC_BUILDING); 旗 7 -> 6 at 4 s (the nearest of the
              player's tanks to RefT's middle, named or not: refb) -> 4 at 7 s (CA's next) -> +8 from ~3 s (aaq takes the
              plant as TEAM_ALLOW_AI_AUTOACQUIRE's member); 钱 1000 -> 3000 at 3 s (the give capped) -> 500 at 5 s ->
              500 at 7 s -> 20000 at 12 s (cap 0 = none) -- the cap's every step a guess]
      BENCH 11-13 (round 213, run_queue, CampActsTTel_mcp_1113_203544; tests/test_simbench.py test_acts_tel_as_the_bench):
        钱 / 位 / 旗  s1 1000 3 15 | s2 6000 3 15 | s3 6000 3 14 | s4 6000 103 14 | s5 6000 203 14 | s6 10000 303 12 |
        s7 10000 403 12 | s8 10000 503 12 | s9-s10 10100 503 12 | s11-s31 20000 503 12. The bench's seconds run 1-2 s
        ahead. Against the prediction: the money cap holds no script's money (the give over the cap, the cap under the
        money, the set over it: all kept -- simulator: recorded, unused; what it caps not benched, inventory NOTES); the
        walk-in garrison put nobody in on the simulator (a transport was only walked to) -- on the bench five of six went
        in, one a second (fixed: simgarrison walks into a transport as into a house, the room asked; the simulator's
        first one goes in ~2 s later than the bench's, not chased). Teleport (the move dropped), the reference (named
        counted, nearest the team's middle: refb, then CA) and UNIT_ALLOW_AI_AUTOACQUIRE as predicted.
    """
    from maps import probe_border
    from modkit.parts import Mission, Script, Test, square, status
    from modkit import benchscript as s8

    TANK, PLANT, MAN, FROG = 'AlliedAntiVehicleVehicleTech1', 'SovietPowerPlant', 'SovietAntiInfantryInfantry', \
        'SovietAntiAirShip'
    O = (1300.0, 4300.0)                            # probe_border's 'stop row'
    RUN = 30.0
    TEL, TEL_GO, TEL_TO = (600.0, 4000.0), (1000.0, 4000.0), (600.0, 4700.0)
    GAR, FROGAT = (1400.0, 4000.0), (1700.0, 4000.0)
    M = (2200.0, 4000.0)
    REFB, CA, CC = (M[0] - 250.0, M[1]), (M[0] + 300.0, M[1]), (M[0], M[1] + 400.0)
    AAQ = {'aaq': (3000.0, 4000.0), 'aaq0': (3800.0, 4000.0)}
    REF = 'UNITRef - CNV Act3 Nearest'


    def _n(part):
        return f'UNIT - CNV Act3 {part.title()}'


    def _unit(m, role, side, template, x, y, crew=None, named=True):
        props = {'originalOwner': m.crew(crew, side=side)} if crew else {}
        m.put(template, 'stop row', x - O[0], y - O[1], side=side, angle=0.0 if side == 'p1' else 3.1416,
              name=_n(role) if named else '', role=role, props=props)


    def mission():
        m = Mission(name='CampActsT', map=probe_border, units=[], facts={})
        m.spawns |= {TANK, PLANT, MAN, FROG}
        for k in range(3):
            _unit(m, f'tel {k}', 'p1', TANK, TEL[0], TEL[1] - 60.0 + 60.0 * k, crew='Tel')
        for spot, at in (('tel go', TEL_GO), ('tel to', TEL_TO)):
            m.waypoint(spot, f'Test Act3 {spot.title()}', 'stop row', at[0] - O[0], at[1] - O[1])
        for k in range(6):
            _unit(m, f'gar {k}', 'p1', MAN, GAR[0] - 90.0 + 35.0 * k, GAR[1], crew='Gar')
        _unit(m, 'gfrog', 'p1', FROG, *FROGAT)
        _unit(m, 'refm', 'p1', MAN, *M, crew='RefT')
        _unit(m, 'refb', 'p1', TANK, *REFB)
        _unit(m, 'ref a', 'p1', TANK, *CA, crew='CA', named=False)
        _unit(m, 'ref c', 'p1', TANK, *CC, crew='CC', named=False)
        for role, (x, y) in AAQ.items():
            _unit(m, role, 'p1', TANK, x, y)
            _unit(m, 'aplant' + role[3:], 's4', PLANT, x + 210.0, y)
        return m


    def tel(m):
        t = Test()
        p1 = m.player()
        t.areas['Test Act3 To'] = square(*TEL_TO, 150.0)
        t.areas['Test Act3 Go'] = square(*TEL_GO, 150.0)
        t.scripts.append(Script('Test - Act3 start', [], [('PLAYER_SET_MONEY', p1, 1000)]))
        pick = ('TEAM_SET_PLAYERS_NEAREST_UNIT_OF_TYPE_TO_REFERENCE', TANK, m.teams['RefT'], REF)
        s8.at(t, 'one', 1.0, [('MOVE_TEAM_TO', m.teams['Tel'], m.mark('tel go'))])
        s8.at(t, 'two', 2.0, [('TEAM_TELEPORT_TO_WAYPOINT', m.teams['Tel'], m.mark('tel to')),
                              ('TEAM_GARRISON_SPECIFIC_BUILDING', m.teams['Gar'], _n('gfrog')),
                              ('UNIT_ALLOW_AI_AUTOACQUIRE', _n('aaq'), 1),
                              ('PLAYER_SET_MONEY_CAP', p1, 3000)])
        s8.at(t, 'three', 3.0, [pick, ('PLAYER_GIVE_MONEY', p1, 5000)])
        s8.at(t, 'four', 4.0, [('NAMED_DELETE', REF)])
        s8.at(t, 'five', 5.0, [('PLAYER_SET_MONEY_CAP', p1, 500)])
        s8.at(t, 'six', 6.0, [pick])
        s8.at(t, 'seven', 7.0, [('NAMED_DELETE', REF), ('PLAYER_SET_MONEY', p1, 10000)])
        s8.at(t, 'nine', 9.0, [('PLAYER_SET_MONEY_CAP', p1, 0)])
        s8.at(t, 'ten', 10.0, [('PLAYER_GIVE_MONEY', p1, 100)])
        s8.at(t, 'twelve', 12.0, [('PLAYER_SET_MONEY', p1, 20000)])
        t.counters.append(('CNV_Act3_M', '钱'))
        t.scripts.append(Script('Test - CNV_Act3_M', [], [('SET_PLAYER_MONEY_TO_COUNTER', p1, 'CNV_Act3_M')], once=False))
        tanks = [_n(f'tel {k}') for k in range(3)]
        s8.total(t, 'CNV_Act3_Where', '位', [(1, ('NAMED_INSIDE_AREA', u, 'Test Act3 To')) for u in tanks]
                 + [(10, ('NAMED_INSIDE_AREA', u, 'Test Act3 Go')) for u in tanks]
                 + [(100, ('UNIT_HAS_OBJECT_STATUS', _n(f'gar {k}'), status('ENCLOSED'))) for k in range(6)])
        s8.total(t, 'CNV_Act3_Flags', '旗', [
            (1, ('NAMED_NOT_DESTROYED', _n('refb'))), (2, ('TEAM_HAS_UNITS', m.teams['CA'])),
            (4, ('TEAM_HAS_UNITS', m.teams['CC'])),
            (8, ('NAMED_ATTACKED_BY_OBJECTTYPE', _n('aplant'), TANK)),
            (16, ('NAMED_ATTACKED_BY_OBJECTTYPE', _n('aplant0'), TANK))])
        s8.watch(t, RUN)
        return t


    MISSION = {'engine_acts_tel': mission}
    CHECKS = {'engine_acts_tel': {'tel': tel}}
    return dict(MISSION=MISSION, CHECKS=CHECKS)


def engine_acts4():
    """Retail-campaign actions, batch 4 (round 214; the gaps of `inventory_retail.py --part 脚本动作`): powers, the context
    attack, buildability. Mission on maps/probe_border.py as benches/script/orders/checks.py#engine_acts3 ('stop row' offsets, enemies on
    Soviet_4, nobody fires unless told). What the simulator predicts is in brackets.

      pow   X = SpecialPowerOrbitalRefuse_Rank1, Y = SpecialPower_DesolatorBomb_Level1 (PlayerSpellBook powers, each
              RequiredPlayerTech PlayerTech_Soviet_<..>_Rank1 and RequiredObject SovietConstructionYard). Player_1 and
              Soviet_4 each own a SovietConstructionYard ('syard', 'syard4').
              2 s: PLAYER_GRANT_SPECIAL_POWER(X, Player_1), (X, Soviet_4); PLAYER_SET_SPECIAL_POWER_COUNTDOWN(Player_1, Y, 0)
                   (Y not granted yet)
              5 s: COUNTDOWN(Player_1, X, 0)          8 s: GRANT(Y, Player_1)        11 s: NAMED_DELETE syard
              14 s: COUNTDOWN(Soviet_4, X, 0)         17 s: COUNTDOWN(Soviet_4, X, 5)  26 s: COUNTDOWN(Soviet_4, X, 0)
              技能 (every frame) = SKIRMISH_SPECIAL_POWER_READY (P1, X) 1 (P1, Y) 2 (s4, X) 4 + PLAYER_HAS_PLAYER_TECH
                (P1, X's tech) 8 (P1, Y's tech) 16 (s4, X's tech) 32
      ctx   UNIT_CONTEXT_SENSITIVE_ATTACK at 2 s: the player's engineer 'eng' -> Soviet_4's power plant 'cplant'; tank 'ctank'
              -> Soviet_4's plant 'tplant'; tank 'ftank' -> the player's own plant 'fplant'; engineer 'eng2' -> Soviet_4's
              plant 'dplant', which got UNIT_CHANGE_OBJECT_STATUS(SKIRMISH_AI_DO_NOT_TAKE, 1) at 1 s. 'eng0' next to
              Soviet_4's 'cplant0', no order (control).
              旗 (every frame) = NAMED_OWNED_BY_PLAYER(Player_1, ...) cplant 1 cplant0 2 dplant 4 + NAMED_ATTACKED_BY_
                OBJECTTYPE(tplant, tank) 8 (fplant, tank) 16
      bld   the player's barracks bk1 / bk2 / bk3 (Allied, a power plant by them, money 20000 at the start).
              bk1: press the spy (AlliedInfiltrationInfantry, needs Upgrade_AlliedTech2) at 1 s; TECHTREE_MODIFY_
                   BUILDABILITY_OBJECT(spy, 1 IGNORE_PREREQUISITES) at 3 s; press again at 4 s.
              bk2: modify(peacekeeper AlliedAntiInfantryInfantry, 2 NO) at 1 s; press at 2 s; modify(peacekeeper, 0 YES) at
                   8 s; press at 9 s.
              bk3: modify(dog AlliedScoutInfantry, 3 ONLY_BY_AI) at 1 s; press at 2 s.
              造 (every frame) = PLAYER_HAS_OBJECT_COMPARISON(Player_1, >=, 1, ...) spy 1 peacekeeper 10 dog 100
              钱 = Player_1's money
      [simulator before the bench: no READY (技能 0), the context attack and buildability not modelled (旗 0, 造 100 110
      with the spy never: NO ignored, the spy's prerequisite asked)]
      BENCH 11-13 (round 214, run_queue, CampActsUActs_mcp_1113_215338; tests/test_simbench.py test_acts_u_as_the_bench):
        技能 / 旗 / 造 / 钱  s1 45 0 0 19868 | s2 45 0 0 19728 | s3-s5 45 5 100 ~19300 | s6-s8 63 5 110 | s9-s12 60 5 110 |
        s13-s14 60 5 111 18400 | s15-s19 56 5 111 | s20-s33 60 5 111 18400. The bench's seconds run 1-2 ahead.
        Powers: the grant gives the protocol (8, 32) and the power READY at once (1, 4), no countdown needed; Y's countdown
        0 before its grant did nothing seen, its grant at 8 s ready at once (+2 +16); the yard deleted at 11 s: P1's READY
        both gone (-3), the protocols kept; s4's countdown 5 at 17 s: not ready s15-s19, ready again from s20 -- a positive
        countdown DID come back here (engine_power / engine_aispecial never saw it: a building's power, not chased).
        Context attack: both engineers took their plants (旗 5: DO_NOT_TAKE no bar), the uncommanded one not; the tank on
        the enemy plant 210 off never fired in 30 s (prediction: attack), on its own plant neither.
        Buildability: the dog (ONLY_BY_AI) and the peacekeeper (NO) were built by the script's presses at once; the spy's
        press at 1 s refused (no Upgrade_AlliedTech2), at 4 s after IGNORE_PREREQUISITES built (s13 = 4 + 10 s); money
        1600 = 200 + 2 x 200 + 1000. The player's own button under NO / ONLY_BY_AI not benched (simulator: refused).
    """
    from maps import probe_border
    from modkit.parts import Mission, Script, Test, status
    from modkit import benchscript as s8

    TANK, PLANT, ENG, CY = 'AlliedAntiVehicleVehicleTech1', 'SovietPowerPlant', 'AlliedEngineer', 'SovietConstructionYard'
    BARRACKS, APLANT = 'AlliedBarracks', 'AlliedPowerPlant'
    SPY, PK, DOG = 'AlliedInfiltrationInfantry', 'AlliedAntiInfantryInfantry', 'AlliedScoutInfantry'
    PRESS = {SPY: 'Command_ConstructAlliedInfiltrationInfantry', PK: 'Command_ConstructAlliedAntiInfantryInfantry',
             DOG: 'Command_ConstructAlliedScoutInfantry'}
    X, Y = 'SpecialPowerOrbitalRefuse_Rank1', 'SpecialPower_DesolatorBomb_Level1'
    TX, TY = 'PlayerTech_Soviet_OrbitalRefuse_Rank1', 'PlayerTech_Soviet_DesolatorBomb_Rank1'
    O = (1300.0, 4300.0)                            # probe_border's 'stop row'
    RUN = 32.0
    YARDS = {'syard': ('p1', (700.0, 4650.0)), 'syard4': ('s4', (1700.0, 4650.0))}
    # (who, its template, its side, where) -> (target, its template, its side, where)
    PAIRS = {'eng': (ENG, (2050.0, 4000.0), 'cplant', 's4'), 'eng0': (ENG, (2050.0, 4700.0), 'cplant0', 's4'),
             'ctank': (TANK, (2790.0, 4000.0), 'tplant', 's4'), 'ftank': (TANK, (2790.0, 4700.0), 'fplant', 'p1'),
             'eng2': (ENG, (3650.0, 4000.0), 'dplant', 's4')}
    BKS = {'bk1': (2600.0, 2700.0), 'bk2': (3100.0, 2700.0), 'bk3': (3600.0, 2700.0), 'bpow': (4100.0, 2700.0)}


    def _n(part):
        return f'UNIT - CNV Act4 {part.title()}'


    def _unit(m, role, side, template, x, y):
        m.put(template, 'stop row', x - O[0], y - O[1], side=side, angle=0.0 if side == 'p1' else 3.1416,
              name=_n(role), role=role)


    def mission():
        m = Mission(name='CampActsU', map=probe_border, units=[], facts={})
        m.spawns |= {TANK, PLANT, ENG, CY, BARRACKS, APLANT, SPY, PK, DOG}
        for role, (side, at) in YARDS.items():
            _unit(m, role, side, CY, *at)
        for who, (template, (x, y), target, side) in PAIRS.items():
            _unit(m, who, 'p1', template, x, y)
            _unit(m, target, side, PLANT, x + (150.0 if template == ENG else 210.0), y)
        for role, at in BKS.items():
            _unit(m, role, 'p1', APLANT if role == 'bpow' else BARRACKS, *at)
        return m


    def acts(m):
        t = Test()
        p1, s4 = m.player(), m.player('s4')
        t.scripts.append(Script('Test - Act4 start', [], [('PLAYER_SET_MONEY', p1, 20000)]))
        s8.at(t, 'a1', 1.0, [('UNIT_CHANGE_OBJECT_STATUS', _n('dplant'), status('SKIRMISH_AI_DO_NOT_TAKE'), 1),
                             ('NAMED_USE_COMMANDBUTTON_ABILITY', _n('bk1'), PRESS[SPY]),
                             ('TECHTREE_MODIFY_BUILDABILITY_OBJECT', PK, 2),
                             ('TECHTREE_MODIFY_BUILDABILITY_OBJECT', DOG, 3)])
        s8.at(t, 'a2', 2.0, [('PLAYER_GRANT_SPECIAL_POWER', X, p1), ('PLAYER_GRANT_SPECIAL_POWER', X, s4),
                             ('PLAYER_SET_SPECIAL_POWER_COUNTDOWN', p1, Y, 0),
                             ('UNIT_CONTEXT_SENSITIVE_ATTACK', _n('eng'), _n('cplant')),
                             ('UNIT_CONTEXT_SENSITIVE_ATTACK', _n('ctank'), _n('tplant')),
                             ('UNIT_CONTEXT_SENSITIVE_ATTACK', _n('ftank'), _n('fplant')),
                             ('UNIT_CONTEXT_SENSITIVE_ATTACK', _n('eng2'), _n('dplant')),
                             ('NAMED_USE_COMMANDBUTTON_ABILITY', _n('bk2'), PRESS[PK]),
                             ('NAMED_USE_COMMANDBUTTON_ABILITY', _n('bk3'), PRESS[DOG])])
        s8.at(t, 'a3', 3.0, [('TECHTREE_MODIFY_BUILDABILITY_OBJECT', SPY, 1)])
        s8.at(t, 'a4', 4.0, [('NAMED_USE_COMMANDBUTTON_ABILITY', _n('bk1'), PRESS[SPY])])
        s8.at(t, 'a5', 5.0, [('PLAYER_SET_SPECIAL_POWER_COUNTDOWN', p1, X, 0)])
        s8.at(t, 'a8', 8.0, [('PLAYER_GRANT_SPECIAL_POWER', Y, p1), ('TECHTREE_MODIFY_BUILDABILITY_OBJECT', PK, 0)])
        s8.at(t, 'a9', 9.0, [('NAMED_USE_COMMANDBUTTON_ABILITY', _n('bk2'), PRESS[PK])])
        s8.at(t, 'a11', 11.0, [('NAMED_DELETE', _n('syard'))])
        s8.at(t, 'a14', 14.0, [('PLAYER_SET_SPECIAL_POWER_COUNTDOWN', s4, X, 0)])
        s8.at(t, 'a17', 17.0, [('PLAYER_SET_SPECIAL_POWER_COUNTDOWN', s4, X, 5)])
        s8.at(t, 'a26', 26.0, [('PLAYER_SET_SPECIAL_POWER_COUNTDOWN', s4, X, 0)])
        s8.total(t, 'CNV_Act4_Pow', '技能', [
            (1, ('SKIRMISH_SPECIAL_POWER_READY', p1, X)), (2, ('SKIRMISH_SPECIAL_POWER_READY', p1, Y)),
            (4, ('SKIRMISH_SPECIAL_POWER_READY', s4, X)), (8, ('PLAYER_HAS_PLAYER_TECH', p1, TX)),
            (16, ('PLAYER_HAS_PLAYER_TECH', p1, TY)), (32, ('PLAYER_HAS_PLAYER_TECH', s4, TX))])
        s8.total(t, 'CNV_Act4_Flags', '旗', [
            (1, ('NAMED_OWNED_BY_PLAYER', p1, _n('cplant'))), (2, ('NAMED_OWNED_BY_PLAYER', p1, _n('cplant0'))),
            (4, ('NAMED_OWNED_BY_PLAYER', p1, _n('dplant'))),
            (8, ('NAMED_ATTACKED_BY_OBJECTTYPE', _n('tplant'), TANK)),
            (16, ('NAMED_ATTACKED_BY_OBJECTTYPE', _n('fplant'), TANK))])
        s8.total(t, 'CNV_Act4_Made', '造', [(w, ('PLAYER_HAS_OBJECT_COMPARISON', p1, 3, 1, u))
                                            for w, u in ((1, SPY), (10, PK), (100, DOG))])
        t.counters.append(('CNV_Act4_M', '钱'))
        t.scripts.append(Script('Test - CNV_Act4_M', [], [('SET_PLAYER_MONEY_TO_COUNTER', p1, 'CNV_Act4_M')], once=False))
        s8.watch(t, RUN)
        return t


    MAN, LIST = 'SovietAntiInfantryInfantry', 'CNV ActT list'
    # team: crew C (tank 'ct' made first, engineer 'ce') beside Soviet_4's plant 'tcp'; crew F (tanks 'f1' 'f2', their
    # autoacquire off) beside Soviet_4's unarmed engineer 'fe' (j08: a fodder team on an enemy unit); Soviet_4's
    # conscripts 'k1' 'k2' far off
    TEAM = {'ct': ('C', 'p1', TANK, (2000.0, 4000.0)), 'ce': ('C', 'p1', ENG, (2050.0, 4100.0)),
            'tcp': (None, 's4', PLANT, (2200.0, 4100.0)), 'f1': ('F', 'p1', TANK, (2790.0, 4000.0)),
            'f2': ('F', 'p1', TANK, (2790.0, 4100.0)), 'fe': (None, 's4', ENG, (3000.0, 4050.0)),
            'k1': (None, 's4', MAN, (4300.0, 4700.0)), 'k2': (None, 's4', MAN, (4400.0, 4700.0))}


    def team_mission():
        m = Mission(name='CampActsT', map=probe_border, units=[], facts={})
        m.spawns |= {TANK, PLANT, ENG, MAN}
        for role, (crew, side, template, (x, y)) in TEAM.items():
            m.put(template, 'stop row', x - O[0], y - O[1], side=side, angle=0.0 if side == 'p1' else 3.1416,
                  name=_n(role), role=role, props={'originalOwner': m.crew(crew)} if crew else {})
        return m


    def team(m):
        """TEAM_CONTEXT_SENSITIVE_ATTACK (j04 / j08) at 2 s: C -> tcp, F -> fe; NAMED_KILL k1 at 3 s.
        旗 = NAMED_OWNED_BY_PLAYER(P1, tcp) 1 + NAMED_ATTACKED_BY_OBJECTTYPE(tcp, tank) 2 (fe, tank) 4.
        活 / 含死 / 列表 = SET_PLAYER_OWNERSHIP_OF_TYPE_COUNTER(conscript, Soviet_4) / _INCLUDE_DEAD(conscript, ...) /
        _INCLUDE_DEAD(list LIST = conscript + dog, ...) every frame (j04's _INCLUDE_DEAD takes object lists).
        [simulator: the engineer takes tcp (旗 1; every member, not the first only), no tank fires; 活 2 -> 1 at 3 s,
        含死 / 列表 2 until k1's SlowDeath has lain out (the health counter's 8.5 s, E161), then 1]"""
        t = Test()
        p1, s4 = m.player(), m.player('s4')
        t.scripts.append(Script('Test - ActT start', [], [
            ('OBJECTLIST_ADDOBJECTTYPE', MAN.lower(), LIST), ('OBJECTLIST_ADDOBJECTTYPE', DOG.lower(), LIST),
            ('TEAM_ALLOW_AI_AUTOACQUIRE', m.crew('F'), 0)]))
        s8.at(t, 't2', 2.0, [('TEAM_CONTEXT_SENSITIVE_ATTACK', m.crew('C'), _n('tcp')),
                             ('TEAM_CONTEXT_SENSITIVE_ATTACK', m.crew('F'), _n('fe'))])
        s8.at(t, 't3', 3.0, [('NAMED_KILL', _n('k1'))])
        s8.total(t, 'CNV_ActT_Flags', '旗', [
            (1, ('NAMED_OWNED_BY_PLAYER', p1, _n('tcp'))), (2, ('NAMED_ATTACKED_BY_OBJECTTYPE', _n('tcp'), TANK)),
            (4, ('NAMED_ATTACKED_BY_OBJECTTYPE', _n('fe'), TANK))])
        for counter, label, action, kind in (('CNV_ActT_L', '活', 'SET_PLAYER_OWNERSHIP_OF_TYPE_COUNTER', MAN),
                                             ('CNV_ActT_D', '含死', 'SET_PLAYER_OWNERSHIP_OF_TYPE_COUNTER_INCLUDE_DEAD', MAN),
                                             ('CNV_ActT_T', '列表', 'SET_PLAYER_OWNERSHIP_OF_TYPE_COUNTER_INCLUDE_DEAD', LIST)):
            t.counters.append((counter, label))
            t.scripts.append(Script(f'Test - {counter}', [], [(action, kind, s4, counter)], once=False))
        s8.watch(t, 20.0, every=0.5)
        return t


    # engine_acts_ui (A328, s07: PLAYER_UNIT_TYPE_SPECIAL_POWER_IGNORE_REQUIREMENTS(drones, '_object list_japan all units',
    # the Emperor, 1), then FIRE_SPECIAL_POWER_ON_TEAM(drones, its mecha)): s4's / s5's Japanese tank on crew I / N; 1 s
    # s4 IGNORE (a list of the tank); 3 s each player's drones on its own crew. 'n' nothing held; 'g' both granted the
    # protocol and given a JapanConstructionYard. 挂 = tank POINT_DEFENSE_DRONE_ATTACHED s4 1 s5 2; 就绪 = READY s4 1 s5 2
    DRONES, JTANK, JCY = 'SpecialPower_PointDefenseDrones', 'JapanAntiVehicleVehicleTech1', 'JapanConstructionYard'


    def ign_mission():
        m = Mission(name='CampActsI', map=probe_border, units=[], facts={})
        for k, side in enumerate(('s4', 's5')):
            m.put(JTANK, 'stop row', 700.0 + 1500.0 * k, -300.0, side=side, angle=3.1416, name=_n(f'j{side}'),
                  role=f'j{side}', props={'originalOwner': m.crew('IN'[k], side)})
            _unit(m, f'y{side}', side, JCY, 2000.0 + 1500.0 * k, 4700.0)
        return m


    def ign(m, held):
        t, s4, s5 = Test(), m.player('s4'), m.player('s5')
        t.scripts.append(Script('Test - ActI start', [], [('OBJECTLIST_ADDOBJECTTYPE', JTANK.lower(), 'CNV ActI list')]
                                + [('PLAYER_GRANT_SPECIAL_POWER', DRONES, p) for p in (s4, s5) if held]
                                + [('NAMED_DELETE', _n(f'y{s}')) for s in ('s4', 's5') if not held]))
        s8.at(t, 'i1', 1.0, [('PLAYER_UNIT_TYPE_SPECIAL_POWER_IGNORE_REQUIREMENTS', DRONES, 'CNV ActI list', s4, 1)])
        s8.at(t, 'i3', 3.0, [('FIRE_SPECIAL_POWER_ON_TEAM', p, DRONES, m.crew(c)) for p, c in ((s4, 'I'), (s5, 'N'))])
        s8.total(t, 'CNV_ActI_On', '挂', [(w, ('UNIT_HAS_OBJECT_STATUS', _n(f'j{s}'), status('POINT_DEFENSE_DRONE_ATTACHED')))
                                         for w, s in ((1, 's4'), (2, 's5'))])
        s8.total(t, 'CNV_ActI_Rdy', '就绪', [(w, ('SKIRMISH_SPECIAL_POWER_READY', p, DRONES)) for w, p in ((1, s4), (2, s5))])
        s8.watch(t, 10.0, every=0.5)
        return t


    MISSION = {'engine_acts_u': mission, 'engine_acts_ut': team_mission, 'engine_acts_ui': ign_mission}
    CHECKS = {'engine_acts_u': {'acts': acts}, 'engine_acts_ut': {'team': team},
              'engine_acts_ui': {'n': lambda m: ign(m, False), 'g': lambda m: ign(m, True)}}
    return dict(MISSION=MISSION, CHECKS=CHECKS)


def engine_attack():
    """Engine unit test: what "attacked by player" reads once the attacker is gone (E2).

    Bench 2026-11-04: NAMED_ATTACKED_BY_PLAYER is not "the player has ever hit it". It holds while the last unit that hit
    the target is still there (between its shots too) and turns false the frame that unit is deleted or killed, the
    target alive and hit all along. Two pairs far apart in the west field, each a player's guardian shooting an enemy
    guardian; at GONE s the attacker of pair A is deleted, the attacker of pair B killed (by then the fight has cost each
    target about a third of its health: the health counters show the hits stop and the target still up). Counters per
    target, set every frame: 1 while the condition holds.
    A plan's "<t> 打 <谁>" (plan.py) fires on the frame of the hit, so this matters to a condition read later, and to a
    hit by a unit that dies of it (a suicide unit, a plane shot down).
    """
    from maps import festival
    from modkit.parts import Mission, Script, Test, counted, square
    from modkit import benchscript as s8
    from benches.map.fixtures.checks import FOES, FRIENDS, OURS

    GUARDIAN = 'AlliedAntiVehicleVehicleTech1'
    GONE, RUN = 6.0, 16.0
    PAIRS = {'A': (-300, -150), 'B': (300, -150)}          # (dx, dy) in the west field; 600 apart, out of each other's range


    def mission():
        m = Mission(name='CampAttack', map=festival, facts={})
        for k, (dx, dy) in PAIRS.items():
            m.put(GUARDIAN, 'west field', dx, dy, name=f'UNIT - CNV Attacker {k}', role=f'attacker {k}')
            m.put(GUARDIAN, 'west field', dx, dy + 150, side='s1', name=f'UNIT - CNV Target {k}', role=f'target {k}')
        return m


    def gone(m):
        t = Test()
        p1 = m.player('p1')
        t.scripts += [Script('Test - start', [], [('MAP_REVEAL_ALL_PERM', p1), ('SET_MILLISECOND_TIMER', 'Test Gone', GONE)]
                             + [('NAMED_ATTACK_NAMED', m.role(f'attacker {k}').name, m.role(f'target {k}').name)
                                for k in PAIRS]),
                      Script('Test - gone', [('TIMER_EXPIRED', 'Test Gone')],
                             [('NAMED_DELETE', m.role('attacker A').name), ('NAMED_KILL', m.role('attacker B').name)])]
        for k, label in (('A', '甲被我方打'), ('B', '乙被我方打')):          # A's attacker deleted, B's killed
            counter = f'CNV_Attacked_{k}'
            t.counters.append((counter, label))
            t.scripts += [Script(f'Test - attacked {k} zero', [], [('SET_COUNTER', counter, 0)], once=False),
                          Script(f'Test - attacked {k}', [('NAMED_ATTACKED_BY_PLAYER', m.role(f'target {k}').name, p1)],
                                 [('SET_COUNTER', counter, 1)], once=False)]
            # the reading a second before GONE is already the frame after it (the bench's seconds lag the mission's)
            t.expect += [(label, 1, '==', 1, GONE - 1), (label, GONE + 1, '==', 0)]
        # did the shooting happen at all, and is the target still up when its attacker goes: the target's health
        counted('CNV_Attacked_HpA', '甲血量', t, health=m.role('target A').name)
        counted('CNV_Attacked_HpB', '乙血量', t, health=m.role('target B').name)
        t.expect += [(hp, 0, 'ever<', 100) for hp in ('甲血量', '乙血量')] + \
                    [(hp, GONE, '>', 0, GONE + 1) for hp in ('甲血量', '乙血量')]     # alive: it is the attacker that went
        t.bench = [('bench_watch', dict(seconds=RUN, every=1, sheet=False, lines=len(t.counters)))]
        return t


    def alias(m):
        """als (A348, l2_scripts1 1: a player argument is a mask): both attacks from the start, nobody removed. Every frame
        打 = NAMED_ATTACKED_BY_PLAYER(target A) FOES 1 / OURS 2 / FRIENDS 4 / <All Players> 8; 主 = NAMED_OWNED_BY_PLAYER
        FOES target A 1 / OURS target A 2 / OURS attacker A 4 / FRIENDS attacker A 8 + NAMED_DISCOVERED(OURS, target A) 16;
        型 = PLAYER_HAS_COMPARISON_UNIT_TYPE_IN_TRIGGER_AREA(Guardian, the field: all four) <All Players> >= 3 1 / >= 2 2,
        FOES == 2 4, OURS == 2 8. Predicted: 打 0 then 10, 主 21, 型 15 (a mask's count summed; each player's alone: 14)."""
        t = Test()
        t.areas['Test field'] = square(*m.site('west field'), 450)
        t.scripts.append(Script('Test - start', [], [('MAP_REVEAL_ALL_PERM', m.player('p1'))] + [
            ('NAMED_ATTACK_NAMED', m.role(f'attacker {k}').name, m.role(f'target {k}').name) for k in PAIRS]))
        ta, aa = m.role('target A').name, m.role('attacker A').name
        s8.total(t, 'CNV_Attacked_By', '打', [(w, ('NAMED_ATTACKED_BY_PLAYER', ta, who)) for w, who in (
            (1, FOES), (2, OURS), (4, FRIENDS), (8, '<All Players>'))])
        s8.total(t, 'CNV_Attacked_Own', '主', [(w, ('NAMED_OWNED_BY_PLAYER', who, u)) for w, who, u in (
            (1, FOES, ta), (2, OURS, ta), (4, OURS, aa), (8, FRIENDS, aa))] + [(16, ('NAMED_DISCOVERED', OURS, ta))])
        s8.total(t, 'CNV_Attacked_Type', '型', [(w, ('PLAYER_HAS_COMPARISON_UNIT_TYPE_IN_TRIGGER_AREA', who, cmp, n,
                                                      GUARDIAN, 'Test field')) for w, who, cmp, n in (
            (1, '<All Players>', 3, 3), (2, '<All Players>', 3, 2), (4, FOES, 2, 2), (8, OURS, 2, 2))])
        s8.watch(t, 8, every=0.5)
        return t


    # the builds this module makes and their checks (core/modkit/registry.py)
    MISSION = {'engine_attack': mission}
    CHECKS = {'engine_attack': {'gone': gone, 'als': alias}}
    return dict(MISSION=MISSION, CHECKS=CHECKS)


def engine_attackarea():
    """NAMED_ATTACK_AREA retail Dreadnought region contrast.

    Four retail uses are a02 Leviathans bombarding one trigger region.
    Prediction/evidence: work/re/c/c_attackarea_report.md. At 4s order a north,
    b south (with map revealed); the other plant and same-player uncommanded ship are controls.
    At 18s directly attack the other plant and the control plant (positive).
    Actual HP, control HP plus ship-position mask, and logical frames are read.
    MEASURED: neither area order damages either plant; direct orders at 18s hit.
    Both ships remain on their start pads through the reliable live-control window.
    Area target-kind/autoacquire/visibility selection is unresolved; no no-op rule
    is inferred. Post-control-death counter accumulation is not a movement reading.
    Random impact choice, exact dispatch timing and other templates remain gaps.
    """
    from maps import island
    from modkit.parts import Mission, Script, Test, square
    from modkit import benchscript as s8


    def mission():
        m = Mission(name='CampAtkArea', map=island, units=[], facts={})
        for role, x, y, template, side in (
            ('gun', 450., 2500., 'SovietAntiStructureShip', 'p1'),
            ('control', 4550., 2500., 'SovietAntiStructureShip', 'p1'),
            ('north', 1250., 2350., 'AlliedPowerPlant', 's4'),
            ('south', 1250., 2650., 'AlliedPowerPlant', 's4'),
            ('other', 3750., 2500., 'AlliedPowerPlant', 's4')):
            m.put(template, 'start', x-1250., y-2500., side=side,
                  role=role, name='CNV Area '+role)
            m.waypoint(role, 'CNV Area '+role+' spot', 'start', x-1250., y-2500.)
        return m


    def check(m, which):
        t = Test()
        for role in ('north', 'south', 'gun', 'control'):
            t.areas['CNV Area '+role] = square(*m.point(role), 20. if role in ('north', 'south') else 100.)
        t.scripts.append(Script('Test Area hold', [], [
            ('UNIT_ALLOW_AI_AUTOACQUIRE', m.role(r).name, 0) for r in ('gun', 'control')] + [
            ('UNIT_CHANGE_OBJECT_STATUS', m.role(r).name, 'NO_ATTACK', 1)
            for r in ('north', 'south', 'other')]))
        if which == 'b':
            t.scripts.append(Script('Test Area reveal', [], [('MAP_REVEAL_ALL_PERM', m.player())]))
        selected, other = ('north', 'south') if which == 'a' else ('south', 'north')
        s8.at(t, 'area order', 4., [('NAMED_ATTACK_AREA', m.role('gun').name, 'CNV Area '+selected)])
        s8.at(t, 'area positive', 18., [
            ('NAMED_ATTACK_NAMED', m.role('gun').name, m.role(other).name),
            ('NAMED_ATTACK_NAMED', m.role('control').name, m.role('other').name)])
        for role, label in (('north', '北靶血量'), ('south', '南靶血量')):
            c = 'CNV_AA_'+role
            t.counters.append((c, label))
            t.scripts.append(Script('Test Area HP '+role, [], [
                ('SET_UNIT_HEALTH_PERCENTAGE_TO_COUNTER', m.role(role).name, c)], once=False))
        c = 'CNV_AA_Control'
        t.counters.append((c, '对照位置码'))
        t.scripts.append(Script('Test Area control HP', [], [
            ('SET_UNIT_HEALTH_PERCENTAGE_TO_COUNTER', m.role('other').name, c)], once=False))
        for k, role in enumerate(('gun', 'control')):
            t.scripts.append(Script('Test Area position '+role,
                [('NAMED_INSIDE_AREA', m.role(role).name, 'CNV Area '+role)],
                [('INCREMENT_COUNTER', 1000*(1 << k), c)], once=False))
        s8.frames(t, 'CNV_AA_Frame', '逻辑帧', [])
        t.expect = [('北靶血量', 0., 'ever==', 100, 3.),
                    ('南靶血量', 0., 'ever==', 100, 3.),
                    ('北靶血量' if selected == 'north' else '南靶血量', 8., 'ever<', 100, 17.),
                    ('对照位置码', 2., '==', 3100, 17.)]
        s8.watch(t, 30., .5)
        return t


    # engine_atkarea2: a02's use (AI-side ships, autoacquire on, the order re-issued every evaluation while enemies
    # are in the area, which reaches ~1600 past ships with range and vision 750). Five ships, each >= 1000 from the
    # others' targets: k -> (ship x, y, target, distance, how the area order goes)
    GROUPS = (('1', 450., 2500., 'AlliedPowerPlant', 800., 'repeat'),
              ('2', 450., 1900., 'AlliedAntiVehicleVehicleTech1', 800., 'repeat'),
              ('3', 450., 3100., 'AlliedAntiVehicleVehicleTech1', 1250., 'repeat'),
              ('4', 4550., 1850., 'AlliedAntiVehicleVehicleTech1', -800., 'once'),
              ('5', 4550., 2500., 'AlliedAntiVehicleVehicleTech1', -800., 'none'))

    def mission2(name='CampAtkArea2', gun='p1', aim='s4'):     # engine_atkarea3: the ships the computer's (a02's)
        from benches.ai.tactics.scenes import aiteams_bench
        host = aiteams_bench()["shared"]
        m = Mission(name=name, map=island, units=[host.host_unit()], facts={})
        for k, x, y, template, d, _ in GROUPS:
            m.put('SovietAntiStructureShip', 'start', x-1250., y-2500., side=gun, role='gun'+k, name='CNV AA2 gun'+k)
            m.put(template, 'start', x+d-1250., y-2500., side=aim, role='aim'+k, name='CNV AA2 aim'+k)
            m.waypoint('gun'+k, 'CNV AA2 gun spot'+k, 'start', x-1250., y-2500.)
            m.waypoint('aim'+k, 'CNV AA2 aim spot'+k, 'start', x+d-1250., y-2500.)
            m.waypoint('near'+k, 'CNV AA2 near spot'+k, 'start', x+(450. if d > 0 else -450.)-1250.,
                       y+(-220. if y < 2500. else 220.)-2500.)
        m.put(host.HOST, 'start', 1750., 100., side=gun, role='teams host')
        m.ext = True
        return m

    def check2(m, which):
        t = Test()
        if which == 'd':
            t.scripts.append(Script('Test AA2 reveal', [], [('MAP_REVEAL_ALL_PERM', m.player())]))
        mask, hits = 'CNV_AA2_Moved', 'CNV_AA2_Hits'
        t.counters += [(hits, '命中码'), (mask, '船离位码')]
        # f: does the parked state (31) stop autoacquire? The tanks jump to 500 off (in range and sight; >= 935 from the next ship) at 8 s:
        # 2 order every frame, 3 once at 4 s, 4 every frame while the tank is in the area (a02's way), 5 none
        how_f = {'1': 'none', '2': 'repeat', '3': 'once', '4': 'inside', '5': 'none'}
        for k, *_, how in GROUPS:
            gun, aim, area = m.role('gun'+k).name, m.role('aim'+k).name, 'CNV AA2 area'+k
            t.areas[area] = square(*m.point('near'+k if which == 'f' else 'aim'+k), 60.)
            if which == 'f':
                how = how_f[k]
                if k != '1':
                    s8.at(t, 'AA2 jump '+k, 8., [('UNIT_TELEPORT_TO_WAYPOINT', aim, 'CNV AA2 near spot'+k)])
            if how == 'inside':
                t.scripts.append(Script('Test AA2 order '+k, [('NAMED_INSIDE_AREA', aim, area)],
                                        [('NAMED_ATTACK_AREA', gun, area)], once=False))
            t.areas['CNV AA2 pad'+k] = square(*m.point('gun'+k), 60.)
            t.scripts.append(Script('Test AA2 hold '+k, [], [('UNIT_CHANGE_OBJECT_STATUS', aim, 'NO_ATTACK', 1)]))
            if how == 'repeat':
                t.scripts.append(Script('Test AA2 order '+k, [], [('NAMED_ATTACK_AREA', gun, area)], once=False))
            elif how == 'once':
                s8.at(t, 'AA2 order '+k, 4., [('NAMED_ATTACK_AREA', gun, area)])
            digit = 10 ** (int(k) - 1)      # 命中码 digit k: 1 once the target is hurt, 2 once it is gone
            t.scripts.append(Script('Test AA2 hurt '+k, [('UNIT_HEALTH', aim, 0, 100)],
                                    [('INCREMENT_COUNTER', digit, hits)]))
            t.scripts.append(Script('Test AA2 gone '+k, [('NAMED_DESTROYED', aim)], [('INCREMENT_COUNTER', digit, hits)]))
            t.scripts.append(Script('Test AA2 off pad '+k, [('NAMED_INSIDE_AREA', gun, 'CNV AA2 pad'+k, 'NOT')],
                                    [('INCREMENT_COUNTER', 10 ** (int(k) - 1), mask)]))
        s8.at(t, 'AA2 positive', 22., [('NAMED_ATTACK_NAMED', m.role('gun5').name, m.role('aim5').name)])
        s8.frames(t, 'CNV_AA2_Frame', '逻辑帧', [])
        t.expect = [('命中码', 23., 'ever>=', 10000, 30.)]
        s8.watch(t, 32., .5)
        return t

    MISSION = {'engine_attackarea': mission, 'engine_atkarea2': mission2,
               'engine_atkarea3': lambda: mission2('CampAtkArea3', 's5', 'p1')}
    CHECKS = {'engine_attackarea': {w: (lambda m, w=w: check(m, w)) for w in 'ab'},
              'engine_atkarea2': {w: (lambda m, w=w: check2(m, w)) for w in 'cd'},
              'engine_atkarea3': {w: (lambda m, w=w: check2(m, w)) for w in 'ef'}}
    return dict(MISSION=MISSION, CHECKS=CHECKS)


def engine_cast():
    """Retail-campaign conditions, batch 6 (round 241 written, round 242 benched): PLAYER_TRIGGERED_SPECIAL_POWER_FROM_
    NAMED (5 uses: a02 (Player_1, specialpower_timebelt, the commando), j03 (Player_1, specialpower_mechakingshockwave,
    o_executioner), s03 (Player_1, specialpower_ejectpassengers, three transports)), PLAYER_TRIGGERED_SPECIAL_POWER_IN_AREA
    (4, j07: (Player_1 / Player_2, specialpowernanoswarmhive, area_relay_01 / _02)) and TEAM_CAN_PATH_TO_WAYPOINT (4, j07:
    NOT (Allies02/Bridge_*, wp_jinzatsu_goto_p1) once a bridge is down -> the team walks off). Mission on maps/probe_air.py
    (its trench: water x ~2160..2440, y 3050..3550, ground units go round it), every place absolute; the start (1250, 2500)
    and the lanes' S ends (x 1700) clear. No enemies.

      all  casts: the player's two JapanMechaKing A (3500, 2200) / B (4500, 2200), Tanya (3500, 3000), a nanoswarm hive
           (JapanSuperWeapon) H at (4500, 3300) inside area 'zone H' (300 round it); area 'zone Q' (250 round Q1 (3500,
           3550)), Q2 (4000, 2700) outside both. NAMED_USE_COMMANDBUTTON_ABILITY A's shockwave at 2 s, B's at 6 s, Tanya's
           time belt at 10 s; NAMED_FIRE_SPECIAL_POWER_AT_WAYPOINT H at Q1 14 s, at Q2 18 s.
           名 (adds its weight every frame its reader holds; the readers in this order) = 1 FROM_NAMED(p1, shockwave, A)
             2 (.., B) 16 (.., A) again 4 PLAYER_TRIGGERED(p1, shockwave) 8 FROM_NAMED(p1, timebelt, Tanya): this last
             script off until 13 s (ENABLE_SCRIPT), 3 s after the belt
           区 = 1 IN_AREA(p1, nanoswarm, zone Q) 2 (.., zone H) 4 PLAYER_TRIGGERED(p1, nanoswarm) 8 FROM_NAMED(p1,
             nanoswarm, H)
           paths: crews G (two Guardians at (800, 3300 / 3450)), A (a Bullfrog at (900, 3800)), M (a Guardian and a
           Bullfrog at (700 / 900, 4600)), K (a Guardian at (1100, 4600), NAMED_KILL at 8 s -> empty); M's Bullfrog
           NAMED_KILL at 16 s. Waypoints L (1300, 4000) land, W (2300, 3300) in the trench's water.
           路 (every frame) = 1 TEAM_CAN_PATH_TO_WAYPOINT(G, L) 2 (G, W) 4 (A, W) 8 (M, W) 16 (K, L)
      [prediction from the data. Generals' ScriptEngine keeps a per-player LIST of triggered powers (power, source id):
       isSpecialPowerTriggered(removeFromList TRUE) -- the FIRST condition that matches TAKES the entry, and an entry no
       one reads stays until one does; FROM_NAMED with the named unit dead is false. The simulator today (sim.py
       'PLAYER_TRIGGERED_SPECIAL_POWER', bench 11-09 pfire 施放数 1) lets every reader see a cast in the next frame only.
       The two read apart: 名 H1 (all see one frame) 21 after A, 27 after B, 27 to the end (the late reader never);
       H2 (taken) 1, 3, then 11 at ~13 s (the late reader takes the belt still listed). 区 by where IN_AREA looks, T the
       cast's point / C the caster's place: H1T 13 then 25, H1C 14 then 28, H2T 1 then 5, H2C 2 then 4. Shockwave casts
       are recorded when the weapon fires (after the unpack), not at the press: the steps come a few frames after the
       timers. 路: from the routing grid with the goal snapped to its nearest open cell (simai.Brain.reach, D152) 1 + 2 +
       4 + 8 = 15 to 8 s, 15 after K dies (16 never: an empty team has no one to path), 7 once M's Bullfrog dies if any
       member counts (W snaps to the bank for a Guardian, so 2 / 8 hold); without the snap (the water cell is no Guardian's)
       1 + 4 + 8 = 13, 5 after 16 s.]
      [bench 11-15 CampCastAll_mcp_1115_040813, PASS: 名 1 / 3 / 19 at ~13 s -- H2 (taken), the belt two entries (+8 x 2:
       her SpecialPower module UpdateModuleStartsAttack="false" records at the press, the ReconstituteStateSpecialAbility
       again; the King's "true": once, at the fire); 区 1 / 5 = H2T; 路 21 -> 5 after K: no snap, M (Guardian + Bullfrog)
       false -- every member must reach the waypoint (the 16 held while K had its Guardian). The bench's steps come
       ~1-2 s before the timers.]
    """
    from maps import probe_air
    from modkit.parts import Mission, Script, Test
    from modkit import benchscript as s8

    KING, TANYA, HIVE, TANK, FROG = ('JapanMechaKing', 'AlliedCommandoTech1', 'JapanSuperWeapon',
                                     'AlliedAntiVehicleVehicleTech1', 'SovietAntiAirShip')
    SHOCK, BELT, NANO = 'SpecialPower_MechaKingShockwave', 'SpecialPower_TimeBelt', 'SpecialPowerNanoSwarmHive'
    O = (4000.0, 1500.0)                            # probe_air's 'air B'
    UNITS = {'king a': (KING, (3500.0, 2200.0)), 'king b': (KING, (4500.0, 2200.0)), 'tanya': (TANYA, (3500.0, 3000.0)),
             'hive': (HIVE, (4500.0, 3300.0)),
             'g1': (TANK, (800.0, 3300.0)), 'g2': (TANK, (800.0, 3450.0)), 'a1': (FROG, (900.0, 3800.0)),
             'm1': (TANK, (700.0, 4600.0)), 'm2': (FROG, (900.0, 4600.0)), 'k1': (TANK, (1100.0, 4600.0))}
    CREWS = {'G': ('g1', 'g2'), 'A': ('a1',), 'M': ('m1', 'm2'), 'K': ('k1',)}
    POINTS = {'q1': (3500.0, 3550.0), 'q2': (4000.0, 2700.0), 'l': (1300.0, 4000.0), 'w': (2300.0, 3300.0)}
    RUN = 30.0


    def _n(part):
        return f'UNIT - CNV Cast {part.title()}'


    def _square(x, y, half):
        return [(x - half, y - half), (x + half, y - half), (x + half, y + half), (x - half, y + half)]


    def mission():
        m = Mission(name='CampCast', map=probe_air, units=[], facts={})
        m.spawns |= {KING, TANYA, TANK, FROG}
        for role, (template, (x, y)) in UNITS.items():
            m.put(template, 'air B', x - O[0], y - O[1], side='p1', angle=0.0, name=_n(role), role=role)
        for k, (x, y) in POINTS.items():
            m.waypoint(k, f'Test Cast {k.title()}', 'air B', x - O[0], y - O[1])
        m.facts.update(zones={'Test Cast Zone Q': _square(*POINTS['q1'], 250.0),
                              'Test Cast Zone H': _square(*UNITS['hive'][1], 300.0)})
        return m


    def _seen(t, counter, label, parts):
        """counter += weight every frame a reader holds (never reset), one script per reader, in this order."""
        t.counters.append((counter, label))
        t.scripts += [Script(f'Test - {counter} {k}', when, [('INCREMENT_COUNTER', w, counter)], once=False,
                             active=active) for k, (w, when, active) in enumerate(parts)]


    def all_(m):
        t = Test()
        p1 = m.player()
        n = {r: m.role(r).name for r in UNITS}
        wp = {k: m.mark(k) for k in POINTS}
        t.areas.update(m.facts['zones'])
        zq, zh = 'Test Cast Zone Q', 'Test Cast Zone H'
        crew = {k: m.crew(f'Cast{k}') for k in CREWS}
        t.scripts.append(Script('Test - Cast start', [], [('MAP_REVEAL_ALL_PERM', p1)] + [
            ('UNIT_SET_TEAM', n[r], crew[k]) for k, rs in CREWS.items() for r in rs]))
        s8.at(t, 'a', 2.0, [('NAMED_USE_COMMANDBUTTON_ABILITY', n['king a'], 'Command_ActivateMechaKingShockwave')])
        s8.at(t, 'b', 6.0, [('NAMED_USE_COMMANDBUTTON_ABILITY', n['king b'], 'Command_ActivateMechaKingShockwave')])
        s8.at(t, 'k', 8.0, [('NAMED_KILL', n['k1'])])
        s8.at(t, 'belt', 10.0, [('NAMED_USE_COMMANDBUTTON_ABILITY', n['tanya'], 'Command_TimeBeltSpecialPower')])
        late = 'Test - CNV_Cast_Named 4'
        s8.at(t, 'late', 13.0, [('ENABLE_SCRIPT', late)])
        s8.at(t, 'q1', 14.0, [('NAMED_FIRE_SPECIAL_POWER_AT_WAYPOINT', n['hive'], NANO, wp['q1'])])
        s8.at(t, 'm', 16.0, [('NAMED_KILL', n['m2'])])
        s8.at(t, 'q2', 18.0, [('NAMED_FIRE_SPECIAL_POWER_AT_WAYPOINT', n['hive'], NANO, wp['q2'])])
        f, a = 'PLAYER_TRIGGERED_SPECIAL_POWER_FROM_NAMED', 'PLAYER_TRIGGERED_SPECIAL_POWER_IN_AREA'
        _seen(t, 'CNV_Cast_Named', '名', [
            (1, [(f, p1, SHOCK, n['king a'])], True), (2, [(f, p1, SHOCK, n['king b'])], True),
            (16, [(f, p1, SHOCK, n['king a'])], True), (4, [('PLAYER_TRIGGERED_SPECIAL_POWER', p1, SHOCK)], True),
            (8, [(f, p1, BELT, n['tanya'])], False)])
        _seen(t, 'CNV_Cast_Area', '区', [
            (1, [(a, p1, NANO, zq)], True), (2, [(a, p1, NANO, zh)], True),
            (4, [('PLAYER_TRIGGERED_SPECIAL_POWER', p1, NANO)], True), (8, [(f, p1, NANO, n['hive'])], True)])
        c = 'TEAM_CAN_PATH_TO_WAYPOINT'
        s8.total(t, 'CNV_Cast_Path', '路', [(1, (c, crew['G'], wp['l'])), (2, (c, crew['G'], wp['w'])),
                                           (4, (c, crew['A'], wp['w'])), (8, (c, crew['M'], wp['w'])),
                                           (16, (c, crew['K'], wp['l']))])
        t.expect = [('名', RUN - 1, '>=', 1), ('区', RUN - 1, '>=', 1)]
        s8.watch(t, RUN, 0.5)
        return t


    MISSION = {'engine_cast': mission}
    CHECKS = {'engine_cast': {'all': all_}}
    return dict(MISSION=MISSION, CHECKS=CHECKS)


def engine_eggcmd():
    """Generic retail Japan egg button versus the concrete SDK button.

    Retail a04/j04 use Command_UnPackJapanEgg (14 occurrences); SDK publishes
    only template-specific commands. Prediction: generic defense/power eggs
    stay cores at home; concrete defense drives 400 east and replaces there;
    untouched defense stays home. Counters: replacement-at-goal bit mask,
    living-name bit mask, original-core-at-home bit mask, logic frame.
    Bits: generic defense 1, generic power 2, concrete defense 4, untouched 8.
    Evidence: work/re/c/c_eggcmd_report.md. No terrain/arrival timing claim.
    MEASURED A: f59 0/15/15/59; f249 4/15/11/249;
    f393 4/15/11/393; f560 4/15/11/560.
    MEASURED naval A: f57 0/7/7/57; f247/390/496 2/7/5/frame.
    Naval legacy/untouched cores stay home; concrete button deploys in water.
    """
    from maps import probe_border, niagara
    from modkit.parts import Mission, Script, Test, counted, square
    from modkit import benchscript as s8

    ROLES = ('generic', 'power', 'concrete', 'control')


    def mission():
        m = Mission(name='CampEggCmd', map=probe_border, units=[], facts={})
        m.spawns |= {'JapanBaseDefense', 'JapanPowerPlant'}
        for k, role in enumerate(ROLES):
            egg = 'JapanPowerPlantEgg' if role == 'power' else 'JapanBaseDefenseEgg'
            m.put(egg, 'stop row', 0., -3100.+k*700., role=role, name='CNV EggCmd '+role)
            m.waypoint(role, 'Test EggCmd '+role, 'stop row', 400., -3100.+k*700.)
        return m


    def check(m):
        t = Test()
        for k, role in enumerate(ROLES):
            u = m.role(role)
            t.areas['Test EggHome '+role] = square(1300., 1200.+k*700., 100.)
            t.areas['Test EggGoal '+role] = square(*m.point(role), 100.)
        s8.at(t, 'egg command', 5., [
            ('NAMED_USE_COMMANDBUTTON_ABILITY_AT_WAYPOINT', m.role(role).name,
             'Command_UnPackJapanBaseDefenseEgg' if role == 'concrete' else 'Command_UnPackJapanEgg', m.mark(role))
            for role in ROLES[:3]])
        s8.total(t, 'CNV_EggCmd_Build', '建筑位', [
            (2**k, ('PLAYER_HAS_COMPARISON_UNIT_TYPE_IN_TRIGGER_AREA', m.player(), 3, 1,
                    'JapanPowerPlant' if role == 'power' else 'JapanBaseDefense', 'Test EggGoal '+role))
            for k, role in enumerate(ROLES)])
        s8.total(t, 'CNV_EggCmd_Name', '存活位', [
            (2**k, ('NAMED_NOT_DESTROYED', m.role(role).name)) for k, role in enumerate(ROLES)])
        s8.total(t, 'CNV_EggCmd_Core', '原处位', [
            (2**k, ('PLAYER_HAS_COMPARISON_UNIT_TYPE_IN_TRIGGER_AREA', m.player(), 3, 1,
                    m.role(role).template, 'Test EggHome '+role)) for k, role in enumerate(ROLES)])
        s8.frames(t, 'CNV_EggCmd_Frame', '逻辑帧', [])
        s8.watch(t, 34., .5)
        return t


    NAVAL_ROLES = ('generic', 'concrete', 'control')


    def naval_mission():
        """Three separated pads in Niagara's southern river, clear of bridges/island.

        Prediction: legacy and untouched cores stay home; the concrete button
        deploys a yard 200 north. Bits 1/2/4; expected final counters 2/7/5/frame.
        SDK JapanNavalYardEgg uses the water locomotor and its dedicated unpack.
        """
        m = Mission(name='CampEggNav', map=niagara, units=[], facts={})
        m.spawns.add('JapanNavalYard')
        for k, role in enumerate(NAVAL_ROLES):
            m.put('JapanNavalYardEgg', 'start', 1400., -1900.+k*700.,
                  role=role, name='CNV EggNav '+role)
            m.waypoint(role, 'Test EggNav '+role, 'start', 1400., -1700.+k*700.)
        return m


    def naval_check(m):
        t = Test()
        for k, role in enumerate(NAVAL_ROLES):
            t.areas['Test NavHome '+role] = square(2650., 600.+k*700., 90.)
            t.areas['Test NavGoal '+role] = square(*m.point(role), 90.)
        s8.at(t, 'naval egg command', 5., [
            ('NAMED_USE_COMMANDBUTTON_ABILITY_AT_WAYPOINT', m.role(role).name,
             'Command_UnPackJapanNavalYardEgg' if role == 'concrete' else 'Command_UnPackJapanEgg',
             m.mark(role)) for role in NAVAL_ROLES[:2]])
        s8.total(t, 'CNV_EggNav_Build', '建筑位', [
            (2**k, ('PLAYER_HAS_COMPARISON_UNIT_TYPE_IN_TRIGGER_AREA', m.player(), 3, 1,
                    'JapanNavalYard', 'Test NavGoal '+role)) for k, role in enumerate(NAVAL_ROLES)])
        s8.total(t, 'CNV_EggNav_Name', '存活位', [
            (2**k, ('NAMED_NOT_DESTROYED', m.role(role).name)) for k, role in enumerate(NAVAL_ROLES)])
        s8.total(t, 'CNV_EggNav_Core', '原处位', [
            (2**k, ('PLAYER_HAS_COMPARISON_UNIT_TYPE_IN_TRIGGER_AREA', m.player(), 3, 1,
                    'JapanNavalYardEgg', 'Test NavHome '+role)) for k, role in enumerate(NAVAL_ROLES)])
        s8.frames(t, 'CNV_EggNav_Frame', '逻辑帧', [])
        s8.watch(t, 30., .5)
        return t


    # engine_navship (A327, retail a07: Japan06's placed JapanNavalYard is pressed Command_ConstructJapanAntiVehicleShip
    # once at the start; the ship needs Upgrade_JapanNavalYardTech2, which a07 gives that yard on Normal only, after a
    # timer): two yards in the eggs' water, 'yard' given the upgrade at s0, 'bare' not, a JapanPowerPlant (a yard draws 50),
    # money 20000; each pressed once at 2 s. 资金 / 船 (JapanAntiVehicleShip owned: 1800, BuildTime 18) / 逻辑帧.
    def ship_mission():
        m = Mission(name='CampNavShip', map=niagara, units=[], facts={})
        for k, role in enumerate(('bare', 'yard')):
            m.put('JapanNavalYard', 'start', 1400., -1200. + 700. * k, role=role, name='CNV NavShip ' + role)
        m.put('JapanPowerPlant', 'base power', role='power', name='CNV NavShip Power')
        m.spawns.add('JapanAntiVehicleShip')
        return m


    def ship_check(m):
        t, p1 = Test(), m.player('p1')
        s8.at(t, 'ship money', 0., [('MAP_REVEAL_ALL_PERM', p1), ('PLAYER_SET_MONEY', p1, 20000),
                                    ('NAMED_RECEIVE_UPGRADE', 'Upgrade_JapanNavalYardTech2', m.role('yard').name)])
        s8.at(t, 'ship press', 2., [('NAMED_USE_COMMANDBUTTON_ABILITY', m.role(role).name,
                                     'Command_ConstructJapanAntiVehicleShip') for role in ('bare', 'yard')])
        t.scripts.append(Script('Test - ship money', [], [('SET_PLAYER_MONEY_TO_COUNTER', p1, 'CNV_NavShip_Money')], once=False))
        t.counters.append(('CNV_NavShip_Money', '资金'))
        counted('CNV_NavShip_Ship', '船', t, template='JapanAntiVehicleShip')
        s8.frames(t, 'CNV_NavShip_Frame', '逻辑帧', [])
        s8.watch(t, 30., .5)
        return t


    MISSION = {'engine_eggcmd': mission, 'engine_eggnav': naval_mission, 'engine_navship': ship_mission}
    CHECKS = {'engine_eggcmd': {'a': check}, 'engine_eggnav': {'a': naval_check}, 'engine_navship': {'a': ship_check}}
    return dict(MISSION=MISSION, CHECKS=CHECKS)


def engine_enter():
    """Retail-campaign conditions, batch 6 (round 245): four of the last seven gaps on one map.
    TEAM_ENTERED_AREA_PARTIALLY (a03 ('TEAM - Hammer Patrol', area, 0); ep01 ('TEAM - Naval Attackers', area, 1)),
    TEAM_OUTSIDE_AREA_ENTIRELY (j04 ('<This Team>', 'AREA - Major Gameplay', 0) twice),
    BUILDING_GARRISONNED_BY_OBJECT_TYPE (a02 ('UNIT - Port Authority', 'alliedcommandotech1', 'Player_1')) and
    PLAYER_HAS_COMPARISON_UNIT_TYPE_IN_TRIGGER_AREA_COMPLETELY_BUILT (a05 ('Player_2', >=, 1, 'sovietoutpost', area)).
    Mission on maps/probe_border.py (level ground), every place absolute; areas apart (a unit in many overlapping areas
    freezes their counts, round 236).

      all  team: the player's crew Go (Guardians go 1 (1000, 1000), go 2 (1000, 1150)), the area Home round them, F 700
           east (squares of half-side 150), as engine_conds team. go 1 -> F at 1 s, go 2 -> F at 6 s, go 1 back home at
           12 s and -> F again at 18 s; TEAM_KILL(Go) at 24 s. Spawn: a reinforcement team never made.
           进入 (only added) = 1 x frames TEAM_ENTERED_AREA_PARTIALLY(Go, F, 0) + 100 x (Go, F, 1) + 10000 x (Go, Home, 0)
           区外 (every frame) = 1 TEAM_OUTSIDE_AREA_ENTIRELY(Go, F, 0) 2 (Go, F, 1) 4 (Go, Home, 0) 8 (Spawn, F, 0)
             16 TEAM_INSIDE_AREA_PARTIALLY(Go, F, 0) (benched, the reference)
           garrisons: retail's AM_Apartments_01 h1 / h2 / h3 at (2400 / 3000 / 3600, 2800) (the civilians'); the player's
           conscript man a 200 south of h1, Soviet_4's man d 200 south of h2 (both NO_ATTACK). At 2 s
           NAMED_GARRISON_SPECIFIC_BUILDING_INSTANTLY man a -> h1, man d -> h2; NAMED_EXIT_BUILDING man a at 10 s.
           驻类 (every frame) = 1 BUILDING_GARRISONNED_BY_OBJECT_TYPE(h1, conscript, Player_1) 2 (h1, conscript, Soviet_4)
             4 (h2, conscript, Soviet_4) 8 (h1, conscript in lower case, Player_1) 16 (h1, AlliedCommandoTech1, Player_1)
             32 (h3, conscript, Player_1)
           building: the area B (x 2100-3900, y 4000-4600); the player's power plant 'plant p' at (2400, 4300), Soviet_4's
           'plant s' at (3000, 4300); at 3 s CREATE_NAMED_ON_TEAM_AT_WAYPOINT the player's 'plant n' at (3600, 4300)
           (made by script it unpacks, UnpackTime 3 s: engine_build b).
           建成 (every frame) = 1 ..._COMPLETELY_BUILT(Player_1, >=, 1, AlliedPowerPlant, B) 2 (Player_1, >=, 2, ...)
             4 (Soviet_4, >=, 1, ...) 8 PLAYER_HAS_COMPARISON_UNIT_TYPE_IN_TRIGGER_AREA(Player_1, >=, 2, ..., B) (benched,
             the reference) 16 _COMPLETELY_BUILT(Player_1, >=, 1, alliedpowerplant, B)
      [prediction (Generals' ScriptConditions / Team.cpp as the guide, INFERRED until the bench):
       ENTERED = Team::didPartialEnter, a member's didEnter(area): one frame as it comes in. 进入 +1 ~s2 (go 1 in F),
       +1 ~s7 (go 2), +10000 ~s13 (go 1 home again), +1 ~s19 (go 1 in F again): 10003 at the end; k 1 never (a
       Guardian has no WATER).
       OUTSIDE = !(INSIDE_ENTIRELY || INSIDE_PARTIALLY), so an absent team is outside: 区外 11 to ~s2 (1 + 2 + 8), 26
       (2 + 8 + 16) with go 1 in F, 30 with go 2 in F too (Home emptied: + 4), 26 while go 1 is home (~s13-s19), 30
       again, 15 from s24 (Go killed: outside everything).
       GARRISONNED = the building holds one of that type and is that player's (a civilian building is its occupant's):
       驻类 0 to s2, 13 (1 + 4 + 8: the type's case ignored, as retail writes it lower case) to ~s10 (+3.5: the garrison
       count dropped him late, engine_razed), 4 after.
       COMPLETELY_BUILT = the _IN_TRIGGER_AREA count of the player's own, unpacked ones only: 建成 21 (1 + 4 + 16), 29
       once plant n is made (the reference counts it at once), 31 once it has unpacked (~s6)]
      BENCH 11-15 (round 245, CampAreaAll_mcp_1115_093807 -- built then as engine_area, since renamed; run_queue at
        bddb0af4; the bench's seconds ~1.5 behind the
        timers): 进入 / 区外 / 驻类 / 建成 s1 10000 11 13 21 | s2-s6 20000 11 13 31 | s7-s8 30001 30 13 31 | s9-s10 30001 30 4
        31 | s11-s20 30002 30 4 31 | s21 30003 30 4 31 | s22-s31 30003 15 4 31. Against the prediction: ENTERED counts
        the first frame (both placed inside Home) and AGAIN the frame each Guardian leaves Home (s2 go 1, s7 go 2) -- but
        not go 1 leaving F (~s12); F: go 1 s7, go 2 s11, go 1 again s21 (go 1, sent home at 12 s, never got there before
        it was sent back: no Home entry). k 1 never. OUTSIDE as Generals (Home stays empty while go 1 is away: 30, not
        26). GARRISONNED drops the man the moment he is ordered out (not ~3.5 s late as the garrison count). COMPLETELY_
        BUILT counts the script's plant at once, unpacking (31 at s2). Simulator: simcond / team_entered
        (INFERRED: an entry seen on the first frame stays marked until the member leaves); tests/test_simbench.py
        test_area_all_as_the_bench.
    """
    from maps import probe_border
    from modkit.parts import Mission, Script, Test, square, status
    from modkit import benchscript as s8

    TANK, MAN, TANYA, HOUSE, POWER = ('AlliedAntiVehicleVehicleTech1', 'SovietAntiInfantryInfantry', 'AlliedCommandoTech1',
                                      'AM_Apartments_01', 'AlliedPowerPlant')
    O = (1300.0, 4300.0)                            # probe_border's 'stop row'
    GO = {'go 1': (1000.0, 1000.0), 'go 2': (1000.0, 1150.0)}
    HOME, F = (1000.0, 1075.0), (1700.0, 1075.0)
    HOUSES = {'h1': (2400.0, 2800.0), 'h2': (3000.0, 2800.0), 'h3': (3600.0, 2800.0)}
    MEN = {'man a': ('p1', 'h1'), 'man d': ('s4', 'h2')}
    PLANTS = {'plant p': ('p1', (2400.0, 4300.0)), 'plant s': ('s4', (3000.0, 4300.0))}
    BUILD = (3600.0, 4300.0)
    B = [(2100.0, 4000.0), (3900.0, 4000.0), (3900.0, 4600.0), (2100.0, 4600.0)]
    GE, KILL_AT, RUN = 3, 24.0, 30.0                # sim.CMP 3 is >=


    def _n(part):
        return f'UNIT - CNV Area {part.title()}'


    def _put(m, template, x, y, **kw):
        m.put(template, 'stop row', x - O[0], y - O[1], **kw)


    def _mark(m, part, x, y):
        m.waypoint(part, f'Test Area {part.title()}', 'stop row', x - O[0], y - O[1])


    def mission():
        m = Mission(name='CampEnter', map=probe_border, units=[], facts={})
        m.spawns |= {TANK, MAN, POWER, TANYA}       # TANYA only named by a condition
        go = m.crew('Go')
        for role, (x, y) in GO.items():
            _put(m, TANK, x, y, angle=0.0, name=_n(role), role=role, props={'originalOwner': go})
            _mark(m, f'to {role}', x + F[0] - HOME[0], y)
            _mark(m, f'home {role}', x, y)
        m.reinforcement('Spawn', [(TANK, 1)], 'p1')
        for role, (x, y) in HOUSES.items():
            _put(m, HOUSE, x, y, side='civ', angle=0.0, name=_n(role), role=role)
        for role, (side, house) in MEN.items():
            x, y = HOUSES[house]
            _put(m, MAN, x, y - 200.0, side=side, angle=0.0, name=_n(role), role=role)
        for role, (side, (x, y)) in PLANTS.items():
            _put(m, POWER, x, y, side=side, angle=0.0, name=_n(role), role=role)
        _mark(m, 'build', *BUILD)
        return m


    def all_(m):
        t = Test()
        p1, s4 = m.player(), m.player('s4')
        go, spawn = m.teams['Go'], m.teams['RSpawn']
        n = {r: m.role(r).name for r in list(GO) + list(HOUSES) + list(MEN) + list(PLANTS)}
        t.areas['Test Area Home'] = square(*HOME, 150.0)
        t.areas['Test Area F'] = square(*F, 150.0)
        t.areas['Test Area B'] = B
        t.scripts.append(Script('Test - Area hold', [], [
            ('UNIT_CHANGE_OBJECT_STATUS', n[r], status('NO_ATTACK'), 1) for r in MEN]))
        s8.at(t, 'go1', 1.0, [('MOVE_NAMED_UNIT_TO', n['go 1'], m.mark('to go 1'))])
        s8.at(t, 'in', 2.0, [('NAMED_GARRISON_SPECIFIC_BUILDING_INSTANTLY', n['man a'], n['h1']),
                             ('NAMED_GARRISON_SPECIFIC_BUILDING_INSTANTLY', n['man d'], n['h2'])])
        s8.at(t, 'make', 3.0, [('CREATE_NAMED_ON_TEAM_AT_WAYPOINT', _n('plant n'), POWER, m.team('p1'), m.mark('build'))])
        s8.at(t, 'go2', 6.0, [('MOVE_NAMED_UNIT_TO', n['go 2'], m.mark('to go 2'))])
        s8.at(t, 'out', 10.0, [('NAMED_EXIT_BUILDING', n['man a'])])
        s8.at(t, 'back', 12.0, [('MOVE_NAMED_UNIT_TO', n['go 1'], m.mark('home go 1'))])
        s8.at(t, 'again', 18.0, [('MOVE_NAMED_UNIT_TO', n['go 1'], m.mark('to go 1'))])
        s8.at(t, 'kill', KILL_AT, [('TEAM_KILL', go)])
        t.counters.append(('CNV_Area_Enter', '进入'))
        t.scripts += [Script(f'Test - CNV_Area_Enter {w}', [('TEAM_ENTERED_AREA_PARTIALLY', go, area, k)],
                             [('INCREMENT_COUNTER', w, 'CNV_Area_Enter')], once=False)
                      for w, area, k in ((1, 'Test Area F', 0), (100, 'Test Area F', 1), (10000, 'Test Area Home', 0))]
        o = 'TEAM_OUTSIDE_AREA_ENTIRELY'
        s8.total(t, 'CNV_Area_Out', '区外', [
            (1, (o, go, 'Test Area F', 0)), (2, (o, go, 'Test Area F', 1)), (4, (o, go, 'Test Area Home', 0)),
            (8, (o, spawn, 'Test Area F', 0)), (16, ('TEAM_INSIDE_AREA_PARTIALLY', go, 'Test Area F', 0))])
        g = 'BUILDING_GARRISONNED_BY_OBJECT_TYPE'
        s8.total(t, 'CNV_Area_Held', '驻类', [
            (1, (g, n['h1'], MAN, p1)), (2, (g, n['h1'], MAN, s4)), (4, (g, n['h2'], MAN, s4)),
            (8, (g, n['h1'], MAN.lower(), p1)), (16, (g, n['h1'], TANYA, p1)), (32, (g, n['h3'], MAN, p1))])
        c = 'PLAYER_HAS_COMPARISON_UNIT_TYPE_IN_TRIGGER_AREA_COMPLETELY_BUILT'
        s8.total(t, 'CNV_Area_Built', '建成', [
            (1, (c, p1, GE, 1, POWER, 'Test Area B')), (2, (c, p1, GE, 2, POWER, 'Test Area B')),
            (4, (c, s4, GE, 1, POWER, 'Test Area B')),
            (8, ('PLAYER_HAS_COMPARISON_UNIT_TYPE_IN_TRIGGER_AREA', p1, GE, 2, POWER, 'Test Area B')),
            (16, (c, p1, GE, 1, POWER.lower(), 'Test Area B'))])
        s8.watch(t, RUN)
        return t


    def exit_area(m):
        """X44 prediction: one frame per ground exit, including a preplaced member's first exit.

        Go 2 stays in Home. Go 1 leaves Home twice and F once; the water filter should stay silent.
        The accumulated exit counter should read 0, 1, 11, 12 around the three moves.
        """
        t = Test()
        go = m.teams['Go']
        mover, anchor = (m.role(r).name for r in GO)
        home, far = 'Test Area Home', 'Test Area F'
        t.areas.update({home: square(*HOME, 150.0), far: square(*F, 150.0)})
        for key, secs, dest in (('leave', 5, 'to go 1'), ('return', 13, 'home go 1'), ('leave again', 21, 'to go 1')):
            s8.at(t, key, secs, [('MOVE_NAMED_UNIT_TO', mover, m.mark(dest))])
        counter = 'CNV_Area_Exit'
        t.counters.append((counter, '离区'))
        t.scripts += [Script(f'Test - Area exit {w}', [('TEAM_EXITED_AREA_PARTIALLY', go, area, surface)],
                             [('INCREMENT_COUNTER', w, counter)], once=False)
                      for w, area, surface in ((1, home, 0), (10, far, 0), (100, home, 1))]
        s8.total(t, 'CNV_Exit_Presence', '区内', [
            (1, ('NAMED_INSIDE_AREA', mover, home)), (2, ('NAMED_INSIDE_AREA', anchor, home)),
            (4, ('NAMED_INSIDE_AREA', mover, far))])
        s8.frames(t, 'CNV_Exit_Frame', '逻辑帧', [])
        s8.watch(t, 29, every=0.5)
        return t


    MISSION = {'engine_enter': mission}
    CHECKS = {'engine_enter': {'all': all_, 'exit': exit_area}}
    return dict(MISSION=MISSION, CHECKS=CHECKS)


def engine_exitbld():
    """Named container exit contrast; evidence: work/re/c/c_exitbld_report.md.

    Prediction: four Conscripts (two crews, two per apartment) start enclosed.
    At 5s exit West (a) or East (b), irrespective of crew. The other apartment
    stays occupied. Repeating at 9s is harmless. Outside crew member stays alive.
    Counters: ENCLOSED mask West=1/2 East=4/8 outside=16, near-West/near-East
    population packed as west+10*east, alive mask (five men, two houses), frame.
    Exact doorway coordinates/timing and other container types remain gaps.
    MEASURED: a f45..75 enclosed15, f82..257 enclosed12; b f49..69 enclosed15,
    f80..321 enclosed3. All 58 samples area22/alive127. The original area2/20
    prediction is retained below and as strict xfail: area counts enclosed men too.
    """
    from maps import probe_border
    from modkit.parts import Mission, Script, Test, square, status
    from modkit import benchscript as s8

    MAN = 'SovietAntiInfantryInfantry'
    MEN = ('west alpha', 'west beta', 'east alpha', 'east beta', 'outside')
    HOUSES = ('west', 'east')


    def mission():
        m = Mission(name='CampExitBld', map=probe_border, units=[], facts={})
        crews = {c: m.crew(c) for c in ('Alpha', 'Beta')}
        for role, x in zip(HOUSES, (1000., 2800.)):
            m.put('AM_Apartments_01', 'stop row', x-1300., -1800., side='civ',
                  role=role, name='CNV ExitBld '+role)
            m.waypoint(role, 'CNV ExitBld '+role, 'stop row', x-1300., -1800.)
        for k, role in enumerate(MEN):
            m.put(MAN, 'stop row', -500.+300.*k, -2300., role=role,
                  name='CNV ExitBld '+role,
                  props={'originalOwner': crews['Beta' if role.endswith('beta') else 'Alpha']})
        return m


    def check(m, which):
        t = Test()
        t.scripts.append(Script('Test - ExitBld hold', [], [
            ('UNIT_CHANGE_OBJECT_STATUS', m.role(r).name, status('NO_ATTACK'), 1)
            for r in (*MEN, *HOUSES)]))
        s8.at(t, 'exitbld load', 1., [
            ('NAMED_GARRISON_SPECIFIC_BUILDING_INSTANTLY', m.role(r).name,
             m.role(r.split()[0]).name) for r in MEN[:-1]])
        target = m.role('west' if which == 'a' else 'east').name
        for label, secs in (('exit', 5.), ('repeat', 9.)):
            s8.at(t, 'exitbld '+label, secs, [('EXIT_SPECIFIC_BUILDING', target)])
        s8.total(t, 'CNV_EB_In', '进驻位', [
            (1 << k, ('UNIT_HAS_OBJECT_STATUS', m.role(r).name, status('ENCLOSED')))
            for k, r in enumerate(MEN)])
        for role in HOUSES:
            t.areas['ExitBld '+role] = square(*m.point(role), 450.)
        s8.total(t, 'CNV_EB_Area', '区域码', [
            (weight*n, ('PLAYER_HAS_COMPARISON_UNIT_TYPE_IN_TRIGGER_AREA', m.player(),
                        2, n, MAN, 'ExitBld '+role))
            for role, weight in zip(HOUSES, (1, 10)) for n in range(1, 5)])
        s8.total(t, 'CNV_EB_Alive', '存活位', [
            (1 << k, ('NAMED_NOT_DESTROYED', m.role(r).name))
            for k, r in enumerate((*MEN, *HOUSES))])
        s8.frames(t, 'CNV_EB_Frame', '逻辑帧', [])
        t.expect = [('进驻位', 0., 'ever==', 15, 4.),
                    ('进驻位', 8., '==', 12 if which == 'a' else 3),
                    ('区域码', 8., '==', 2 if which == 'a' else 20),
                    ('存活位', 0., '==', 127)]
        s8.watch(t, 14., .5)
        return t


    MISSION = {'engine_exitbld': mission}
    CHECKS = {'engine_exitbld': {w: (lambda m, w=w: check(m, w)) for w in 'ab'}}
    return dict(MISSION=MISSION, CHECKS=CHECKS)


def engine_jpndeploy():
    """Japan MCV waypoint command; evidence: work/re/c/c_jpndeploy_report.md.

    Prediction from the SDK ReplaceSelf ability and existing order_unpack:
    two ordered MCVs drive 400 east to separate clear pads and become yards;
    the untouched MCV stays home. Names survive replacement. At 24 seconds
    yard-at-goal / living-name / MCV-at-home masks should be 3/7/4.
    Only ordinary living hosts and clear ground; arrival/unfold timing,
    obstructed pads, damage transfer and repeated orders remain gaps.
    """
    from maps import probe_border
    from modkit.parts import Mission, Test, square
    from modkit import benchscript as s8

    ROLES = ('first', 'second', 'control')
    BUTTON = 'Command_UnPackJapanMCV'


    def mission():
        m = Mission(name='CampJpnDeploy', map=probe_border, units=[], facts={})
        m.spawns.add('JapanConstructionYard')
        for k, role in enumerate(ROLES):
            m.put('JapanMCV', 'stop row', 0., -3100.+900.*k,
                  role=role, name='CNV JpnDeploy '+role)
            m.waypoint(role, 'Test JpnDeploy '+role, 'stop row', 400., -3100.+900.*k)
        return m


    def check(m):
        t = Test()
        for role in ROLES:
            x, y = m.point(role)
            t.areas['Test JpnHome '+role] = square(x-400., y, 100.)
            t.areas['Test JpnGoal '+role] = square(*m.point(role), 100.)
        s8.at(t, 'deploy', 5., [
            ('NAMED_USE_COMMANDBUTTON_ABILITY_AT_WAYPOINT', m.role(role).name,
             BUTTON, m.mark(role)) for role in ROLES[:2]])
        s8.total(t, 'CNV_JD_Yard', '场位', [
            (2**k, ('PLAYER_HAS_COMPARISON_UNIT_TYPE_IN_TRIGGER_AREA', m.player(), 3, 1,
                    'JapanConstructionYard', 'Test JpnGoal '+role)) for k, role in enumerate(ROLES)])
        s8.total(t, 'CNV_JD_Name', '名字位', [
            (2**k, ('NAMED_NOT_DESTROYED', m.role(role).name)) for k, role in enumerate(ROLES)])
        s8.total(t, 'CNV_JD_Home', '原车位', [
            (2**k, ('PLAYER_HAS_COMPARISON_UNIT_TYPE_IN_TRIGGER_AREA', m.player(), 3, 1,
                    'JapanMCV', 'Test JpnHome '+role)) for k, role in enumerate(ROLES)])
        s8.frames(t, 'CNV_JD_Frame', '逻辑帧', [])
        s8.watch(t, 28., .5)
        return t


    MISSION = {'engine_jpndeploy': mission}
    CHECKS = {'engine_jpndeploy': {'a': check}}
    return dict(MISSION=MISSION, CHECKS=CHECKS)


def engine_modeldur():
    """C borrowed script action: timed ModelCondition, queried on real objects.

    At 2 s set USER_1 for 3 s on short and 7 s on long, with the retail fourth
    argument 1.0. Control is untouched; held uses the measured permanent USER_1
    action. Predict mask 8 -> 11 -> 10 -> 8 and 45/105 active logic frames.
    The four counters are mask, short active frames, long active frames, clock.
    No visual/animation inference. Fourth-argument alternatives, repeat/overlap,
    zero duration and native producers remain gaps. Evidence: work/re/c/c_modeldur_report.md.
    MEASURED A: f44 11/14/14/44, f75 11/45/45/75, f83 10/46/53/83,
    f134 10/46/104/134, f144 8/46/106/144. Inclusive duration boundary.
    MEASURED B: f44 11/14/14/44, f54 10/16/24/54, f62 8/16/31/62;
    final f284 8/16/31/284. One and two seconds also include the boundary.
    """
    from maps import probe_border
    from modkit.parts import Mission, Script, Test
    from modkit import benchscript as s8


    def mission():
        m = Mission(name='CampModelDur', map=probe_border, units=[], facts={})
        for k, role in enumerate(('short', 'long', 'control', 'held')):
            m.put('SovietAntiInfantryInfantry', 'stop row', k * 200., -500.,
                  name='CNV ModelDur '+role, role=role)
        for k, role in enumerate(('e1', 'e2', 'loner')):            # t: s03's Japanese engineer team + one outside it
            props = {} if role == 'loner' else {'originalOwner': m.crew('E')}
            m.put('JapanEngineer', 'stop row', 800. + k * 200., -500., name='CNV ModelDur '+role, role=role, props=props)
        return m


    def check(m, durations=(3., 7.)):
        t = Test()
        t.scripts.append(Script('Test - modeldur setup', [], [
            ('MAP_REVEAL_ALL_PERM', m.player('p1')),
            ('UNIT_SET_MODELCONDITION', m.role('held').name, 1, 1)]))
        s8.at(t, 'modeldur set', 2., [
            ('UNIT_SET_MODELCONDITION_FOR_DURATION', m.role(role).name, 'USER_1', secs, 1.)
            for role, secs in zip(('short', 'long'), durations)])
        s8.total(t, 'CNV_ModelDur_Mask', '状态', [
            (2**k, ('UNIT_HAS_MODELCONDITION', m.role(role).name, 'USER_1'))
            for k, role in enumerate(('short', 'long', 'control', 'held'))])
        for role, label in (('short', '短帧'), ('long', '长帧')):
            s8.frames(t, 'CNV_ModelDur_'+role, label, [
                ('UNIT_HAS_MODELCONDITION', m.role(role).name, 'USER_1')])
        s8.frames(t, 'CNV_ModelDur_Clock', '逻辑帧', [])
        t.bench = [('bench_watch', dict(seconds=14., every=.5, sheet=False, lines=4))]
        return t


    def b(m):
        """Independent 1/2-second duration contrast: predict 16/31 inclusive frames."""
        return check(m, (1., 2.))


    def _team(m, condition, fires, seconds):
        """The engineer team's members e1 / e2 and the loner outside it: mask of `condition` (1 / 2 / 4), each member's
        frames with it, the clock; `fires` [(mission seconds, label, action)]."""
        t = Test()
        t.scripts.append(Script('Test - modeldur team setup', [], [('MAP_REVEAL_ALL_PERM', m.player('p1'))]))
        for secs, label, action in fires:
            s8.at(t, label, secs, [action])
        s8.total(t, 'CNV_ModelDur_Team', '状态', [
            (2**k, ('UNIT_HAS_MODELCONDITION', m.role(role).name, condition))
            for k, role in enumerate(('e1', 'e2', 'loner'))])
        for role in ('e1', 'e2'):
            s8.frames(t, 'CNV_ModelDur_'+role, role+'帧', [('UNIT_HAS_MODELCONDITION', m.role(role).name, condition)])
        s8.frames(t, 'CNV_ModelDur_Clock', '逻辑帧', [])
        t.bench = [('bench_watch', dict(seconds=seconds, every=.5, sheet=False, lines=4))]
        return t


    def t(m):
        """TEAM_SET_MODELCONDITION_FOR_DURATION as s03 calls it (EMOTION_CELEBRATING, 10 s, 1.0) on the team at 2 s:
        predict both members (mask 3, never the loner's 4) for 151 inclusive frames, as the unit action."""
        return _team(m, 'EMOTION_CELEBRATING', [(2., 'modeldur team set', (
            'TEAM_SET_MODELCONDITION_FOR_DURATION', m.crew('E'), 'EMOTION_CELEBRATING', 10., 1.))], 16.)


    def u(m):
        """TEAM_SET_MODELCONDITION as a08 calls it (USER_2 on, later off) on the team at 2 s, off at 8 s: predict mask 3
        (never the loner's 4) from the 2 s frame to the 8 s one."""
        return _team(m, 'USER_2', [(2., 'modeldur team on', ('TEAM_SET_MODELCONDITION', m.crew('E'), 2, 1)),
                                   (8., 'modeldur team off', ('TEAM_SET_MODELCONDITION', m.crew('E'), 2, 0))], 12.)


    def n(m):
        """PLAYER_HAS_NUMBER_OBJECTS_WITH_MODELCONDITION as s08 asks it (player, 3, 1, SUCKED_UP_HIGH): the condition set
        by script on the team at 2 s for 10 s and on the loner at 4 s for 2 s, all p1's. Frames each query holds: predict
        >= 1 151, == 2 120, == 3 31, s1 >= 1 never (another player's count)."""
        t = Test()
        t.scripts.append(Script('Test - modeldur number setup', [], [('MAP_REVEAL_ALL_PERM', m.player('p1'))]))
        s8.at(t, 'modeldur number team', 2., [
            ('TEAM_SET_MODELCONDITION_FOR_DURATION', m.crew('E'), 'SUCKED_UP_HIGH', 10., 1.)])
        s8.at(t, 'modeldur number loner', 4., [
            ('UNIT_SET_MODELCONDITION_FOR_DURATION', m.role('loner').name, 'SUCKED_UP_HIGH', 2., 1.)])
        for key, label, side, cmp, k in (('Ge1', '至少1', 'p1', 3, 1), ('Eq2', '正好2', 'p1', 2, 2),
                                         ('Eq3', '正好3', 'p1', 2, 3), ('Foe', '敌方', 's1', 3, 1)):
            s8.frames(t, 'CNV_ModelDur_'+key, label, [
                ('PLAYER_HAS_NUMBER_OBJECTS_WITH_MODELCONDITION', m.player(side), cmp, k, 'SUCKED_UP_HIGH')])
        t.bench = [('bench_watch', dict(seconds=14., every=.5, sheet=False, lines=4))]
        return t


    def clear(m):
        """Set STUNNED on all three engineers, then clear it only on the team at 8 s. Predict mask 0, 7, then 4."""
        condition = 'STUNNED'
        fires = [(2., 'stun ' + role, ('UNIT_SET_MODELCONDITION_GENERIC', m.role(role).name, condition, 0.))
                 for role in ('e1', 'e2', 'loner')]
        fires.append((8., 'clear team stun', ('TEAM_CLEAR_MODELCONDITION', m.crew('E'), condition)))
        return _team(m, condition, fires, 12.)


    MISSION = {'engine_modeldur': mission}
    CHECKS = {'engine_modeldur': {'a': check, 'b': b, 't': t, 'u': u, 'n': n, 'c': clear}}
    return dict(MISSION=MISSION, CHECKS=CHECKS)


def engine_namedcount():
    """Named building countdown, isolated owners and untouched control.

    Prediction before bench: IC/p1 set 0 at 1s is ready; IC/s4 set 2
    is not script-ready even after 2s (engine_power/engine_aispecial).
    At 7s swap: p1 gets 2, s4 gets 0. s5 is never touched.
    Ready mask bits p1/s4/s5=1/2/4; alive mask same; zero-excess-power mask
    same (comparison 2 is equality, NOT positive power); last counter is
    the actual logical frame. No AI is woken.
    This queries readiness, not a countdown display or an actual reload end.
    Evidence and remaining clock gap: work/re/c/c_namedcount_report.md.
    MEASURED IC: f43..143 ready=0, f153..315 ready=7, alive=7 and
    zero-excess-power=0 throughout. The untouched owner changes too;
    the prediction is refuted. Do not infer named countdown semantics.
    MEASURED Vacuum: f41..148 ready=0, f155..300 ready=3, alive=7 and
    zero-excess-power=0 throughout. Two runs do not distinguish a READY
    refresh phase from host initialization or an input/timer issue; no
    model implementation or inventory promotion. See report hypotheses.
    """
    import dataclasses

    from maps import probe_border
    from modkit.parts import Mission, Script, Test
    from modkit import benchscript as s8

    SIDES = ('p1', 's4', 's5')
    POWER = 'SpecialPowerIronCurtain'


    def mission(vacuum=False):
        m = Mission(name='CampNamedVac' if vacuum else 'CampNamedCount', map=probe_border, units=[],
                    facts={'power': 'SpecialPowerVacuumBomb' if vacuum else POWER})
        for k, side in enumerate(SIDES):
            for role, template, dy in (('ic', 'SovietSuperWeaponAdvanced' if vacuum else 'SovietSuperWeapon', 0.),
                                        ('plant', 'SovietPowerPlant', 400.)):
                m.put(template, 'stop row', -500.+1500.*k, -2300.+dy,
                      side=side, role=side+' '+role, name='CNV NamedCount '+side+' '+role)
        return m


    def check(m):
        t = Test()
        power = m.facts['power']
        for key, seconds, values in (('first', 1., (0, 2)), ('swap', 7., (2, 0))):
            s8.at(t, key, seconds, [
                ('NAMED_SET_SPECIAL_POWER_COUNTDOWN', m.role(side+' ic').name, power, value)
                for side, value in zip(SIDES, values)])
        s8.total(t, 'CNV_NC_Ready', '就绪位', [
            (2**k, ('SKIRMISH_SPECIAL_POWER_READY', m.player(side), power))
            for k, side in enumerate(SIDES)])
        s8.total(t, 'CNV_NC_Alive', '宿主位', [
            (2**k, ('NAMED_NOT_DESTROYED', m.role(side+' ic').name))
            for k, side in enumerate(SIDES)])
        s8.total(t, 'CNV_NC_Power', '供电位', [
            (2**k, ('PLAYER_EXCESS_POWER_COMPARE_VALUE', m.player(side), 2, 0))
            for k, side in enumerate(SIDES)])
        s8.frames(t, 'CNV_NC_Frame', '逻辑帧', [])
        s8.watch(t, 15., .5)
        return t


    def late(m):
        """b (A434): p1 set 0 at 1 s, s4 never, s5 set 0 at 12 s; 就绪位 read from the start, 迟读位 the same readers
        switched on at 4 s, 模型位 the hosts' SPECIALPOWER1_READY (MonitorSpecialPowerTimerUpdate). A reader that, not
        ready at its first look, looks again 10 s on: 迟读位 has p1 from 4 s, 就绪位 only from ~10 s. A host not usable for
        its first ~10 s: all three late alike."""
        t = Test()
        power = m.facts['power']
        s8.at(t, 'p1', 1., [('NAMED_SET_SPECIAL_POWER_COUNTDOWN', m.role('p1 ic').name, power, 0)])
        s8.at(t, 's5', 12., [('NAMED_SET_SPECIAL_POWER_COUNTDOWN', m.role('s5 ic').name, power, 0)])
        ready = [(2**k, ('SKIRMISH_SPECIAL_POWER_READY', m.player(side), power)) for k, side in enumerate(SIDES)]
        s8.total(t, 'CNV_NC_Ready', '就绪位', ready)
        s8.total(t, 'CNV_NC_Late', '迟读位', ready)
        t.scripts = [dataclasses.replace(s, active=False) if s.name.startswith('Test - CNV_NC_Late ')
                     and not s.name.endswith('zero') else s for s in t.scripts]
        s8.at(t, 'late', 4., [('ENABLE_SCRIPT', f'Test - CNV_NC_Late {k}') for k in range(len(SIDES))])
        s8.total(t, 'CNV_NC_Model', '模型位', [
            (2**k, ('UNIT_HAS_MODELCONDITION', m.role(side+' ic').name, 'SPECIALPOWER1_READY'))
            for k, side in enumerate(SIDES)])
        s8.frames(t, 'CNV_NC_Frame', '逻辑帧', [])
        s8.watch(t, 25., .5)
        return t


    MISSION = {'engine_namedcount': mission, 'engine_namedvac': lambda: mission(True)}
    CHECKS = {'engine_namedcount': {'a': check, 'b': late}, 'engine_namedvac': {'a': check, 'b': late}}
    return dict(MISSION=MISSION, CHECKS=CHECKS)


def engine_ref():
    """Engine probe: how SET_REF_TO_NEREST_TEAM_OF_UNNAMED_TYPE_OWNED_BY_PLAYER (type, player, team, ref) picks
    (benches/script/orders/scenes.py#engine_ref; A4's Ghost King pick, devices/horn.py).

    Members are made by script at 1 s (order M1, M2; ref_a2 M2, M1); at PICK s the action runs on the wall type; at
    DEL s the ref is deleted (NAMED_DELETE) -- the area whose wall count falls from 1 to 0 is the wall it pointed at.
      墙A 墙B 墙C  walls of the type standing in the square round each wall (1 / 0)
      引用血  SET_UNIT_HEALTH_PERCENTAGE_TO_COUNTER of the ref, every frame (0 before the pick)
    ref_c (no area counts; the three walls unnamed): pick at 3 s; at 5 s pick a type nobody owns; at 7 s the wall type
    again; at 8 s the members are deleted; at 10 s the wall type with an EMPTY team; at 12 s the ref is deleted. 引用血
    tells whether a failed pick leaves the ref or clears it; 墙A 墙B 墙C when the delete at 12 s hits.
    Readings: see RESULTS below.
    RESULTS (bench 2026-11-07; bench s = script s - ~1; counters 墙A 墙B 墙C 引用血):
      ref_a / ref_a2 (members made M1,M2 / M2,M1; walls unnamed): s2-s4 1 1 1 100 -> s5+ 1 1 0 100: the ref pointed at C, the
        wall nearest the CENTRE of the members (150 from it; A 472, B 412), not the first / last / any-member nearest;
        the swapped order changes nothing.
      ref_b (C named, A B unnamed): s4+ 1 0 1 100: C skipped, the ref took B (next nearest the centre) -- a NAMED object is
        skipped, "UNNAMED" means the wall has no script name.
      ref_c (pick wall at 3, pick a type nobody owns at 5, wall at 7, members deleted at 8, wall with an EMPTY team at 10,
        ref deleted at 12): s11+ 0 1 1: the ref then pointed at A, the wall nearest the map's (0,0) (A 2183, C 2713, B 2977
        from it: inference), so an empty team's centre reads (0,0) and the pick still sets the ref. 引用血 read 100 all
        the time, also after a NAMED_DELETE of the ref (a_a: s5+ still 100): it is no sign of a cleared ref. The no-such-type
        pick (s5) left no trace in these readings.
      ref_d (bench 2026-11-09, CampRefDFrames_mcp_1109_061813; counters 造了 坦克 墙A 墙B; the members made by ONE script
        run twice, CREATE_UNNAMED_ON_TEAM_AT_WAYPOINT at M2; the tank type picked at 8 s, deleted at 10 s): s1-s3 2 2 1 1,
        s4-s7 2 2 1 0, s8+ 2 1 1 0 -- two objects, both on the team (the wall pick took B, nearest M2; an empty team takes
        A), and an unnamed made one is picked by the type's pick.
      a4/smash: see the coordinator's note (冰墙 1 at s58, 鬼王上岸 1 at s58, 血量 100 s58-s67, 76 s70, 53 s73, 41 s76,
        18 s79, 6 s82-s106; 冰墙 0 from s82).
    """
    from modkit.parts import Script, Test, counted, square

    PICK, DEL, RUN = 3.0, 6.0, 16.0
    REF = 'UNITRef - CNV Ref Nearest'
    TANK_PICK, TANK_DEL, TANK_REF = 8.0, 10.0, 'UNITRef - CNV Ref Tank'     # ref_d
    MEMBER = 'AlliedAntiVehicleVehicleTech1'


    def frames(m):
        t = Test()
        p1, team = m.player('p1'), m.teams['Ref']
        wall = 'CNV_RefWall'
        pts = [('m1', 'UNIT - CNV Ref M1'), ('m2', 'UNIT - CNV Ref M2')]
        if m.facts['swap']:
            pts.reverse()
        make = [('CREATE_NAMED_ON_TEAM_AT_WAYPOINT', n, MEMBER, team, m.mark(k)) for k, n in pts]
        pick = ('SET_REF_TO_NEREST_TEAM_OF_UNNAMED_TYPE_OWNED_BY_PLAYER', wall, p1, team, REF)
        extra = m.facts['extra']
        timers = [('SET_MILLISECOND_TIMER', 'Test Pick', PICK), ('SET_MILLISECOND_TIMER', 'Test Del', DEL)]
        if extra:
            timers = [('SET_MILLISECOND_TIMER', f'Test S{i}', s) for i, s in enumerate((3.0, 5.0, 7.0, 8.0, 10.0, 12.0))]
        unnamed = m.facts.get('unnamed')
        if unnamed:                                 # one script, run twice: two unnamed members at M2
            make = []
            timers += [('SET_MILLISECOND_TIMER', 'Test Tank Pick', TANK_PICK),
                       ('SET_MILLISECOND_TIMER', 'Test Tank Del', TANK_DEL)]
            t.counters.append(('CNV_Ref_Made', '造了'))
            t.scripts.append(Script('Test - make unnamed', [('COUNTER', 'CNV_Ref_Made', 0, 2)],
                                    [('CREATE_UNNAMED_ON_TEAM_AT_WAYPOINT', MEMBER, team, m.mark('m2')),
                                     ('INCREMENT_COUNTER', 1, 'CNV_Ref_Made')], once=False))
        t.scripts.append(Script('Test - start', [], [('MAP_REVEAL_ALL_PERM', p1)] + make + timers))
        if unnamed:                                 # then the tank type itself: is an unnamed made one picked?
            t.scripts += [Script('Test - tank pick', [('TIMER_EXPIRED', 'Test Tank Pick')],
                                 [('SET_REF_TO_NEREST_TEAM_OF_UNNAMED_TYPE_OWNED_BY_PLAYER', MEMBER, p1, team, TANK_REF)]),
                          Script('Test - tank del', [('TIMER_EXPIRED', 'Test Tank Del')], [('NAMED_DELETE', TANK_REF)])]
            counted('CNV_Ref_T', '坦克', t, template=MEMBER, most=3)
        if not extra:
            t.scripts += [Script('Test - pick', [('TIMER_EXPIRED', 'Test Pick')], [pick]),
                          Script('Test - del', [('TIMER_EXPIRED', 'Test Del')], [('NAMED_DELETE', REF)])]
        else:
            none = ('SET_REF_TO_NEREST_TEAM_OF_UNNAMED_TYPE_OWNED_BY_PLAYER', 'CNV_RefNone', p1, team, REF)
            t.scripts += [Script('Test - S0', [('TIMER_EXPIRED', 'Test S0')], [pick]),
                          Script('Test - S1', [('TIMER_EXPIRED', 'Test S1')], [none]),
                          Script('Test - S2', [('TIMER_EXPIRED', 'Test S2')], [pick]),
                          Script('Test - S3', [('TIMER_EXPIRED', 'Test S3')],
                                 [('NAMED_DELETE', n) for _, n in pts]),
                          Script('Test - S4', [('TIMER_EXPIRED', 'Test S4')], [pick]),
                          Script('Test - S5', [('TIMER_EXPIRED', 'Test S5')], [('NAMED_DELETE', REF)])]
        for k in 'AB' if unnamed else 'ABC':        # the mission publishes each wall's spot (four lines fit: d drops C)
            t.areas[f'Test Ref {k}'] = square(*m.point(f'spot {k}'), 100.0)
            counted(f'CNV_Ref_{k}', f'墙{k}', t, template=wall, area=f'Test Ref {k}', most=2)
        if unnamed:
            t.expect += [('造了', 1, 'ever>=', 2)]
        else:
            counted('CNV_Ref_H', '引用血', t, health=REF)
            t.expect += [('引用血', RUN - 1, 'ever>=', 0)]
        t.bench = [('bench_watch', dict(seconds=RUN, every=1, sheet=False, lines=len(t.counters)))]
        return t


    CHECKS = {k: {'frames': frames} for k in ('ref_a', 'ref_a2', 'ref_b', 'ref_c', 'ref_d')}
    return dict(CHECKS=CHECKS)


def engine_reinf():
    """Engine unit test: CREATE_REINFORCEMENT_TEAM(team, waypoint) -- retail's most used action the simulator lacked (753
    uses, docs/engine/inventory.md). In RA3 a reinforcement team is a team template in the map's Teams: not a singleton,
    teamMaxInstances, seven unit lines teamUnitType / teamUnitMinCount / teamUnitMaxCount (no transport, no origin: no
    retail team has one, work/logs/a137_teamkeys.log). Mission.reinforcement writes one (mapxml.add_team).

    On the Niagara map the player's template R (teamMaxInstances 1): A = AlliedAntiInfantryInfantry min 2 max 3, B =
    AlliedAntiVehicleVehicleTech1 min 1 max 2, made at the spawn waypoint (west field) at 1 s:
      two    again at 3 s, at 5 s MOVE_TEAM_TO the team to the goal waypoint (500 east)
      old    at 1.5 s MOVE_TEAM_TO goal (the first instance only exists), again at 14 s (the first one stands at the goal),
             at 16 s MOVE_TEAM_TO the far waypoint (500 north of the spawn): the old instance goes (到达A falls) or the new
             one (出生A falls)
    Counters: 兵A (how many the player owns), 出生A (A in the square of half-side 250 round the spawn), 到达A (A in the
    square of half-side 200 round the goal), two: 兵B (owned), old: 远处A (A within 200 of the far waypoint).

    Bench 11-10 (round 137):
      two   CampReinfTwoGo_mcp_1110_013013 (counters then 兵A 兵B 出生A 到达A): s1 3 2 3 0 | s2-s8 6 4 6 0 | s9 6 4 4 0 | s10-s26 6 4 3 3 -- a line makes its
            MAX count (3 A, 2 B, not min 2 / 1); the second call past teamMaxInstances 1 makes a second instance all the
            same (6 / 4); the order by the team's name moves ONE instance's three, the other three stay.
      old   CampReinfOldGo_mcp_1110_013618: s1-s4 3 3 0 0 | s5 3 2 0 0 | s6 3 0 1 0 | s7-s12 3 0 3 0 | s13-s17 6 3 3 0 |
            s18-s19 6 3 2 0 | s20 6 4 0 0 | s21 6 5 0 0 | s22 6 4 0 0 | s23 6 3 0 0 | s24 6 3 0 2 | s25-s46 6 3 0 3 -- the
            first instance walks to the goal; made again, the order by the name takes the OLD instance (the goal empties,
            it walks back past the spawn to far), the new three stay at the spawn. (An earlier layout -- second call at 3 s,
            far north of the goal, CampReinfOldGo_mcp_1110_013308 -- could not tell the two apart.)
    Simulator (sim.Sim.reinforce, tests/test_simbench.py test_reinforcement_teams_as_the_bench): two ends 6 3 3 4, old
    s1 3 3 0 0, s9 3 0 3 0, s14 6 3 3 0, s26 6 3 0 3 -- the same counts, 1-2 s later on the bench's labels.
    """
    from modkit import resources
    from maps import niagara
    from modkit.parts import Mission, Script, Test, counted, square

    A, B = 'AlliedAntiInfantryInfantry', 'AlliedAntiVehicleVehicleTech1'
    UNITS = [(A, 2, 3), (B, 1, 2)]
    SPAWN, GOAL, FAR = ('west field', 0.0, 0.0), ('west field', 500.0, 0.0), ('west field', 0.0, 500.0)
    RUN = {'two': 30.0, 'old': 45.0}
    AGAIN, GO = {'two': 3.0, 'old': 14.0}, {'two': 5.0, 'old': 16.0}
    VARIANTS = ('two', 'old')


    def mission(variant='two'):
        m = Mission(name=f'CampReinf{variant.title()}', map=resources.measured(niagara), units=[], facts={'variant': VARIANTS.index(variant)})
        m.reinforcement('Reinf', UNITS, 'p1', instances=1)
        m.waypoint('spawn', 'Test Reinf Spawn', *SPAWN)
        m.waypoint('goal', 'Test Reinf Goal', *GOAL)
        m.waypoint('far', 'Test Reinf Far', *FAR)
        return m


    def frames(m):
        t = Test()
        v = VARIANTS[m.facts['variant']]
        p1, team = m.player('p1'), m.teams['RReinf']
        t.areas['Test Spawn'] = square(*m.point('spawn'), 250.0)
        t.areas['Test Goal'] = square(*m.point('goal'), 200.0)
        t.areas['Test Far'] = square(*m.point('far'), 200.0)
        t.scripts.append(Script('Test - start', [], [('MAP_REVEAL_ALL_PERM', p1),
                                                     ('SET_MILLISECOND_TIMER', 'Test Make', 1.0),
                                                     ('SET_MILLISECOND_TIMER', 'Test First', 1.5),
                                                     ('SET_MILLISECOND_TIMER', 'Test Again', AGAIN[v]),
                                                     ('SET_MILLISECOND_TIMER', 'Test Go', GO[v])]))
        make = [('CREATE_REINFORCEMENT_TEAM', team, m.mark('spawn'))]
        t.scripts.append(Script('Test - make', [('TIMER_EXPIRED', 'Test Make')], make))
        t.scripts.append(Script('Test - again', [('TIMER_EXPIRED', 'Test Again')], make))
        if v == 'old':
            t.scripts.append(Script('Test - first', [('TIMER_EXPIRED', 'Test First')],
                                    [('MOVE_TEAM_TO', team, m.mark('goal'))]))
        t.scripts.append(Script('Test - go', [('TIMER_EXPIRED', 'Test Go')],
                                [('MOVE_TEAM_TO', team, m.mark('goal' if v == 'two' else 'far'))]))
        counted('CNV_Reinf_A', '兵A', t, template=A)
        counted('CNV_Reinf_SA', '出生A', t, template=A, area='Test Spawn')
        counted('CNV_Reinf_GA', '到达A', t, template=A, area='Test Goal')
        if v == 'two':
            counted('CNV_Reinf_B', '兵B', t, template=B)
        else:
            counted('CNV_Reinf_FA', '远处A', t, template=A, area='Test Far')
        t.bench = [('bench_watch', dict(seconds=RUN[v], every=1, sheet=False, lines=len(t.counters)))]
        return t


    MISSION = {f'engine_reinf_{v}': (lambda v=v: mission(v)) for v in VARIANTS}
    CHECKS = {f'engine_reinf_{v}': {'go': frames} for v in VARIANTS}      # mod CampReinfTwoGo: 15 characters at most
    return dict(MISSION=MISSION, CHECKS=CHECKS)


def engine_reinfat():
    """Engine unit test: CREATE_REINFORCEMENT_TEAM_AT_UNIT_POSITION(team, unit) (A round 253; 31 uses in the 27 retail
    missions: j07 makes a civilian garrison team at each of 15 civilian buildings, s08 a Man Cannon's crew at the cannon).
    The simulator makes it as CREATE_REINFORCEMENT_TEAM with the named object's place as the waypoint (Sim.reinforce,
    Sim.point: INFERRED until this bench). Three calls of the player's template R (A = AlliedAntiInfantryInfantry, min 2
    max 3: three made a call, engine_reinf) on Niagara's west field:
      2 s   at HS, a civilian apartment block (AM_Apartments_01, as j07's buildings) 500 east of the field's middle
      12 s  at MV, a Guardian tank placed at the middle and sent 500 north at 0.5 s (there by ~8 s): its place now, or
            where it was placed?
      19 s  at DK, a Guardian 400 west, killed by NAMED_KILL at 17 s: made at a dead unit's place, or not at all?
    Counters: 兵A (how many A the player owns), 楼A (A within 250 of HS), 楼内A (A within 60 of HS: inside its
    footprint), 远处A (A within 200 of MV's goal).
    What the simulator predicts (Sim.reinforce on a grid of SPREAD round the point): 兵A 3 from s2, 6 from s12, 9 from
    s19; 楼A 3 from s2; 楼内A 3 (the grid stands on the house; does the game push them out?); 远处A 3 from s12.
    Bench 2026-11-15 (round 254, CampReinfAtGo_mcp_1115_235514): s1-s10 3 3 3 0, s11-s27 6 3 3 3 -- on the house and not
    pushed off, at the tank's place now, nothing at the dead tank (兵A stays 6). Sim now: no team at a dead unit
    (tests/test_simbench.py::test_reinforcement_at_a_unit_as_the_bench).
    """
    from modkit import resources
    from maps import niagara
    from modkit.parts import Mission, Test, counted, square
    from modkit import benchscript as s8

    A, TANK, HOUSE = 'AlliedAntiInfantryInfantry', 'AlliedAntiVehicleVehicleTech1', 'AM_Apartments_01'
    SITE = 'west field'
    ROWS = {'HS': (HOUSE, 500.0, 0.0, 'civ'), 'MV': (TANK, 0.0, 0.0, 'p1'), 'DK': (TANK, -400.0, 0.0, 'p1')}
    GOAL = (0.0, 500.0)
    GO, AT_HOUSE, AT_MOVER, KILL, AT_DEAD, RUN = 0.5, 2.0, 12.0, 17.0, 19.0, 26.0


    def _n(row):
        return f'UNIT - CNV ReinfAt {row}'


    def mission():
        m = Mission(name='CampReinfAt', map=resources.measured(niagara), units=[], facts={})
        m.reinforcement('ReinfAt', [(A, 2, 3)], 'p1', instances=1)
        m.spawns |= {r[0] for r in ROWS.values()}
        for row, (tmpl, dx, dy, side) in ROWS.items():
            m.put(tmpl, SITE, dx, dy, side=side, angle=0.0, name=_n(row), role=row.lower())
        m.waypoint('goal', 'Test ReinfAt Goal', SITE, *GOAL)
        return m


    def go(m):
        t = Test()
        team = m.teams['RReinfAt']
        make = lambda row: [('CREATE_REINFORCEMENT_TEAM_AT_UNIT_POSITION', team, _n(row))]  # noqa: E731
        s8.at(t, 'reveal', 0.1, [('MAP_REVEAL_ALL_PERM', m.player('p1'))])
        s8.at(t, 'go', GO, [('MOVE_NAMED_UNIT_TO', _n('MV'), m.mark('goal'))])
        s8.at(t, 'house', AT_HOUSE, make('HS'))
        s8.at(t, 'mover', AT_MOVER, make('MV'))
        s8.at(t, 'kill', KILL, [('NAMED_KILL', _n('DK'))])
        s8.at(t, 'dead', AT_DEAD, make('DK'))
        hx, hy = _site_point('HS')
        t.areas['Test ReinfAt House In'] = square(hx, hy, 60.0)
        t.areas['Test ReinfAt House'] = square(hx, hy, 250.0)
        t.areas['Test ReinfAt Goal'] = square(*m.point('goal'), 200.0)
        counted('CNV_ReinfAt_A', '兵A', t, template=A)
        counted('CNV_ReinfAt_H', '楼A', t, template=A, area='Test ReinfAt House')
        counted('CNV_ReinfAt_HI', '楼内A', t, template=A, area='Test ReinfAt House In')
        counted('CNV_ReinfAt_G', '远处A', t, template=A, area='Test ReinfAt Goal')
        s8.watch(t, RUN)
        return t


    def _site_point(row):
        o = niagara.SITES[SITE]
        return o.x + ROWS[row][1], o.y + ROWS[row][2]


    MISSION = {'engine_reinfat': mission}
    CHECKS = {'engine_reinfat': {'go': go}}      # mod CampReinfAtGo: 15 characters at most
    return dict(MISSION=MISSION, CHECKS=CHECKS)


def engine_sighted():
    """Retail-campaign conditions, batch 4 (round 238): TYPE_SIGHTED (17 uses: a02's spies sighted by a Soviet
    anti-infantry type written in lower case, ep01's '_object list_allied all units'), NAMED_BUILDING_IS_EMPTY (13: a04's
    garrisons, always NOT) and BUILT_BY_PLAYER (8: a01's war factory reveals a bonus objective). Mission on
    maps/probe_border.py (level ground), every place absolute; every unit NO_ATTACK. Clear of probe_range's lanes (y 400,
    1200-1900, 3300-3750) and the start (1250, 2500). Trigger areas do not overlap.

      all  sight: the player's 'watch' (Guardian, sight 200) at (1000, 4500), 'lone' alone at (2200, 4100); Soviet_4's
           'near' (Guardian) 150 east of watch, its 'scout' (Peacekeeper) 600 east, sent at 5 s to 150 west of watch;
           Soviet_5's 'far' (Guardian) 350 north of watch, never moves. OBJECTLIST_ADDOBJECTTYPE(peacekeeper, L) at 1 s.
           看见 (every frame) = 1 TYPE_SIGHTED(watch, Guardian, Soviet_4) 2 (watch, Peacekeeper, Soviet_4)
             4 (lone, Guardian, Player_1) 8 (watch, Guardian, Soviet_5) 16 (watch, L, Soviet_4)
             32 (watch, guardian -- lower case, Soviet_4)
           garrisons: three of retail's AM_Apartments_01 (the civilians') at (2400 / 3000 / 3600, 2800), H1 H2 H3; the
           player's conscripts 'man 2' / 'man 3' 200 south of H2 / H3. At 2 s NAMED_GARRISON_SPECIFIC_BUILDING_INSTANTLY
           man 2 -> H2, man 3 -> H3; at 8 s NAMED_EXIT_BUILDING(man 2); at 10 s NAMED_KILL(H3).
           驻军 (every frame) = 1 NAMED_BUILDING_IS_EMPTY(H1) 2 (H2) 4 (H3) 8 (the barracks: no garrison) 16 (watch: a
             tank, no transport)
           building: the player's AlliedBarracks (3400, 4400, facing west) and AlliedPowerPlant (4200, 4400), money
           2000; at 2 s NAMED_USE_COMMANDBUTTON_ABILITY(barracks, Command_ConstructAlliedEngineer) (engine_production e:
           out ~160 frames after the press); at 22 s UNIT_KILL_ALL_IN_AREA(Player_1, X): X west of the barracks
           (x 2900-3380, y 4150-4650; the barracks' own centre outside).
           建造 (every frame) = 1 BUILT_BY_PLAYER(AlliedEngineer, Player_1) 2 (Guardian, Player_1: placed on the map)
             4 (AlliedBarracks, Player_1: placed) 8 (AlliedEngineer, Soviet_4) 16 (alliedengineer, lower case, Player_1)
           帧 (only added) = 1 a frame BUILT_BY_PLAYER(AlliedEngineer, Player_1) holds (an edge or a state)
      [prediction from the data (the simulator before this round knew none of the three; Generals' ScriptConditions
       read as a guide, INFERRED): TYPE_SIGHTED as ENEMY_SIGHTED's range query (round 237) with a type filter in place of
       the relation, the viewer counting itself (lone, as ENEMY_SIGHTED's Friend): 看见 1 + 4 + 32 = 37 to ~s6, then
       + 2 + 16 = 55 once scout is within 200 of watch; 8 never (far is 350 off). NAMED_BUILDING_IS_EMPTY = the
       object's container holds nobody, false for an object with no container or a dead one: 驻军 7 to s2, 1 s2-s8, 3
       from ~s8 (man 2 out), 3 after H3's death (H3 false: gone). BUILT_BY_PLAYER = the player owns a finished one
       (Player::countObjectsByThingTemplate, not "built by production"): 建造 6 from the start, 23 once the engineer
       is out (~s13), 6 again after the kill at 22 s; 帧 grows ~15 a second from ~s13 to s22]
      BENCH 11-15 (round 238, CampSightedAll_mcp_1115_001541 PASS; the bench's seconds ~1.5 behind the timers): 看见 /
        驻军 / 建造 / 帧 s1-s5 37 1 6 0 | s6-s10 37 3 6 0 | s11 37 3 23 5 | s12-s27 39 3 23 20..248 | s31 39 3 6 252.
        So: TYPE_SIGHTED as predicted except &16 -- a list made by OBJECTLIST_ADDOBJECTTYPE never matched (the same
        list PLAYER_HAS_OBJECT_COMPARISON reads, engine_scripts7); NAMED_BUILDING_IS_EMPTY as predicted; BUILT_BY_PLAYER
        as predicted (placed ones count, a state), but the killed engineer still counted until ~s27 (~7 s after the
        kill: while it lies; the simulator's LINGER 0 drops it at once). Simulator: simcond
        (tests/test_simbench.py test_sighted_all_as_the_bench).
    """
    from maps import probe_border
    from modkit.parts import Mission, Script, Test, square, status
    from modkit import benchscript as s8

    TANK, PK, MAN = 'AlliedAntiVehicleVehicleTech1', 'AlliedAntiInfantryInfantry', 'SovietAntiInfantryInfantry'
    HOUSE, BARRACKS, POWER, ENGINEER = 'AM_Apartments_01', 'AlliedBarracks', 'AlliedPowerPlant', 'AlliedEngineer'
    BUTTON = 'Command_ConstructAlliedEngineer'
    O = (1300.0, 4300.0)                            # probe_border's 'stop row'
    WATCH, LONE, NEAR, SCOUT, SCOUT_TO, FAR = ((1000.0, 4500.0), (2200.0, 4100.0), (1150.0, 4500.0), (1600.0, 4500.0),
                                               (850.0, 4500.0), (1000.0, 4850.0))
    HOUSES = {'h1': (2400.0, 2800.0), 'h2': (3000.0, 2800.0), 'h3': (3600.0, 2800.0)}
    YARD = {'barracks': (BARRACKS, (3400.0, 4400.0)), 'power': (POWER, (4200.0, 4400.0))}
    KILL = (2900.0, 4150.0, 3380.0, 4650.0)
    RUN = 30.0


    def _n(part):
        return f'UNIT - CNV Sighted {part.title()}'


    def _put(m, template, x, y, **kw):
        m.put(template, 'stop row', x - O[0], y - O[1], **kw)


    def _rect(x0, y0, x1, y1):
        return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


    def mission():
        m = Mission(name='CampSighted', map=probe_border, units=[], facts={})
        m.spawns |= {TANK, PK, MAN, ENGINEER}
        for role, side, template, (x, y) in (('watch', 'p1', TANK, WATCH), ('lone', 'p1', TANK, LONE),
                                             ('near', 's4', TANK, NEAR), ('scout', 's4', PK, SCOUT),
                                             ('far', 's5', TANK, FAR)):
            _put(m, template, x, y, side=side, angle=0.0 if side == 'p1' else 3.1416, name=_n(role), role=role)
        for role, (x, y) in HOUSES.items():
            _put(m, HOUSE, x, y, side='civ', angle=0.0, name=_n(role), role=role)
        for k in ('2', '3'):
            x, y = HOUSES[f'h{k}']
            _put(m, MAN, x, y - 200.0, side='p1', angle=0.0, name=_n(f'man {k}'), role=f'man {k}')
        for role, (template, (x, y)) in YARD.items():
            _put(m, template, x, y, side='p1', angle=3.1416, name=_n(role), role=role)
        m.waypoint('scout to', 'Test Sighted Scout To', 'stop row', SCOUT_TO[0] - O[0], SCOUT_TO[1] - O[1])
        return m


    def all_(m):
        t = Test()
        p1, s4, s5 = m.player(), m.player('s4'), m.player('s5')
        n = {r: m.role(r).name for r in ('watch', 'lone', 'near', 'scout', 'far', 'h1', 'h2', 'h3', 'man 2', 'man 3',
                                         'barracks', 'power')}
        t.areas['Test Sighted X'] = _rect(*KILL)
        t.scripts.append(Script('Test - Sighted start', [], [('PLAYER_SET_MONEY', p1, 2000)] + [
            ('UNIT_CHANGE_OBJECT_STATUS', n[r], status('NO_ATTACK'), 1)
            for r in ('watch', 'lone', 'near', 'scout', 'far', 'man 2', 'man 3')]))
        s8.at(t, 'list', 1.0, [('OBJECTLIST_ADDOBJECTTYPE', PK.lower(), 'L')])
        s8.at(t, 'in', 2.0, [('NAMED_GARRISON_SPECIFIC_BUILDING_INSTANTLY', n['man 2'], n['h2']),
                             ('NAMED_GARRISON_SPECIFIC_BUILDING_INSTANTLY', n['man 3'], n['h3']),
                             ('NAMED_USE_COMMANDBUTTON_ABILITY', n['barracks'], BUTTON)])
        s8.at(t, 'scout', 5.0, [('MOVE_NAMED_UNIT_TO', n['scout'], m.mark('scout to'))])
        s8.at(t, 'out', 8.0, [('NAMED_EXIT_BUILDING', n['man 2'])])
        s8.at(t, 'kill', 10.0, [('NAMED_KILL', n['h3'])])
        s8.at(t, 'gone', 22.0, [('UNIT_KILL_ALL_IN_AREA', p1, 'Test Sighted X')])
        s8.total(t, 'CNV_Sighted_Sight', '看见', [
            (1, ('TYPE_SIGHTED', n['watch'], TANK, s4)), (2, ('TYPE_SIGHTED', n['watch'], PK, s4)),
            (4, ('TYPE_SIGHTED', n['lone'], TANK, p1)), (8, ('TYPE_SIGHTED', n['watch'], TANK, s5)),
            (16, ('TYPE_SIGHTED', n['watch'], 'L', s4)), (32, ('TYPE_SIGHTED', n['watch'], TANK.lower(), s4))])
        s8.total(t, 'CNV_Sighted_Empty', '驻军', [(w, ('NAMED_BUILDING_IS_EMPTY', n[r])) for w, r in (
            (1, 'h1'), (2, 'h2'), (4, 'h3'), (8, 'barracks'), (16, 'watch'))])
        s8.total(t, 'CNV_Sighted_Built', '建造', [
            (1, ('BUILT_BY_PLAYER', ENGINEER, p1)), (2, ('BUILT_BY_PLAYER', TANK, p1)),
            (4, ('BUILT_BY_PLAYER', BARRACKS, p1)), (8, ('BUILT_BY_PLAYER', ENGINEER, s4)),
            (16, ('BUILT_BY_PLAYER', ENGINEER.lower(), p1))])
        s8.frames(t, 'CNV_Sighted_Frames', '帧', [('BUILT_BY_PLAYER', ENGINEER, p1)])
        t.expect = [('看见', 0, 'ever>=', 1, RUN)]
        s8.watch(t, RUN)
        return t


    MISSION = {'engine_sighted': mission}
    CHECKS = {'engine_sighted': {'all': all_}}
    return dict(MISSION=MISSION, CHECKS=CHECKS)


def engine_sovdeploy():
    """Soviet MCV waypoint command; evidence: work/re/c/c_sovdeploy_report.md.

    Prediction from the SDK ReplaceSelf ability and existing order_unpack:
    two ordered MCVs drive 400 east to separate clear pads and become yards;
    the untouched MCV stays home. Names survive replacement. At 24 seconds
    yard-at-goal / living-name / MCV-at-home masks should be 3/7/4.
    Only ordinary living hosts and clear ground; arrival/unfold timing,
    obstructed pads, damage transfer and repeated orders remain gaps.
    """
    from maps import probe_border
    from modkit.parts import Mission, Test, square
    from modkit import benchscript as s8

    ROLES = ('first', 'second', 'control')
    VARIANTS = {
        'engine_sovdeploy': ('CampSovDeploy', 'SovietMCV', 'SovietConstructionYard', 'Command_UnPackSovietMCV'),
        # X37: SDK ReplaceSelf says Sputnik becomes a SovietOutpost. Same 3/7/4 prediction.
        'engine_sputnik': ('CampSputnik', 'SovietSurveyor', 'SovietOutpost', 'Command_UnPackSovietSurveyor'),
    }


    def mission(mod, unit, replacement):
        m = Mission(name=mod, map=probe_border, units=[], facts={})
        m.spawns.add(replacement)
        for k, role in enumerate(ROLES):
            m.put(unit, 'stop row', 0., -3100.+900.*k,
                  role=role, name='CNV SovDeploy '+role)
            m.waypoint(role, 'Test SovDeploy '+role, 'stop row', 400., -3100.+900.*k)
        return m


    def check(m, unit, replacement, button):
        t = Test()
        for role in ROLES:
            x, y = m.point(role)
            t.areas['Test SovHome '+role] = square(x-400., y, 100.)
            t.areas['Test SovGoal '+role] = square(*m.point(role), 100.)
        s8.at(t, 'deploy', 5., [
            ('NAMED_USE_COMMANDBUTTON_ABILITY_AT_WAYPOINT', m.role(role).name,
             button, m.mark(role)) for role in ROLES[:2]])
        s8.total(t, 'CNV_SD_Yard', '场位', [
            (2**k, ('PLAYER_HAS_COMPARISON_UNIT_TYPE_IN_TRIGGER_AREA', m.player(), 3, 1,
                    replacement, 'Test SovGoal '+role)) for k, role in enumerate(ROLES)])
        s8.total(t, 'CNV_SD_Name', '名字位', [
            (2**k, ('NAMED_NOT_DESTROYED', m.role(role).name)) for k, role in enumerate(ROLES)])
        s8.total(t, 'CNV_SD_Home', '原车位', [
            (2**k, ('PLAYER_HAS_COMPARISON_UNIT_TYPE_IN_TRIGGER_AREA', m.player(), 3, 1,
                    unit, 'Test SovHome '+role)) for k, role in enumerate(ROLES)])
        s8.frames(t, 'CNV_SD_Frame', '逻辑帧', [])
        s8.watch(t, 28., .5)
        return t


    MISSION = {key: (lambda mod=mod, unit=unit, replacement=replacement: mission(mod, unit, replacement))
               for key, (mod, unit, replacement, _) in VARIANTS.items()}
    CHECKS = {key: {'a': lambda m, unit=unit, replacement=replacement, button=button: check(m, unit, replacement, button)}
              for key, (_, unit, replacement, button) in VARIANTS.items()}
    return dict(MISSION=MISSION, CHECKS=CHECKS)


def engine_teamexit():
    """TEAM_EXIT_ALL_BUILDINGS mixed-team building/transport contrast.

    Before bench prediction: at 5s Target's house and Bullfrog passengers exit,
    Other's passengers sharing both containers stay enclosed. An outside Target
    member stays alive. Empty crew at 3s and repeated exit at 9s are harmless.
    Four counters: Target enclosed mask (house=1, frog=2, outside=4), Other
    enclosed mask (house=1, frog=2), alive mask (five men then two hosts), frame.
    MEASURED A: f44..74 3/3/127/frame; f82..287 0/3/127/frame (33 samples).
    Evidence and unmeasured boundaries: work/re/c/c_teamexit_report.md.
    """
    from maps import probe_border
    from modkit.parts import Mission, Script, Test, status
    from modkit import benchscript as s8

    MAN = 'SovietAntiInfantryInfantry'
    ROLES = ('target house', 'target frog', 'target outside', 'other house', 'other frog')


    def mission():
        m = Mission(name='CampTeamExit', map=probe_border, units=[], facts={})
        crews = {c: m.crew(c) for c in ('Target', 'Other', 'Empty')}
        for role, template, dx, side in (
                ('house', 'AM_Apartments_01', 0., 'civ'),
                ('frog', 'SovietAntiAirShip', 1800., 'p1')):
            m.put(template, 'stop row', -300.+dx, -1800., side=side,
                  role=role, name='CNV TeamExit '+role)
        for k, role in enumerate(ROLES):
            crew = crews['Target' if role.startswith('target') else 'Other']
            m.put(MAN, 'stop row', -500.+k*300., -2100., role=role,
                  name='CNV TeamExit '+role, props={'originalOwner': crew})
        return m


    def check(m):
        t = Test()
        t.scripts.append(Script('Test - TeamExit hold', [], [
            ('UNIT_CHANGE_OBJECT_STATUS', m.role(r).name, status('NO_ATTACK'), 1)
            for r in (*ROLES, 'house', 'frog')]))
        s8.at(t, 'load', 1., [
            ('NAMED_GARRISON_SPECIFIC_BUILDING_INSTANTLY', m.role(r).name,
             m.role(r.split()[1]).name) for r in ROLES if not r.endswith('outside')])
        s8.at(t, 'empty exit', 3., [('TEAM_EXIT_ALL_BUILDINGS', m.teams['Empty'])])
        s8.at(t, 'target exit', 5., [('TEAM_EXIT_ALL_BUILDINGS', m.teams['Target'])])
        s8.at(t, 'repeat exit', 9., [('TEAM_EXIT_ALL_BUILDINGS', m.teams['Target'])])
        for prefix, label in (('target', '本队驻'), ('other', '异队驻')):
            roles = [r for r in ROLES if r.startswith(prefix)]
            s8.total(t, 'CNV_TE_'+prefix, label, [
                (2**k, ('UNIT_HAS_OBJECT_STATUS', m.role(r).name, status('ENCLOSED')))
                for k, r in enumerate(roles)])
        s8.total(t, 'CNV_TE_Alive', '存活位', [
            (2**k, ('NAMED_NOT_DESTROYED', m.role(r).name))
            for k, r in enumerate((*ROLES, 'house', 'frog'))])
        s8.frames(t, 'CNV_TE_Frame', '逻辑帧', [])
        s8.watch(t, 16., .5)
        return t


    def mission_player():
        # engine_plexit: j07's PLAYER_EXIT_ALL_BUILDINGS('Player_2'): the same five p1 men, and s4's man in a second house
        m = mission()
        m.name = 'CampPlExit'
        m.put('AM_Apartments_01', 'stop row', 900., -1800., side='civ', role='house2', name='CNV TeamExit house2')
        m.put(MAN, 'stop row', 1000., -2100., side='s4', role='foe', name='CNV TeamExit foe')
        return m


    def check_player(m, side):
        t = Test()
        men = [r for r in ROLES if not r.endswith('outside')]
        t.scripts.append(Script('Test - PlExit hold', [], [
            ('UNIT_CHANGE_OBJECT_STATUS', m.role(r).name, status('NO_ATTACK'), 1) for r in (*ROLES, 'foe', 'frog')]))
        s8.at(t, 'load', 1., [('NAMED_GARRISON_SPECIFIC_BUILDING_INSTANTLY', m.role(r).name, m.role(r.split()[1]).name)
                              for r in men] + [('NAMED_GARRISON_SPECIFIC_BUILDING_INSTANTLY', m.role('foe').name,
                                                m.role('house2').name)])
        s8.at(t, 'empty exit', 3., [('PLAYER_EXIT_ALL_BUILDINGS', m.player('s6'))])
        s8.at(t, 'player exit', 5., [('PLAYER_EXIT_ALL_BUILDINGS', m.player(side))])
        s8.at(t, 'repeat exit', 9., [('PLAYER_EXIT_ALL_BUILDINGS', m.player(side))])
        s8.total(t, 'CNV_PX_Own', '本方驻', [(2**k, ('UNIT_HAS_OBJECT_STATUS', m.role(r).name, status('ENCLOSED')))
                                            for k, r in enumerate(men)])
        s8.total(t, 'CNV_PX_Foe', '敌方驻', [(1, ('UNIT_HAS_OBJECT_STATUS', m.role('foe').name, status('ENCLOSED')))])
        s8.total(t, 'CNV_PX_Alive', '存活位', [(2**k, ('NAMED_NOT_DESTROYED', m.role(r).name))
                                             for k, r in enumerate((*ROLES, 'foe', 'house', 'frog', 'house2'))])
        s8.frames(t, 'CNV_PX_Frame', '逻辑帧', [])
        s8.watch(t, 12., .5)
        return t


    MISSION = {'engine_teamexit': mission, 'engine_plexit': mission_player}
    CHECKS = {'engine_teamexit': {'a': check}, 'engine_plexit': {'a': lambda m: check_player(m, 'p1'), 'b': lambda m: check_player(m, 's4')}}
    return dict(MISSION=MISSION, CHECKS=CHECKS)


def engine_teamgarr():
    """Nearest-building team action; evidence: work/re/c/c_teamgarr_report.md.

    Prediction before bench: Target's two conscripts walk into the nearer neutral
    apartment, Other stays out. Empty crew at 2s and repeated order at 12s do no
    harm. a starts by West, b by East, with identical building insertion order.
    Counters: enclosed mask (Target 1/2, Other 4), owner mask (West 1/East 2),
    alive mask (three men and two apartments 1/2/4/8/16), logical frame.
    Walk/entry transition timing, capacity, contested/full buildings and other
    templates are gaps; this probes ordinary infantry and two empty apartments.
    X6 c/d prediction: only the named conscript enters; west wins in c, east
    in d after west is replaced at the same position by a non-garrison building.
    Read p1 conscript occupancy separately for each building. See work/re/x/x6_namedgarr.md.
    """
    from maps import probe_border
    from modkit.parts import Mission, Script, Test, status
    from modkit import benchscript as s8

    MEN = ('target 1', 'target 2', 'other')
    HOUSES = ('west', 'east')


    def mission():
        m = Mission(name='CampTeamGarr', map=probe_border, units=[], facts={})
        crews = {c: m.crew(c) for c in ('Target', 'Other', 'Empty')}
        for role, x in zip(HOUSES, (1200., 2300.)):
            m.put('AM_Apartments_01', 'stop row', x-1300., 1500.-4300.,
                  side='civ', role=role, name='CNV TeamGarr '+role)
        for k, role in enumerate(MEN):
            m.put('SovietAntiInfantryInfantry', 'stop row', -100.+60.*k, -3100.,
                  role=role, name='CNV TeamGarr '+role,
                  props={'originalOwner': crews['Other' if role == 'other' else 'Target']})
        return m


    def check(m, which):
        if which == 'b':
            for obj in m.objects:
                if obj.name in {m.role(role).name for role in MEN}:
                    obj.x += 1100.
        named = which in 'cd'
        if which == 'd':
            west = m.role('west')
            west.template = 'AlliedPowerPlant'
            next(obj for obj in m.objects if obj.name == west.name).template = west.template
        t = Test()
        t.scripts.append(Script('Test - TeamGarr hold', [], [
            ('UNIT_CHANGE_OBJECT_STATUS', m.role(r).name, status('NO_ATTACK'), 1)
            for r in (*MEN, *HOUSES)]))
        if named:
            s8.at(t, 'enter', 5., [('NAMED_GARRISON_NEAREST_BUILDING', m.role(MEN[0]).name)])
        else:
            for label, secs, crew in (('empty', 2., 'Empty'), ('enter', 5., 'Target'),
                                      ('repeat', 12., 'Target')):
                s8.at(t, label, secs, [('TEAM_GARRISON_NEAREST_BUILDING', m.teams[crew])])
        s8.total(t, 'CNV_TG_In', '进驻位', [
            (2**k, ('UNIT_HAS_OBJECT_STATUS', m.role(r).name, status('ENCLOSED')))
            for k, r in enumerate(MEN)])
        if named:
            s8.total(t, 'CNV_TG_Occ', '楼驻位', [
                (2**k, ('BUILDING_GARRISONNED_BY_OBJECT_TYPE', m.role(r).name,
                        'SovietAntiInfantryInfantry', m.player('p1')))
                for k, r in enumerate(HOUSES)])
        else:
            s8.total(t, 'CNV_TG_Own', '楼归属', [
                (2**k, ('NAMED_OWNED_BY_PLAYER', m.player('p1'), m.role(r).name))
                for k, r in enumerate(HOUSES)])
        s8.total(t, 'CNV_TG_Alive', '存活位', [
            (2**k, ('NAMED_NOT_DESTROYED', m.role(r).name))
            for k, r in enumerate((*MEN, *HOUSES))])
        s8.frames(t, 'CNV_TG_Frame', '逻辑帧', [])
        s8.watch(t, 42. if named else 22., .5)
        return t


    MISSION = {'engine_teamgarr': mission}
    CHECKS = {'engine_teamgarr': {w: (lambda m, w=w: check(m, w)) for w in 'abcd'}}
    return dict(MISSION=MISSION, CHECKS=CHECKS)


def engine_teamhp():
    """TEAM_SET_HEALTH current-member percentage contrast.

    Prediction: at 4s Given Guardian and Conscript become 25 percent; at 8s
    both become 75 percent. Same-player other crew and another player's
    Guardian stay 100 percent. Variant b reverses 75/25. Actual named HP
    counters, controls packed as other + 1000*enemy, and logical frame.
    Future/dead/absent members, AI team instances, out-of-range values and
    exact dispatch phase remain gaps. Evidence: work/re/c/c_teamhp_report.md.
    MEASURED: a f44..59=100/100, f68..120=25/25, f128..241=75/75;
    b f45..59=100/100, f66..120=75/75, f127..241=25/25.
    All 54 displayed samples have control HP code 100100.
    """
    from maps import probe_border
    from modkit.parts import Mission, Script, Test
    from modkit import benchscript as s8

    ROLES = ('first', 'second', 'other', 'enemy')


    def mission():
        m = Mission(name='CampTeamHP', map=probe_border, units=[], facts={})
        for k, role in enumerate(ROLES):
            side = 's4' if role == 'enemy' else 'p1'
            crew = 'Given' if k < 2 else 'Other'+role
            template = 'SovietAntiInfantryInfantry' if k == 1 else 'AlliedAntiVehicleVehicleTech1'
            m.put(template, 'stop row', 0., -1800.+k*500., side=side,
                  name='CNV TeamHP '+role, role=role,
                  props={'originalOwner': m.crew(crew, side=side)})
        return m


    def check(m, which):
        t = Test()
        t.scripts.append(Script('Test TeamHP hold', [], [
            ('UNIT_CHANGE_OBJECT_STATUS', m.role(r).name, 'NO_ATTACK', 1) for r in ROLES]))
        values = (25., 75.) if which == 'a' else (75., 25.)
        for secs, value in zip((4., 8.), values):
            s8.at(t, 'teamhp '+str(secs), secs, [('TEAM_SET_HEALTH', m.teams['Given'], value)])
        for role, label in zip(ROLES[:2], ('甲血量', '乙血量')):
            c = 'CNV_TH_'+role
            t.counters.append((c, label))
            t.scripts.append(Script('Test HP '+role, [], [
                ('SET_UNIT_HEALTH_PERCENTAGE_TO_COUNTER', m.role(role).name, c)], once=False))
        c, tmp = 'CNV_TH_Control', 'CNV_TH_Enemy'
        t.counters.append((c, '对照血量码'))
        t.scripts.append(Script('Test HP controls', [], [
            ('SET_UNIT_HEALTH_PERCENTAGE_TO_COUNTER', m.role('other').name, c),
            ('SET_UNIT_HEALTH_PERCENTAGE_TO_COUNTER', m.role('enemy').name, tmp),
            ('COUNTER_MATH_VALUE', tmp, 2, 1000),
            ('COUNTER_MATH_COUNTER', c, 0, tmp)], once=False))
        s8.frames(t, 'CNV_TH_Frame', '逻辑帧', [])
        t.expect = [('甲血量', 0., 'ever==', 100, 3.),
                    ('乙血量', 0., 'ever==', 100, 3.),
                    ('甲血量', 6., 'ever==', int(values[0]), 8.),
                    ('乙血量', 6., 'ever==', int(values[0]), 8.),
                    ('甲血量', 10., '==', int(values[1])),
                    ('乙血量', 10., '==', int(values[1])),
                    ('对照血量码', 0., '==', 100100)]
        s8.watch(t, 13., .5)
        return t


    DMG = (('house', 'AM_RowHouse01'), ('tank', 'AlliedAntiVehicleVehicleTech1'), ('man', 'SovietAntiInfantryInfantry'))


    def mission_dmg():
        # engine_teamdmg: j09's DAMAGE_MEMBERS_OF_TEAM (a civilian building team, 1800) on a house, a Guardian and a
        # conscript of one team; the same house and Guardian off the team are the controls
        m = Mission(name='CampTeamDmg', map=probe_border, units=[], facts={})
        for k, (role, template) in enumerate(DMG + (('ctl house', DMG[0][1]), ('ctl tank', DMG[1][1]))):
            crew = 'Given' if k < 3 else 'Other'
            m.put(template, 'stop row', -600.+(k % 3)*600., -2100.+(k // 3)*600., name='CNV TeamDmg '+role, role=role,
                  props={'originalOwner': m.crew(crew)})
        return m


    def check_dmg(m):
        t = Test()
        roles = [r for r, _ in DMG] + ['ctl house', 'ctl tank']
        t.scripts.append(Script('Test TeamDmg hold', [], [
            ('UNIT_CHANGE_OBJECT_STATUS', m.role(r).name, 'NO_ATTACK', 1) for r in roles]))
        s8.at(t, 'teamdmg 4', 4., [('DAMAGE_MEMBERS_OF_TEAM', m.teams['Given'], 50.)])
        s8.at(t, 'teamdmg 8', 8., [('DAMAGE_MEMBERS_OF_TEAM', m.teams['Given'], 1800.)])
        tmp = 'CNV_TD_Tmp'      # four lines fit: house + 1000 tank, man, control house + 1000 control tank, frame
        for (low, high), c, label in (((0, 1), 'CNV_TD_HT', '屋坦血量码'), ((2, None), 'CNV_TD_Man', '兵血量'),
                                      ((3, 4), 'CNV_TD_Ctl', '对照血量码')):
            t.counters.append((c, label))
            acts = [('SET_COUNTER', c, 0), ('SET_COUNTER', tmp, 0),     # a dead one's reading: 0 (not its last)
                    ('SET_UNIT_HEALTH_PERCENTAGE_TO_COUNTER', m.role(roles[low]).name, c)]
            if high is not None:
                acts += [('SET_UNIT_HEALTH_PERCENTAGE_TO_COUNTER', m.role(roles[high]).name, tmp),
                         ('COUNTER_MATH_VALUE', tmp, 2, 1000), ('COUNTER_MATH_COUNTER', c, 0, tmp)]
            t.scripts.append(Script('Test HP '+c, [], acts, once=False))
        s8.frames(t, 'CNV_TD_Frame', '逻辑帧', [])
        s8.watch(t, 12., .5)
        return t


    MISSION = {'engine_teamhp': mission, 'engine_teamdmg': mission_dmg}
    CHECKS = {'engine_teamhp': {w: (lambda m, w=w: check(m, w)) for w in 'ab'}, 'engine_teamdmg': {'a': check_dmg}}
    return dict(MISSION=MISSION, CHECKS=CHECKS)


def engine_teamup():
    """TEAM_UPGRADE on two living members, same-owner and other-owner negatives.

    Retail j05 uses map-local upgrade_j05_easy/med; their consumers are not
    published by the SDK. This dispatch slice uses the retail OBJECT upgrade
    Upgrade_Veterancy_HEROIC with its real Guardian status-bit consumer instead.
    Predict at 10 s: both Given members have WEAPON_UPGRADED_02 (mask 3),
    same-owner Other and enemy Other have none (mask 0), player holds >=2
    but not >=3 upgraded units (query mask 3). At 16 s remove one member's
    upgrade: masks 2/0/1. Re-grant the team at 22 s: masks 3/0/3.
    Fourth counter is logic frame. Evidence: work/re/c/c_teamup_report.md.
    MEASURED A: f150 0/0/0/150; f157 3/0/3/157; f248 2/0/1/248;
    f323 2/0/1/323; f332 3/0/3/332; f453 3/0/3/453.
    Map-local j05 effects, future members, dead/absent teams remain gaps.
    X28 check 'has' reads UNIT_HAS_UPGRADE instead of the status bit.
    Predict the same masks from grant, removal and re-grant.
    """
    from maps import probe_border
    from modkit.parts import Mission, Script, Test, status
    from modkit import benchscript as s8

    UPGRADE = 'Upgrade_Veterancy_HEROIC'
    ROLES = ('first', 'second', 'other', 'enemy')


    def mission():
        m = Mission(name='CampTeamUp', map=probe_border, units=[], facts={})
        for k, role in enumerate(ROLES):
            side = 's4' if role == 'enemy' else 'p1'
            crew = 'Given' if k < 2 else 'Other'+role
            m.put('AlliedAntiVehicleVehicleTech1', 'stop row', 0., -1800.+k*400.,
                  side=side, name='CNV TeamUp '+role, role=role,
                  props={'originalOwner': m.crew(crew, side=side)})
        return m


    def check(m, has=False):
        t = Test()
        t.scripts.append(Script('Test TeamUp hold', [], [
            ('UNIT_CHANGE_OBJECT_STATUS', m.role(r).name, 'NO_ATTACK', 1) for r in ROLES]))
        s8.at(t, 'teamup grant', 10., [('TEAM_UPGRADE', m.teams['Given'], UPGRADE)])
        s8.at(t, 'teamup remove', 16., [('NAMED_REMOVE_UPGRADE', UPGRADE, m.role('first').name)])
        s8.at(t, 'teamup again', 22., [('TEAM_UPGRADE', m.teams['Given'], UPGRADE)])
        cond, arg = ('UNIT_HAS_UPGRADE', UPGRADE) if has else (
            'UNIT_HAS_OBJECT_STATUS', status('WEAPON_UPGRADED_02'))
        for key, label, roles in [('Given', '本队位', ROLES[:2]), ('Other', '异队位', ROLES[2:])]:
            s8.total(t, 'CNV_TeamUp_'+key, label, [
                (2**k, (cond, m.role(r).name, arg))
                for k, r in enumerate(roles)])
        s8.total(t, 'CNV_TeamUp_Query', '升级查询', [
            (2**k, ('PLAYER_HAS_NUM_UNITS_WITH_UPGRADE', m.player(), n, UPGRADE))
            for k, n in enumerate((1, 2, 3))])
        s8.frames(t, 'CNV_TeamUp_Clock', '逻辑帧', [])
        s8.watch(t, 28., .5)
        return t


    MISSION = {'engine_teamup': mission}
    CHECKS = {'engine_teamup': {'a': check, 'has': lambda m: check(m, has=True)}}
    return dict(MISSION=MISSION, CHECKS=CHECKS)


def engine_unitban():
    """C line: PLAYER_ENABLE_UNIT_CONSTRUCTION, native engineer production.

    Two fully powered Allied barracks, p1 disabled then enabled, s5 the normal control.
    A presses both native engineer buttons at 2 s, enables p1 at 10 s, presses again
    at 14 s. Prediction: disabled p1 spends nothing until enabled; s5 pays 500 and
    produces an engineer. The pre-run question was whether a scripted press queues
    or bypasses the gate. Counters are p1 money, s5 money, engineer threshold code,
    and script logic frame. The count encodes >=1 as 1 and >=2 as 2 (two units = 3),
    with s5 multiplied by ten.
    B presses once at 2 s, disables p1 at 6 s and enables it at 12 s: predict a
    partly paid queue freezes without refund and resumes, while s5 finishes normally.
    Scope and evidence: work/re/c/c_unitban_report.md.
    BENCH 11-16: A f150 2000/1603/0, f198 1843/1500/10, f484 1000/1000/33;
    B f101 1800/1766/0, f180 1800/1503/0, f195 1753/1500/10, f285 1500/1500/11.
    The gate holds queued jobs and retains partial payments. A f322 1466/1129/11:
    the second job starts when the first engineer leaves the door, not at full.
    """
    from maps import probe_border
    from modkit.parts import Mission, Script, Test
    from modkit import benchscript as s8

    ENGINEER = 'AlliedEngineer'
    BUTTON = 'Command_ConstructAlliedEngineer'


    def mission():
        m = Mission(name='CampUnitBan', map=probe_border, units=[], facts={})
        m.spawns.add(ENGINEER)
        for side, dx in (('p1', 0.), ('s5', 1800.)):
            for template, role, dy in (('AlliedConstructionYard', 'yard', -800.),
                                       ('AlliedPowerPlant', 'power', -650.),
                                       ('AlliedBarracks', 'barracks', -500.)):
                m.put(template, 'stop row', dx, dy, side=side, angle=3.1416,
                      name=f'CNV UnitBan {side} {role}', role=f'{role} {side}')
        return m


    def check(m, which):
        t = Test()
        t.scripts.append(Script('Test - unitban setup', [], [
            ('MAP_REVEAL_ALL_PERM', m.player('p1')),
            ('PLAYER_SET_MONEY', m.player('p1'), 2000),
            ('PLAYER_SET_MONEY', m.player('s5'), 2000)] + (
            [('PLAYER_DISABLE_UNIT_CONSTRUCTION', m.player('p1'))] if which == 'a' else [])))
        for side, label in (('p1', '甲资金'), ('s5', '乙资金')):
            counter = f'CNV_UnitBan_{side}'
            t.counters.append((counter, label))
            t.scripts.append(Script(f'Test - unitban money {side}', [], [
                ('SET_PLAYER_MONEY_TO_COUNTER', m.player(side), counter)], once=False))
        s8.total(t, 'CNV_UnitBan_Made', '工程师', [
            (w*n, ('PLAYER_HAS_OBJECT_COMPARISON', m.player(side), 3, n, ENGINEER))
            for side, w in (('p1', 1), ('s5', 10)) for n in (1, 2)])
        s8.frames(t, 'CNV_UnitBan_Clock', '逻辑帧', [])
        for secs in ((2., 14.) if which == 'a' else (2.,)):
            s8.at(t, f'unitban press {secs}', secs, [
                ('NAMED_USE_COMMANDBUTTON_ABILITY', f'CNV UnitBan {side} barracks', BUTTON)
                for side in ('p1', 's5')])
        if which == 'b':
            s8.at(t, 'unitban disable', 6., [
                ('PLAYER_DISABLE_UNIT_CONSTRUCTION', m.player('p1'))])
        s8.at(t, 'unitban enable', 10. if which == 'a' else 12., [
            ('PLAYER_ENABLE_UNIT_CONSTRUCTION', m.player('p1'))])
        t.bench = [('bench_watch', dict(seconds=32., every=1., sheet=False, lines=4))]
        return t


    def a(m):
        return check(m, 'a')


    def b(m):
        return check(m, 'b')


    MISSION = {'engine_unitban': mission}
    CHECKS = {'engine_unitban': {'a': a, 'b': b}}
    return dict(MISSION=MISSION, CHECKS=CHECKS)


def engine_wayatk():
    """Engine probe for the ATTACK versions of the waypoint paths (Sim.order_follow attacking=True: an attack-move each
    leg): mission missions/waypath_bench.py engine_wayatk -- the player's Guardian tanks (weapon 150, vision 200; both
    tanks' bounding circle 23.3: the weapon reaches 196.6 centre to centre, an idle one goes after an enemy within 223.3,
    benches/weapon/firing/checks.py#engine_acquire) in the west field, the L of waypoints A (+150, -150) -> B (+450, -150) -> C (+450, +150).
    Each check writes its own waypoints on A, B, C labelled 'CNVRoad' (checks/engine_waypath.py's _road) and makes, in
    the first frame, an enemy Guardian (s1, NO_ATTACK: it never fires back) at F, d beside the middle of the A -> B leg
    (+300, -150 - d); the orders at 2 s.

    Counters: 段k = the last of tank k's boxes (40 half-side; team 100) it was in: 1 A, 2 B, 3 C; 敌血 = the enemy's
    health (percent); 近敌 = 1 while tank 1 (team: tank 2) is within 100 of F (it turned aside to it).

      atk    NAMED_ATTACK_FOLLOW_WAYPOINTS tank 1 'CNVRoad', F 150 off the leg (within the weapon's reach from the path).
      plain  NAMED_FOLLOW_WAYPOINTS the same: does a plain path walker fire on the way, stop, or pass it by?
      atk2   NAMED_ATTACK_FOLLOW_WAYPOINTS, F 220 off (beyond the weapon from the path, within an idle unit's acquire).
      team   TEAM_ATTACK_MOVE_FOLLOW_WAYPOINTS W23 (tanks 2, 3; asTeam 1), F 150 off (tank 2 runs 75 from it).
      amove  ATTACK_MOVE_TEAM_TO W1 (tank 1) to B, F 150 off: the one-leg attack-move, beside atk.

    Simulator 11-10 (round 145, work/logs/a145_wayatk_sim.log): atk / amove 段1 1 s4, 敌血 from s6 6.25 %/s, 0 s21, B
    s24 (atk C s28); plain B s8, C s12 (81 at the end); atk2 passes by (B s8, C s12, 敌血 100); team tank 3 on to B s9 /
    C s12 while tank 2 fights, tank 2 B s27.
    Simulator round 146 (work/logs/a146_wayatk_sim.log; sim.Sim.attack_chase): atk2 敌血 from s7, 0 s23, B s25, C s29,
    近敌 0; team 敌血 from s6, both firing from s8 (12 %/s), 0 s15, B s18 / s18, C s21 / s22 (the fire model's 3 s, as atk).

    读数 (bench 2026-11-10; 敌血 stays at a dead unit's last value: SET_UNIT_HEALTH_PERCENTAGE_TO_COUNTER of the dead)
      atk    段1 s3 1; 敌血 86 s4, a shot every 2 s (13.9 %): 72 58 45 31 17, 3 at s16 (the 8th kills ~s18); B s21, C s25.
             It stops to fight (stays in A's box) and goes on once its target is dead.
      amove  the same, second by second (B s21).
      plain  段1 s3 1, s7 2, s10 3; 敌血 86 s4, 73 s6: fires on the way, does not stop.
      atk2   F 220 off (beyond the weapon from the path): it goes for it all the same -- 敌血 86 s6 (2 s after atk's), 13
             a shot to 8 at s18; B s22, C s26; 近敌 0 (a step aside, not within 100). Generals AIAttackFollowWaypointPathState
             ::update (and AIAttackMoveToState) takes getNextMoodTarget every idle frame: the mood scan, an idle unit's
             reach (VisionRange + the target's radius, engine_acquire: 223.3 here). The simulator's attack-move only takes
             what its weapon reached from where it was until round 146 (now its own chase: sim.Sim.attack_chase).
      team   敌血 86 s4, 73 s6, 59 s7, 32 s8 (both firing), 5 at s11 (dead ~s12); 段2 1 s2, 段3 1 s4; then B 段3 s14 /
             段2 s15, C s18 / s19: the team waits while one fights (tank 3 at A did not move the team on). Read (round
             146): Generals moves the team's waypoint on when any member's move ends (AIFollowWaypointPathState::update,
             Team::setCurrentWaypoint) -- no hold for a fighter -- so tank 3 was fighting too: its A spot is 270 from F,
             beyond any scan, so it took the team's target (getNextMoodTarget returns Team::getTeamTargetObject, the first
             member's victim, at any distance) and walked up (first hit s7). WRONG (round 148, cut): no place is kept on
             the attack version, tank 3 walked to A itself, 212 from F, within its own scan.
      far    (engine_wayatk2, round 147: tank 3 starts at +450) bench 11-10 CampWayAtk2Far_mcp_1110_173620 (a slow run:
             the popup at 37 s): 段2 1 s6; 敌血 86 s11, 72 s15 (tank 2 alone, ~4 s a hit); 段3 1 s17; 58 s19, 45 s20,
             31 s26, 18 s27, 5 s31 (two shooters from tank 3's arrival); B 段3 s38 / 段2 s40, C s49 / s51 -- the team
             held until the kill. Simulator (work/logs/a147_far_sim.log): tank 3 at A s9, both firing s11, dead s17.
             No answer on the common target by itself: tank 3 entered A's 100 box, ~212 from F, within its own scan.
      cut    (engine_wayatk3, round 148: the team's own road P (+350, +150) -> Q (+350, +500), F at A) bench 11-10
             CampWayAtk3Cut_mcp_1110_183430: 敌血 86 s3, 73 s5, 60 s7, 47 s8, 34 s11, 21 s13, 8 s14 (tank 2 alone, a shot
             every ~2 s); 近3 0 throughout; 段3 1 s6, 2 s11 (tank 3 on while tank 2 fought); 段2 1 s20, 2 s25. So the
             team shares NO target (round 146's Team::getTeamTargetObject reading refuted: in team and far tank 3 found F
             by its own scan at A) and keeps NO places (both within 60 of P, standing 300 apart) nor one waypoint: each
             member walks its own (sim.py TEAM_FOLLOWS: the attack version not as_team). First try (CampWayAtk3Cut_mcp_
             1110_183020, P (+350, 0), Q (+350, +300): both 427 from the team's middle) both went straight to Q, F never
             seen -- the join is the waypoint nearest the team's middle, a tie the game broke the other way.
             Simulator (work/logs/a148_sim.log): hit s4, 近3 0, 段3 1 s7 / 2 s13, dead s20, 段2 1 s24 / 2 s28 (the
             fire model's GAP as atk's).
    Tested (tests/test_simbench.py test_wayatk_*): plain, atk, amove, atk2, team, cut.
    """
    from modkit.parts import Script, Test, counted, square
    from checks.engine_waypath import PATH, _at, _road

    FOE, FOE_TEMPLATE = 'UNIT - CNV Wayatk Foe', 'AlliedAntiVehicleVehicleTech1'
    RUN = 50.0
    LEG_MIDDLE = (300.0, -150.0)            # offsets from 'west field': the A -> B leg's middle


    def _legs(t, m, tanks, half=40.0):
        for k in tanks:
            name, counter = m.role(f'tank {k}').name, f'CNV_Wayatk_Leg{k}'
            t.counters.append((counter, f'段{k}'))
            for i, p in enumerate(PATH, 1):
                area = f'Test Wayatk Box {p}'
                t.areas[area] = square(*m.point(p), half)
                t.scripts.append(Script(f'Test - {counter} {p}', [('NAMED_INSIDE_AREA', name, area)],
                                        [('SET_COUNTER', counter, i)], once=False))


    def _foe(t, m, d, near):
        """The enemy at F (d beside the A -> B leg's middle), NO_ATTACK, made in the first frame; 敌血 and 近敌."""
        ax, ay = m.point('A')                           # A is (+150, -150) from the field: F from A
        fx, fy = ax + (LEG_MIDDLE[0] - 150.0), ay - d
        t.waypoints['Test Wayatk F'] = (fx, fy)
        t.areas['Test Wayatk Near'] = square(fx, fy, 100.0)
        t.scripts.append(Script('Test - foe', [], [('CREATE_NAMED_ON_TEAM_AT_WAYPOINT', FOE, FOE_TEMPLATE, m.team('s1'),
                                                    'Test Wayatk F'),
                                                   ('UNIT_CHANGE_OBJECT_STATUS', FOE, 'NO_ATTACK', 1)]))
        counted('CNV_Wayatk_Hp', '敌血', t, health=FOE)
        counted('CNV_Wayatk_Near', '近敌', t, named=m.role(f'tank {near}').name, area='Test Wayatk Near')


    def _probe(m, d, actions, tanks=(1,), half=40.0):
        t = Test()
        t.scripts.append(Script('Test - reveal', [], [('MAP_REVEAL_ALL_PERM', m.player('p1'))]))
        _road(t, m, 'CNVRoad')
        _foe(t, m, d, tanks[0])
        _at(t, 'go', 2.0, actions)
        _legs(t, m, tanks, half)
        t.bench = [('bench_watch', dict(seconds=RUN, every=1.0, sheet=False, lines=len(t.counters)))]
        return t


    def atk(m):
        return _probe(m, 150.0, [('NAMED_ATTACK_FOLLOW_WAYPOINTS', m.role('tank 1').name, 'CNVRoad')])


    def plain(m):
        return _probe(m, 150.0, [('NAMED_FOLLOW_WAYPOINTS', m.role('tank 1').name, 'CNVRoad')])


    def atk2(m):
        return _probe(m, 220.0, [('NAMED_ATTACK_FOLLOW_WAYPOINTS', m.role('tank 1').name, 'CNVRoad')])


    def team(m):
        return _probe(m, 150.0, [('TEAM_ATTACK_MOVE_FOLLOW_WAYPOINTS', m.crew('W23'), 'CNVRoad', 1, 0)], (2, 3), 100.0)


    def amove(m):
        return _probe(m, 150.0, m.order('attack_move', [m.role('tank 1').name], m.mark('B'), crew='W1'))


    def far(m):
        """team on engine_wayatk2 (tank 3 starts at +450, 300 further from F than in team): is the team's common target
        taken at any distance (Team::getTeamTargetObject), or did team's tank 3 find F by some reach of its own?"""
        return team(m)


    def cut(m):
        """engine_wayatk3 (tank 1 parked at +600, tank 2 at 0, tank 3 at +300; the team's middle (-50, +150)): the team
        W23 attack-walks its own road P (+350, +150) -> Q (+350, +500) (P the nearest to the middle, 400 to Q's 566:
        the first try had P, Q both 427 off and the game joined at Q). F at A (+150, -150): tank 2's leg passes 150 off
        it (each member keeping its place from the middle) or 211 (all to P) -- within its scan 223.3 either way, its
        start 250 off; tank 3's legs never come within 351 of F, either way. 近3 = tank 3 within 190 of F (square): only
        if it takes the team's target (Team::getTeamTargetObject) -- its own scan never reaches F."""
        t = Test()
        t.scripts.append(Script('Test - reveal', [], [('MAP_REVEAL_ALL_PERM', m.player('p1'))]))
        ax, ay = m.point('A')                           # A is (+150, -150) from the field
        road = {'P': (ax + 200.0, ay + 300.0), 'Q': (ax + 200.0, ay + 650.0)}
        for k, xy in road.items():
            t.waypoints[f'Test Wayatk {k}'] = xy
        t.path('CNVCut', *[f'Test Wayatk {k}' for k in road])
        fx, fy = ax, ay
        t.waypoints['Test Wayatk F'] = (fx, fy)
        t.areas['Test Wayatk Near'] = square(fx, fy, 190.0)
        t.scripts.append(Script('Test - foe', [], [('CREATE_NAMED_ON_TEAM_AT_WAYPOINT', FOE, FOE_TEMPLATE, m.team('s1'),
                                                    'Test Wayatk F'),
                                                   ('UNIT_CHANGE_OBJECT_STATUS', FOE, 'NO_ATTACK', 1)]))
        counted('CNV_Wayatk_Hp', '敌血', t, health=FOE)
        counted('CNV_Wayatk_Near3', '近3', t, named=m.role('tank 3').name, area='Test Wayatk Near')
        _at(t, 'go', 2.0, [('TEAM_ATTACK_MOVE_FOLLOW_WAYPOINTS', m.crew('W23'), 'CNVCut', 1, 0)])
        for k in (2, 3):
            name, counter = m.role(f'tank {k}').name, f'CNV_Wayatk_Leg{k}'
            t.counters.append((counter, f'段{k}'))
            for i, (p, xy) in enumerate(road.items(), 1):
                area = f'Test Wayatk Box {p}'
                t.areas[area] = square(*xy, 60.0)
                t.scripts.append(Script(f'Test - {counter} {p}', [('NAMED_INSIDE_AREA', name, area)],
                                        [('SET_COUNTER', counter, i)], once=False))
        t.bench = [('bench_watch', dict(seconds=RUN, every=1.0, sheet=False, lines=len(t.counters)))]
        return t


    CHECKS = {'engine_wayatk': {'atk': atk, 'plain': plain, 'atk2': atk2, 'team': team, 'amove': amove},
              'engine_wayatk2': {'far': far}, 'engine_wayatk3': {'cut': cut}}
    return dict(CHECKS=CHECKS)


def engine_no_ai_attack():
    """Compare the status on strategic targets, idle acquisition and explicit orders.

    The model predicts only the idle control hunter hits, and both ordered hunters hit.
    The labeled damage bits are flagged = 1 and control = 2 in each pair.
    The two human right clicks are bench inputs and are observed separately.
    """
    from benches.ai.targets.scenes import aitargetpick_bench
    from modkit.benchscript import at, total
    from modkit.parts import Script, Test, status

    base = aitargetpick_bench()['shared']
    tank = base.TANK
    bit = status('NO_ATTACK_FROM_AI')

    def mission():
        m = base.mission('CampNoAIAttack', [('XPowerTarget', None)], (4, 0, 0, 0))
        m.ext, m.ext_logs = True, ('target',)
        asset, xml, ref = m.assets[0]
        heuristic = ('<AITargetingHeuristic id="XPowerTarget" HeuristicType="EnemyStructure" '
                     'SortType="Distance" VitalKindOf="FS_POWER"/>')
        m.assets[0] = asset, xml.replace('<AIStrategicStateDefinition ', heuristic + '\n  <AIStrategicStateDefinition ', 1), ref
        m.put('AlliedPowerPlant', 'east gate', -450, 0, name='X AI Control Plant', role='control plant')
        for lane, (dx, dy) in {'idle': (-650, 0), 'order': (-650, 750), 'human': (0, -625)}.items():
            for i, suffix in enumerate(('flag', 'control')):
                player, enemy = ('p1', 's4') if lane == 'human' else ('s4', 'p1')
                x, y = dx + 500 * i, dy
                m.put(tank, 'base yard', x, y, side=player, name=f'X {lane} gun {suffix}', role=f'{lane} gun {suffix}')
                m.put(tank, 'base yard', x + 170, y, side=enemy, name=f'X {lane} mark {suffix}', role=f'{lane} mark {suffix}')
        return m

    def check(m):
        t = Test()

        def name(role):
            return m.role(role).name

        lanes = ('idle', 'order', 'human')
        marked = ['plant', *(f'{lane} mark flag' for lane in lanes)]
        t.scripts.append(Script('Test - X no AI setup', [], [
            *(('UNIT_CHANGE_OBJECT_STATUS', name(role), bit, 1) for role in marked),
            *(('UNIT_SET_STANCE', name(f'{lane} mark {suffix}'), 3)
              for lane in lanes for suffix in ('flag', 'control')),
            *(('UNIT_SET_STANCE', name(f'{lane} gun {suffix}'), 3)
              for lane in ('order', 'human') for suffix in ('flag', 'control'))]))
        at(t, 'X explicit attacks', 4, [('NAMED_ATTACK_NAMED', name(f'order gun {suffix}'), name(f'order mark {suffix}'))
                                       for suffix in ('flag', 'control')])
        total(t, 'XStatus', '状态', [
            *((2 ** i, ('UNIT_HAS_OBJECT_STATUS', name(role), bit)) for i, role in enumerate(marked)),
            (16, ('UNIT_HEALTH', name('plant'), 0, 100)),
            (32, ('UNIT_HEALTH', name('control plant'), 0, 100))])
        for label, lane in zip(('自动', '指令', '点击'), lanes):
            total(t, 'XHits' + lane, label, [(2 ** i, ('UNIT_HEALTH', name(f'{lane} mark {suffix}'), 0, 100))
                                             for i, suffix in enumerate(('flag', 'control'))])
        watch = dict(every=1, sheet=False, lines=len(t.counters))
        gun = m.find(name('human gun flag'))
        x, y = gun.x + 335, gun.y
        t.waypoints['X Human Camera'] = (x, y)
        t.scripts.append(Script('Test - X human camera', [], [('MOVE_CAMERA_TO', 'X Human Camera', 0.1, 0.0, 0.0, 0.0)]))
        t.bench = [('bench_watch', dict(seconds=5, **watch)), ('bench_view', dict(x=x, y=y, look=True))]
        # The sloped lane puts ground-projected clicks outside the tanks' hulls.
        # Use the hull centers in the scripted view at the bench's 1280x720 resolution.
        for gun_x, target_x in ((166, 405), (875, 1118)):
            t.bench.extend([('bench_click', dict(x=gun_x, y=352, world=False, look=True)),
                            ('bench_click', dict(x=target_x, y=352, world=False, right=True, look=True))])
        t.bench.append(('bench_watch', dict(seconds=35, **watch)))
        t.expect = [('状态', 1, '==', 15, 5), ('自动', 2, '==', 2, 10),
                    ('指令', 5, 'ever==', 3, 12),
                    ('点击', 0, 'ever==', 1), ('点击', 0, 'ever==', 2)]
        return t

    build = 'engine_no_ai_attack'
    return dict(MISSION={build: mission}, CHECKS={build: {'a': check}})


def engine_engsprint():
    """X29: press the native Engineer sprint button on one of two walking engineers.

    SDK: base speed 40, sprint 150% for 10 s. From the move at s2 and press at
    s4, predict crossing the 280-unit marker near s7.3 vs s9, and the 740-unit
    marker near s15.5 vs s20.5 if both walk uninterrupted. First-entry logic
    frames are latched. MEASURED a: 112/308/137/309. The near lead disappears.
    The exit check puts markers on either side of the estimated expiry
    position: expect a lead at the first, then about BusyDurationOnExit
    (5 s) added before reaching the second. MEASURED e: 187/293/249/294.
    """
    from modkit import benchscript as s8
    from maps import probe_border
    from modkit.parts import Mission, Script, Test, square

    button = 'Command_JapanEngineerSprint'
    lanes = ('sprint', 'control')

    def mission():
        m = Mission(name='CampEngSprint', map=probe_border, units=[], facts={})
        for lane, site in zip(lanes, ('stop row', 'guard row')):
            m.put('JapanEngineer', site, -650, 0, name=f'X Engineer {lane}', role=lane)
        return m

    def check(m, distances=(300, 760)):
        t = Test()
        t.scripts.append(Script('Test - sprint clock', [], [('INCREMENT_COUNTER', 1, 'XSprintClock')], once=False))
        moves = []
        for lane, labels in zip(lanes, (('冲刺近', '冲刺远'), ('对照近', '对照远'))):
            unit = m.role(lane).name
            start = m.find(unit)
            goal = f'X Sprint Goal {lane}'
            t.waypoints[goal] = (start.x + 960, start.y)
            moves.append(('MOVE_NAMED_UNIT_TO', unit, goal))
            for distance, label in zip(distances, labels):
                marker = f'XSprint{lane}{distance}'
                t.areas[marker] = square(start.x + distance, start.y, 20)
                t.counters.append((marker, label))
                t.scripts.append(Script(f'Test - {marker}', [('NAMED_INSIDE_AREA', unit, marker)],
                                        [('SET_COUNTER_TO_COUNTER', marker, 'XSprintClock')]))
                t.expect.append((label, 0, 'ever>=', 1))
        s8.at(t, 'sprint move', 2., moves)
        s8.at(t, 'sprint press', 4., [('NAMED_USE_COMMANDBUTTON_ABILITY', m.role('sprint').name, button)])
        s8.watch(t, 32.)
        return t

    build = 'engine_engsprint'
    return dict(MISSION={build: mission}, CHECKS={build: {'a': check, 'e': lambda m: check(m, (600, 720))}})


def engine_spybutton():
    """X30: a named disguise press, an idle control and an explicit attack.

    The native spy power starts an attack and its weapon delivers the disguise.
    Predict all six alive and no disguise before the press. Afterwards the
    button and attack lanes should disguise while the hold-fire control stays bare.
    """
    from modkit import benchscript as s8
    from maps import probe_border
    from modkit.parts import Mission, Test, status

    lanes = ('button', 'control', 'attack')

    def mission():
        m = Mission(name='CampSpyButton', map=probe_border, units=[], facts={})
        for lane, x in zip(lanes, (-550, 50, 650)):
            m.put('AlliedInfiltrationInfantry', 'stop row', x, 0, name=f'X Spy {lane}', angle=0.)
            m.put('SovietAntiInfantryInfantry', 'stop row', x + 130, 0, side='s4',
                  name=f'X Spy Target {lane}', angle=3.1416)
        return m

    def check(m):
        t = Test()
        spies = [f'X Spy {lane}' for lane in lanes]
        targets = [f'X Spy Target {lane}' for lane in lanes]
        s8.at(t, 'spy hold', 0.1, [('MAP_REVEAL_ALL_PERM', m.player('p1'))] +
              [('UNIT_SET_STANCE', spy, 3) for spy in spies] +
              [('UNIT_CHANGE_OBJECT_STATUS', target, status('NO_ATTACK'), 1) for target in targets])
        s8.at(t, 'spy order', 4., [
            ('NAMED_USE_COMMANDBUTTON_ABILITY_ON_NAMED', spies[0], 'Command_ActivateDisguiseSpecialPower', targets[0]),
            ('NAMED_ATTACK_NAMED', spies[2], targets[2]),
        ])
        s8.total(t, 'XSpyAlive', '存活', [(1 << k, ('NAMED_NOT_DESTROYED', unit))
                                          for k, unit in enumerate(spies + targets)])
        s8.total(t, 'XSpyDisguise', '伪装', [(1 << k, ('UNIT_HAS_MODELCONDITION', spy, 'DISGUISED'))
                                            for k, spy in enumerate(spies)])
        s8.watch(t, 14., every=.5)
        return t

    build = 'engine_spybutton'
    return dict(MISSION={build: mission}, CHECKS={build: {'a': check}})


def engine_yurikodynamics():
    """X31: set and clear DYNAMICS_DISABLED on expansion and base Yuriko.

    Each pair receives the same move. Predict the bit stays set until clear.
    If it only disables external physics, both walks should still reach the
    first goal. If it gates locomotion, only the control should reach it before
    clear. A fresh equal move after clear checks that both can walk again.
    Measured on 1.12: both base units reached both goals, the raw name read back
    before clear, and neither expansion unit appeared. See work/re/x/x31_yurikodynamics.md.
    """
    from modkit import benchscript as s8
    from maps import probe_border
    from modkit.parts import Mission, Test, square, status

    lanes = ('disabled', 'control', 'expansion disabled', 'expansion control')
    # The expansion map's argument. The base SDK calls ordinal 117 HAS_TIBERIUM_UPGRADE.
    bit = (117, 0.0, 'DYNAMICS_DISABLED')

    def mission():
        m = Mission(name='CampDynamics', map=probe_border, units=[], facts={})
        for lane, site in zip(lanes, ('stop row', 'guard row')):
            m.put('JapanCommandoTech1', site, -650, 0, name=f'X Yuriko {lane}', role=lane)
        return m

    def check(m):
        t = Test()
        units = [f'X Yuriko {lane}' for lane in lanes]
        starts = [(m.find(u).x, m.find(u).y) for u in units[:2]]
        starts += [(x, y + 100) for x, y in starts]
        for k in (2, 3):
            spawn = f'X Dynamics Spawn {k}'
            t.waypoints[spawn] = starts[k]
            s8.at(t, f'dynamics spawn {k}', 0.1,
                  [('CREATE_NAMED_ON_TEAM_AT_WAYPOINT', units[k], 'JapanYurikoTech3', m.team('p1'), spawn)])
        for phase, distance, when in (('first', 270, 3.), ('second', 540, 15.)):
            moves, arrivals = [], []
            for k, (unit, (x, y)) in enumerate(zip(units, starts)):
                goal = f'X Dynamics {phase} {k}'
                t.waypoints[goal] = (x + distance, y)
                t.areas[goal] = square(*t.waypoints[goal], 30)
                moves.append(('MOVE_NAMED_UNIT_TO', unit, goal))
                arrivals.append((1 << k, ('NAMED_INSIDE_AREA', unit, goal)))
            s8.at(t, f'dynamics move {phase}', when, moves)
            s8.total(t, f'XDynamics{phase}', '首点' if phase == 'first' else '次点', arrivals)
        for when, value in ((2., 1), (14., 0)):
            s8.at(t, f'dynamics switch {value}', when,
                  [('UNIT_CHANGE_OBJECT_STATUS', units[k], bit, value) for k in (0, 2)])
        s8.total(t, 'XDynamicsStatus', '状态', [(1 << (k + shift), ('UNIT_HAS_OBJECT_STATUS', u, arg))
                                              for k, u in enumerate(units)
                                              for shift, arg in ((0, bit), (4, status('HAS_TIBERIUM_UPGRADE')))])
        s8.total(t, 'XDynamicsAlive', '存活', [(1 << k, ('NAMED_NOT_DESTROYED', u)) for k, u in enumerate(units)])
        s8.watch(t, 26.)
        return t

    build = 'engine_yurikodynamics'
    return dict(MISSION={build: mission}, CHECKS={build: {'a': check}})


def engine_evacbutton():
    """X32: press the Sudden Transport HUD's Evacuate button after the retail UI action.

    The initial prediction was that only the named disabled vehicle would keep
    its crew inside. All three unloaded when the action ran before selection.
    When fired after selection, the grey HUD button persisted on the untreated
    vehicle. Only the restored vehicle unloaded. See work/re/x/x32_evacbutton.md.
    """
    from modkit import benchscript as s8
    from modkit.parts import Mission, Script, Test, status

    lanes = ('disabled', 'control', 'restored')
    button = 'Command_DisguisedEvacuate'
    action = 'DISABLE_UI_UNIT_ABILITY_BUTTON'

    def mission():
        from maps import probe_border

        m = Mission(name='CampEvacUI', map=probe_border, units=[], facts={})
        for lane, dx in zip(lanes, (-330, 0, 330)):
            m.put('JapanLightTransportVehicle', 'stop row', dx, 0,
                  name=f'X {lane} transport', role=lane)
            m.put('SovietAntiInfantryInfantry', 'stop row', dx, -100,
                  name=f'X {lane} passenger', role=f'{lane} crew', props={'originalOwner': m.crew(lane)})
        return m

    def check(m, selected=False):
        t = Test()
        transports = [m.role(lane) for lane in lanes]
        center = m.find(transports[1].name)
        t.waypoints['X Evac Camera'] = (center.x, center.y)
        t.counters.append(('XEvacPhase', '阶段'))
        s8.at(t, 'evac setup', 0.1, [('MAP_REVEAL_ALL_PERM', m.player('p1')),
                                    ('MOVE_CAMERA_TO', 'X Evac Camera', 0.1, 0., 0., 0.)])
        s8.at(t, 'evac load', 1., [('TEAM_GARRISON_SPECIFIC_BUILDING_INSTANTLY', m.teams[lane], unit.name)
                                   for lane, unit in zip(lanes, transports)])
        if selected:
            # Replay the bench's box selections via flags. The physical bench
            # selects directly and never sets these flags.
            for lane, unit in zip(lanes, transports):
                t.scripts.append(Script(f'Test - replay evac select {lane}', [('FLAG', f'X Evac Select {lane}', 1)],
                                        [('SELECT_OBJECT', m.player('p1'), unit.name)]))
            for i, phase in ((0, 1), (2, 2)):
                unit = transports[i].name
                actions = [(action, unit, button, 1), ('SET_COUNTER', 'XEvacPhase', phase)]
                if i == 2:
                    actions.append(('SET_MILLISECOND_TIMER', 'X Evac Restore', 1.))
                t.scripts.append(Script(f'Test - evac selected {lanes[i]}', [('NAMED_SELECTED', unit)], actions))
            t.scripts.append(Script('Test - evac restore when selected', [('TIMER_EXPIRED', 'X Evac Restore')], [
                (action, transports[2].name, button, 0), ('SET_COUNTER', 'XEvacPhase', 3)]))
        else:
            s8.at(t, 'evac disable', 2., [(action, transports[i].name, button, 1) for i in (0, 2)] +
                  [('SET_COUNTER', 'XEvacPhase', 1)])
            s8.at(t, 'evac restore', 4., [(action, transports[2].name, button, 0), ('SET_COUNTER', 'XEvacPhase', 2)])
        s8.total(t, 'XEvacAlive', '存活', [(1 << i, ('NAMED_NOT_DESTROYED', u.name))
                                        for i, u in enumerate(transports)])
        s8.total(t, 'XEvacLoaded', '装载', [(1 << i, ('UNIT_HAS_OBJECT_STATUS', m.role(f'{lane} crew').name,
                                                  status('ENCLOSED'))) for i, lane in enumerate(lanes)])
        watch = dict(every=1, sheet=False, lines=len(t.counters))
        t.bench = [('bench_watch', dict(seconds=16, **watch)),
                   ('bench_view', dict(x=center.x, y=center.y, look=False))]
        for transport in transports:
            unit = m.find(transport.name)
            t.bench.append(('bench_box', dict(x0=unit.x - 60, y0=unit.y - 60, x1=unit.x + 60, y1=unit.y + 60)))
            if selected:
                t.bench.append(('bench_watch', dict(seconds=5, **watch)))
            t.bench.extend([('bench_click', dict(x=1135, y=628, world=False)),
                            ('bench_watch', dict(seconds=5, **watch))])
        return t

    build = 'engine_evacbutton'
    return dict(MISSION={build: mission}, CHECKS={build: {'a': check, 'b': lambda m: check(m, selected=True)}})


def engine_guardianpainter():
    """Romania's named button then named attack, with an unpressed Guardian as control.

    SDK prediction: only the pressed Guardian enters GENERIC_TOGGLE_STATE.
    The pressed tank should stop dealing cannon damage. A third-party shot
    at a painted target should do 1.5 times the control shot's damage.
    The bench read the mode and cannon difference. Neither striker hit in
    either run, so the damage multiplier remains unmeasured (work/re/x/x38_guardianpainter.md).
    """
    from benches.weapon.firing.checks import engine_missile
    from benches.weapon.target_effects.checks import engine_weaponfx
    from modkit import benchscript as s8
    from maps import probe_range
    from modkit.parts import Mission, Script, Test, status

    lanes = ('base', 'high')
    guardian = 'AlliedAntiVehicleVehicleTech1'
    button = 'Command_ToggleTargetPainter'

    def mission():
        target = engine_missile()['shared'].target('CNV_GuardianTarget', health=1000)
        striker = engine_weaponfx()['shared'].gun('CNV_GuardianStriker', 100)
        m = Mission(name='CampGuardian', map=probe_range, units=[target, striker], facts={})
        for lane in lanes:
            site = lane + ' gun'
            for role, template, x, y, side in (('guardian', guardian, 0, 0, 'p1'),
                    ('target', target.id, 0, 200, 's1'), ('striker', striker.id, 100, 0, 'p1')):
                name = f'X Painter {lane} {role}'
                angle = 2.03444 if role == 'striker' else 1.5708
                m.put(template, site, x, y, side=side, angle=angle, name=name)
        return m

    def check(m):
        t = Test()
        hold = status('NO_ATTACK')
        stop = [('UNIT_CHANGE_OBJECT_STATUS', p.name, hold, 1) for p in m.objects]
        s8.at(t, 'painter setup', .1, [('MAP_REVEAL_ALL_PERM', m.player('p1')), *stop])
        s8.at(t, 'painter press', 2., [('NAMED_USE_COMMANDBUTTON_ABILITY', 'X Painter base guardian', button)])
        for lane, label in zip(lanes, ('按键靶', '对照靶')):
            tank, target, striker = (f'X Painter {lane} {role}' for role in ('guardian', 'target', 'striker'))
            for phase, at, shooter, duration in (('tank', 4., tank, 5. if lane == 'base' else 3.2),
                                                  ('strike', 7.5, striker, .75)):
                s8.at(t, f'painter {lane} {phase}', at, [('UNIT_CHANGE_OBJECT_STATUS', shooter, hold, 0),
                      ('NAMED_ATTACK_NAMED', shooter, target)])
                s8.at(t, f'painter {lane} {phase} stop', at + duration,
                      [('UNIT_CHANGE_OBJECT_STATUS', shooter, hold, 1)])
            counter = 'XPainterHP' + lane
            t.counters.append((counter, label))
            t.scripts.append(Script(f'Test - Painter HP {lane}', [],
                             [('SET_UNIT_HEALTH_PERCENTAGE_TO_COUNTER', target, counter)], once=False))
        s8.total(t, 'XPainterMode', '模式', [(1 << k, ('UNIT_HAS_OBJECT_STATUS', f'X Painter {lane} guardian',
                 status('GENERIC_TOGGLE_STATE'))) for k, lane in enumerate(lanes)])
        s8.frames(t, 'XPainterFrame', '逻辑帧', [])
        s8.watch(t, 14., .25)
        return t

    MISSION = {'engine_guardianpainter': mission}
    CHECKS = {'engine_guardianpainter': {'a': check}}
    return dict(MISSION=MISSION, CHECKS=CHECKS)


def engine_izumishield():
    """X53: test Izumi's availability with a base-game shield as a positive control.

    Spawn both pairs by the same action. Press one Athena's shield and compare
    its readiness with the idle Athena's. The Izumi button and readiness power
    are unpublished in this packager; see work/re/x/x53_izumi_shield.md.
    """
    from modkit import benchscript as s8
    from maps import probe_range
    from modkit.parts import Mission, Test

    units = ('X Athena press', 'X Athena idle', 'X Izumi press', 'X Izumi idle')
    templates = ('AlliedAntiStructureVehicle',) * 2 + ('JapanIzumi',) * 2

    def mission():
        return Mission(name='CampIzumiX', map=probe_range, units=[], facts={}, ext=True)

    def check(m):
        t = Test()
        start = [('MAP_REVEAL_ALL_PERM', m.player('p1'))]
        for name, template, site, dx in zip(units, templates, ('base gun', 'high gun') * 2, (-100, -100, 100, 100)):
            t.waypoints[name] = m.site(site, dx, 0)
            start.append(('CREATE_NAMED_ON_TEAM_AT_WAYPOINT', name, template, m.team('p1'), name))
        s8.at(t, 'shield spawn', .1, start)
        s8.at(t, 'shield press', 5., [('NAMED_USE_COMMANDBUTTON_ABILITY', units[0], 'Command_ToggleShieldSphere')])
        s8.total(t, 'XShieldAlive', '存活', [(1 << i, ('NAMED_NOT_DESTROYED', n)) for i, n in enumerate(units)])
        s8.total(t, 'XShieldReady', '就绪', [(1 << i, ('UNIT_SPECIAL_POWER_READY', n, 'specialpower_toggleshieldsphere'))
                                          for i, n in enumerate(units[:2])])
        s8.watch(t, 13., .5)
        return t

    build = 'engine_izumishield'
    return dict(MISSION={build: mission}, CHECKS={build: {'spawn': check}})


def engine_techcap():
    """A1's power plants as tech buildings (12-08): the retail NR_PowerPlnt (BaseTechStructure + GenericEngineerContain,
    1500 HP, NOT_AUTOACQUIRABLE) on probe_range's six lanes, a plant on each `<lane> gun`; at 10 s every engineer gets
    Command_CaptureBuilding on its lane's plant and every Hammer NAMED_ATTACK_NAMED on its own. Lanes (role: the plant's
    owner, UNATTACKABLE = the plan's 无敌; who comes):
      base    new shield   neutral, UNATTACKABLE        the player's engineer 180 south
      high    new plain    neutral                      the player's engineer 180 south
      order   held shield  the player's, UNATTACKABLE   s1's engineer 180 south (the enemy takes it back)
      removed held plain   the player's                 s1's engineer 180 south
      switch  tank shield  the player's, UNATTACKABLE   s1's Hammer 250 south
      low     tank plain   the player's                 s1's Hammer 250 south
    Counters (four lines): 新占 / 抢回 the two engineer lanes of a pair, shield then plain, each two digits: the owner
    (1 NAMED_OWNED_BY_PLAYER the player -- the plan's 占点 count asks just this --, 2 s1's, 0 neutral) and 1 while
    its engineer lives; 无敌血 / 对照血 the tank lanes' plant HP %.
    Prediction (the simulator: order.capture_due takes no notice of UNATTACKABLE): the captures land a few seconds
    after the order, the engineer consumed: 新占 0101 -> 1010, 抢回 1111 -> 2020; 无敌血 stays 100, 对照血 falls."""
    from maps import probe_range
    from modkit.parts import Mission, Script, Test, counted

    LANES = (('base', 'new shield', 'neutral', 'AlliedEngineer', 'p1'),
             ('high', 'new plain', 'neutral', 'AlliedEngineer', 'p1'),
             ('order', 'held shield', 'p1', 'SovietEngineer', 's1'),
             ('removed', 'held plain', 'p1', 'SovietEngineer', 's1'),
             ('switch', 'tank shield', 'p1', 'SovietAntiVehicleVehicleTech1', 's1'),
             ('low', 'tank plain', 'p1', 'SovietAntiVehicleVehicleTech1', 's1'))
    ORDER, RUN = 10.0, 40

    def mission():
        m = Mission(name='CampTechCap', map=probe_range, units=[])
        for lane, role, side, man, man_side in LANES:
            m.put('NR_PowerPlnt', lane + ' gun', side=side, role=role, name='Plant ' + role)
            m.put(man, lane + ' gun', 0, -250 if 'tank' in role else -180, side=man_side, role=role + ' man',
                  name='Man ' + role)
        return m

    def check(m):
        t = Test()
        p, s1 = m.player('p1'), m.player('s1')
        order = []
        for _, role, *_ in LANES:
            plant, man = m.role(role).name, m.role(role + ' man').name
            order.append(('NAMED_ATTACK_NAMED', man, plant) if 'tank' in role else
                         ('NAMED_USE_COMMANDBUTTON_ABILITY_ON_NAMED', man, 'Command_CaptureBuilding', plant))
        t.scripts = [
            Script('Test - start', [], [('MAP_REVEAL_ALL_PERM', p), ('SET_MILLISECOND_TIMER', 'Test Order', ORDER)] +
                   [('UNIT_CHANGE_OBJECT_STATUS', m.role(role).name, 'UNATTACKABLE', 1)
                    for _, role, *_ in LANES if 'shield' in role]),
            Script('Test - no money', [], [('PLAYER_SET_MONEY', s1, 0)], once=False),
            Script('Test - order', [('TIMER_EXPIRED', 'Test Order')], order)]
        for c, label, pair in (('Test New', '新占', LANES[:2]), ('Test Held', '抢回', LANES[2:4])):
            t.counters.append((c, label))
            t.scripts.append(Script(f'Test - {c} zero', [], [('SET_COUNTER', c, 0)], once=False))
            for k, (_, role, *_) in zip((100, 1), pair):
                plant, man = m.role(role).name, m.role(role + ' man').name
                t.scripts += [Script(f'Test - {role} {who}', [('NAMED_OWNED_BY_PLAYER', m.player(who), plant)],
                                     [('INCREMENT_COUNTER', d * k * 10, c)], once=False) for who, d in (('p1', 1), ('s1', 2))]
                t.scripts.append(Script(f'Test - {role} alive', [('NAMED_NOT_DESTROYED', man)],
                                        [('INCREMENT_COUNTER', k, c)], once=False))
        counted('Test Shield HP', '无敌血', t, health=m.role('tank shield').name)
        counted('Test Plain HP', '对照血', t, health=m.role('tank plain').name)
        t.expect = [('新占', 30, '==', 1010, 34), ('抢回', 30, '==', 2020, 34), ('无敌血', 30, '==', 100, 34)]
        t.bench = [('bench_watch', dict(seconds=RUN, every=1, sheet=False, lines=len(t.counters)))]
        return t

    build = 'engine_techcap'
    return dict(MISSION={build: mission}, CHECKS={build: {'a': check}})


def engine_frogcap():
    """A1's retake waves by Bullfrog (12-09): s1's Bullfrog (SovietAntiAirShip: TransportContain, SpecialPower_EjectPassengers
    StartAbilityRange 1000, TimePerPassenger 0.5 s) off the island's west coast (no scenery, a gentle beach at
    x ~1000-1150), a SovietEngineer put in it by NAMED_GARRISON_SPECIFIC_BUILDING_INSTANTLY (A: placed, in at 2 s;
    B, C: made at the frog's waypoint at GO, in and thrown in that frame, as plan.py's 载 wave); at 3 s (GO) each throws its man at its lane's landing spot
    (NAMED_USE_COMMANDBUTTON_ABILITY_AT_WAYPOINT Command_ActivateEjectPassengersSpecialPower), 150 short of a retail
    NR_PowerPlnt the player owns, UNATTACKABLE (engine_techcap's 抢回 lane). Lanes (y 1900 / 2200 / 2800, the landings on the
    west field's grass, the plants 150 east of them):
      A  frog at x 700, landing 600 east; Command_CaptureBuilding at GO + 1 s (the man in the air); the frog sent off when
         NAMED_BUILDING_IS_EMPTY holds for it
      B  frog at x 700, landing 600 east; the capture once the man is inside the 120 square at the landing, neither ENCLOSED nor
         AIRBORNE_TARGET; the frog sent off at GO + 4 s
      C  frog at x 300, landing 1400 east (beyond the range); the capture as B's; the frog sent off once the man is in the square
    A frog sent off moves to its exit (250 south of where it started, at sea) and is NAMED_DELETEd inside the 120 square
    there. Counters (A x100 + B x10 + C):
      归属  the plant s1's (1)          工兵  ENCLOSED 1 + AIRBORNE_TARGET 2 + in the landing square 4 (0: gone)
      牛蛙  alive 1 + NAMED_BUILDING_IS_EMPTY 2 + in the exit square 4        帧数  frames since GO
    Prediction (engine_freefall: airborne ~8.3 s, over the spot from ~1.5 s; engine_techcap: owner ~2 s after the
    order; garrison.py: out of range, it drives in first -- INFERRED): 工兵 111 -> 222 -> 666 -> 444 -> 0; a capture
    given in the air is kept (归属 A 1); B ~2 s after its landing; C late by the drive in; 牛蛙 111 -> 333 -> 0."""
    from maps import island
    from modkit.parts import NOT, Mission, Script, Test, square, status
    from modkit import benchscript as s8

    FROG, MAN, PLANT = 'SovietAntiAirShip', 'SovietEngineer', 'NR_PowerPlnt'
    LANES = {'A': (1900.0, 700.0, 600.0), 'B': (2200.0, 700.0, 600.0), 'C': (2800.0, 300.0, 1400.0)}  # y, frog x, landing dx
    EXIT, BOX = -250.0, 120.0                   # the exit: 250 south of where the frog starts
    S = island.START                            # 'start' (1250, 2500): the places by it
    LOAD, GO, RUN = 2.0, 3.0, 50
    W = {'A': 100, 'B': 10, 'C': 1}

    def _n(part):
        return f'UNIT - CNV FC {part}'

    def mission():
        m = Mission(name='CampFrogCap', map=island, units=[], facts={})
        m.spawns |= {FROG, MAN}
        for r, (y, x, land) in LANES.items():
            at = lambda px: (px - S[0], y - S[1])
            m.put(FROG, 'start', *at(x), side='s1', angle=0.0, name=_n(f'{r} Frog'), role=f'{r} frog')
            if r == 'A':                        # B, C: made in the water at GO, as a plan's 载 wave makes them
                m.put(MAN, 'start', *at(2100.0), side='s1', name=_n(f'{r} Man'), role=f'{r} man')
            m.waypoint(f'frog {r}', f'CNV FC Frog {r}', 'start', *at(x))
            m.put(PLANT, 'start', *at(x + land + 150.0), side='p1', name=_n(f'{r} Plant'), role=f'{r} plant')
            m.waypoint(f'land {r}', f'CNV FC Land {r}', 'start', *at(x + land))
            m.waypoint(f'exit {r}', f'CNV FC Exit {r}', 'start', x - S[0], y + EXIT - S[1])
        return m

    def check(m):
        t = Test()
        p, s1 = m.player('p1'), m.player('s1')
        going = ('FLAG', 'Test FC Going', 1)
        boxes = {}
        for r in LANES:
            for k in ('land', 'exit'):
                boxes[k, r] = f'Test FC {k} {r}'
                t.areas[boxes[k, r]] = square(*m.point(f'{k} {r}'), BOX)
        hold = [('UNIT_CHANGE_OBJECT_STATUS', _n(f'{r} Frog'), status('NO_ATTACK'), 1) for r in LANES]
        hold += [('UNIT_CHANGE_OBJECT_STATUS', _n(f'{r} Plant'), 'UNATTACKABLE', 1) for r in LANES]
        t.scripts.append(Script('Test - no money', [], [('PLAYER_SET_MONEY', s1, 0)], once=False))
        s8.at(t, 'hold', 0.1, hold + [('MAP_REVEAL_ALL_PERM', p)])
        s8.at(t, 'load', LOAD, [('NAMED_GARRISON_SPECIFIC_BUILDING_INSTANTLY', _n('A Man'), _n('A Frog'))])
        s8.at(t, 'go', GO, [('SET_FLAG', 'Test FC Going', 1)]
              + [a for r in 'BC' for a in (
                  ('CREATE_NAMED_ON_TEAM_AT_WAYPOINT', _n(f'{r} Man'), MAN, m.team('s1'), m.mark(f'frog {r}')),
                  ('NAMED_GARRISON_SPECIFIC_BUILDING_INSTANTLY', _n(f'{r} Man'), _n(f'{r} Frog')))]
              + [('NAMED_USE_COMMANDBUTTON_ABILITY_AT_WAYPOINT', _n(f'{r} Frog'),
                  'Command_ActivateEjectPassengersSpecialPower', m.mark(f'land {r}')) for r in LANES])
        cap = lambda r: ('NAMED_USE_COMMANDBUTTON_ABILITY_ON_NAMED', _n(f'{r} Man'), 'Command_CaptureBuilding',
                         _n(f'{r} Plant'))
        off = lambda r: ('MOVE_NAMED_UNIT_TO', _n(f'{r} Frog'), m.mark(f'exit {r}'))
        s8.at(t, 'cap A', GO + 1.0, [cap('A')])
        s8.at(t, 'off B', GO + 4.0, [off('B')])
        down = lambda r: [going, ('NAMED_INSIDE_AREA', _n(f'{r} Man'), boxes['land', r]),
                          ('UNIT_HAS_OBJECT_STATUS', _n(f'{r} Man'), status('ENCLOSED'), NOT),
                          ('UNIT_HAS_OBJECT_STATUS', _n(f'{r} Man'), status('AIRBORNE_TARGET'), NOT)]
        t.scripts += [Script(f'Test - cap {r}', down(r), [cap(r)]) for r in 'BC']
        t.scripts.append(Script('Test - off A', [going, ('NAMED_BUILDING_IS_EMPTY', _n('A Frog'))], [off('A')]))
        t.scripts.append(Script('Test - off C', [going, ('NAMED_INSIDE_AREA', _n('C Man'), boxes['land', 'C'])],
                                [off('C')]))
        t.scripts += [Script(f'Test - gone {r}', [('NAMED_INSIDE_AREA', _n(f'{r} Frog'), boxes['exit', r])],
                             [('NAMED_DELETE', _n(f'{r} Frog'))]) for r in LANES]
        s8.total(t, 'CNV_FC_Own', '归属', [(W[r], ('NAMED_OWNED_BY_PLAYER', s1, _n(f'{r} Plant'))) for r in LANES])
        s8.total(t, 'CNV_FC_Man', '工兵', [(W[r] * k, c) for r in LANES for k, c in (
            (1, ('UNIT_HAS_OBJECT_STATUS', _n(f'{r} Man'), status('ENCLOSED'))),
            (2, ('UNIT_HAS_OBJECT_STATUS', _n(f'{r} Man'), status('AIRBORNE_TARGET'))),
            (4, ('NAMED_INSIDE_AREA', _n(f'{r} Man'), boxes['land', r])))])
        s8.total(t, 'CNV_FC_Frog', '牛蛙', [(W[r] * k, c) for r in LANES for k, c in (
            (1, ('NAMED_NOT_DESTROYED', _n(f'{r} Frog'))),
            (2, ('NAMED_BUILDING_IS_EMPTY', _n(f'{r} Frog'))),
            (4, ('NAMED_INSIDE_AREA', _n(f'{r} Frog'), boxes['exit', r])))])
        s8.frames(t, 'CNV_FC_Frames', '帧数', [going])
        t.expect = [('归属', 40, '==', 11, RUN)]        # bench 12-09: A's order in the air is dropped (readings.toml)
        t.bench = [('bench_watch', dict(every=0.5, sheet=False, lines=len(t.counters), seconds=RUN))]
        return t

    build = 'engine_frogcap'
    return dict(MISSION={build: mission}, CHECKS={build: {'a': check}})


BENCHES = (
    ally, engine_acts, engine_acts10, engine_acts11,
    engine_acts12, engine_acts13, engine_acts3, engine_acts4,
    engine_attack, engine_attackarea, engine_cast, engine_eggcmd,
    engine_engsprint, engine_enter, engine_frogcap, engine_evacbutton, engine_exitbld, engine_guardianpainter,
    engine_izumishield, engine_jpndeploy, engine_modeldur,
    engine_namedcount, engine_no_ai_attack, engine_ref, engine_reinf, engine_reinfat,
    engine_sighted, engine_sovdeploy, engine_spybutton, engine_teamexit, engine_teamgarr,
    engine_teamhp, engine_teamup, engine_techcap, engine_unitban, engine_wayatk, engine_yurikodynamics,
)
