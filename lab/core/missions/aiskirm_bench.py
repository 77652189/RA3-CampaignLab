"""A small skirmish for the skirmish AI in the simulator (simai.py, tests/test_simai.py): the AI builds, makes units,
teams them up and goes out.

Same Niagara map and wake as benches/ai/production/scenes.py#aiopen_bench: the enemy (s1) is Allied with the stock AlliedBalanced personality, one
construction yard at the east base, woken at WAKE_AT the retail way with MONEY. Unlike aiopen the player has a base
worth attacking -- a yard, a war factory and a power plant on the west bank -- so the AI's attack states have
structures to pick (RequireUniqueTarget heuristics take one each) and its teams somewhere to go. No player units, no
scripts beyond the wake. Not run on the bench yet (no check): the readings it would give are the opening's
(aiopen) and when the first attack team leaves / reaches the west bank.

Facts: wake at, money.
"""
import math
import os

import labpaths
from modkit import resources
from maps import niagara
from modkit.parts import Mission, Script, Unit

JAV = 'AlliedAntiVehicleInfantry'
OUT_DIST = 1200.0                    # aiskjav's OUT: straight south of the yard on open grass (as aidefense_bench)
WAKE_AT, MONEY = 10.0, 50000        # the simulator's miners gather nothing: the AI lives on this
PERSONALITY = 'AIPersonalityDefinition:1AlliedBalanced'


# the AI's own teams, by the engine's names (published so checks may count them; nothing is written into the map):
# the pool 'defaultSkirmishTeam' + player (work/re/l/l4_states.md) and a strategic state's instances '%s_%s_%u_%u' (work/re/l/l4_states.md:
# state, a tactic string, two indices -- the tactic's id or its type is what checks g / h tell apart)
AI_TEAMS = {'pool': 'Soviet_1/defaultSkirmishTeamSoviet_1',
            'defense type': 'Soviet_1/LandDefense_MEDIUM_StaticDefense_0_0',
            'defense id': 'Soviet_1/LandDefense_MEDIUM_Defense_0_0',
            'attack type': 'Soviet_1/BalancedAttackGround_MEDIUM_DefenseAvoidanceAttack_0_0',
            'attack id': 'Soviet_1/BalancedAttackGround_MEDIUM_Attack_0_0'}
INDICES = ('0_1', '1_0', '0_2', '1_1')  # the other instances checks i / j count ('<state>_<type>_<a>_<b>')
AI_TEAMS.update({f'{k} {i}': v[:-len('0_0')] + i for k in ('defense type', 'attack type') for i in INDICES
                 for v in [AI_TEAMS[k]]})
# other strategic states 1AlliedBalanced runs at MEDIUM (SDK States/*.xml: state -> its tactic types), checks k / l
OTHER_STATES = {'overwhelm': 'BalancedAttackOverwhelm_MEDIUM_DefenseAvoidanceAttack_0_0',
                'bal defense': 'BalancedDefense_StaticDefense_0_0',
                'cleanup': 'BalancedCleanup_SimpleAttack_0_0',
                'cleanup 0_1': 'BalancedCleanup_SimpleAttack_0_1',
                'emergency': 'LandEmergencyDefense_MEDIUM_SimpleAttack_0_0',
                'scout': 'AlliedScout_DefenseAvoidanceAttack_0_0',
                'scout 2': 'AlliedScout_DefenseAvoidanceAttack_1_0',
                'escort': 'EscortMCV_StaticDefense_0_0',
                # Tactic id/type "Engineer"; the engine's name word is EngineerTactic (C's team log of aiskirmc:m)
                'capture tech': 'AlliedCaptureTech_MEDIUM_EngineerTactic_0_0'}
AI_TEAMS.update({k: 'Soviet_1/' + v for k, v in OTHER_STATES.items()})


def ai_map(base, library=True, player='Soviet_1'):
    """`base` (a map module) with AI_TEAMS published (review 1122ss #1: one in TEAMS read 0 members, not absent); library=False also empties `player`'s script library list: the
    container gives Player_2 and Soviet_1/2/3 Lib_Skirmish_Setup, whose start-up scripts (MAKE_BASE,
    UNIT_AI_TRANSFER_ALL, USE_REPAIRS 1 ...) run at frame 0, before this mission's own wake (handoff.md round 135).
    Same trick as engine_scripts9 _libraries."""
    import types
    import mapstudy
    mod = types.ModuleType(base.__name__)
    mod.__dict__.update({k: v for k, v in vars(base).items() if not k.startswith('__')})
    mod.AI_TEAMS = dict(AI_TEAMS)      # not TEAMS: those are the map's own, a team with an instance (Sim.active)
    if not library:
        mod.LIBRARIES = dict(getattr(base, 'LIBRARIES', {}), **{player: ()})    # what model.libraries reads (line A)

        def terrain(m):
            pictures = base.terrain(m)
            names = [''] + list(mapstudy.players(m))
            libs = [n for _, n in m.walk() if n.name == 'LibraryMaps']
            libs[names.index(player)].head = bytes(4)
            return pictures
        mod.terrain = terrain
    return mod


EAST_ORE = (4225.0, 3040.0)           # aiskirmr: the east field's two nodes (niagara, measured: 4173,2987 / 4279,3093)
FLIP_NEAR = 300.0


def flipped(mod, centre=EAST_ORE, near=FLIP_NEAR, angle=math.pi):
    """`mod` with the ore nodes within `near` of `centre` turned to `angle` (aiskirmr, B190 F2: is a node's default
    refinery spot straight ahead of its facing? measured has every node at 0)."""
    import dataclasses
    import types
    cp = types.ModuleType(mod.__name__)
    cp.__dict__.update({k: v for k, v in vars(mod).items() if not k.startswith('__')})
    cp.OBJECTS = [dataclasses.replace(o, angle=angle) if o.template == 'OreNode'
                  and math.hypot(o.x - centre[0], o.y - centre[1]) <= near else o for o in mod.OBJECTS]
    return cp


EXPIRE_PID = 'CNVExpire'              # aiskexp: 1AlliedBalanced with SecondsTillTargetsExpire changed (Base writes 5)


def expire_xml(secs):
    """A personality = 1AlliedBalanced (SDK Personalities/AlliedBalanced.xml) with SecondsTillTargetsExpire=`secs`
    (XSD default 15, BasePersonality.xml writes 5): the slot re-pick interval of l4_states.md 1.2."""
    return '\n'.join([
        '<?xml version="1.0" encoding="utf-8"?>',
        '<AssetDeclaration xmlns="uri:ea.com:eala:asset" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">',
        '  <Tags></Tags>',
        '  <Includes>',
        '    <Include type="instance" source="DATA:SkirmishAI/Personalities/AlliedBalanced.xml" />',
        '  </Includes>',
        f'  <AIPersonalityDefinition id="{EXPIRE_PID}" PersonalityType="{EXPIRE_PID}" inheritFrom="1AlliedBalanced"'
        f' SecondsTillTargetsExpire="{secs:g}"/>',
        '</AssetDeclaration>', ''])


POWER_PID = 'CNVPower'                # aiskpw0 / aiskpw3: 1AlliedBalanced with DesiredExcessPowerBuffer changed (x)


def power_xml(buffer):
    """A personality = 1AlliedBalanced with DesiredExcessPowerBuffer=`buffer` (XSD default 0; BasePersonality.xml
    writes 100, DefaultPersonality.xml 10). B handoff 123: after the opening (power 250 = yard 50 + two plants, drain
    175) the AI builds a 3rd and 4th AlliedPowerPlant; the buffer is the candidate for NonPathDependentStructure's
    POWER line."""
    return '\n'.join([
        '<?xml version="1.0" encoding="utf-8"?>',
        '<AssetDeclaration xmlns="uri:ea.com:eala:asset" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">',
        '  <Tags></Tags>',
        '  <Includes>',
        '    <Include type="instance" source="DATA:SkirmishAI/Personalities/AlliedBalanced.xml" />',
        '  </Includes>',
        f'  <AIPersonalityDefinition id="{POWER_PID}" PersonalityType="{POWER_PID}" inheritFrom="1AlliedBalanced"'
        f' DesiredExcessPowerBuffer="{buffer}"/>',
        '</AssetDeclaration>', ''])


PT_PID, PT_TYPE = 'CNVPtId', 'CNVPtType'   # aiskpt / aiskpti (check pt): a personality's id and its PersonalityType


def ptype_xml(write_type=True):
    """aiskpt: 1AlliedBalanced under the id PT_PID whose PersonalityType is PT_TYPE (not its id: in retail and our
    own data the two are always the same); aiskpti: the same id with no PersonalityType written (does it inherit
    1AlliedBalanced's?). D59 (work/re/d/d59_b_fields.md 1): PLAYER_IS_HUMAN_OR_AI_PERSONALITY compares the AI's
    PersonalityType, not the asset id."""
    ptype = f' PersonalityType="{PT_TYPE}"' if write_type else ''
    return '\n'.join([
        '<?xml version="1.0" encoding="utf-8"?>',
        '<AssetDeclaration xmlns="uri:ea.com:eala:asset" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">',
        '  <Tags></Tags>',
        '  <Includes>',
        '    <Include type="instance" source="DATA:SkirmishAI/Personalities/AlliedBalanced.xml" />',
        '  </Includes>',
        f'  <AIPersonalityDefinition id="{PT_PID}"{ptype} inheritFrom="1AlliedBalanced"/>',
        '</AssetDeclaration>', ''])


MT_PID, MT_STATE = 'CNVMinT', 'CNVMinTBuild'   # aiskmt / aiskmto (check mt): BuildEntry.MinTime on a TECH entry
MT_TECH = 'AlliedTechStructure'       # TECH, needs an airfield + a refinery (SDK Allied/Structures, GameDependency)
MT_TIMES = {'aiskmt': (150, 151), 'aiskmto': (250, 151)}   # build -> (MinTime, ForceTime), seconds
MT_CONST = ('AlliedBaseDefense', 300)   # aiskmtc: the state's one entry is this tower, CONSTANT Score 300
MT_OWNED = (('AlliedAirfield', 'east airfield'), ('AlliedRefinery', 'east refinery'))   # s1's from s0, by site
# + three power plants (+300): without them the opening's buildings and these two draw 275 against 250 and the
# tech building's 75 never passes the power gate (work/re/l/l4_buildstate.md "电力门"; first aiskmt run, B handoff 154)
MT_POWER = ((-300.0, -150.0), (-300.0, -350.0), (-500.0, -250.0))   # from the east base (D's aiskcapp spots + one)
MT_POWER_MORE = ((-500.0, -450.0), (-700.0, -150.0), (-700.0, -350.0))   # aiskmt0 (D82 G1): three more


def mintime_xml(min_time, force_time, build=MT_TECH, const=MT_CONST[0], score=MT_CONST[1], power_adv=None,
                eff=None):
    """1AlliedBalanced plus one ConstantHeuristic build state of its own with one entry MT_TECH TECH MinTime /
    ForceTime (retail writes MinTime on TECH / UPGRADE_TECH entries only, SDK States/AlliedBaseStates.xml; ForceTime
    is the XSD's, default 99999s). D59 (work/re/d/d59_b_fields.md 3): t = seconds since the AI woke; t < MinTime -> 0,
    t > ForceTime -> 200 (forced), between -> 140 or 0 by efficiency. aiskmto writes ForceTime < MinTime: which gate
    comes first? The stock tech state (MinTime 360 s at MEDIUM) cannot build it earlier. min_time None (aiskmtc,
    H2 of B handoff 154): the entry is MT_CONST instead -- a building with no prerequisite at a constant 300: does
    a building entry of the AI's own state reach the yard at all? build: aiskmtt puts the TECH entry (MinTime 200 /
    ForceTime 201) on that same tower -- TECH's own gate without the tech building's prerequisites. const: the
    CONSTANT entry's building (aiskmtk: the tech building itself at CONSTANT 300 -- past TECH's evaluator, does the
    yard's general gate take it? D round 82)."""
    return '\n'.join([
        '<?xml version="1.0" encoding="utf-8"?>',
        '<AssetDeclaration xmlns="uri:ea.com:eala:asset" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">',
        '  <Tags></Tags>',
        '  <Includes>',
        '    <Include type="instance" source="DATA:SkirmishAI/Personalities/AlliedBalanced.xml" />',
        '  </Includes>',
        f'  <AIBuildStateDefinition id="{MT_STATE}">',
        '    <Heuristic>',
        '      <ConstantHeuristic/>',
        '    </Heuristic>',
        (f'    <BuildEntry Build="{const}" Heuristic="CONSTANT" Score="{score}"/>' if min_time is None else
         f'    <BuildEntry Build="{build}" Heuristic="TECH" MinTime="{min_time}s" ForceTime="{force_time}s"/>'),
        '  </AIBuildStateDefinition>',
        f'  <AIPersonalityDefinition id="{MT_PID}" PersonalityType="{MT_PID}" inheritFrom="1AlliedBalanced"'
        + ('' if power_adv is None else f' BuildTechMinPowerAdvantage="{power_adv}"')
        + ('' if eff is None else f' BuildTechEfficiencyThreshold="{eff}"') + '>',
        f'    <BuildState id="{MT_STATE}" State="{MT_STATE}" Difficulty="EASY MEDIUM HARD BRUTAL"/>',
        '  </AIPersonalityDefinition>',
        '</AssetDeclaration>', ''])


UMOD_PID = 'CNVUMod'                  # aiskmod: 1AlliedBalanced plus UnitModifier lines (check u)
UMOD_ZERO = ('AlliedAntiInfantryInfantry', 'AlliedAntiVehicleInfantry')   # Peacekeeper, Javelin soldier


def umod_xml(zero):
    """A personality = 1AlliedBalanced with <UnitModifier Unit=x OffensiveModifier=0 DefensiveModifier=0/> for each x
    in `zero` (all difficulties). The model (private ai/teams.py UnitBuilder, l4_unitbuilder.md 6 / round 35): the
    modifier scales only the builder's score (work/re/l/l4_unitbuilder.md), which shapes the draw only under a UnitBuilderUnitChoiceStrategy -- no
    SDK personality has one, so the barracks still draws the zeroed units uniformly."""
    return '\n'.join([
        '<?xml version="1.0" encoding="utf-8"?>',
        '<AssetDeclaration xmlns="uri:ea.com:eala:asset" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">',
        '  <Tags></Tags>',
        '  <Includes>',
        '    <Include type="instance" source="DATA:SkirmishAI/Personalities/AlliedBalanced.xml" />',
        '  </Includes>',
        f'  <AIPersonalityDefinition id="{UMOD_PID}" PersonalityType="{UMOD_PID}" inheritFrom="1AlliedBalanced">',
        *[f'    <UnitModifier Unit="{u}" OffensiveModifier="0" DefensiveModifier="0"/>' for u in zero],
        '  </AIPersonalityDefinition>',
        '</AssetDeclaration>', ''])


DEFPREF_PID = 'CNVDefPref'            # aiskvd0 / aiskvd9 (check z): 1AlliedBalanced plus UnitBuilderOverallDefensivePreference


def defpref_xml(value, field='UnitBuilderOverallDefensivePreference'):
    """1AlliedBalanced, nothing else changed, with field=value on the definition."""
    return '\n'.join([
        '<?xml version="1.0" encoding="utf-8"?>',
        '<AssetDeclaration xmlns="uri:ea.com:eala:asset" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">',
        '  <Tags></Tags>',
        '  <Includes>',
        '    <Include type="instance" source="DATA:SkirmishAI/Personalities/AlliedBalanced.xml" />',
        '  </Includes>',
        f'  <AIPersonalityDefinition id="{DEFPREF_PID}" PersonalityType="{DEFPREF_PID}" inheritFrom="1AlliedBalanced"'
        f' {field}="{value}">',
        '  </AIPersonalityDefinition>',
        '</AssetDeclaration>', ''])


ACCT_PID = 'CNVAcct'                  # aiskacp / aiskacd: 1AlliedBalanced rebuilt with its opening's Account changed
# 1AlliedBalanced's own strategic-state lines (SDK Personalities/AlliedBalanced.xml lines 46-68, copied as written)
BALANCED_STATES = (
    ('BalancedDefense', 'EASY MEDIUM HARD BRUTAL'), ('BalancedCleanup', 'EASY MEDIUM HARD'),
    ('AlliedScout', 'MEDIUM HARD BRUTAL'), ('ACVHarrassment', 'HARD BRUTAL'),
    ('BalancedAttackGround', 'HARD BRUTAL'), ('BalancedAttackWater', 'HARD BRUTAL'),
    ('BalancedAttackOverwhelm', 'HARD BRUTAL'), ('BalancedAttackGround_MEDIUM', 'MEDIUM'),
    ('BalancedAttackWater_MEDIUM', 'MEDIUM'), ('BalancedAttackOverwhelm_MEDIUM', 'MEDIUM'),
    ('BalancedAttackGround_EASY', 'EASY'), ('BalancedAttackWater_EASY', 'EASY'))
# retail AlliedStandard (SDK OpeningMoves/AlliedOpeningMoves.xml), the Time 10s line's Account left to the variant
STANDARD = ('<Order Build="AlliedBarracks" />', None, '<Order Build="AlliedPowerPlant" />',
            '<Order Build="AlliedRefinery" />', '<Order Build="AlliedRefinery" />', '<Order Build="AlliedPowerPlant" />',
            '<Order Build="AlliedWarFactory" />', *['<Order Build="AlliedAntiInfantryVehicle_Ground" />'] * 3,
            '<Order Time="120s" />')


def acct_xml(account):
    """1AlliedBalanced rebuilt on its parent AlliedCoopBaseSkirmishPersonality (which has no OpeningMove), with one
    opening = retail AlliedStandard except `<Order Time="10s" Account=account Deposit="2000"/>` (retail: PRODUCTION).
    Rebuilt, not inheritFrom 1AlliedBalanced: its five OpeningMove lines have no id to remove. The model (private
    ai/player.py UNIT_ACCOUNT): the barracks spends the PRODUCTION account only; the opening's budget gives it 0 %, so a
    DEFENSE deposit leaves the barracks idle until the opening ends (~120 s after the wake)."""
    orders = [o or f'<Order Time="10s" Account="{account}" Deposit="2000" />' for o in STANDARD]
    return '\n'.join([
        '<?xml version="1.0" encoding="utf-8"?>',
        '<AssetDeclaration xmlns="uri:ea.com:eala:asset" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"'
        ' xmlns:xai="uri:ea.com:eala:asset:instance">',
        '  <Tags></Tags>',
        '  <Includes>',
        '    <Include type="instance" source="DATA:SkirmishAI/Personalities/AlliedCoopBaseSkirmishPersonality.xml" />',
        '  </Includes>',
        '  <SkirmishOpeningMove id="CNVAcctOpen" Side="PlayerTemplate:Allies">',
        *[f'    {o}' for o in orders],
        '  </SkirmishOpeningMove>',
        f'  <AIPersonalityDefinition id="{ACCT_PID}" PersonalityType="{ACCT_PID}"'
        ' inheritFrom="AlliedCoopBaseSkirmishPersonality" SkirmishPersonality="true">',
        '    <OpeningMove Name="CNVAcctOpen" Weight="100%" Difficulty="EASY MEDIUM HARD BRUTAL"/>',
        '    <StrategicState id="Cleanup" xai:joinAction="Remove"/>',
        *[f'    <StrategicState id="{s}" State="{s}" Difficulty="{d}"/>' for s, d in BALANCED_STATES],
        '  </AIPersonalityDefinition>',
        '</AssetDeclaration>', ''])


NEW_PK = 'CNVNewPK'                   # aisknew / aisknew2 (check y): retail Peacekeeper under a new id = "a unit of ours"
NEW_BARRACKS = 'CNVAIBarracks'        # retail AlliedBarracks copied with a NEW_PK button (units/production.py), s1's
NEW_PID, NEW_STATE = 'CNVNew', 'CNVNewBuild'
NEW_AT = (0.0, 300.0)                 # the copied barracks, from the east base (clear of the yard)


DEAR_PK = 'CNVDearPK'                 # aiskcu / aiskcs (check yc): the Peacekeeper at build cost DEAR_COST, a unit that is
DEAR_BARRACKS = 'CNVAIBarracks2'      # never affordable, built from a second copied barracks; the personality lists it
DEAR_COST = 100000                    # in the build state, aiskcs also counts it as a structure for build purposes
DEAR_AT = (-300.0, 300.0)             # the second copied barracks, from the east base (clear of the first and the yard)


def new_pk(uid=NEW_PK, cost=None):
    """The Peacekeeper (SDK Allied/Units/AlliedAntiInfantryInfantry.xml) under NEW_PK, nothing else changed: the way a
    level's own unit reaches the game (its own template, built from a copied barracks). uid / cost (aiskcu, aiskcs):
    another id, and the build cost's Amount replaced."""
    import os
    import labpaths
    from modkit.parts import Unit
    path = os.path.join(labpaths.SDK3, 'SageXML', 'Allied', 'Units', 'AlliedAntiInfantryInfantry.xml')
    x = open(path, encoding='utf-8').read()
    for old in ('id="AlliedAntiInfantryInfantry"', 'EditorName="AlliedAntiInfantryInfantry"'):
        assert x.count(old) == 1, old
        x = x.replace(old, old.replace('AlliedAntiInfantryInfantry', uid))
    if cost is not None:
        old = '<BuildCost Account="=$ACCOUNT_ORE" Amount="200"/>'
        assert x.count(old) == 1, old
        x = x.replace(old, old.replace('"200"', f'"{cost}"'))
    return Unit(uid, x, what='对照：原版维和换了 id（AI 会不会造"我们的"单位）')


# aiskblk* (check y): the new state's NEW_PK entry gets a BlockIfThingNearFactory filter (SDK States/AlliedBaseStates.xml
# writes it on the barracks' BEST_UNIT_EXPECTED entries: Rule ANY Relationship ENEMIES, IncludeThing dogs / bears),
# here NEUTRAL so nobody fights the blocker; build -> (blocker template, its distance north of the copied barracks)
BLOCK = {'near': ('SovietScoutInfantry', 120.0),      # bear radius 5: inside the default 150
         'far': ('SovietScoutInfantry', 400.0),       # outside
         'radius': ('AlliedPowerPlant', 190.0)}       # centre outside 150, inside 150 + the plant's ~54 circle


OFF_FLAG = 'CNVNever'                 # aiskoff (check y): a flag no script sets -> the new state's heuristic is 0


def new_xml(cap=None, block=None, off=False, dear=None, unitcap=None):
    """1AlliedBalanced plus one build state of its own (CNVNewBuild: ConstantHeuristic, BuildEntry NEW_PK FEWEST_UNIT,
    the shape of SDK States/AlliedBaseStates.xml AlliedBarracksBuildState_FEWEST) -- what a level's personality would
    need to list for the AI to build a unit of ours (B handoff 126). cap (aiskcap): + a SpecificUnitCap on NEW_PK at
    all four difficulties, a unit no parent personality caps (after the BuildState lines, as retail writes them).
    off (aiskoff): the heuristic is a ScriptedFlagHeuristic on a flag nobody sets (0 for good) -- NEW_PK stays listed
    in a build state that never builds, so a new Peacekeeper can only come from the unit builder (B handoff 151).
    dear (aiskcu / aiskcs): the state has a second entry DEAR_PK CONSTANT 1; dear == 'cs' also writes the personality's
    CountAsStructureForBuildPurposesFilter as BasePersonality.xml does, plus IncludeThing DEAR_PK (xsd: after the
    BuildState / SpecificUnitCap lines). unitcap (aiskucn): UnitCap lines (Cap, Difficulty), before the BuildState
    line as the xsd orders them."""
    caps = [] if cap is None else [
        f'    <SpecificUnitCap Unit="{NEW_PK}" Cap="{cap}" Difficulty="EASY MEDIUM HARD BRUTAL"/>']
    return '\n'.join([
        '<?xml version="1.0" encoding="utf-8"?>',
        '<AssetDeclaration xmlns="uri:ea.com:eala:asset" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">',
        '  <Tags></Tags>',
        '  <Includes>',
        '    <Include type="instance" source="DATA:SkirmishAI/Personalities/AlliedBalanced.xml" />',
        f'    <Include type="all" source="DATA:CNVUnits/Data/{NEW_PK}.xml" />',
        *([f'    <Include type="all" source="DATA:CNVUnits/Data/{DEAR_PK}.xml" />'] if dear else []),
        '  </Includes>',
        f'  <AIBuildStateDefinition id="{NEW_STATE}">',
        '    <Heuristic>',
        f'      <ScriptedFlagHeuristic FlagName="{OFF_FLAG}"/>' if off else '      <ConstantHeuristic/>',
        '    </Heuristic>',
        *([f'    <BuildEntry Build="{NEW_PK}" Heuristic="FEWEST_UNIT"/>'] if block is None else [
            f'    <BuildEntry Build="{NEW_PK}" Heuristic="FEWEST_UNIT">',
            '      <BlockIfThingNearFactory Rule="ANY" Relationship="NEUTRAL">',
            f'        <IncludeThing>{BLOCK[block][0]}</IncludeThing>',
            '      </BlockIfThingNearFactory>',
            '    </BuildEntry>']),
        *([f'    <BuildEntry Build="{DEAR_PK}" Heuristic="CONSTANT" Score="1"/>'] if dear else []),
        '  </AIBuildStateDefinition>',
        f'  <AIPersonalityDefinition id="{NEW_PID}" PersonalityType="{NEW_PID}" inheritFrom="1AlliedBalanced">',
        *[f'    <UnitCap Cap="{c}" Difficulty="{d}"/>' for c, d in (unitcap or ())],
        f'    <BuildState id="{NEW_STATE}" State="{NEW_STATE}" Difficulty="EASY MEDIUM HARD BRUTAL"/>',
        *caps,
        *(['    <CountAsStructureForBuildPurposesFilter Rule="ANY" Include="STRUCTURE UNPACKS_INTO_BUILDING">',
           '      <ExcludeThing>AlliedMiner</ExcludeThing>',
           '      <ExcludeThing>SovietSurveyor</ExcludeThing>',
           '      <ExcludeThing>JapanRefineryEgg</ExcludeThing>',
           f'      <IncludeThing>{DEAR_PK}</IncludeThing>',
           '    </CountAsStructureForBuildPurposesFilter>'] if dear == 'cs' else []),
        '  </AIPersonalityDefinition>',
        '</AssetDeclaration>', ''])


NEW_JAV = 'CNVNewJav'                 # aiskrand / aiskdiff (check s): the Javelin soldier under a new id, the same way
RAND_PID, RAND_STATE = 'CNVRand', 'CNVRandBuild'
DIFF_PID = 'CNVDiff'
SCORE_PID = 'CNVScore'                # aisksp / aisksj (check s): two CONSTANT entries, Score 1000 / 1


def new_jav():
    """The Javelin soldier (SDK Allied/Units/AlliedAntiVehicleInfantry.xml) under NEW_JAV, as new_pk."""
    import os
    import labpaths
    from modkit.parts import Unit
    path = os.path.join(labpaths.SDK3, 'SageXML', 'Allied', 'Units', 'AlliedAntiVehicleInfantry.xml')
    x = open(path, encoding='utf-8').read()
    for old in ('id="AlliedAntiVehicleInfantry"', 'EditorName="AlliedAntiVehicleInfantry"'):
        assert x.count(old) == 1, old
        x = x.replace(old, old.replace('AlliedAntiVehicleInfantry', NEW_JAV))
    return Unit(NEW_JAV, x, what='对照：原版标枪换了 id（随机打分 / 难度门）')


def _two_new_xml(pid, states):
    """1AlliedBalanced plus build states of its own: states = [(id, difficulty, [BuildEntry attribute strings])]."""
    out = ['<?xml version="1.0" encoding="utf-8"?>',
           '<AssetDeclaration xmlns="uri:ea.com:eala:asset" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">',
           '  <Tags></Tags>',
           '  <Includes>',
           '    <Include type="instance" source="DATA:SkirmishAI/Personalities/AlliedBalanced.xml" />',
           f'    <Include type="all" source="DATA:CNVUnits/Data/{NEW_PK}.xml" />',
           f'    <Include type="all" source="DATA:CNVUnits/Data/{NEW_JAV}.xml" />',
           '  </Includes>']
    for sid, _, entries in states:
        out += [f'  <AIBuildStateDefinition id="{sid}">', '    <Heuristic>', '      <ConstantHeuristic/>',
                '    </Heuristic>', *[f'    <BuildEntry {e}/>' for e in entries], '  </AIBuildStateDefinition>']
    out.append(f'  <AIPersonalityDefinition id="{pid}" PersonalityType="{pid}" inheritFrom="1AlliedBalanced">')
    out += [f'    <BuildState id="{sid}" State="{sid}" Difficulty="{d}"/>' for sid, d, _ in states]
    out += ['  </AIPersonalityDefinition>', '</AssetDeclaration>', '']
    return '\n'.join(out)


def rand_xml():
    """aiskrand: one ConstantHeuristic state, NEW_PK RANDOM_UNIT 0%..30% and NEW_JAV RANDOM_UNIT "30".."100" -- the
    second written without '%' as retail AlliedBarracksBuildState_RANDOM is (SDK States/AlliedBaseStates.xml), so
    the bench tells whether a bare 30 is 30 % or 30 (never under a [0, 1) roll)."""
    return _two_new_xml(RAND_PID, [(RAND_STATE, 'EASY MEDIUM HARD BRUTAL',
                                    [f'Build="{NEW_PK}" Heuristic="RANDOM_UNIT" PercentLow="0%" PercentHigh="30%"',
                                     f'Build="{NEW_JAV}" Heuristic="RANDOM_UNIT" PercentLow="30" PercentHigh="100"'])])


def diff_xml():
    """aiskdiff: NEW_PK FEWEST_UNIT in a state hung at HARD only, NEW_JAV FEWEST_UNIT in one hung at MEDIUM only
    (the bench's skirmish AI plays MEDIUM): BuildState.Difficulty gates the state."""
    return _two_new_xml(DIFF_PID, [('CNVHardBuild', 'HARD', [f'Build="{NEW_PK}" Heuristic="FEWEST_UNIT"']),
                                   ('CNVMedBuild', 'MEDIUM', [f'Build="{NEW_JAV}" Heuristic="FEWEST_UNIT"'])])


def score_xml(jav):
    """aisksp / aisksj: one ConstantHeuristic state, NEW_PK and NEW_JAV both CONSTANT, Score 1000 on NEW_JAV if jav
    else on NEW_PK and 1 on the other -- does the higher Score win the one barracks every evaluation?"""
    hi, lo = (NEW_JAV, NEW_PK) if jav else (NEW_PK, NEW_JAV)
    return _two_new_xml(SCORE_PID, [('CNVScoreBuild', 'EASY MEDIUM HARD BRUTAL',
                                     [f'Build="{NEW_PK}" Heuristic="CONSTANT" Score="{1000 if hi == NEW_PK else 1}"',
                                      f'Build="{NEW_JAV}" Heuristic="CONSTANT" Score="{1000 if hi == NEW_JAV else 1}"'])])


AIDATA = 'AIData:AIData'              # aiskad / aiskfon / aiskfof (check a / fm): the global AIData under its retail id
# canary: the team maker's poll handles at most Optimization_NumTeamsToRecruit teams a frame, none at <= 0 (l4_recruit)
AIDATA_RUNS = {'aiskad': {'Optimization_NumTeamsToRecruit': '0'},
               'aiskfon': {'UseFormations': 'true'},     # retail's value, through the same override (the control)
               'aiskfof': {'UseFormations': 'false'},
               # aiskna: the nine fields no reader was found for (l4_aidata_readers), at extremes; must read as aiskfon
               'aiskna': {'WallHeight': '500', 'RotateSkirmishBases': 'false', 'MinDistanceForGroup': '5000.0',
                          'FormationEnemyDistance': '5000.0', 'AICrushesInfantry': 'false',
                          'FormationColumnWidth': '600.0', 'FormationSquadSpacing': '600.0', 'MaxSquadWidth': '1',
                          'ChaseFromBehindLimit': '5000.0'},
               'aiskmrd': {'MaxRecruitDistance': '1.0'},   # read fields, one at a time against aiskfon
               'aiskts': {'TeamSeconds': '600'},
               # aiskwp: the five read only by Generals' AIPlayer team building (select / build-specific / afford)
               'aiskwp': {'ResourcesWealthy': '0', 'ResourcesPoor': '100000', 'TeamWealthyMod': '100.0',
                          'TeamPoorMod': '100.0', 'TeamResourcesToBuild': '100.0'},
               # aiskot / aiskoe / aiskoc: the five Optimization_ cache times / per-frame counts at extremes, split
               # (readers: work/re l4_aidata_readers; all five at once read as aiskoe, B 11-27)
               'aiskot': {'Optimization_TimeToCacheCanEnterTransport': '3600s'},
               'aiskoe': {'Optimization_NumEfficiencyUpdates': '0'},
               'aiskoe1': {'Optimization_NumEfficiencyUpdates': '1'},   # aiskoe1 / aiskoci0: one off stock, the
               'aiskoci0': {'Optimization_TimeToCacheCanReachImmobileTarget': '0s'},   # other way (B 11-28)
               # aiskocm / aiskoci / aiskock: the three that at once read off stock (aiskoc), one at a time
               'aiskocm': {'Optimization_TimeToCacheCanReachMobileTarget': '3600s'},
               'aiskoci': {'Optimization_TimeToCacheCanReachImmobileTarget': '3600s'},
               'aiskock': {'Optimization_TacticsEmergencyKickPeriod': '3600s'},
               # aiskrd / aiskru: the read fields not yet benched at extremes, the AI / group layer and the unit layer
               'aiskrd': {'ForceSkirmishAI': 'true', 'WaitForOthers': 'true', 'HordesWaitForHordes': 'false',
                          'AttackMoveUsesFormations': 'false', 'FormationRowDepth': '600.0', 'NarrowPassageScale': '5.0',
                          'CastleSiegeStandBackDistance': '5000.0', 'AIDozerBoredRadiusModifier': '20.0'},
               'aiskru': {'RepulsedDistance': '2000.0', 'EnableRepulsors': 'false', 'WadeWaterDepth': '30.0',
                          'DeepWaterDepth': '1.0', 'AttackUsesLineOfSight': 'false'},
               'aiskgf': {'SkirmishGroupFudgeValue': '200.0'},   # stock 4: x5 units = a 1000 waypoint radius
               # aiskn1 / aiskn10: the poll's per-pass cap at 1 against 10 (stock), both with the teams host
               'aiskn1': {'Optimization_NumTeamsToRecruit': '1'},
               'aiskn10': {'Optimization_NumTeamsToRecruit': '10'}}
# aiskga (check fm): GathererTemplate, the ArmyDefinition field no reader was found for (work/re b1126_armydef), made
# the Peacekeeper; stock AIData beside it. Read anywhere, the miners or the Peacekeepers would read off aiskfon's
GATHERER_RUN = {'AlliedArmy': {'GathererTemplate': 'AlliedAntiInfantryInfantry'}}
# aiskew (check fm): EnergyProducer (its one reader resolves it and drops it) made the wall piece, WallPiece (every AI
# brain gathers them, the use not read) made the barracks the AI builds; must read as aiskfon
ENERGY_WALL_RUN = {'AlliedArmy': {'EnergyProducer': 'AlliedWallPiece', 'WallPiece': 'AlliedBarracks'}}


class AIDataPack:
    """The SDK's SkirmishAI/AIData.xml (id AIData) with the attributes of `changes` rewritten, plus each ArmyDefinition
    of `army` ({id: {attribute: value}}, from the SDK's ArmyDef*.xml) rewritten the same way, compiled as a static pack
    (Mission.statics): splice_assets puts them over retail's in the global stream. The map stream's same-id copy
    (Mission.replaces, aiskad 11-12) did not take."""
    FOLDER = 'CNVAIData'
    files = ()

    def __init__(self, changes, army=None):
        self.changes = dict(changes)
        self.army = {k: dict(v) for k, v in (army or {}).items()}

    def xml(self):
        import glob
        import re

        def rewrite(xml, changes):
            for k, v in changes.items():
                xml, n = re.subn(rf'(\s{k}=)"[^"]*"', rf'\1"{v}"', xml)
                assert n == 1, (k, n)
            return xml
        folder = os.path.join(labpaths.SDK3, 'SageXML', 'SkirmishAI')
        with open(os.path.join(folder, 'AIData.xml'), encoding='utf-8') as f:
            xml = rewrite(f.read(), self.changes)
        for aid, changes in self.army.items():
            texts = [open(p, encoding='utf-8-sig').read() for p in glob.glob(os.path.join(folder, 'ArmyDef*.xml'))]
            block, = [b for t in texts for b in re.findall(r'<ArmyDefinition\b.*?</ArmyDefinition>', t, re.S)
                      if f'id="{aid}"' in b]
            xml = xml.replace('</AssetDeclaration>', rewrite(block, changes) + '\n</AssetDeclaration>')
        return xml

    @property
    def include(self):          # written on first use (the build): the offline contract never writes the SDK
        data = os.path.join(labpaths.SDK3, 'Mods', self.FOLDER, 'Data')
        os.makedirs(data, exist_ok=True)
        with open(os.path.join(data, 'aidata.xml'), 'w', encoding='utf-8', newline='\r\n') as f:
            f.write(self.xml())
        return f'DATA:{self.FOLDER}/Data/aidata.xml'

    def check(self, files):
        """A spliced global stream carries our AIData and ArmyDefinitions (they replaced retail's)."""
        from ra3voice import manifest, refpack
        unpack = lambda b: refpack.decompress(b) if refpack.is_refpack(b) else b
        for name in [AIDATA] + [f'ArmyDefinition:{a}' for a in self.army]:
            where = [n for n, b in files if n.lower().startswith('data\\global') and n.lower().endswith('.manifest')
                     and any(a.name == name for a in manifest.parse(unpack(b)))]
            assert where, f'{name} is in no spliced global stream: the override never reaches the game'
            print(f'aidata: {name} spliced into {where}')


UC_PID = 'CNVUnitCap'                 # aiskuc (check uc): 1AlliedBalanced plus two UnitCap lines
UC_CAPS = ((3, 'MEDIUM'), (1, 'EASY HARD BRUTAL'))   # the bench plays MEDIUM: 3 counts, 1 must be skipped


def unitcap_xml(caps=UC_CAPS):
    """1AlliedBalanced plus UnitCap lines (no SDK parent of it writes one; AlliedCoopBaseCampaignPersonality writes
    Cap 100 at all four). Engine (work/re l4_unitbuilder.md 1, l4_buildstate.md): the smallest Cap of the lines whose
    difficulty bit matches; the unit builder and the build states' unit entries both stop while the AI owns strictly
    more units than it; structures are not capped."""
    return '\n'.join([
        '<?xml version="1.0" encoding="utf-8"?>',
        '<AssetDeclaration xmlns="uri:ea.com:eala:asset" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">',
        '  <Tags></Tags>',
        '  <Includes>',
        '    <Include type="instance" source="DATA:SkirmishAI/Personalities/AlliedBalanced.xml" />',
        '  </Includes>',
        f'  <AIPersonalityDefinition id="{UC_PID}" PersonalityType="{UC_PID}" inheritFrom="1AlliedBalanced">',
        *[f'    <UnitCap Cap="{c}" Difficulty="{d}"/>' for c, d in caps],
        '  </AIPersonalityDefinition>',
        '</AssetDeclaration>', ''])


INERT_PID = 'CNVInert'                # aiskinb (check ib): 1AlliedBalanced with seven fields read as acting nowhere
# the seven personality fields D read as not acting in the 27 levels (work/re d126 section 2, d127 section 2), each at
# an extreme value; 1AlliedBalanced's own (BasePersonality.xml) in the comment. EmergencyManagerHandleConyardInDanger-
# AtDifficulty stays unwritten (empty in all 94 personalities: the gate D read as closing the three ConyardInDanger).
INERT = (('ConyardInDangerEmergencyUnderAttackTime', '1000s'),     # 5s
         ('ConyardInDangerEmergencyHealthPercent', '100%'),        # 70%
         ('ConyardInDangerEmergencyEngineerDistance', '5000.0'),   # 175.0
         ('HoldObjectBeaconRadius', '5000.0'),                     # 300 (XSD default)
         ('ResourceNodeValueRemainingForExpansion', '1000000'),    # 22000
         ('DefaultThreatFindRadius', '5000.0'),                    # 300.0
         ('MaxWallDestroyTimeToCountAsGoThroughWalls', '1000s'))   # 10s


INERT2_PID = 'CNVInert2'              # aiskinc (check ib): the second batch, d126 section 3 (round 185)
# eleven fields D read as acting only under a condition aiskirm never meets (no beacon, a live yard, income, ore that
# lasts, the first refinery spot free, no human ally). 1AlliedBalanced's own (CoopBasePersonality / BasePersonality)
# in the comment; the enemy personalities of the 27 levels write Coop false and the three emergencies empty.
INERT2 = (('RefineryPlacementStartDistanceDelta', '1000.0'),        # -30.0
          ('RefineryPlacementIncreaseTickAmount', '1000.0'),        # 30.0
          ('RefineryPlacementNumberOfIncreaseTicksBeforeGivingUp', '0'),  # 15
          ('ResourceNodeSearchRadius', '5000.0'),                   # 700
          ('CleanupRefineries', 'false'),                           # true
          ('CoopPersonality', 'false'),                             # true
          ('AssaultBeaconRadius', '5000.0'),                        # 250.0
          ('HoldPositionBeaconRadius', '5000.0'),                   # 250.0
          ('EmergencyManagerHandleNoIncomeAtDifficulty', ''),       # EASY MEDIUM HARD BRUTAL
          ('EmergencyManagerHandleNoConyardAtDifficulty', ''),      # EASY MEDIUM HARD BRUTAL
          ('EmergencyManagerHandleUnderAttackAtDifficulty', ''))    # EASY MEDIUM HARD BRUTAL


def inert_xml(fields=INERT, pid=INERT_PID):
    """1AlliedBalanced with every field of a batch at its extreme: if none acts, the run reads as stock aiskirm's."""
    attrs = ' '.join(f'{k}="{v}"' for k, v in fields)
    return '\n'.join([
        '<?xml version="1.0" encoding="utf-8"?>',
        '<AssetDeclaration xmlns="uri:ea.com:eala:asset" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">',
        '  <Tags></Tags>',
        '  <Includes>',
        '    <Include type="instance" source="DATA:SkirmishAI/Personalities/AlliedBalanced.xml" />',
        '  </Includes>',
        f'  <AIPersonalityDefinition id="{pid}" PersonalityType="{pid}" inheritFrom="1AlliedBalanced"'
        f' {attrs}/>',
        '</AssetDeclaration>', ''])


# acbr0 / acbr1 (B213, work/re/l/l4_allied_radii.md): the player's yard 700 south-west of the AI's, friends both ways;
# its 600 radius covers the AI's first structures' spots (aiskin0 rpb: power s19 at ~(3625,3225), 419 from it)
ACBR_AT = (-495.0, -495.0)
FRIEND = (2, 0.0, 'Friend')

# aiskrs1 / aiskrs0 (check rpb, B 11-27, work/re/a/a415_for_b.md): an s1 refinery copy 140 to the side of the barracks'
# FRONT spot (acbr0 rpb: s49 strips x10 y17, ~(3614,3243) = 284 at -146 deg from the yard), facing it, so its
# reserved box (30 x 45, 90 ahead) covers the spot and its own 60 x 45 base stands ~35 clear of the barracks' 45 x 45;
# rs0's copy has the StructurePlacementBehavior include removed (only that differs)
RSV_ID, RSV_AT, RSV_FACE = 'CNVAIRsvRef', (-158.5, -273.6), 2.157
RSV_INCLUDE = r'<xi:include\s+href="DATA:Includes/GenericRefineryStructurePlacementBehavior.xml"\s*/>'


def reserve_refinery(keep):
    """The retail AlliedRefinery as RSV_ID; keep=False drops its StructurePlacementBehavior include."""
    import re
    from checks.engine_modulebatch import native
    u = native('AlliedRefinery', 'Structures', RSV_ID)
    u.xml = re.sub(r'="=([0-9.]+s)"', r'="\1"', u.xml)    # native()'s '=4s' expressions would not parse
    if not keep:
        u.xml, n = re.subn(RSV_INCLUDE, '', u.xml)
        assert n == 1
    return u


# aiskapo / aiskapa (check rpx, B 11-27, work/re/a/a415_for_b.md 2-3): the retail OreNode recompiled with its
# AssistedPlacementInfoBehavior SuggestedOffset x ASSIST_OFFSET (moves every node's default spot S, so the pre-check's
# blocks), aiskapa with AlliedRefinery's PlacementHint FACING_AWAY on top (turns S, so its passage point P goes out)
# aiskaps: S put on the very spot stock aiskirm's first refinery takes (node A ring ~250 at -33.75 deg, B188 x26 y9),
# which the pre-check must then refuse
ASSIST_OFFSET = {'offset': (300.0, 0.0), 'away': (300.0, 0.0), 'side': (208.0, -139.0)}
HINT_INCLUDE = r'<xi:include\s+href="DATA:Includes/GenericRefineryPlacementHint.xml"\s*/>'


def assist_units(assist):
    """[OreNode with SuggestedOffset ASSIST_OFFSET[assist]] (+ AlliedRefinery with its hint FACING_AWAY if 'away')."""
    import re
    path = os.path.join(labpaths.SDK3, 'SageXML', '{}', 'Structures', '{}.xml')
    with open(path.format('Neutral', 'OreNode'), encoding='utf-8-sig') as f:
        (x, y), away = ASSIST_OFFSET[assist], assist == 'away'
        node, n = re.subn(r'x = "180.0"(\s*)y = "0.0"', rf'x = "{x}"\1y = "{y}"', f.read())
    assert n == 1
    units = [Unit('OreNode', node)]
    if away:
        with open(path.format('Allied', 'AlliedRefinery'), encoding='utf-8-sig') as f:
            xml, n = re.subn(HINT_INCLUDE, '''<AssistedPlacementBehavior id="ModuleTag_AsssitedPlacementBehavior"
                PlacementHint="FACING_AWAY ALLOW_SHROUDED" SnappingDistance="50">
                <RequirementObjectFilter Rule="ANY" Include="ORE_NODE"/></AssistedPlacementBehavior>''', f.read())
        assert n == 1
        units.append(Unit('AlliedRefinery', xml))
    return units


SIDE_PID = 'CNVSideX'              # aisksd1 / aisksd2 (check sd): work/re d123_side.md 3, S1 / S2
SIDE_FACTION = 'PlayerTemplate:Japan'   # s1's faction: neither CNVSideX's own Side (Soviet) nor what it may inherit
SIDE_JAPAN = ('1JapanBalanced', '2JapanAmbushDivision', '3JapanFleetCommand', '2JapanMechaWarfare')


# aisksd3 (check sd, d123 S3): CNVSideX also maps Japan -> CNVSideZ (Side Allies), then Soviet -> CNVSideY (Side
# Japan); neither mapped one is a SkirmishPersonality, so the random library cannot hand either out
SIDE_MAP = (('Japan', 'CNVSideZ', 'Allies'), ('Soviet', 'CNVSideY', 'Japan'))


def side_xml(skirmish, pid=SIDE_PID, side='Soviet', maps=()):
    """1AlliedBalanced (a SkirmishPersonality) as `pid` with Side `side` only and SkirmishPersonality written
    false (S1: the gate closed, as all 27 retail missions) or true (S2: the Side is checked against s1's Japan), and
    a PersonalityMap line per (entry Side, Personality) of `maps` (S3)."""
    return '\n'.join([
        '<?xml version="1.0" encoding="utf-8"?>',
        '<AssetDeclaration xmlns="uri:ea.com:eala:asset" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">',
        '  <Tags></Tags>',
        '  <Includes>',
        '    <Include type="instance" source="DATA:SkirmishAI/Personalities/AlliedBalanced.xml" />',
        '  </Includes>',
        f'  <AIPersonalityDefinition id="{pid}" PersonalityType="{pid}" inheritFrom="1AlliedBalanced"'
        f' SkirmishPersonality="{str(bool(skirmish)).lower()}">',
        f'    <Side>{side}</Side>'] +
        [f'    <PersonalityMap Side="PlayerTemplate:{s}" Personality="{p}"/>' for s, p in maps] + [
        '  </AIPersonalityDefinition>',
        '</AssetDeclaration>', ''])


def _yard_xml():
    with open(os.path.join(labpaths.SDK3, 'SageXML', 'Allied', 'Structures', 'AlliedConstructionYard.xml'),
              encoding='utf-8') as f:
        xml = f.read()
    assert xml.count('<Behaviors>') == 1 and xml.count('id="AlliedConstructionYard"') == 1
    return xml


def teams_yard(m):
    """Observe on the existing Allied yard (ra3ext team: / cmd: lines of the AI owning it): no extra structure, power or
    AI candidate. D round 105: the yard keeps its retail id (recompiled over retail's with the passive CNVTeams behavior
    added) -- a renamed copy (CNVSkirmTeamsYard, before) changed the AI: retail data names AlliedConstructionYard
    (AlliedPowerPlant's GameDependency, the budget states' ObjectOfTypeExists, ...), and aiskxn (the rename alone, no
    ra3ext) kept AlliedScout dogless like the carrier while aiskxo (ra3ext, no host) matched stock. The player's yard
    gets the behavior too; ra3ext's CNVTeams skips a host whose owner has no AI."""
    xml = _yard_xml().replace('<Behaviors>', '<Behaviors>\n'
                              '  <DeletionUpdate id="ModuleTag_CNVTeams" MinFrames="15" MaxFrames="4000"/>')
    link = 'GameObject:AlliedConstructionYard'
    m.assets.append(('CNVSkirmTeamsYard.xml', xml, link))
    m.replaces.append(link)
    m.ext = True


ARMY_INF, ARMY_VEH ='SovietAntiInfantryInfantry', 'SovietAntiVehicleVehicleTech1'   # conscript / Hammer tank
ARMY_N = 10                            # aiskvinf / aiskvveh (check z): what the player owns, idle behind its yard
NEAR_AT = (-300.0, 300.0)             # aisknr*: the near group's first, from the east base (inside 800 of the yard)


def mission(name='CampAISkirm', money=MONEY, jav=False, lib=True, expire=None, umod=None, account=None,
            buffer=None, new=None, army=None, two=None, observe=False, cap=None, block=None, off=False,
            ptype=None, mintime=None, aidata=None, dear=None, dear_cost=DEAR_COST, power_more=None, mt_secs=300.0,
            carrier=None, unitcap=None, inert=False, power_adv=None, side=None, inert2=False, flip=False, defpref=None,
            allied=None, wake='xfer', armydef=None, reserve=None, assist=None, near=None, eff=None, pid=None):
    base = resources.measured(niagara)
    m = Mission(name=name, map=ai_map(flipped(base) if flip else base, lib), facts={'wake at': WAKE_AT, 'money': money})
    m.sides['s1'] = {'playerFaction': 'PlayerTemplate:Allies',      # pid: aiskgil / aisklis, another retail personality
                     'aiPersonality': 'AIPersonalityDefinition:' + pid if pid else PERSONALITY}
    m.draw = 0.6    # the AI's protocol draw (simtech.Book): bench aiskirmc bought the cryo satellite (0.6 on it)
    if side == 'none':                   # aisksd4 (check sd, d123 S4): s1 with no aiPersonality at all
        del m.sides['s1']['aiPersonality']
    elif side is not None:               # aisksd1 / 2 / 3 (check sd, d123 S1 - S3): CNVSideX on a Japanese s1
        m.sides['s1'] = {'playerFaction': SIDE_FACTION, 'aiPersonality': f'AIPersonalityDefinition:{SIDE_PID}'}
        maps = [(s, p) for s, p, _ in SIDE_MAP] if side == 'map' else ()
        m.assets.append((f'{SIDE_PID}.xml', side_xml(side, maps=maps), f'AIPersonalityDefinition:{SIDE_PID}'))
        for _, pid, own in SIDE_MAP if maps else ():
            m.assets.append((f'{pid}.xml', side_xml(False, pid, own), f'AIPersonalityDefinition:{pid}'))
    if aidata is not None or armydef:    # aiskad / aiskfon / aiskga: the global AIData / ArmyDefinitions overridden
        m.facts['use formations'] = int((aidata or {}).get('UseFormations', 'true') == 'true')
        m.statics = [AIDataPack(aidata or {}, armydef)]
    if expire is not None:               # aiskexp (check q): the same AI with SecondsTillTargetsExpire = expire
        m.facts['targets expire'] = expire
        m.sides['s1']['aiPersonality'] = f'AIPersonalityDefinition:{EXPIRE_PID}'
        m.assets.append((f'{EXPIRE_PID}.xml', expire_xml(expire), f'AIPersonalityDefinition:{EXPIRE_PID}'))
    if umod is not None:                 # aiskmod (check u): the same AI with the umod units' UnitModifier at 0
        m.facts['zeroed'] = len(umod)
        m.sides['s1']['aiPersonality'] = f'AIPersonalityDefinition:{UMOD_PID}'
        m.assets.append((f'{UMOD_PID}.xml', umod_xml(umod), f'AIPersonalityDefinition:{UMOD_PID}'))
    if defpref is not None:              # aiskvd0 / aiskvd9 (check z): UnitBuilderOverallDefensivePreference written
        m.facts['defensive preference'] = defpref   # aisknr*: (field, value) writes that field instead
        m.sides['s1']['aiPersonality'] = f'AIPersonalityDefinition:{DEFPREF_PID}'
        xml = defpref_xml(*defpref[::-1]) if isinstance(defpref, tuple) else defpref_xml(defpref)
        m.assets.append((f'{DEFPREF_PID}.xml', xml, f'AIPersonalityDefinition:{DEFPREF_PID}'))
    if ptype is not None:                # aiskpt / aiskpti (check pt): id CNVPtId, PersonalityType CNVPtType / unwritten
        m.facts['type written'] = int(ptype)
        m.sides['s1']['aiPersonality'] = f'AIPersonalityDefinition:{PT_PID}'
        m.assets.append((f'{PT_PID}.xml', ptype_xml(ptype), f'AIPersonalityDefinition:{PT_PID}'))
    if mintime is not None:              # aiskmt / aiskmto (check mt): a TECH entry with MinTime / ForceTime
        lo, hi, build, const, score = (*mintime, *(MT_TECH, *MT_CONST)[len(mintime) - 2:])
        m.facts['min time'], m.facts['force time'], m.facts['build'], m.facts['const'] = lo, hi, build, const
        m.facts['score'], m.facts['mt secs'] = score, mt_secs   # aiskmt20: watched 600 s after the wake
        if power_adv is not None:        # aiskmtp: BuildTechMinPowerAdvantage written on the personality
            m.facts['power advantage'] = power_adv
        if eff is not None:              # aiskmte*: BuildTechEfficiencyThreshold too
            m.facts['efficiency threshold'] = eff
        m.sides['s1']['aiPersonality'] = f'AIPersonalityDefinition:{MT_PID}'
        m.assets.append((f'{MT_PID}.xml', mintime_xml(lo, hi, build, const, score, power_adv, eff),
                         f'AIPersonalityDefinition:{MT_PID}'))
        for k, (tpl, site) in enumerate(MT_OWNED):
            m.put(tpl, site, side='s1', name=f'UNIT - CNV AI Owned {k}', role=f'ai owned {k}')
        more = lo == 0 if power_more is None else power_more   # aiskmt03: TECH 0/1 with the three plants only
        m.facts['plants'] = len(MT_POWER) + (len(MT_POWER_MORE) if more else 0)
        for k, (x, y) in enumerate(MT_POWER + (MT_POWER_MORE if more else ())):
            m.put('AlliedPowerPlant', 'east base', x, y, side='s1', angle=0.0, name=f'UNIT - CNV AI Power {k}',
                  role=f'ai power {k}')
    if unitcap is not None:              # aiskuc (check uc): UnitCap lines
        m.facts['unit cap'] = min(c for c, d in unitcap if 'MEDIUM' in d.split())
        if not new:                      # aiskucn: the lines go into CNVNew (new_xml) instead
            m.sides['s1']['aiPersonality'] = f'AIPersonalityDefinition:{UC_PID}'
            m.assets.append((f'{UC_PID}.xml', unitcap_xml(unitcap), f'AIPersonalityDefinition:{UC_PID}'))
    if inert:                            # aiskinb (check ib): the seven INERT fields at extremes
        m.sides['s1']['aiPersonality'] = f'AIPersonalityDefinition:{INERT_PID}'
        m.assets.append((f'{INERT_PID}.xml', inert_xml(), f'AIPersonalityDefinition:{INERT_PID}'))
    if inert2:                           # aiskinc / aiskind / aiskine (check ib): INERT2 fields at extremes
        fields = inert2 if isinstance(inert2, tuple) else {
            True: INERT2, 'radius': INERT2[3:4], 'rest': INERT2[:3] + INERT2[4:], 'place': INERT2[:3],
            'seven': INERT2[4:], 'start': INERT2[:1], 'ticks': INERT2[2:3]}[inert2]
        m.sides['s1']['aiPersonality'] = f'AIPersonalityDefinition:{INERT2_PID}'
        m.assets.append((f'{INERT2_PID}.xml', inert_xml(fields, INERT2_PID), f'AIPersonalityDefinition:{INERT2_PID}'))
    if allied is not None:               # acbr0 / acbr1 (check rpb, B213): a friendly yard over the AI's front
        pid = f'CNVAcbr{int(allied)}'
        m.facts['allied radii'] = int(allied)
        m.sides['s1']['aiPersonality'] = f'AIPersonalityDefinition:{pid}'
        m.assets.append((f'{pid}.xml', inert_xml((('CanBuildInAlliedBuildRadii', 'true' if allied else 'false'),), pid),
                         f'AIPersonalityDefinition:{pid}'))
        m.put('AlliedConstructionYard', 'east base', ACBR_AT[0], ACBR_AT[1], angle=0.7854,
              name='UNIT - CNV AI Ally Yard', role='ally yard')
    if reserve is not None:              # aiskrs1 / aiskrs0 (check rpb): s1's refinery copy by the barracks' spot
        m.facts['reserved box'] = int(reserve)
        m.units.append(reserve_refinery(reserve))
        m.put(RSV_ID, 'east base', RSV_AT[0], RSV_AT[1], side='s1', angle=RSV_FACE, name='UNIT - CNV AI Rsv Refinery',
              role='ai reserve refinery')
    if assist is not None:               # aiskapo / aiskapa (check rpx): the node's offset / + the refinery's hint
        (m.facts['node offset x'], m.facts['node offset y']), m.facts['hint away'] = ASSIST_OFFSET[assist], int(
            assist == 'away')
        m.units += assist_units(assist)
    if buffer is not None:               # aiskpw0 / aiskpw3 (check x): DesiredExcessPowerBuffer = buffer
        m.facts['power buffer'] = buffer
        m.sides['s1']['aiPersonality'] = f'AIPersonalityDefinition:{POWER_PID}'
        m.assets.append((f'{POWER_PID}.xml', power_xml(buffer), f'AIPersonalityDefinition:{POWER_PID}'))
    if account is not None:              # aiskacp / aiskacd (check v): the opening's Deposit into `account`
        m.facts['production deposit'] = int(account == 'PRODUCTION')   # facts are numbers
        m.sides['s1']['aiPersonality'] = f'AIPersonalityDefinition:{ACCT_PID}'
        m.assets.append((f'{ACCT_PID}.xml', acct_xml(account), f'AIPersonalityDefinition:{ACCT_PID}'))
    if new is not None:                  # aisknew / aisknew2 (check y): s1 owns a barracks that builds NEW_PK too
        from units import production
        pk = new_pk()
        m.units += [pk, production.building('AlliedBarracks', [pk.id], NEW_BARRACKS)]
        m.facts['own build state'] = int(new)
        if new:                          # aisknew2: the personality lists NEW_PK in a build state of its own
            m.sides['s1']['aiPersonality'] = f'AIPersonalityDefinition:{NEW_PID}'
            if cap is not None:          # aiskcap (check y): + SpecificUnitCap NEW_PK = cap
                m.facts['new cap'] = cap
            if block is not None:        # aiskblk* (check y): + a BlockIfThingNearFactory, a neutral blocker
                thing, dist = BLOCK[block]
                m.facts['block distance'] = dist
                m.facts['block radius'] = int(block == 'radius')
                m.spawns.add(thing)
                m.put(thing, 'east base', NEW_AT[0], NEW_AT[1] + dist, side='neutral', angle=0.0,
                      name='UNIT - CNV AI Blocker', role='ai blocker')
            if off:                      # aiskoff (check y): the state never scores, NEW_PK still listed
                m.facts['state off'] = 1
            if dear:                     # aiskcu / aiskcs (check yc): the unaffordable unit, a second barracks building it
                m.facts['dear counts as structure'] = int(dear == 'cs')
                dpk = new_pk(DEAR_PK, dear_cost)
                m.units += [dpk, production.building('AlliedBarracks', [dpk.id], DEAR_BARRACKS)]
                m.put(DEAR_BARRACKS, 'east base', DEAR_AT[0], DEAR_AT[1], side='s1', angle=3.1416,
                      name='UNIT - CNV AI Dear Barracks', role='ai dear barracks')
            m.assets.append((f'{NEW_PID}.xml', new_xml(cap, block, off, dear, unitcap),
                             f'AIPersonalityDefinition:{NEW_PID}'))
        m.put(NEW_BARRACKS, 'east base', NEW_AT[0], NEW_AT[1], side='s1', angle=3.1416, name='UNIT - CNV AI New Barracks',
              role='ai new barracks')
    if two is not None:                  # aiskrand / aiskdiff (check s): a copied barracks building NEW_PK and NEW_JAV
        from units import production
        pk, jav = new_pk(), new_jav()
        m.units += [pk, jav, production.building('AlliedBarracks', [pk.id, jav.id], NEW_BARRACKS)]
        pid, xml = {'rand': (RAND_PID, rand_xml), 'diff': (DIFF_PID, diff_xml),
                    'sp': (SCORE_PID, lambda: score_xml(False)), 'sj': (SCORE_PID, lambda: score_xml(True))}[two]
        m.facts['difficulty gate'] = int(two == 'diff')
        m.facts['javelin wins'] = int(two in ('diff', 'sj'))
        m.sides['s1']['aiPersonality'] = f'AIPersonalityDefinition:{pid}'
        m.assets.append((f'{pid}.xml', xml(), f'AIPersonalityDefinition:{pid}'))
        m.put(NEW_BARRACKS, 'east base', NEW_AT[0], NEW_AT[1], side='s1', angle=3.1416, name='UNIT - CNV AI New Barracks',
              role='ai new barracks')
    s1 = m.player('s1')
    yard = 'AlliedConstructionYard'
    if carrier == 'ext':                 # aiskxo (D round 105): the stock yard, ra3ext loaded, no CNVTeams host
        m.ext = True
    if observe:
        teams_yard(m)
        m.name += 'C'  # keep the opt-in carrier's mod separate from the stock bench
    if carrier == 'name':
        # aiskxn (D round 105): the old carrier's rename alone -- a copy under its own id, no behavior, no ra3ext.
        yard = 'CNVSkirmTeamsYard'
        xml = _yard_xml().replace('id="AlliedConstructionYard"', f'id="{yard}"')
        m.units.append(Unit(yard, xml, names=dict(unit=yard), what='原建造厂改名复制（对照）', params=dict(every=15)))
    m.put(yard, 'east base', 0, 0, side='s1', name='UNIT - CNV AI Yard', role='ai yard')
    m.put('AlliedConstructionYard', 'base yard', name='UNIT - CNV AI Player Yard', role='player yard')
    m.put('AlliedWarFactory', 'base factory', angle=3.1416, role='player factory')
    m.put('AlliedPowerPlant', 'base power', angle=0.0, role='player power')
    base = 'CNV AI Base'
    m.waypoint('ai base', base, 'east base')
    if army is not None:                 # aiskvinf / aiskvveh (check z): the player owns ARMY_N of `army` at home
        m.facts['player vehicles'] = int(army == ARMY_VEH)
        m.spawns.add(army)
        for k in range(ARMY_N):
            m.put(army, 'base yard', -150.0 - 60.0 * (k % 5), -150.0 + 60.0 * (k // 5), angle=0.0,
                  role=f'player army {k}')
    if near is not None:                 # aisknr* (check z): + ARMY_N of the player's `near` NEAR_AT from the AI's yard
        m.spawns.add(near)
        for k in range(ARMY_N):
            m.put(near, 'east base', NEAR_AT[0] - 40.0 * (k % 5), NEAR_AT[1] + 40.0 * (k // 5), angle=0.0,
                  role=f'player near {k}')
    if jav:                              # aiskjav: one named Javelin soldier of s1's, 100 west of the yard (check e)
        m.spawns.add(JAV)
        m.put(JAV, 'east base', -100.0, 0.0, side='s1', angle=3.1416, name='UNIT - CNV AI Jav', role='ai jav')
        m.waypoint('out', 'CNV AI Out', 'east base', 0.0, -OUT_DIST)
    m.scripts += [
        Script('CNV AI - Start', [], [('PLAYER_SET_MONEY', s1, 0), ('SET_MILLISECOND_TIMER', 'CNV AI Wake', WAKE_AT)]),
        Script('CNV AI - Wake', [('TIMER_EXPIRED', 'CNV AI Wake')],
               # wake: 'xfer' the retail UNIT_AI_TRANSFER_ALL, 'start' SKIRMISH_AI_START, None neither (A270)
               # 'startx' a07's: the yard handed (UNIT_AI_TRANSFER) then SKIRMISH_AI_START; 'team' the team step
               # alone (SKIRMISH_AI_TRANSFER_ALL)
               [*{'xfer': [('UNIT_AI_TRANSFER_ALL', s1, 1)], 'start': [('SKIRMISH_AI_START', s1)], None: [],
                  'startx': [('UNIT_AI_TRANSFER', 'UNIT - CNV AI Yard', 1), ('SKIRMISH_AI_START', s1)],
                  'team': [('SKIRMISH_AI_TRANSFER_ALL', s1, 1)]}[wake],
                ('SKIRMISH_AI_MAKE_BASE', s1, base),
                ('SKIRMISH_AI_SET_ALL_ENEMY_PLAYERS_PRIORITIES', s1, 20), ('SKIRMISH_AI_USE_REPAIRS', s1, 0),
                ('SKIRMISH_AI_USE_REBUILD_SYSTEM', s1, 0), ('PLAYER_SET_MONEY', s1, money)])]
    if allied is not None:               # the player and s1 friends both ways from frame 0 (plan.relates)
        p1 = m.player('p1')
        next(x for x in m.scripts if x.name == 'CNV AI - Start').do += [('PLAYER_RELATES_PLAYER', s1, p1, FRIEND), ('PLAYER_RELATES_PLAYER', p1, s1, FRIEND)]
    return m


# the builds this module makes (core/modkit/registry.py): build name -> mission factory
