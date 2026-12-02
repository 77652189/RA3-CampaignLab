"""AttackDroneSortie (engine/modules/drone.py) and the carrier's WeaponOCLNugget launch (engine/combat/drone.py). Read
on the bench: checks/engine_slaughter_e.readings.toml (p, q, engine_droneproducer_on / off)."""
import engine.testing.small as simsmall
from engine.kernel import interfaces
from engine.ports.command import Command


def _ordered():
    s = simsmall.small_world([('carrier', 'AlliedAntiStructureShip', 'Player_1', 1400.0, 2400.0),
                              ('plant', 'SovietPowerPlant', 'Soviet_1', 1400.0, 2750.0)], model=False)
    assert s.commands.do(Command('attack', units=('carrier',), target='plant')) == (True, '')
    return s


def _drones(s):
    return [b for b in s.bodies.values() if b.alive and b.template == 'AlliedAttackDrone']


def test_a_clip_sends_five_drones_that_fire_once_each_and_the_retail_carrier_takes_them_in():
    s = _ordered()
    simsmall.preload_clips(s.bodies['carrier'])
    plant = s.bodies['plant']
    s.advance(80)
    assert plant.hp < plant.max_hp
    hit = plant.max_hp - plant.hp
    s.advance(40)                               # the clip spent, the drones home: none left out, no more hits
    assert not _drones(s) and plant.max_hp - plant.hp == hit
    assert sum(1 for b in s.bodies.values() if b.template == 'AlliedAttackDrone') == 5


def test_a_drone_climbs_in_place_then_its_missile_lands_nine_frames_after_the_shot():
    s = _ordered()
    simsmall.preload_clips(s.bodies['carrier'])
    while not _drones(s):
        s.advance(1)
    d, plant, carrier = _drones(s)[0], s.bodies['plant'], s.bodies['carrier']
    sortie = next(m for m in d.find(interfaces.Update) if type(m).__name__ == 'Sortie')
    assert (d.x, d.y) == (carrier.x - 25, carrier.y) and sortie.wait     # a step on, still in its takeoff climb
    while not sortie.fired:
        s.advance(1)
    assert sortie.shot and plant.hp == plant.max_hp     # the missile in flight
    due, held = sortie.shot[0], []
    while s.world.frame < due + 1:              # the world's frames run several to one advance
        held.append(plant.hp == plant.max_hp or s.world.frame >= due)
        s.advance(1)
    assert all(held) and plant.hp < plant.max_hp


def test_a_dead_carriers_drones_die_with_it():
    s = _ordered()
    while not _drones(s):
        s.advance(1)
    s.world.kill(s.bodies['carrier'], 'test')
    s.advance(2)
    assert not _drones(s)


def test_a_new_carrier_loads_its_first_clip_before_preattack():
    owner, ship = 'Player_1', 'AlliedAntiStructureShip'
    s = simsmall.small_world([('yard', 'AlliedNavalYard', owner, 1400.0, 2400.0),
                              ('plant', 'SovietPowerPlant', 'Soviet_1', 1400.0, 2750.0)], model=False)
    s.produce_out(s.bodies['yard'], {'owner': owner, 'template': ship}, (0, 0), None)
    carrier = next(b for b in s.bodies.values() if b.template == ship)
    assert s.commands.do(Command('attack', units=(carrier.name,), target='plant')) == (True, '')
    s.advance(170)
    launches = [round(b.made_at * s.fps) + 1 for b in s.bodies.values() if b.template == 'AlliedAttackDrone']
    assert min(launches) == 165  # 150 frames of initial reload, then 15 of preattack
