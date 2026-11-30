"""The SpecialPower modules (engine/modules/specialpower.py, step M8): one a block of any SpecialPowerModule tag --
SpecialPower, OCLSpecialPower, MovementSpecialPower, DominateEnemySpecialPower, RecallUnitsSpecialPower,
StoreObjectsSpecialPower, TeleportStoredObjectsSpecialPower, TeleportToCasterSpecialPower, PlayerUpgradeSpecialPower,
ReturnToProducerSpecialPower, ActivateModuleSpecialPower, AssignSlavesTargetObjectSpecialPower,
GiveProductionBonusSpecialPower, PrematureDischargeSpecialPower, ReturnToDockSpecialPower -- keeping the frame its
power's reload ends; the body's ready_at forwarded as {power: frame} of the reloads started, {} before any. The bench
replay of a script's cast starting the retail reload: test_super_a_scripts_cast_starts_the_retail_reload
(tests/test_simbench.py)."""
import pytest

from test_plans import small  # noqa: F401,I001  (tests/ is on the path by its conftest; puts experimental/cnv on it)
from engine.modules import specialpower  # noqa: E402
import engine.orders.order as simorder  # noqa: E402
import engine.orders.ability as simability  # noqa: E402

COLLIDER, CANNON = 'AlliedSuperWeaponAdvanced', 'SpecialPowerParticleCannon'


def test_every_tag_is_named_here_and_reads_its_power():
    src = open(__file__, encoding='utf-8').read().split('import pytest', 1)[0]
    assert all(tag in src for tag in specialpower.TAGS)
    assert len(specialpower.TAGS) == 15
    assert specialpower.SpecialPowerData.parse(' id="M" SpecialPowerTemplate="SpecialPowerX"', '').power == 'SpecialPowerX'
    assert specialpower.SpecialPowerData.parse(' id="M"', '').power is None


def _collider():
    import engine.testing.small as simsmall
    e = simsmall.small_world()
    e.add('collider', COLLIDER, 'Player_1', 300.0, 300.0)
    return e, e.bodies['collider']


def test_a_template_gets_one_module_a_block_and_no_reload_before_a_cast():
    import sim
    e, b = _collider()
    mods = b.find(sim.kernel_interfaces.SpecialPower)
    # Compiled AlliedSuperWeaponAdvanced: one OCLSpecialPower ModuleTag_ParticleCannon, zero SpecialPower blocks.
    assert e.world.data_of(COLLIDER, 'SpecialPower') == ()
    assert [d.power for d in e.world.data_of(COLLIDER, 'OCLSpecialPower')] == [CANNON]
    assert [(type(m).__name__, m.power()) for m in mods] == [('OCLRun', CANNON)]
    assert all(m.ready_at() is None for m in mods)
    assert b.ready_at == {}
    with pytest.raises(AttributeError):
        b.ready_at = {CANNON: 1}


def test_the_cannon_module_refuses_the_click_until_its_reload_ends():
    import sim
    import engine.objects.power as simpower
    e, b = _collider()
    now = e.frame_now()
    simpower.start_reload(e, b, CANNON, now + 100)
    # Compiled AlliedSuperWeaponAdvanced: only OCLSpecialPower ModuleTag_ParticleCannon serves the cannon.
    assert [m.ready_at() for m in b.find(sim.kernel_interfaces.SpecialPower)] == [now + 100]
    assert b.ready_at == {CANNON: now + 100}
    assert simability.order_power(e, simorder.Peers(e), b, CANNON, (b.x + 500, b.y))[1] == 'reloading'
    simpower.start_reload(e, b, CANNON, now + 30)       # every cast starts it anew
    assert b.ready_at == {CANNON: now + 30}
    e.advance(30)
    assert simability.order_power(e, simorder.Peers(e), b, CANNON, (b.x + 500, b.y))[1] != 'reloading'


def test_the_first_charge_runs_from_the_frame_it_was_made():
    # review 141 A388: a thing made later (a script's at frame 19) charges from that frame, not from its seconds label
    import sim
    import engine.testing.small as simsmall
    e = simsmall.small_world().advance(19)
    made = e.frame_now()
    e.add('collider', COLLIDER, 'Player_1', 300.0, 300.0, at=1.2)
    e.unpowered = lambda b: False       # no plant here; the pause: reading g_a_chronosphere_charges...
    e.advance(1)
    (m,) = e.bodies['collider'].find(sim.kernel_interfaces.SpecialPower)
    reload = sim.simunits.power_rules(COLLIDER, CANNON, e.own)['reload']
    assert made > 18 and m.first_charge() == made + reload


def test_the_monitor_shows_its_condition_only_while_the_power_is_ready():
    # MonitorSpecialPowerTimerUpdate (the collider's ReadyCondition SPECIALPOWER1_READY); bench: engine_modulebatch
    import engine.objects.power as simpower
    e, b = _collider()
    now = e.frame_now()
    # its SpecialPower blocks are AvailableAtStart="false": not ready before a reload starts (review yy #6)
    assert not e.has_model_condition(b, 'SPECIALPOWER1_READY') and not e.has_model_condition(b, 'SPECIALPOWER2_READY')
    simpower.start_reload(e, b, CANNON, now + 1)
    assert not e.has_model_condition(b, 'SPECIALPOWER1_READY')
    simpower.start_reload(e, b, CANNON, now)
    assert e.has_model_condition(b, 'SPECIALPOWER1_READY')


def test_a_power_no_block_serves_gets_a_module_attached():
    import sim
    import engine.objects.power as simpower
    e, b = _collider()
    simpower.start_reload(e, b, 'Command_X', 77)
    simpower.start_reload(e, b, 'Command_X', 88)        # the attached one is found again, not a second
    assert b.ready_at == {'Command_X': 88}
    assert [m.power() for m in b.find(sim.kernel_interfaces.SpecialPower)].count('Command_X') == 1
    e.add('plain', 'AlliedMiner', 'Player_1', 500.0, 300.0)
    p = e.bodies['plain']
    assert p.ready_at == {}
    simpower.start_reload(e, p, CANNON, 5)
    assert p.ready_at == {CANNON: 5}


# --- AssignSlavesTargetObjectSpecialPower (step M13): a SpecialPower with a dispatch, its healing in the assignments
# cell. The bench replay: checks/engine_assignslaves.readings.toml (E66 / E67 / E181).

class _Drones:
    """A SpawnBehavior stand-in: the drones it made."""

    def __init__(self, *alive):
        self.kids = [type('Drone', (), {'alive': a})() for a in alive]

    def children(self):
        return self.kids


class _World:
    def __init__(self):
        self.woken, self.gaps, self.used = [], [], set()

    def wake(self, module, frame=None):
        self.woken.append(module)

    def gap(self, kind, name, what=''):
        self.gaps.append((kind, name))


def _things(drones=(True,)):
    from engine.kernel import interfaces, module

    class Thing(module.Thing):
        def __init__(self, x, hp, mods=()):
            self.x, self.y, self.alive, self.owner, self.hp, self.max_hp = x, 0.0, True, 'P', hp, 480.0
            self.modules, self.status = mods, set()

        def mend(self, amount):
            self.hp = min(self.max_hp, self.hp + amount)

    spawn = type('Spawn', (_Drones, interfaces.Spawn), {})(*drones)      # found by the Spawn interface
    w = _World()
    source = Thing(0.0, 1000.0)
    data = specialpower.AssignData.parse(' id="M" SpecialPowerTemplate="SpecialPower_TargetedRepairVehicle"', '').seal()
    m = specialpower.AssignSlaves(source, data, w)
    source.modules = (spawn, m)
    return w, source, m, Thing(100.0, 400.0)


def test_assign_reads_the_plain_shape_only():
    plain = specialpower.AssignData.parse(' id="M" SpecialPowerTemplate="SpecialPower_TargetedRepairVehicle"', '')
    assert plain.plain and plain.power == 'SpecialPower_TargetedRepairVehicle'
    assert not specialpower.AssignData.parse(' id="M" SpecialPowerTemplate="X" Other="1"', '').plain
    assert not specialpower.AssignData.parse(' id="M" SpecialPowerTemplate="X"', '<Child/>').plain
    import engine.testing.small as simsmall
    from engine.kernel import interfaces
    s = simsmall.small_world()
    factory = s.add('factory', 'AlliedWarFactory', 'Player_1', 300.0, 300.0)
    (m,) = factory.find(interfaces.Assign)
    assert m.plain() and m.power() == 'SpecialPower_TargetedRepairVehicle' and m.target() is None
    assert m in factory.find(interfaces.SpecialPower)


def test_assign_mends_on_the_drones_pulse_till_whole_then_sleeps():
    from engine.kernel import interfaces
    w, source, m, target = _things()
    m.assign(target, 20.0)
    assert m.target() is target and w.woken == [m] and target.status == specialpower.REPAIR_BITS   # E66 110
    for frame in range(20):
        assert m.update(frame) == 1
    assert target.hp == pytest.approx(400.0 + 20.0 * 20 / 15) and 'assigned repair' in w.used    # one pulse (f2)
    target.hp = 479.0
    m.last = 479.0
    assert m.update(22) is interfaces.SLEEP and target.hp == 480.0 and m.target() is None and not w.gaps
    assert not target.status


@pytest.mark.parametrize('disturb', ['target moved', 'source moved', 'hp changed', 'target dead', 'owner',
                                     'no drone'])
def test_assign_stops_once_anything_moves(disturb):
    from engine.kernel import interfaces
    w, source, m, target = _things()
    m.assign(target, 20.0)
    m.update(0)
    hp = target.hp
    if disturb == 'target moved':
        target.x += 1
    elif disturb == 'source moved':
        source.y += 1
    elif disturb == 'hp changed':
        target.hp = hp = hp - 5
    elif disturb == 'target dead':
        target.alive = False
    elif disturb == 'owner':
        target.owner = 'Q'
    else:
        source.modules[0].kids[0].alive = False
    assert m.update(1) is interfaces.SLEEP and m.target() is None and target.hp == hp
    assert w.gaps == [('AssignSlavesTargetObjectSpecialPower', 'interrupted')]


def test_the_press_sends_an_idle_drone_and_heals_the_fourth_itself():
    """The host's press (simassign): E235 c / d, an idle drone of the factory flies to the target (attached later,
    not at the press); E181, its three drones busy, the module heals the fourth itself. A target a drone already holds
    is not given another (unmeasured, deliberately not inferred)."""
    import engine.testing.small as simsmall
    from engine.kernel import interfaces
    s = simsmall.small_world()
    one = s.add('one', 'AlliedWarFactory', 'Player_1', 300.0, 300.0)
    two = s.add('two', 'AlliedWarFactory', 'Player_1', 300.0, 500.0)
    hurt = [s.add(f'v{i}', 'AlliedAntiVehicleVehicleTech1', 'Player_1', 350.0, 400.0 + 20 * i) for i in range(4)]
    for v in hurt:
        v.set_hp(100.0, tell=False)
    (m,) = one.find(interfaces.Assign)

    def held(f):
        return [h.name for d in f.spawned_children for a in d.find(interfaces.Attach) if (h := a.repairing())]
    for v in hurt[:3]:
        assert s.assignments.press(one, 'Command_RepairVehicle', v) and m.target() is None
    assert sorted(held(one)) == ['v0', 'v1', 'v2']
    assert s.assignments.press(two, 'Command_RepairVehicle', hurt[0]) and not held(two)
    assert s.assignments.press(one, 'Command_RepairVehicle', hurt[3]) and m.target() is hurt[3]
    s.advance(5)
    assert not any('UNDERGOING_REPAIR' in v.status for v in hurt[:3])       # 0.25 s and the flight first
    s.advance(25)
    assert all('UNDERGOING_REPAIR' in v.status for v in hurt)


def test_a_cast_at_the_nearest_needs_the_team_to_be_found():
    # review 1121oo #2 (work/re a283): no such team, nothing; the team found, the cast at the target player's nearest
    # -- an AI's team found by its own lookup too, not being a map team (review 1121pp #1)
    import engine.testing.small as simsmall
    s = simsmall.small_world([('gun', COLLIDER, 'Player_1', 1500.0, 2500.0),
                              ('pill', 'AlliedBaseDefense', 'Player_2', 3000.0, 2500.0)], model=False)
    s.add_team_lookup(lambda t: {'Player_1/X_0_0': (True, [s.bodies['gun']]), 'Player_1/X_0_1': (False, [])}.get(t))
    for team in ('Player_1/teamNone', 'Player_1/X_0_1', 'Player_1/teamPlayer_1', 'Player_1/X_0_0'):
        s.act('FIRE_SPECIAL_POWER_ON_NEAREST_OBJECTTYPE_BY_PLAYER',
              ['Player_1', CANNON, 'AlliedBaseDefense', team, 'Player_2'], None)
    assert [c[-1] for c in s.casts] == [(3000.0, 2500.0)] * 2


def test_a_mask_of_target_players_takes_the_first_in_slot_order_that_has_one():
    # A344 (bench engine_scripts8bs nae / nas): <This Player's Enemies> -- Player_1's (ours run in its list) --
    # Soviet_1's pill though Soviet_4's is nearer; Soviet_1 with none, Soviet_4's
    import engine.testing.small as simsmall
    s = simsmall.small_world([('gun', COLLIDER, 'Player_1', 1500.0, 2500.0),
                              ('far', 'AlliedBaseDefense', 'Soviet_1', 3000.0, 2500.0),
                              ('near', 'AlliedBaseDefense', 'Soviet_4', 2000.0, 2500.0)], model=False)
    s.add_team_lookup(lambda t: {'Player_1/X': (True, [s.bodies['gun']])}.get(t))
    cast = ['Player_1', CANNON, 'AlliedBaseDefense', 'Player_1/X', "<This Player's Enemies>"]
    s.act('FIRE_SPECIAL_POWER_ON_NEAREST_OBJECTTYPE_BY_PLAYER', cast, None)
    s.bodies['far'].alive = False
    s.act('FIRE_SPECIAL_POWER_ON_NEAREST_OBJECTTYPE_BY_PLAYER', cast, None)
    assert [c[-1] for c in s.casts] == [(3000.0, 2500.0), (2000.0, 2500.0)]


def test_an_availability_mask_sets_each_of_its_players_own_word():
    # A346 (retail ep01 j03's 64 lines): "<1st Human Player's Enemies>" turns the enemies' power off, not ours; <All
    # Players> then one player's Available: that player's own word
    import engine.testing.small as simsmall
    from engine.orders import ability as simability, order as simorder
    power = 'SpecialPower_ToggleShieldSphere'
    s = simsmall.small_world([('ours', 'AlliedAntiStructureVehicle', 'Player_1', 1000.0, 1000.0),
                              ('theirs', 'AlliedAntiStructureVehicle', 'Soviet_1', 3000.0, 1000.0)], model=False)
    why = lambda: [simability.power_refusal(s, simorder.Peers(s), s.bodies[n], power, 0.0, 0.0) for n in ('ours', 'theirs')]
    s.act('PLAYER_SPECIAL_POWER_AVAILABILITY', ["<1st Human Player's Enemies>", power, 'Disabled'], None)
    assert why() == [None, 'disabled']
    s.act('PLAYER_SPECIAL_POWER_AVAILABILITY', ['<All Players>', power, 'Disabled'], None)
    s.act('PLAYER_SPECIAL_POWER_AVAILABILITY', ['Player_1', power, 'Available'], None)
    assert why() == [None, 'disabled']
    s.act('PLAYER_SET_BASE_POWER', ["<1st Human Player's Allies incl Self>", 9999], None)     # A348, retail twice
    assert [s.power(p)[0] for p in ('Player_1', 'Soviet_1')] == [9999, 0]


def test_the_shrink_ray_spares_an_airborne_target_and_a_scripts_own_condition():
    # review 1122yy #2: an airborne target (excluded by AIRBORNE_TARGET) was shrunk, so was one an EMP'd caster
    # pressed at; #3: the shrink's end cleared the SHRINK_EFFECT a script had set for good
    import engine.testing.small as simsmall
    rows = ('kept', 'air', 'emp')
    s = simsmall.small_world([o for i, r in enumerate(rows) for o in (
        (f'c {r}', 'AlliedSupportAircraft', 'Player_1', 1000.0, 1000.0 + 400 * i),
        (f'm {r}', 'JapanAntiAirShip' if r == 'air' else 'AlliedMCV', 'Player_1', 1200.0, 1000.0 + 400 * i))],
        model=False)
    s.set_model_condition(s.bodies['m kept'], 'SHRINK_EFFECT')
    s.act('NAMED_SET_DISABLED', ['c emp', 'EMP', 1], None)
    s.act('NAMED_USE_COMMANDBUTTON_ABILITY', ['m air', 'Command_JAAS_Transform'], None)     # the Sea-Wing takes off
    s.advance(45)
    for r in rows:
        s.act('NAMED_USE_COMMANDBUTTON_ABILITY_ON_NAMED', [f'c {r}', 'Command_AlliedSupportAircraftShrinkRay', f'm {r}'],
              None)
    s.advance(90)
    assert ['SHRUNK' in s.bodies[f'm {r}'].status for r in rows] == [True, False, False]
    s.advance(450)
    assert 'SHRUNK' not in s.bodies['m kept'].status and s.has_model_condition(s.bodies['m kept'], 'SHRINK_EFFECT')


@pytest.mark.parametrize('options, at_b, dies', [
    ({'MASTER', 'RELEASE_WHEN_MASTER_CHANGES_TARGET'}, True, (None, 'b own')),  # retail: let go on the switch
    ({'MASTER'}, True, ('a', 'b late')),     # held: A bombed, B's calls refused till the run is gone
    ({'MASTER'}, False, (None, None)),       # she stops calling: let go, nothing drops
    (set(), False, ('a', None))])            # no OCLMonitorUpdate: the run drops all the same
def test_a_bombing_run_drops_after_its_delay_and_the_monitor_holds_or_lets_it_go(options, at_b, dies):
    """A375 (checks/engine_oclmonitor_e.readings.toml): OCLSpecialPower's ParabolicCurve run under OCLMonitorUpdate."""
    import engine.testing.small as simsmall
    from engine.data import units as simunits
    from engine.kernel import interfaces
    power = 'SpecialPowerBombingRun'
    s = simsmall.small_world([('n', 'SovietCommandoTech1', 'Player_1', 1400.0, 1400.0),
                              ('a', 'AlliedAntiVehicleVehicleTech1', 'Player_1', 1400.0, 1600.0),
                              ('b', 'AlliedAntiVehicleVehicleTech1', 'Player_1', 1550.0, 1600.0)], model=False)
    n, a, b = (s.bodies[k] for k in 'nab')
    for mon in n.find(specialpower.OCLMonitor):
        mon.data = specialpower.OCLMonitorData(frozenset(options))
    run = next(m for m in n.find(interfaces.OCLRun) if m.power() == power)
    curve = simunits.nugget_self_power('SovietCommandoTech1', power)['curve']
    died = {}
    for i in range(32):                 # a step is half a second: a call every 15 frames
        if i == 0 or (at_b and i % 2 == 0):
            run.call(a if i == 0 else b, curve, 23)
        s.advance(1)
        died.update({k: s.frame_now() for k, t in (('a', a), ('b', b)) if not t.alive and k not in died})
    # the hit: the call + InitialDelay 53 + ApproachTime 23 + FALL 6 (82), seen at the end of its step
    want = {'a': 83, 'b own': 15 + 83, 'b late': 120 + 83, None: None}
    assert (died.get('a'), died.get('b')) == tuple(want[d] for d in dies)


@pytest.mark.parametrize('shot_down', [False, True])
def test_natasha_calls_her_bombing_run_on_the_default_clock_too(shot_down):
    """Review 133: her attack order brings the run without the opt-in shot clock (P1: the levels' replays run
    without); a bomber killed at f70, before it is over the target, drops nothing (P2, INFERRED)."""
    import engine.testing.small as simsmall
    from engine.ports.command import Command
    s = simsmall.small_world([('n', 'SovietCommandoTech1', 'Player_1', 1400.0, 2400.0),
                              ('t', 'SovietAntiVehicleVehicleTech3', 'Soviet_1', 1400.0, 2530.0)], model=False)
    s.act('UNIT_CHANGE_OBJECT_STATUS', ['t', 'NO_ATTACK', 1], None)
    s.commands.do(Command('attack', units=('n',), target='t'))
    s.advance(70)
    if shot_down:
        s.act('NAMED_KILL', [next(b.name for b in s.bodies.values() if b.template == 'Soviet_BombingRun')], None)
    s.advance(85)
    assert s.bodies['t'].alive == shot_down


def test_the_players_bribe_takes_the_foes_round_the_spy_then_waits_its_reload():
    # a1:yard: the player's press (order_power, the power at a spot) takes as the script's button does
    # (engine_dominate_e a: within 65, not 90); the click then waits the 10 s ReloadTime (INFERRED)
    import engine.testing.small as simsmall
    s = simsmall.small_world([('spy', 'AlliedInfiltrationInfantry', 'Player_1', 1000.0, 1000.0),
                              ('near', 'SovietAntiVehicleInfantry', 'Soviet_1', 1040.0, 1000.0),
                              ('far', 'SovietAntiVehicleInfantry', 'Soviet_1', 1000.0, 1090.0)], model=False)
    spy, bribe = s.bodies['spy'], 'SpecialPower_Bribe'
    assert simability.order_power(s, simorder.Peers(s), spy, bribe, (spy.x, spy.y)) == (True, None)
    assert [s.bodies[n].owner for n in ('near', 'far')] == ['Player_1', 'Soviet_1']
    assert simability.order_power(s, simorder.Peers(s), spy, bribe, (spy.x, spy.y))[1] == 'reloading'
