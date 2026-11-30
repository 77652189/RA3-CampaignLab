"""AttackDroneSortie (engine/modules/drone.py) and the carrier's WeaponOCLNugget launch (engine/combat/drone.py). Read
on the bench: checks/engine_slaughter_e.readings.toml (p, q, engine_droneproducer_on / off)."""
import engine.testing.small as simsmall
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
    plant = s.bodies['plant']
    s.advance(80)
    assert plant.hp < plant.max_hp
    hit = plant.max_hp - plant.hp
    s.advance(40)                               # the clip spent, the drones home: none left out, no more hits
    assert not _drones(s) and plant.max_hp - plant.hp == hit
    assert sum(1 for b in s.bodies.values() if b.template == 'AlliedAttackDrone') == 5


def test_a_dead_carriers_drones_die_with_it():
    s = _ordered()
    while not _drones(s):
        s.advance(1)
    s.world.kill(s.bodies['carrier'], 'test')
    s.advance(2)
    assert not _drones(s)
