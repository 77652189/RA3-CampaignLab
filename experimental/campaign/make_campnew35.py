"""盟军「时滞炮车」机制验证 (CampNew35): a zero-damage shell that pushes its target out of time, no new model yet.

Design (docs/story/units.md, user 2026-10-20): the Allied ground siege piece. It deals no damage; a hit takes the target
out of time -- a unit for 8 s, a structure for 15 s: it cannot move or fire and cannot be hurt, then comes back as it
was. One shot every 30 s. Siege by tempo: phase two of three towers, kill the third.

Stand-in: a copy of the Guardian (its model, turret, painter) with the cannon replaced by CNV_PhaseShell: the
Guardian's shell flight, range 350, a warhead carrying only the phase modifiers (UNATTACKABLE NO_ATTACK
NON_AUTOACQUIRABLE IN_STASIS, speed 0 %, the retail Chrono Rift shader). The 30 s cooldown is CampNew34's trick: the
shot gives its owner COOLDOWN_BIT for 30 s and the weapon does not fire under it (a long clip reload would also run
from the start).

Scene: two of our Guardians 140 south of an enemy Apocalypse (it beats them alone), the phase tank 300 south of it.
CNV_NO_PHASE=1: the same shell without the phase (the control).

Bench (2026-10-20): the Apocalypse turns blue at 1 s, stops moving and firing, is back before 8 s; our Guardians hold
fire meanwhile and shoot again as soon as it returns; the second shot at 29 s. Two Guardians still lose, dying at
10 / 15 s instead of 3 / 10 s. It only fired once its own vision reached the target (see VisionRange below).
Second round: UNATTACKABLE alone already keeps it from being targeted (CNV_SCENE=hammer without NON_AUTOACQUIRABLE:
the Guardians never aimed at the blue Hammer; the control's Hammer died at 5-7 s, the phased one lived past 12 s); a
sentry gun stays out for 15 s (CNV_SCENE=tower); deployed (box select, the ability slot at 1135, 628) it fires and
ignores a move order, packed it drives off and does not fire.
Siege (CNV_SCENE=siege, 2026-10-21): the middle coil fell at ~20 s with 3 of 6 Guardians left without the phase,
before 17 s with 5 left with it (both outer coils blue from 5 s).

  python -I -X utf8 experimental/campaign/make_campnew35.py            -> Documents\\Red Alert 3\\Mods\\CampNew35
"""
import math
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import make_campnew29 as c29                    # noqa: E402
sys.path.insert(0, os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '.')))
import labpaths  # noqa: E402

c28, c23 = c29.c28, c29.c23
c26, c7, c6, c4, c2 = c28.c26, c23.c7, c23.c6, c23.c4, c23.c2
newmap = c23.newmap
import mapxml  # noqa: E402
NAME = 'CampNew35'
c4.NAME = c2.NAME = NAME
c2.SRC_DIR = os.path.join(c2.SDK, 'Mods', NAME, 'data')
c2.BUILT = os.path.join(c2.SDK, 'BuiltMods', 'mods', NAME.lower(), 'data')
c2.OUT = c4.OUT = os.path.join(os.path.expanduser('~'), 'Documents', 'Red Alert 3', 'Mods', NAME)
c7.MAP_MOD = NAME + 'Map'

SAGE = os.path.join(c2.SDK, 'SageXML', 'Allied', 'Units')
UNIT = 'CNV_PhaseProbe'
c7.EXTRA_TEMPLATES[UNIT] = {'file': f'DATA:CNVUnits/Data/{UNIT}.xml', 'EditorSorting': 'UNIT'}
c7.EXTRA_OWN += [b'AttributeModifier:AttributeModifier_CNV_PhaseUnit', b'AttributeModifier:AttributeModifier_CNV_PhaseDeploy',
                 b'AttributeModifier:AttributeModifier_CNV_PhaseStructure',
                 b'AttributeModifier:AttributeModifier_CNV_PhaseTag',
                 b'AttributeModifier:AttributeModifier_CNV_PhaseCooldown',
                 b'WeaponTemplate:CNV_PhaseShell', b'WeaponTemplate:CNV_PhaseWarhead']

UNIT_TIME, STRUCTURE_TIME = os.environ.get('CNV_PHASE_UNIT', '8s'), os.environ.get('CNV_PHASE_STRUCTURE', '15s')
# range 400, just outside the defences' 350 (Tesla coil, Spectrum tower, Wave-force tower; the design had 350): at
# 350 it would stand inside a coil's range to fire. It deals no damage, so outranging towers is safe
RELOAD, RANGE = os.environ.get('CNV_PHASE_RELOAD', '30s'), 400
COOLDOWN_BIT = 'DOES_CONTAIN_TIBERIUM'           # a C&C3 bit no RA3 XML uses (as in CampNew34)
PHASE_STATUS = os.environ.get('CNV_PHASE_STATUS', 'UNATTACKABLE NO_ATTACK NON_AUTOACQUIRABLE IN_STASIS')
NO_PHASE = os.environ.get('CNV_NO_PHASE') == '1'
# 展开: the Guardian's painter toggle becomes deploy / pack up. Deployed (GENERIC_TOGGLE_STATE): IMMOBILE (鸣神's
# signal form) and the shell is its only weapon; packed: it drives and cannot fire. CNV_DEPLOY=0: always armed
DEPLOY = os.environ.get('CNV_DEPLOY', '1') == '1'
# CNV_SCENE: apoc (default) | hammer (a Hammer: do the Guardians' shells hurt it while it is out of time? run with
# CNV_PHASE_STATUS without NON_AUTOACQUIRABLE so they aim at it) | tower (a Soviet sentry gun and a power plant:
# the 15 s structure phase)
SCENE_KIND = os.environ.get('CNV_SCENE', 'apoc')


def nugget(modifier, include, owner=None):
    own = f'\n\t\t\t\tAttributeModifierOwnerName="{owner}"' if owner else ''
    return f'''			<AttributeModifierNugget Radius="10" PartitionFilterTestType="SPHERE"
				AttributeModifierName="{modifier}"{own}>
				<SpecialObjectFilter Rule="ANY" Relationship="ENEMIES" Include="{include}"/>
			</AttributeModifierNugget>
'''


PHASE = '' if NO_PHASE else (nugget('AttributeModifier_CNV_PhaseUnit', 'VEHICLE INFANTRY')
                             + nugget('AttributeModifier_CNV_PhaseStructure', 'STRUCTURE'))
DECL = f'''	<AttributeModifier id="AttributeModifier_CNV_PhaseUnit" Category="NONE" Duration="{UNIT_TIME}"
		StackingLimit="1" ObjectStatusToSet="{PHASE_STATUS}" Shader="ShaderOverride_ObjectsChronoRift">
		<Modifier Type="SPEED" Value="0%"/>
	</AttributeModifier>
	<AttributeModifier id="AttributeModifier_CNV_PhaseStructure" Category="NONE" Duration="{STRUCTURE_TIME}"
		StackingLimit="1" ObjectStatusToSet="{PHASE_STATUS}" Shader="ShaderOverride_ObjectsChronoRift">
	</AttributeModifier>
	<AttributeModifier id="AttributeModifier_CNV_PhaseTag" Category="NONE" Duration="0.1s">
	</AttributeModifier>
	<AttributeModifier id="AttributeModifier_CNV_PhaseDeploy" Category="NONE" ObjectStatusToSet="IMMOBILE">
		<Modifier Type="VISION" Value="100%"/>
	</AttributeModifier>
	<AttributeModifier id="AttributeModifier_CNV_PhaseCooldown" Category="NONE" Duration="{RELOAD}"
		StackingLimit="1" ObjectStatusToSet="{COOLDOWN_BIT}">
	</AttributeModifier>
	<WeaponTemplate id="CNV_PhaseWarhead" RadiusDamageAffects="ENEMIES"
		RequiredAntiMask="ANTI_GROUND ANTI_STRUCTURE ANTI_WATER" Flags="NOT_ATTRACTED_BY_MAGNETS">
		<Nuggets>
			<DamageNugget Damage="1.0" DamageType="CANNON" DamageFXType="ALLIED_CANNON" DeathType="EXPLODED"/>
{PHASE}		</Nuggets>
	</WeaponTemplate>
'''
# the 1 damage: with the phase modifiers only, the tank turned to the Apocalypse and never fired (bench 2026-10-20;
# auto-targeting seems to skip a weapon that cannot hurt its target)


def sub1(x, old, new):
    assert x.count(old) == 1, (old[:60], x.count(old))
    return x.replace(old, new, 1)


def shell_weapon():
    """The Guardian's cannon under our id: range 350, our warhead, the owner cooldown."""
    w = open(os.path.join(c2.SDK, 'SageXML', 'GlobalData', 'Weapon.xml'), encoding='utf-8').read()
    m = re.search(r'\t*<WeaponTemplate\s+id="AlliedAntiVehicleVehicleTech1Cannon".*?</WeaponTemplate>\n', w, re.S)
    x = m.group(0).replace('id="AlliedAntiVehicleVehicleTech1Cannon"', 'id="CNV_PhaseShell"')
    x = sub1(x, 'AttackRange="150.0"', f'AttackRange="{RANGE}.0"')
    x = sub1(x, 'CanFireWhileMoving="true"', f'CanFireWhileMoving="true"\n\t\tForbiddenFiringObjectStatus="{COOLDOWN_BIT}"')
    x = x.replace('WarheadTemplate="AlliedAntiVehicleVehicleTech1Warhead"', 'WarheadTemplate="CNV_PhaseWarhead"')
    cooldown = nugget('AttributeModifier_CNV_PhaseTag', 'VEHICLE INFANTRY STRUCTURE',
                      owner='AttributeModifier_CNV_PhaseCooldown')
    return sub1(x, '\t\t\t<InformTargetNugget />', cooldown + '\t\t\t<InformTargetNugget />')


def unit_xml():
    x = open(os.path.join(SAGE, 'AlliedAntiVehicleVehicleTech1.xml'), encoding='utf-8').read()
    x = sub1(x, 'id="AlliedAntiVehicleVehicleTech1"', f'id="{UNIT}"')
    x = sub1(x, 'EditorName="AlliedAntiVehicleVehicleTech1"', f'EditorName="{UNIT}"')
    x = sub1(x, 'Template="AlliedAntiVehicleVehicleTech1Cannon"', 'Template="CNV_PhaseShell"')
    # the Guardian sees 200: at 300 the tank turned to the Apocalypse and never fired (bench). The Athena sees 500
    x = sub1(x, 'VisionRange="200"', 'VisionRange="450"')
    if DEPLOY:
        x, n = re.subn(r'Template="CNV_PhaseShell"\s*ForbiddenObjectStatus="GENERIC_TOGGLE_STATE"/>\s*<Weapon\s*'
                       r'Ordering="SECONDARY_WEAPON"\s*Template="AlliedAntiVehicleVehicleTech1TargetPainter"\s*'
                       r'ObjectStatus="GENERIC_TOGGLE_STATE"/>',
                       'Template="CNV_PhaseShell"\n\t\t\t\t\t\tObjectStatus="GENERIC_TOGGLE_STATE"/>', x)
        assert n == 1
        x = sub1(x, 'AttributeModifier="AttributeModifier_TargetPaintVisionBonus"',
                 'AttributeModifier="AttributeModifier_CNV_PhaseDeploy"')
    x = sub1(x, '</AssetDeclaration>', DECL + shell_weapon() + '</AssetDeclaration>')
    with open(os.path.join(c26.DATA, UNIT + '.xml'), 'w', encoding='utf-8', newline='\r\n') as f:
        f.write(x.replace('\r\n', '\n'))


A = c28.A
SCENE = [(UNIT, (A[0], A[1] - 100), True),
         ('AlliedAntiVehicleVehicleTech1', (A[0] - 60, A[1] + 60), True),
         ('AlliedAntiVehicleVehicleTech1', (A[0] + 60, A[1] + 60), True),
         ('SovietAntiVehicleVehicleTech3', (A[0], A[1] + 200), False)]
if SCENE_KIND == 'hammer':
    SCENE[3] = ('SovietAntiVehicleVehicleTech1', (A[0], A[1] + 200), False)
# siege: three Tesla coils in a row (2000 hp, range 350, -75 power each; three power plants out of view north), six
# Guardians 400 south of the middle one, a phase tank on each flank 375-390 from an outer coil and 425+ from the
# middle one (so each auto-picks its outer coil). Bench actions: deploy each tank, send the Guardians at the middle
# coil. Baseline: CNV_NO_PHASE=1 (same clicks, the shells do nothing)
if SCENE_KIND == 'siege':
    SCENE = [(UNIT, (1000, 2330), True), (UNIT, (1380, 2315), True)]
    SCENE += [('AlliedAntiVehicleVehicleTech1', (x, y), True) for y in (2315, 2275) for x in (1120, 1180, 1240)]
    SCENE += [('SovietBaseDefenseAdvanced', p, False) for p in ((1010, 2705), (1180, 2715), (1350, 2705))]
    SCENE += [('SovietPowerPlant', (x, 2900), False) for x in (1000, 1180, 1360)]
if SCENE_KIND == 'tower':
    SCENE[3] = ('SovietBaseDefenseGround', (A[0], A[1] + 200), False)
    SCENE.append(('SovietPowerPlant', (A[0] + 220, A[1] + 330), False))

_generate = c6.edit


def generate(m):
    unit_xml()
    _generate(m)                                 # CampNew29's scene: factory, power plant, our tanks, Hammers
    objs = next(n for _, n in m.walk() if n.name == 'ObjectsList')
    head = lambda k: k.head[:60]                 # noqa: E731
    p1 = next(k for k in objs.kids if b'CNV_LightTank2' in head(k))
    s1 = next(k for k in objs.kids if b'SovietAntiVehicleVehicleTech1' in head(k))
    gone = [k for k in objs.kids if any(u in head(k) for u in (b'CNV_LightTank2', b'CNV_ShrinkVehicle', b'Allied',
                                                                 b'SovietAntiVehicleVehicleTech1'))
            and b'AlliedWarFactory' not in head(k) and b'AlliedPowerPlant' not in head(k)
            and b'AlliedConstructionYard' not in head(k)]
    objs.kids[:] = [k for k in objs.kids if k not in gone]
    for template, (x, y), ours in SCENE:
        pr, flags = mapxml.typed_props_of(m, p1 if ours else s1)
        objs.kids.append(mapxml.object_node(m, pr, flags, template, x, y, angle=math.pi / 2 if ours else -math.pi / 2,
                                            uniqueID=f'{template} {len(objs.kids)}'))
    print('CNV35: removed', len(gone), 'units;', len(SCENE), 'placed', '(no phase)' if NO_PHASE else '')


c6.edit = generate

if __name__ == '__main__':
    if c23.game_running():
        c2.OUT = c4.OUT = os.path.join(labpaths.WORK, 'staging', NAME)
        print('RA3 is running -> staging at', c4.OUT)
    c4.main()
