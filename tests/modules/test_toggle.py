"""The ToggleStatusSpecialAbilityUpdate module (engine/modules/toggle.py, step M5): its data read from the block, the
first state's status from the start, a press entering the next state at once (its ObjectStatus on through the host,
World.toggled) or once its UnpackTime is out in the toggles cell (engine_toggle d: 1 s -> 15 frames + UNPACK_LAG), a
state with a DisabledType or a waiting press taking no press, a dead thing's waiting press not entered, and the body's
toggle_at / armor_up in the frame record as the fields were. On the bench: engine_toggle a-f, engine_acts_tgl."""
from test_plans import small  # noqa: F401,I001  (tests/ is on the path by its conftest; puts experimental/cnv on it)
import simrecord  # noqa: E402
import engine.objects.locomotion as simlocomotion  # noqa: E402
import engine.testing.small as simsmall  # noqa: E402
from engine.kernel import interfaces  # noqa: E402
from engine.modules import toggle  # noqa: E402

ARMOUR = '''<GameObject id="CNV_TestArmour" Side="Soviet" KindOf="STRUCTURE">
  <Behaviors>
    <ToggleStatusSpecialAbilityUpdate id="ModuleTag_Toggle" SpecialPowerTemplate="SpecialPower_ToggleArmorUp">
      <!-- <ToggleState ObjectStatus="OLD_COMMENTED" /> -->
      <ToggleState ObjectStatus="" />
      <ToggleState ObjectStatus="GENERIC_TOGGLE_STATE SPECIAL_ARMOR_ACTIVE" />
    </ToggleStatusSpecialAbilityUpdate>
  </Behaviors>
</GameObject>'''
TENT = '''<GameObject id="CNV_TestTent" Side="Allies" KindOf="STRUCTURE">
  <Behaviors>
    <ToggleStatusSpecialAbilityUpdate id="ModuleTag_Toggle" SpecialPowerTemplate="SpecialPower_ToggleAlliedEngineerHeal"
        PackTime="1s" UnpackTime="1s">
      <ToggleState ObjectStatus="WEAPON_UPGRADED_01" />
      <ToggleState ObjectStatus="GENERIC_TOGGLE_STATE" DisabledType="HELD" LocomotorSet="NORMAL" />
    </ToggleStatusSpecialAbilityUpdate>
  </Behaviors>
</GameObject>'''


def _world():
    s = simsmall.small_world()
    s.own.update({'CNV_TestArmour': ARMOUR, 'CNV_TestTent': TENT})
    return s


def _made(s):
    return s.eng.frame if s.eng is not None else 0          # the frame Sim.add built it in (at=0)


def _run(s, frames):
    for f in frames:
        s.world.frame = f
        s.world.schedule.run('toggles', f)


def test_the_block_is_read_its_states_in_order_comments_left_out():
    s = _world()
    (d,) = s.world.data_of('CNV_TestTent', 'ToggleStatusSpecialAbilityUpdate')
    assert (d.power, d.pack, d.unpack) == ('SpecialPower_ToggleAlliedEngineerHeal', 1.0, 1.0)
    assert [(st['status'], st['disabled'], st['locomotor']) for st in d.states] == [
        ({'WEAPON_UPGRADED_01'}, None, None), ({'GENERIC_TOGGLE_STATE'}, 'HELD', 'NORMAL')]
    (d,) = s.world.data_of('CNV_TestArmour', 'ToggleStatusSpecialAbilityUpdate')
    assert [st['status'] for st in d.states] == [set(), {'GENERIC_TOGGLE_STATE', 'SPECIAL_ARMOR_ACTIVE'}]
    d = toggle.ToggleData.parse('', '')
    assert (d.power, d.pack, d.unpack, d.states) == (None, 0.0, 0.0, [])


def test_a_press_enters_the_next_state_at_once_its_status_on_and_round_again():
    s = _world()
    s.add('m', 'CNV_TestArmour', 'Player_1', 100.0, 100.0)
    b = s.bodies['m']
    (m,) = b.find(interfaces.Toggle)
    assert (b.toggle_at, b.armor_up) == ({}, False) and 'SPECIAL_ARMOR_ACTIVE' not in b.status
    assert m.press(_made(s)) is True
    assert (b.toggle_at, b.armor_up) == ({0: 1}, True) and {'GENERIC_TOGGLE_STATE', 'SPECIAL_ARMOR_ACTIVE'} <= b.status
    assert 'miner armor' in s.used and 'toggle' in s.used
    assert m.press(_made(s) + 1) is True
    assert (b.toggle_at, b.armor_up) == ({0: 0}, False) and 'SPECIAL_ARMOR_ACTIVE' not in b.status


def test_the_first_state_holds_from_the_start_an_unpack_time_puts_a_press_off_and_a_disabled_state_takes_none():
    s = _world()
    s.add('t', 'CNV_TestTent', 'Player_1', 100.0, 100.0)
    b, f = s.bodies['t'], _made(s)
    (m,) = b.find(interfaces.Toggle)
    assert 'WEAPON_UPGRADED_01' in b.status                 # the first state's bits from the start
    assert m.press(f) is True and b.toggle_at == {}         # UnpackTime 1 s: waiting
    assert m.press(f + 1) is False                          # a press while one waits: refused
    _run(s, range(f, f + 15))
    assert b.toggle_at == {} and 'GENERIC_TOGGLE_STATE' not in b.status
    _run(s, [f + 15])                                       # 15 frames + UNPACK_LAG 0 (engine_toggle d: 16 counted
    assert b.toggle_at == {0: 1} and 'GENERIC_TOGGLE_STATE' in b.status    # from the frame before the press's cell)
    assert m.press(f + 20) is False and b.toggle_at == {0: 1}   # DisabledType HELD: no further press


def test_a_dead_things_waiting_press_is_not_entered():
    s = _world()
    s.add('t', 'CNV_TestTent', 'Player_1', 100.0, 100.0)
    b, f = s.bodies['t'], _made(s)
    (m,) = b.find(interfaces.Toggle)
    assert m.press(f) is True
    s.world.kill(b, 'test')
    _run(s, range(f, f + 30))
    assert m.state() == 0 and not m.entered()


def test_the_record_keeps_toggle_at_and_armor_up_where_the_fields_were():
    s = _world()
    s.add('m', 'CNV_TestArmour', 'Player_1', 100.0, 100.0)
    s.add('t', 'CNV_TestTent', 'Player_1', 300.0, 100.0)
    s.bodies['m'].find(interfaces.Toggle)[0].press(_made(s))
    state = simrecord.body_state(s.bodies['m'])
    assert (state['toggle_at'], state['armor_up']) == ({0: 1}, True)
    state = simrecord.body_state(s.bodies['t'])
    assert (state['toggle_at'], state['armor_up']) == ({}, False)
    assert not {'at', 'moved', 'due_at'} & set(state)       # several toggles a thing: one record field for all


def test_a_state_s_locomotor_set_brings_its_surfaces_the_sea_wing_up_and_down_again():
    import engine.script.cond_object as cond
    s = _world()
    s.add('w', 'JapanAntiAirShip', 'Player_1', 100.0, 100.0)      # NORMAL: DEEP_WATER; SUPERSONIC: AIR, 150
    b = s.bodies['w']
    (m,) = [t for t in b.find(interfaces.Toggle) if t.rules()['power'] == 'SpecialPower_JAAS_Transform']
    up = lambda: cond.unit_has_object_status(s, 'UNIT_HAS_OBJECT_STATUS', ['w', 'AIRBORNE_TARGET'])  # noqa: E731
    assert (b.surface, b.speed, up()) == ('water', 125.0, False)
    m.press(_made(s))
    assert (b.surface, b.speed, up()) == ('air', 150.0, True)       # engine_acts_wing WT: up from the press
    m.press(_made(s) + 1)
    assert (b.surface, b.speed, up()) == ('water', 125.0, False)    # WB: back on the water


def test_back_on_the_water_the_sea_wing_drops_its_air_way_onto_the_land():
    # review 1121nn P2: pressed back mid-flight it went on along its air way over the bank (y 3600 on: land)
    from maps import probe_air
    s = simsmall.small_world(map=probe_air)
    s.add('w', 'JapanAntiAirShip', 'Player_1', 2200.0, 3200.0)
    b = s.bodies['w']
    (m,) = [t for t in b.find(interfaces.Toggle) if t.rules()['power'] == 'SpecialPower_JAAS_Transform']
    m.press(_made(s))
    simlocomotion.go_to(s, b, (2200.0, 3850.0))
    assert b.path == [(2200.0, 3850.0)]                             # up: straight over the bank
    s.advance(30)
    m.press(_made(s) + 1)
    s.advance(150)
    assert b.surface == 'water' and s.ground.open('water', b.x, b.y)


def test_the_players_tengu_transform_is_the_scripts_press_and_its_reload_and_host_are_checked():
    """E206: the player's transform (the command port's power via 'transform', simproxy's) does to a Tengu what the
    script's Command_JAIV_Transform press does, frame by frame on a move (the press is engine_acts10's reading); its
    15 s reload (XML) and host check are INFERRED for the player's press."""
    from types import SimpleNamespace
    from engine.orders import order as simorder
    from engine.ports.command import Command
    power = 'SpecialPower_JAIV_Transform'

    def player(s, n):
        return s.commands.do(Command('power', 'proxy', units=(n,), power=power, args=(('objects', True), ('via', 'transform'))))

    tracks = {}
    for via in ('player', 'script'):
        s = simsmall.small_world([('tt', 'JapanAntiInfantryVehicle', 'Player_1', 100.0, 100.0),
                                  ('tp', 'JapanAntiInfantryVehicle', 'Player_1', 100.0, 200.0),
                                  ('vt', 'JapanAntiAirVehicleTech1', 'Player_1', 100.0, 300.0)], model=False)
        tt, tp = s.bodies['tt'], s.bodies['tp']
        if via == 'player':
            assert player(s, 'tt') == (True, '') and player(s, 'tt')[0] is False        # reloading
            assert player(s, 'vt')[0] is False and 'TRANSFORMATION_TOGGLE_STATE' not in s.bodies['vt'].status
        else:
            s.executor.action('NAMED_USE_COMMANDBUTTON_ABILITY', ['tt', 'Command_JAIV_Transform'], SimpleNamespace(name='p'))
        for b in (tt, tp):
            simorder.order_move(s, simorder.Peers(s), b, f'@1500,{b.y:g}', False)
        tracks[via] = [(s.advance(15).t, tt.x, 'TRANSFORMATION_TOGGLE_STATE' in tt.status, tp.x) for _ in range(16)]
    assert tracks['player'] == tracks['script']
    assert tracks['player'][3][1] > tracks['player'][3][3]                  # the transformed one is the faster
    s =simsmall.small_world([('tt', 'JapanAntiInfantryVehicle', 'Player_1', 100.0, 100.0),
                              ('tp', 'JapanAntiInfantryVehicle', 'Player_1', 100.0, 200.0)], model=False)
    assert player(s, 'tt')[0] is True
    s.advance(225)
    assert player(s, 'tt')[0] is True and 'TRANSFORMATION_TOGGLE_STATE' not in s.bodies['tt'].status
    assert s.bodies['tt'].speed == s.bodies['tp'].speed


def test_activate_special_power_on_create_presses_its_toggle_in_its_first_update():
    # ActivateSpecialPowerOnCreate (E212 engine_oncreate_e): the _Ambush tank buster in its hole, the plain one not
    s = simsmall.small_world([('a', 'JapanAntiVehicleInfantry_Ambush', 'Player_1', 100.0, 100.0),
                              ('p', 'JapanAntiVehicleInfantry', 'Player_1', 100.0, 300.0)], model=False)
    s.advance(2)
    a, p = s.bodies['a'], s.bodies['p']
    assert 'IN_SPIDER_HOLE' in a.status and a.toggle_at == {0: 1}
    assert 'IN_SPIDER_HOLE' not in p.status and p.toggle_at == {}


def test_spider_hole_scans_only_while_burrowed_and_blocks_exit_until_clear():
    # SpiderHoleUpdate: the scan and the toggle are linked by the ToggleState's ModuleId.
    s = simsmall.small_world([('infantry', 'JapanAntiVehicleInfantry', 'Player_1', 100.0, 100.0),
                              ('vehicle', 'AlliedAntiVehicleVehicleTech1', 'Player_1', 102.0, 100.0)], model=False)
    infantry, vehicle = s.bodies['infantry'], s.bodies['vehicle']
    (button,) = infantry.find(interfaces.Toggle)
    frame = _made(s)
    _run(s, [frame])
    assert not s.has_model_condition(infantry, 'PARALYZED')
    assert button.press(frame) and s.has_model_condition(infantry, 'PARALYZED')
    assert 'IGNORE_AI_COMMAND' in infantry.engine_status and not button.press(frame + 1)
    vehicle.x = 120.0
    _run(s, range(frame + 1, frame + 16))
    assert not s.has_model_condition(infantry, 'PARALYZED')
    assert 'IGNORE_AI_COMMAND' not in infantry.engine_status and 'IN_SPIDER_HOLE' in infantry.status
    assert button.press(frame + 16) and 'IN_SPIDER_HOLE' not in infantry.status
