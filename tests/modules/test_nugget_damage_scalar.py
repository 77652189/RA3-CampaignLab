"""DamageScalarDetails on a direct DamageNugget and on a projectile's warhead (A599: the multi-function tower's
missile x2.5 on INFANTRY, the campaign's x5; data/weapons._scalars, combat/damage.scalar)."""
import pytest

SCALARS = ('<DamageScalarDetails Scalar= "250%"><Filter Rule="NONE" Include="INFANTRY" /></DamageScalarDetails>'
           '<DamageScalarDetails Scalar="50%"><Filter Rule="NONE"><IncludeThing>SovietAntiVehicleVehicleTech1'
           '</IncludeThing></Filter></DamageScalarDetails>'
           '<DamageScalarDetails Scalar="10%"><Filter Rule="ALL" Relationship="ALLIES" /></DamageScalarDetails>')


@pytest.mark.parametrize('template,owner,dealt', [
    ('SovietAntiInfantryInfantry', 'Soviet_1', 100),        # INFANTRY: 40 x 2.5
    ('SovietAntiVehicleVehicleTech1', 'Soviet_1', 20),      # its IncludeThing: 40 x 0.5
    ('JapanAntiVehicleVehicleTech1', 'Soviet_1', 40),       # neither; ALL ALLIES does not take an enemy
    ('JapanAntiVehicleVehicleTech1', 'Player_1', 4),        # an ally: ALL ALLIES 40 x 0.1
])
def test_direct_hit_takes_the_filters_scalar(weapon_world, template, owner, dealt):
    s, fire = weapon_world
    caster = s.add('caster', 'AlliedAntiInfantryInfantry', 'Player_1', 1250, 2500)
    target = s.add('target', template, owner, 1300, 2500)
    target.armor, before = {}, target.hp
    fire('<WeaponTemplate id="SampleHit" RequiredAntiMask="ANTI_GROUND"><Nuggets>'
         f'<DamageNugget Damage="40" DamageType="UNRESISTABLE">{SCALARS}</DamageNugget>'
         '</Nuggets></WeaponTemplate>', target, caster)
    assert before - target.hp == pytest.approx(dealt)


def test_projectile_snapshot_takes_the_warheads_scalar(weapon_world):
    s, fire = weapon_world
    caster = s.add('caster', 'AlliedAntiInfantryInfantry', 'Player_1', 1250, 2500)
    target = s.add('target', 'SovietAntiInfantryInfantry', 'Soviet_1', 1360, 2500)
    target.armor = {}
    s.own['SampleShell'] = ('<GameObject id="SampleShell"><Behaviors><ProjectileUpdate id="Flight" '
                            'StateMachine="StraightLineProjectile"><MoveInStraightLine MuzzleVelocity="25"/>'
                            '</ProjectileUpdate></Behaviors></GameObject>')
    fire('<WeaponTemplate id="SampleHit" RequiredAntiMask="ANTI_GROUND"><Nuggets>'
         '<ProjectileNugget ProjectileTemplate="SampleShell" WarheadTemplate="SampleWarhead"/></Nuggets></WeaponTemplate>'
         '<WeaponTemplate id="SampleWarhead"><Nuggets>'
         f'<DamageNugget Damage="40" DamageType="UNRESISTABLE">{SCALARS}</DamageNugget>'
         '</Nuggets></WeaponTemplate>', target, caster)
    assert [hit[2] for hit in s._harm().projectile_hits] == [pytest.approx(100)]
