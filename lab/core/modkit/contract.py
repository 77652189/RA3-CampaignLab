"""Layer L5, the rule checks on the product: contract() says, before any build, which script argument names something
nobody published (a map's SITES, a mission's cast, a unit's abilities ...).

Imports model.py at most, never package.py (tests/test_architecture.py, G-layers). The campaign folder must already be
on sys.path (package.py / parts.py put it there) for mapscript. Split out of parts.py (ADR 0016).
"""
import collections
import math
import re


AREA_ARG = 9                            # script argument type of a trigger area name (script_catalog.json)
# the engine's own names of player masks (work/re l2_scripts1.md 1), published players (retail a01's
# PLAYER_RELATES_PLAYER('Soviet_1', '<All Players>', 'Neutral'))
PLAYER_MASKS = frozenset({'<All Players>', '<All Human Players>', '<1st Human Player>', "<This Player's Enemies>",
                          "<This Player's Allies>", "<This Player's Allies incl Self>"} |
                         {f"<1st Human Player's {k}>" for k in ('Enemies', 'Allies', 'Allies incl Self')})
# the other argument types contract() holds against what was published
TEAM_ARG, WAYPOINT_ARG, PLAYER_ARG, OBJECT_ARG, STRING_ARG, POWER_ARG, TEMPLATE_ARG = 3, 7, 11, 14, 25, 31, 61
COMMAND_ARG = 34                        # a command button (NAMED_USE_COMMANDBUTTON_ABILITY)
PATH_ARG = 24                           # a waypoint path's label (*_FOLLOW_WAYPOINTS): Part.labels
# retail units' own command buttons a script may press (SageXML GlobalData/LogicCommandSet.xml): ours publish theirs
RETAIL_COMMANDS = {'Command_UnPackJapanEgg',          # serialized retail a04/j04 legacy id; engine_eggcmd probes it
                   'Command_UnPackJapanNavalYardEgg',  # SDK JapanNavalYardEggCommandSet; engine_eggnav
                   'Command_CaptureBuilding',           # an engineer takes a building (AlliedEngineerCommandSet)
                   'Command_ActivateBribeSpecialPower',  # the spy's bribe (engine_dominate_e)
                   'Command_PurchaseAlliedTech2',       # the outpost's / yard's Tech2 (engine_techbuy b)
                   'Command_ToggleArmorUp',            # retail SovietMiner's reactive armor (InformTarget control)
                   'Command_UnPackAlliedMCV',           # the MCV deploys (AlliedMCVCommandSet)
                   'Command_UnPackAlliedMiner',         # the miner deploys (AlliedMinerCommandSet)
                   'Command_UnPackSovietSurveyor',     # Sputnik deploys (SovietSurveyorCommandSet)
                   'Command_UnPackSovietMCV', 'Command_UnPackJapanMCV',     # the same ReplaceSelfSpecialAbility
                   'Command_PackAlliedMCV', 'Command_PackSovietMCV',        # a yard packs back up (engine_pack)
                   'Command_PackJapanMCV',
                   'Command_UnPackJapanBaseDefenseEgg', # a Japanese egg unfolds (engine_unpack egg)
                   'Command_UnPackJapanPowerPlantEgg',  # j08's power plant eggs (engine_unpack pwr)
                   'Command_UnPackJapanBarracksEgg', 'Command_UnPackJapanRefineryEgg',      # engine_unpack brk / ref
                   'Command_UnPackJapanWarFactoryEgg',                                      # engine_unpack fac
                   'Command_ToggleDeployWeapon',        # s03's Ore Collector gun (engine_acts_jmn)
                   'Command_JAIV_Transform',            # the Tengu transforms (JapanAntiInfantryVehicle)
                   'Command_JAAVT1_Transform',          # the VX transforms (JapanAntiAirVehicleTech1)
                   'Command_JAAS_Transform',            # the Sea-Wing takes off (JapanAntiAirShip, engine_acts_wing)
                   'Command_ToggleJapanFortressShipTransformMode',  # the Uprising fortress (engine_fortress_button)
                   'Command_ToggleSpiderHole',          # the Tankbuster digs in (engine_acts_btn SH)
                   'Command_SovietAntiGroundAircraftEvacuate',  # the Twinblade lands its passengers (EVACUATE)
                   'Command_Evacuate',                  # a06's Marine One (AlliedMarine1, engine_marine)
                   'Command_ToggleShieldSphere',        # the Athena's shield (engine_avail)
                   'Command_ToggleRadarLockSpecialPower',   # the Javelin's laser lock (engine_a1jav f)
                   'Command_ToggleTargetPainter',        # the Guardian (AlliedAntiVehicleVehicleTech1CommandSet)
                   'Command_ToggleMirageField',        # the Mirage tank's field on / off (AlliedAntiVehicleVehicleTech3CommandSet)
                   'Command_JapanAntiInfantryInfantryBonzai',   # the Imperial Warrior's Bonzai charge (engine_aimicro)
                   'Command_ToggleMolotovCocktailSpecialPower', 'Command_ToggleLeechBeam',     # engine_toggle b / c
                   'Command_ToggleAlliedEngineerHeal', 'Command_ToggleBinaryWeapon',          # engine_toggle d / e
                   'Command_JapanEngineerSprint',                                            # engine_engsprint
                   'Command_ToggleShortCircuit',                                              # engine_toggle f
                   'Command_ToggleMagneticBombSpecialPower',    # the Flak trooper's mine (engine_fwcollide)
                   'Command_ToggleRiotShieldSpecialPower',      # the Peacekeeper's riot shield (engine_aitoggle)
                   'Command_ToggleMagneticArmor',       # the Assault Destroyer's black hole (engine_magnet_e)
                   'Command_ActivateEjectPassengersSpecialPower',   # the Bullfrog's man cannon at a spot (engine_transport)
                   'Command_ActivateEjectPassengersSpecialPowerUntargeted',     # the bomber's paradrop (retail a01)
                   'Command_VacuumBomb',                # s08's imploder at a waypoint (engine_super b / u)
                   'Command_PsyonicBlastSpecialPower',          # Yuriko's blast (WeaponFireSpecialAbilityUpdate,
                   'Command_ActivatePilotSnipeSpecialPower',    # engine_wfire); Natasha's pilot snipe
                   'Command_ActivateBarkSpecialPower',          # the dog's bark
                   'Command_AlliedSupportAircraftShrinkRay',    # the Cryocopter's shrink ray (engine_acts_shr)
                   'Command_DisguisedEvacuate', 'Command_CivilianStructureEvacuate',  # EVACUATE (engine_acts_tgl)
                   'Command_ActivateDisguiseSpecialPower',  # the spy's disguise, on the Sudden transport too (engine_acts_dsg)
                   'Command_AlliedAntiInfantryVehicleEvacuate',  # retail Riptide (engine_ifvevac_e)
                   'Command_JapanBaseDefenseToggleBinaryWeapon',   # the Japanese tower's air / ground toggle
                   'Command_ToggleHarpoonSpecialPower', 'Command_ToggleAfterburners',  # Apocalypse / Kirov toggles
                   'Command_SmokeBombSpecialPower', 'Command_ToggleEnergizedArmorSpecialPower',  # engine_acts_mix:
                   'Command_ActivateRoarSpecialPower', 'Command_ActivateLeapSpecialPower',       # shinobi, Tsunami,
                   'Command_CAMPAlliedBomberDrop2', 'Command_CAMPAlliedBomberDrop1',  # bear, Sickle, the drop store
                   'Command_ActivateJumpSpecialPower',  # the dolphin's jump (engine_acts_wet)
                   'Command_ActivateMechaKingShockwave',  # King Oni's shockwave, Tanya's time belt (retail j03 /
                   'Command_TimeBeltSpecialPower',        # a02 read them cast: engine_cast)
                   'Command_ToggleRapidLaunchSpecialPower'}  # the Dreadnought's drain toggle (engine_drain)
# a factory's build button (a UNIT_BUILD command: Command_ConstructAlliedEngineer, retail j07's
# Command_ConstructJapanMinerFromRefinery): a script's press builds as the player's click does -- paid, the build time
# (bench 2026-11-08 engine_production e / f); the simulator and playcheck take the button from the factory's CommandSet
# (simunits.build_button)
RETAIL_BUILD = re.compile(r'Command_Construct\w+$')
# the names the script engine itself publishes: the running script's object / team / player (a sequential script's
# unit, a team's OnCreate, the list's side)
THIS_NAMES = frozenset({'<This Object>', '<This Team>', '<This Player>'})
# retail buildings' own special powers a script may fire / read (they publish no unit ability here)
RETAIL_POWERS = {'SpecialPowerIronCurtain', 'SpecialPowerParticleCannon', 'SpecialPowerVacuumBomb',
                 'SpecialPowerNanoSwarmHive', 'SpecialPowerTelekineticProjectorDevice',            # the Soviet superweapon building's (SovietSuperWeapon, OCLSpecialPower)
                 'SpecialPowerCAMPAlliedBomberDrop2',   # the campaign's bomber drop store (j04 fires it by name)
                 'SpecialPower_Roar',   # the bear's roar: engine_acts_wet reads it cast (PLAYER_TRIGGERED_SPECIAL_POWER)
                 'SpecialPower_MechaKingShockwave', 'SpecialPower_TimeBelt',    # read cast (engine_cast)
                 'SpecialPower_ToggleShieldSphere',     # the Athena's shield, set Disabled (engine_avail)
                 'SpecialPower_WeaponScrambler'}        # the hydrofoil's scrambler hit, read cast (engine_spnscr d)


def spellbook_powers():
    """The special powers on the PlayerSpellBook (SDK System/PlayerSpellBook.xml): the engine gives every player one,
    so a script may grant / set / read them (PLAYER_GRANT_SPECIAL_POWER, PLAYER_SET_SPECIAL_POWER_COUNTDOWN,
    SKIRMISH_SPECIAL_POWER_READY) with no unit of the mission publishing them. No SDK here: none."""
    global _SPELLBOOK
    if _SPELLBOOK is None:
        import os
        import engine.data.units as simunits
        try:
            with open(os.path.join(simunits.SAGEXML, 'System', 'PlayerSpellBook.xml'), encoding='utf-8',
                      errors='replace') as f:
                found = set(re.findall(r'SpecialPowerTemplate="([^"]+)"', f.read()))
        except OSError:
            found = set()
        _SPELLBOOK = frozenset(found)
    return _SPELLBOOK


_SPELLBOOK = None
OBJECTIVE_ARG = 91                      # a mission objective's name (SET_MISSION_OBJECTIVE_STATUS ...)
MUSIC_EVENT_ARG = 96                    # a Pathfinder event's name (PATH_MUSIC_PLAY_EVENT): held to Mission.music
SOUND_ARG = 12                          # a sound event (PLAY_SOUND_EFFECT, HAS_FINISHED_AUDIO): ours (CNV_*) held to
                                        # Mission.voice, retail's free
CREATES_NAMED = ('CREATE_NAMED_ON_TEAM_AT_WAYPOINT', 'CREATE_NAMED_ON_TEAM_AT_WAYPOINT_WITH_ORIENTATION',
                 'UNIT_SPAWN_NAMED_OBJECT_ON_TEAM_AT_NAMED_OBJECT_LOCATION')


POINTS_AT_UNNAMED = 'SET_REF_TO_NEREST_TEAM_OF_UNNAMED_TYPE_OWNED_BY_PLAYER'    # (kind, player, team, name)
POINTS_AT_ANY = 'SET_REF_TO_NEREST_TEAM_OF_TYPE_OWNED_BY_PLAYER'               # the same, named objects too
POINTS_AT_TEAMS = 'TEAM_SET_PLAYERS_NEAREST_UNIT_OF_TYPE_TO_REFERENCE'         # (kind, team, name)


OUTLET_SCRIPTS = re.compile(r'CNV \w+ - (Say \d+( chat)?|Now \d+|Phase \d+ line \d+)')    # ctx.talk's: a queued line, a scene's
QUEUE_SCRIPTS = re.compile(r'CNV \w+ - (Say|Drop) (\d+)( chat)?')
PENDING_FLAG = re.compile(r'CNV_\w+_Say_\d+')
TALKING_FLAG = re.compile(r'CNV_\w+_Talking')


def said_outside_the_outlet(m, cat):
    """G3b (K1): everything the player sees said or hears said -- a caption, an announcer line, one of our voice lines,
    a talking head -- is done by a script of the one queue (ctx.say: `CNV <tag> - Say k`, or a scene's `Phase n line k`,
    which wait for the floor), or by the ending's own script (ctx.final: the ending line, which waits for the floor),
    never by a script of its own, where two lines would come up together. Test scripts (`Test - ...`, a check's own)
    are not the level's."""
    talk = {n for n in cat if 'MILITARY_CAPTION' in n or 'EVA_EVENT' in n} | {'MOVIE_PLAY_RADAR'}
    ends = set(m.endings)
    return [f'{s.name}: {name} outside the dialogue outlet (ctx.say queues every line, one at a time)'
            for s in m.scripts if not s.name.startswith('Test') and not OUTLET_SCRIPTS.fullmatch(s.name)
            and s.name not in ends
            for name, *args in s.do
            if name in talk or (name == 'PLAY_SOUND_EFFECT' and str(args[0]).startswith('CNV_'))]


def said_lines_kept(m):
    """K2 (2026-11-04): what must be said is never lost. A line is dropped only by its own `Drop k` script, and only
    a 闲话 line (its `Say k chat`) has one; nothing else puts a queued line's flag down; an ending script that shows
    its line waits for the floor (the flag `Talking` is down), so it comes after the line being said and is said in
    the frame the mission ends."""
    names, out = {s.name for s in m.scripts}, []
    for s in m.scripts:
        q = QUEUE_SCRIPTS.fullmatch(s.name)
        if q and q[1] == 'Drop' and s.name.replace('Drop', 'Say') + ' chat' not in names:
            out.append(f'{s.name}: drops a line that is not 闲话 (a 功能 line is never dropped)')
        if q:
            continue
        out += [f'{s.name}: puts the queued line flag {a[0]!r} down (only its own Say / Drop may)'
                for name, *a in s.do if name == 'SET_FLAG' and PENDING_FLAG.fullmatch(str(a[0])) and not a[1]]
    for s in m.scripts:
        if s.name in m.endings and any('MILITARY_CAPTION' in x[0] for x in s.do) \
                and not (any(c[0] == 'FLAG' and TALKING_FLAG.fullmatch(str(c[1])) and not c[2] for c in s.when)
                         and any(x[0] == 'SET_FLAG' and TALKING_FLAG.fullmatch(str(x[1])) and x[2] for x in s.do)):
            out.append(f'{s.name}: an ending that says its line must wait for the floor and then take it '
                       f'(ctx.ending_gate, ctx.ending_begin)')
    return out


NOW_SCRIPTS = re.compile(r'CNV \w+ - Now \d+')            # a 功能 line's caption (ctx.Talk): shown the frame its event came
FUNC_SAY = re.compile(r'CNV \w+ - Say \d+')               # the 功能 queue's (a 闲话 line's has ' chat' after the number)
SHOW_FLAG = re.compile(r'CNV_\w+_Show_\d+')
SCENE_FLAG = re.compile(r'CNV_\w+_InScene')
FRESH_FLAG = re.compile(r'CNV_\w+_Fresh')                 # a 功能 caption went up FUNC_HOLD ago (it is not cut short)
STRIP_COUNTER = re.compile(r'CNV_\w+_Strip')              # the lines in the strip now: a caption waits for room in it (I1)


def said_once_and_on_time(m):
    """E6 (2026-11-04, the engine's two channels: one caption box that holds a line, one dialogue panel that stacks the
    subtitles of dubbed lines) and K1's "a 功能 line is never late": (a) no line is shown in both places: a script that
    plays a recording carrying its own subtitle shows no caption, and no caption has the words of such a subtitle;
    (b) the recordings the voice pack gives a subtitle are exactly the ones the mission counts; (c) a 功能 line's
    caption is a script of its own that waits for nothing but its event, a scene's end and the 功能 caption before it
    (ctx.FUNC_HOLD), so it is up within ctx.FUNC_LATE of the event (the sim holds the run to that: late_captions), and
    never sits in the queue; (d) nothing but that script shows a caption in the 功能 queue's scripts."""
    out = []
    texts = {m.strings.get(k, k) for k in m.subtitles.values()}
    for s in m.scripts:
        if s.name.startswith('Test'):
            continue
        plays = [a[0] for name, *a in s.do if name == 'PLAY_SOUND_EFFECT' and a and a[0] in m.subtitles]
        caps = [a for name, *a in s.do if 'MILITARY_CAPTION' in name]
        if plays and caps:
            out.append(f'{s.name}: plays {plays[0]}, which carries its own subtitle, and shows a caption: one channel')
        out += [f'{s.name}: caption {m.strings.get(c[0], c[0])!r} says what a recording\'s own subtitle shows (one channel)'
                for c in caps if m.strings.get(c[0], c[0]) in texts]
        if NOW_SCRIPTS.fullmatch(s.name):
            late = [c for c in s.when if not ((c[0] == 'FLAG' and SHOW_FLAG.fullmatch(str(c[1])) and c[2])
                                              or (c[0] == 'FLAG' and SCENE_FLAG.fullmatch(str(c[1])) and not c[2])
                                              or (c[0] == 'FLAG' and FRESH_FLAG.fullmatch(str(c[1])) and not c[2])
                                              or (c[0] == 'COUNTER' and STRIP_COUNTER.fullmatch(str(c[1]))))]
            out += [f'{s.name}: a 功能 caption that waits for {c[:2]} is late (it waits for its event only)' for c in late]
        elif FUNC_SAY.fullmatch(s.name) and caps:
            out.append(f'{s.name}: a caption in the 功能 queue is late (a 功能 line shows its caption at once, ctx.Talk)')
    have = set(getattr(m.voice, 'subtitled', ())) if m.voice else set()
    if have != set(m.subtitles):
        out.append(f'the voice pack gives {sorted(have ^ set(m.subtitles))} a subtitle the mission does not count (or the '
                   f'other way): plan.py and voice_link.Later.subtitled must agree')
    return out


# G6b (E3): the game finds a team by name without making it, so an order to a team nobody joined does nothing. A team
# of the mission's own gets an instance when a unit is put on it (UNIT_SET_TEAM, even a unit that is not there; a
# CREATE_*_ON_TEAM) or one placed in the map is its member.
TEAM_COMMANDS = ('MOVE_TEAM_TO', 'ATTACK_MOVE_TEAM_TO', 'TEAM_ATTACK_NAMED', 'TEAM_GUARD_AREA', 'TEAM_STOP', 'TEAM_HUNT')
JOINS_TEAM = {'UNIT_SET_TEAM': 1, 'CREATE_NAMED_ON_TEAM_AT_WAYPOINT': 2,
              'CREATE_NAMED_ON_TEAM_AT_WAYPOINT_WITH_ORIENTATION': 2,      # action -> the index of the team it names
              'CREATE_REINFORCEMENT_TEAM': 0, 'CREATE_REINFORCEMENT_TEAM_AT_UNIT_POSITION': 0}


# E7 (2026-11-04, ra3-script-reference E7-6, E7-7). PATH_MUSIC_PLAY_EVENT suspends the game's combat music (the dynamic
# system) and nothing brings it back, so every cue after it was switched on must switch it on again in the same action
# list (the order the bench heard work: cue, then ENABLE, the same frame). And the library's Mission Won / Mission Lost
# (Lib_End_Mission) play S_EndMissionWin / S_EndMissionLose themselves, then take the player's input away, show the
# victory screen after 2 s and end in 5 s (QUICKVICTORY()) or end in 3 s (DEFEAT()): a caption set in the same script
# is on screen that long at most.
MUSIC_CUE, MUSIC_DYNAMIC = 'PATH_MUSIC_PLAY_EVENT', 'PATH_MUSIC_ENABLE_SPECIFIC_DYNAMIC_SYSTEM'
ENDING_EVENTS = 'S_EndMission'                      # the library plays these; the shell's own end-of-mission music
PHASE_SCRIPT = re.compile(r'CNV \w+ - Phase (\d+)( \(\d+\))?')      # phase n's own script (its 开场 acts)
PHASE_FLAG = re.compile(r'CNV_\w+_Phase_(\d+)')                     # raised when phase n begins, stays up
ENDING_LIBRARY_AT = {'Mission Won': 5.0, 'Mission Lost': 3.0}       # seconds from the flag to QUICKVICTORY() / DEFEAT()
                                                                    # (the victory screen comes at 2 s, whether the caption
                                                                    # shows under it is not known)
CJK_CPS, LATIN_CPS = 9.0, 17.0                      # characters a player reads in a second: the subtitle norm (Netflix
                                                    # timed-text style guide: Chinese 9, English 17)


def read_seconds(text):
    """Seconds a player needs to read a caption."""
    return sum(1 / CJK_CPS if ord(c) >= 0x2e80 else 1 / LATIN_CPS for c in text)


def script_phase(s):
    """The latest phase a script is certain to run in (or after): phase n's own script, or one whose condition holds
    a phase's flag up. None: nothing ties it to a phase (a rule waiting for a device's event, say)."""
    n = None
    own = PHASE_SCRIPT.fullmatch(s.name)
    if own:
        n = int(own[1])
    for c in s.when:
        f = PHASE_FLAG.fullmatch(str(c[1])) if c[0] == 'FLAG' and len(c) > 2 and c[2] == 1 else None
        if f:
            n = max(n or 0, int(f[1]))
    return n


def unresumed_cues(scripts):
    """[(script, index of the last cue)]: scripts that play a (non-ending) music cue in or after the phase that switches
    the combat music on, with no switch-on after the cue."""
    on = [script_phase(s) for s in scripts if any(a[0] == MUSIC_DYNAMIC for a in s.do)]
    on = [n for n in on if n is not None]
    if not on:
        return []
    out = []
    for s in scripts:
        n = script_phase(s)
        if n is None or n < min(on):
            continue
        cues = [i for i, a in enumerate(s.do) if a[0] == MUSIC_CUE and not str(a[1]).startswith(ENDING_EVENTS)]
        if cues and not any(a[0] == MUSIC_DYNAMIC for a in s.do[cues[-1]:]):
            out.append((s, cues[-1]))
    return out


def music_resumes(m):
    """E7: once the combat music is on, a cue switches it on again (see MUSIC_CUE above); the ending's cues are the
    library's, so a script that sets Mission Won / Mission Lost plays none of its own."""
    out = [f'{s.name}: plays a music cue after the combat music was switched on and does not switch it on again '
           f'(it stays suspended: PATH_MUSIC_PLAY_EVENT, E7-6)' for s, _ in unresumed_cues(m.scripts)]
    out += [f'{s.name}: plays {a[1]} itself; the library plays it when {flag!r} is set (E7-7)' for s in m.scripts
            for flag in ENDING_LIBRARY_AT if ('SET_FLAG', flag, 1) in s.do
            for a in s.do if a[0] == MUSIC_CUE and str(a[1]).startswith(ENDING_EVENTS)]
    return out


def ending_line_fits(m):
    """E7: the caption of a script that sets Mission Won / Mission Lost stays on the screen only until the library's
    QUICKVICTORY() / DEFEAT() (ENDING_LIBRARY_AT), and has the words a player reads in that time (read_seconds)."""
    out = []
    for s in m.scripts:
        for flag, until in ENDING_LIBRARY_AT.items():
            if ('SET_FLAG', flag, 1) not in s.do:
                continue
            for name, *a in s.do:
                if 'MILITARY_CAPTION' not in name:
                    continue
                text = m.strings.get(a[0], a[0])
                if a[1] > until:
                    out.append(f'{s.name}: the ending caption stays {a[1]:g} s, {flag!r} ends it in {until:g} s')
                if read_seconds(text) > until:
                    out.append(f'{s.name}: the ending caption {text!r} takes {read_seconds(text):.1f} s to read, '
                               f'{flag!r} ends it in {until:g} s')
    return out


def team_orders_land(m):
    """G6b: every whole-team order of the level (a check's `Test ...` own are not) goes to a team that has an instance
    when it runs: the same script put a unit on that team before it (ctx.order does: UNIT_SET_TEAM for each name, then
    the order), or the team is one of the map's own or has a member placed in the map. A TEAM_STOP only needs the team
    to be joined by some script of the level (it adds nobody, so it follows an order given before)."""
    placed = {o.props.get('originalOwner') for o in m.objects if isinstance(getattr(o, 'props', {}).get('originalOwner'), str)}
    own = set(getattr(m.map, 'TEAMS', {}).values()) | set(getattr(m.map, 'AI_TEAMS', {}).values()) | placed
    joined = {a[JOINS_TEAM[name]] for s in m.scripts if not s.name.startswith('Test')
              for name, *a in s.do if name in JOINS_TEAM}
    out = []
    for s in m.scripts:
        if s.name.startswith('Test'):
            continue
        here = set()
        for name, *a in s.do:
            if name in JOINS_TEAM:
                here.add(a[JOINS_TEAM[name]])
            elif name in TEAM_COMMANDS and a[0] not in own | here and not (name == 'TEAM_STOP' and a[0] in joined):
                out.append(f'{s.name}: {name} {a[0]}: nobody joined this team before the order (UNIT_SET_TEAM first, or '
                           f'place a member in the map): the game ignores an order to a team without an instance')
    return out


# G6c's known case, kept as the record of a method that fails (mission names, matched from their start): only ever
# deleted from. A new probe that must address an AI player's placed units goes through s4..s6 or makes them by script.
AI_PROBES_LEFT = ('CampAITFAr5', 'CampAITFAr6', 'CampAITFAr7', 'CampAITFAr8')


def placed_ai_units_unordered(m, cat):
    """G6c (bench 11-09 engine_scripts9 memb / memb11 / memb12, work/re round 135): the container hands Soviet_1 / 2 / 3
    to the skirmish AI at the start (model.handed_to_ai: its Lib_Skirmish_Setup runs UNIT_AI_TRANSFER_ALL), which takes
    their PLACED units off every team -- the crew the map put them in (originalOwner) and their player's own team. A
    level script (a check's `Test ...` own are not) that names such a team -- an order, a kill, a relation -- reaches
    none of them, unless the team gets members by script: some level script puts units on it (UNIT_SET_TEAM / CREATE_*;
    Mission.order does, before its order -- which also takes them out of the AI's hands, aidefense_bench round 61). A
    join in a script of no conditions (the first frame) does not count: the transfer runs after it (memb2), so what
    such a script makes or puts on a team of that player is taken off alike, and only that script's own orders after
    the join reach it (INFERRED from memb2; the order is given before the transfer). B line's aiar5..8 (their
    TEAM_TELEPORT_TO_WAYPOINT on teamSoviet_1 moved nothing, bench round 91) are the known case: AI_PROBES_LEFT."""
    from modkit import model
    handed = model.handed_to_ai(m.map)
    players, default = getattr(m.map, 'PLAYERS', {}), getattr(m.map, 'TEAMS', {})
    crews = {}                                      # bare team name -> a placed unit on it
    for o in m.objects:
        if players.get(o.side) in handed:
            team = (getattr(o, 'props', None) or {}).get('originalOwner')
            team = team if isinstance(team, str) else default.get(o.side)
            if team:
                crews.setdefault(team.split('/')[-1], o.name or o.template)
    mine = [s for s in m.scripts if not s.name.startswith('Test')]

    def team_of(name, a, whole=False):
        types = cat[name]['args']
        return None if TEAM_ARG not in types else str(a[types.index(TEAM_ARG)]) if whole else \
            str(a[types.index(TEAM_ARG)]).split('/')[-1]

    def joins(name):
        return name in JOINS_TEAM or 'CREATE' in name or 'SPAWN' in name
    for s in mine:                                  # made or put on such a team in the first frame: taken off alike
        if not s.when:                              # (INFERRED from memb2's UNIT_SET_TEAM; test_sim)
            for name, *a in s.do:
                team = team_of(name, a, whole=True)
                if team and joins(name) and team.split('/')[0] in handed:
                    crews.setdefault(team.split('/')[-1], f'what {s.name!r} makes / puts on it')
    if not crews or str(m.name).startswith(AI_PROBES_LEFT):
        return []
    filled = {team_of(name, a) for s in mine if s.when for name, *a in s.do if joins(name)}
    out = []
    for s in mine:
        here = set()                                # a first-frame script's own order after its join: before the transfer
        for name, *a in s.do:
            team = team_of(name, a)
            if joins(name):
                here.add(team)
            elif team in crews and team not in filled and team not in here:
                out.append(f'{s.name}: {name} {team}: its member ({crews[team]}) belongs to a player the container '
                           f'hands to the skirmish AI at the start ({"/".join(sorted(handed))}: Lib_Skirmish_Setup), '
                           f'which takes it off every team -- place it on s4..s6, or make it by script')
    return out


def pace_released(m):
    """齐步 (units/pace.py): every pace upgrade a unit is granted is taken away again by a script of the level that
    waits for that unit to be inside an area (where the force was sent). A slowed unit nobody releases stays slow for
    good. A check's `Test ...` own scripts are not looked at."""
    from units import pace
    mine = [s for s in m.scripts if not s.name.startswith('Test')]
    freed = {(a[0], a[1]) for s in mine if any(w[0] == 'NAMED_INSIDE_AREA' for w in s.when)
             for name, *a in s.do if name == 'NAMED_REMOVE_UPGRADE'}
    return [f'{s.name}: {a[1]} is slowed by {a[0]} and no script takes it away when it arrives (齐步)'
            for s in mine for name, *a in s.do
            if name == 'NAMED_RECEIVE_UPGRADE' and pace.is_pace_upgrade(a[0]) and (a[0], a[1]) not in freed]


KIND_IN_AREA = 'PLAYER_HAS_COMPARISON_UNIT_KIND_IN_TRIGGER_AREA'


def kind_counts_in_area(m):
    """E1 (the engine reads one table for every player, bench 2026-11-04): a count of a unit kind in a trigger area is a
    count of everyone's, whatever player the condition names, so a level's own script (a check's `Test ...` own are not)
    never uses it. Ask SKIRMISH_PLAYER_HAS_UNITS_IN_AREA (per player), or count a template
    (PLAYER_HAS_COMPARISON_UNIT_TYPE_IN_TRIGGER_AREA, per player)."""
    return [f'{s.name}: {KIND_IN_AREA} counts every player\'s units of a kind (the engine ignores the player): ask '
            f'SKIRMISH_PLAYER_HAS_UNITS_IN_AREA or count a template'
            for s in m.scripts if not s.name.startswith('Test') for c in s.when if c[0] == KIND_IN_AREA]


def camera_outside_the_view(m):
    """K5 (G10): a level's camera move aims at a view point (ctx.camera: the site held inside the playable area in
    force, a screen's half-size from its edge), so no frame shows the black beyond the border. Every MOVE_CAMERA_TO of
    the level's scripts (a check's `Test ...` own are not) names a waypoint the compiler published a view rect for,
    and the waypoint lies inside it."""
    out = []
    for s in m.scripts:
        if s.name.startswith('Test'):
            continue
        for name, *a in s.do:
            if name not in ('MOVE_CAMERA_TO', 'RESET_CAMERA'):
                continue
            rect, at = m.views.get(a[0]), m.waypoints.get(a[0])
            if rect is None or at is None:
                out.append(f'{s.name}: camera aims at {a[0]!r}, which is no view point (ctx.camera makes them)')
            elif not (rect[0] - 1e-6 <= at[0] <= rect[2] + 1e-6 and rect[1] - 1e-6 <= at[1] <= rect[3] + 1e-6):
                out.append(f'{s.name}: camera aims at {a[0]!r} {at}, outside where the screen stays on the map {rect}')
    return out


OPENING_CAMERA = ' - Opening camera'      # the script plan.py adds that cuts the camera in once the game has set its own


def start_camera_inside_the_view(m):
    """K5 (I23): the camera the game starts with looks at the map's `start` site and nothing moves it before a script
    does, so the first picture shows black beyond the map's edge unless `start` is a screen's half-size inside the
    playable area the mission opens with (the border its start script switches to, else the first, the whole map).
    Else a script with no condition (it runs at the start) must move the camera (MOVE_CAMERA_TO, itself held in view by
    camera_outside_the_view). (User 2026-11-05, A2: a strip of black at the top and a big one top left for the first
    minute, the start 430 from the west edge; A9 the same.)"""
    from modkit import model
    borders = getattr(m.map, 'BORDERS', None) or {}
    start = (getattr(m.map, 'SITES', None) or {}).get('start')
    if not borders or start is None:
        return []
    mine = [s for s in m.scripts if not s.name.startswith('Test')]
    names = list(borders)
    opening = next((names[a[0]] for s in mine if not s.when for name, *a in s.do if name == 'MAP_SWITCH_BORDER'), names[0])
    x0, y0, x1, y1 = model.view_rect([borders[opening]])
    if x0 - 1e-6 <= start.x <= x1 + 1e-6 and y0 - 1e-6 <= start.y <= y1 + 1e-6:
        return []
    if any(name == 'MOVE_CAMERA_TO' for s in mine if not s.when or s.name.endswith(OPENING_CAMERA) for name, *a in s.do):
        return []
    return [f'the start {start.x:.0f}, {start.y:.0f} is outside where the screen stays on the map {(x0, y0, x1, y1)} '
            f'({opening!r}) and no script moves the camera at the start: the first picture shows black (K5)']


# K8 (I4, G14): what a demonstration does that is not seen is not done in the picture. Its scripts are named
# `CNV <tag> - Demo ...`; those that make, take away or move a unit belong to a stage (ctx.stage) with a camera of its
# own, and the stage's geometry holds on the product: the camera aims at a view point whose picture (the ground a
# scene's camera shows, model.LETTERBOX_BAND about it) holds what is to be seen with STAGE_MARGIN to spare and has the
# spots where a unit appears from or goes to unseen STAGE_MARGIN outside it. (User 2026-11-05, A4: "the troops vanished
# on open snow" -- the picture was taken to be 345 units tall (it is ~500), the engineer's cast mark was just under its edge and the sculpture
# the troops went down was just above.)
DEMO_UNIT_ACTIONS = ('CREATE_NAMED_ON_TEAM_AT_WAYPOINT', 'NAMED_DELETE', 'UNIT_TELEPORT_TO_WAYPOINT')


def demo_unframed(m):
    from modkit import model
    k = model.STAGE_MARGIN
    band = model.LETTERBOX_BAND
    out, declared = [], set()
    for st in m.stages:
        at = m.waypoints.get(st['camera'])
        if at is None or st['camera'] not in m.views:
            out.append(f"stage {st['label']}: camera {st['camera']!r} is no view point (ctx.camera makes them)")
            continue
        declared |= set(st['scripts'])
        for what, (x, y) in st['see']:
            if not model.in_letterbox(x - at[0], y - at[1], k):
                out.append(f"stage {st['label']}: {what} at ({x:.0f}, {y:.0f}) is not {k:g} inside the picture of the "
                           f"camera at ({at[0]:.0f}, {at[1]:.0f}) (the band: {band['north']:g} north, {band['south']:g} south of it, "
                           f"{2 * band['half_bottom']:g} .. {2 * band['half_top']:g} wide)")
        for what, (x, y) in st['hide']:
            if model.in_letterbox(x - at[0], y - at[1], -k):
                out.append(f"stage {st['label']}: {what} at ({x:.0f}, {y:.0f}) is less than {k:g} outside the picture of "
                           f"the camera at ({at[0]:.0f}, {at[1]:.0f}): a unit would appear or vanish in view")
        by_name = {s.name: s for s in m.scripts}
        for name in st.get('smoke', ()):
            s = by_name.get(name)
            made = [m.waypoints.get(a[3]) for a in (s.do if s else ()) if a[0] == 'CREATE_UNNAMED_ON_TEAM_AT_WAYPOINT']
            if s is None:
                out.append(f"stage {st['label']}: script {name!r} (it makes or takes away units in the picture) is not built")
            elif not any(p and model.in_letterbox(p[0] - at[0], p[1] - at[1]) for p in made):
                out.append(f"{name}: makes or takes away units in the picture of the camera at ({at[0]:.0f}, {at[1]:.0f}) "
                           f"with no smoke made in it (an unseen appearing or vanishing needs the picture's edge, a seen "
                           f"one a smoke)")
    for s in m.scripts:
        if ' - Demo ' in s.name and not s.name.startswith('Test') and s.name not in declared \
                and any(a[0] in DEMO_UNIT_ACTIONS for a in s.do):
            out.append(f'{s.name}: makes, takes away or moves a unit in a demonstration without a stage (ctx.stage) '
                       f'that frames it')
    return out


# G6 (K6): the commands that give one named unit an order. A level never uses them: a group is a team of the map's own
# and is ordered as one (ctx.order / Mission.order: the units join the team in the same script, so a member lost leaves
# the rest all going and one made later takes the order too, I7).
SINGLE_ORDERS = ('NAMED_ATTACK_NAMED', 'UNIT_GUARD_AREA', 'NAMED_HUNT', 'ATTACK_MOVE_NAMED_UNIT_TO',
                 'MOVE_NAMED_UNIT_TO', 'NAMED_STOP')
# scripts still allowed one (regexes on the script name, matched from its start): only ever deleted from
# (tests/test_architecture G6). Empty: every level goes through the outlet.
SINGLE_ORDERS_LEFT = ()


def single_orders(m, allow=SINGLE_ORDERS_LEFT):
    """G6: no script of the level (a check's `Test ...` own are not) orders one unit by name, except the scripts the
    list `allow` still holds."""
    return [f'{s.name}: {name} orders one unit (ctx.order gives the whole team the order)'
            for s in m.scripts if not s.name.startswith('Test') and not any(re.match(p, s.name) for p in allow)
            for name, *_ in s.do if name in SINGLE_ORDERS]


# K4 (G12): ore, refineries and oil stand in the relations retail's maps keep (resources.py holds the measures; every
# check here reads the finished objects, so a node typed into a map by hand is held to them too).
def _placed(m):
    """Everything standing on the ground: the map's own objects and the mission's."""
    return list(getattr(m.map, 'OBJECTS', ())) + list(m.objects)


def _pads(m):
    """{site name: (x, y, facing radians)}: the refinery pads the map publishes (resources.sites)."""
    return {k: (s.x, s.y, s.facing) for k, s in getattr(m.map, 'SITES', {}).items() if s.facing is not None}


def ore_faces_refinery(m):
    """Every refinery -- a pad the map publishes, one the mission places -- has the ore node it mines straight ahead,
    resources.AXIS away (retail: 138 of 171 exactly there). A placed refinery stands at the pad's facing (Mission.put
    turns it), so a refinery put by raw coordinates, or turned away from its ore, fails here."""
    from modkit import resources
    ore = [(o.x, o.y) for o in _placed(m) if o.template == 'OreNode']
    spots = {f'pad {k}': v for k, v in _pads(m).items()}
    spots.update({f'{o.template} at ({o.x:g}, {o.y:g})': (o.x, o.y, o.angle) for o in _placed(m)
                  if o.template.endswith('Refinery')})
    out = []
    for what, (x, y, a) in spots.items():
        if a is None:
            out.append(f'{what}: no facing (a refinery stands facing its ore: place it on a pad, resources.Field)')
            continue
        want = (x + resources.AXIS * math.cos(a), y + resources.AXIS * math.sin(a))
        near = min((math.dist(want, n) for n in ore), default=None)
        if near is None or near > resources.AXIS_SLACK:
            out.append(f'{what}: no ore node {resources.AXIS:g} straight ahead of it'
                       + ('' if near is None else f' (nearest {near:.0f} off the spot)'))
    return out


def ore_in_groups(m):
    """Ore comes as retail has it: one node or a pair (never a field of three), and every node is one a Field makes --
    the front node of a pad or the one beside it -- not a coordinate typed into the map."""
    from modkit import resources
    ore = [(o.x, o.y) for o in _placed(m) if o.template == 'OreNode']
    made = []
    for x, y, a in _pads(m).values():
        fx, fy = x + resources.AXIS * math.cos(a), y + resources.AXIS * math.sin(a)
        made += [(fx, fy)] + [(fx - s * resources.PAIR_GAP * math.sin(a), fy + s * resources.PAIR_GAP * math.cos(a))
                              for s in (-1, 1)]
    out = [f'OreNode at ({x:g}, {y:g}): not made by a resources.Field (no pad has it ahead or beside)'
           for x, y in ore if min((math.dist((x, y), p) for p in made), default=1e9) > 5.0]
    left = list(ore)
    while left:
        group = [left.pop()]
        for n in left[:]:
            if any(math.dist(n, g) <= resources.PAIR_MAX for g in group):
                group.append(n)
                left.remove(n)
        if len(group) > resources.GROUP_MAX:
            out.append(f'{len(group)} ore nodes together near ({group[0][0]:g}, {group[0][1]:g}): '
                       f'at most {resources.GROUP_MAX} (one or a pair)')
    return out


def ore_faces_back(m):
    """Every node a pad makes faces back at it (angle = the pad's facing + 180, resources.node_angle): retail stands
    them so, and a node turned away makes the miner drive round it -- 45 off costs a fifth of the income, 180 off half
    (round 174). A map pinned to the benches' old geometry (NODES = resources.MEASURED, resources.measured) is let be."""
    from modkit import resources
    from modkit.model import facing
    if getattr(m.map, 'NODES', resources.RETAIL) == resources.MEASURED:
        return []
    out = []
    for x, y, a in _pads(m).values():
        fx, fy = x + resources.AXIS * math.cos(a), y + resources.AXIS * math.sin(a)
        spots = [(fx, fy)] + [(fx - s * resources.PAIR_GAP * math.sin(a), fy + s * resources.PAIR_GAP * math.cos(a))
                              for s in (-1, 1)]
        want = (a + math.pi) % (2 * math.pi)
        for o in _placed(m):
            if o.template != 'OreNode' or min(math.dist((o.x, o.y), p) for p in spots) > 5.0:
                continue
            off = abs((facing(o) - want + math.pi) % (2 * math.pi) - math.pi)
            if off > 1e-3:
                out.append(f'OreNode at ({o.x:g}, {o.y:g}): turned {math.degrees(off):.0f} off facing its refinery '
                           f'(angle {math.degrees(want):g}: resources.objects puts it so)')
    return out


def _bases(m):
    """[(site name, owner, x, y)]: the bases the map's fields serve (resources.Field.base)."""
    sites = getattr(m.map, 'SITES', {})
    return [(f.base, f.owner, sites[f.base].x, sites[f.base].y) for f in getattr(m.map, 'FIELDS', ())
            if f.base in sites]


def oil_off_the_camps(m):
    """Oil is a prize outside the camps: every derrick stands resources.OIL_CLEAR from each enemy base the map's fields
    name and from anything an enemy (s1) of the mission stands on (retail: 96% of derricks, I9: the derrick was in the
    enemy camp)."""
    from modkit import resources
    enemy = [(f'base {k}', x, y) for k, owner, x, y in _bases(m) if owner == 's1']
    enemy += [(f'{o.template} at ({o.x:g}, {o.y:g})', o.x, o.y) for o in m.objects if o.side == 's1']
    return [f'OilDerrick at ({d.x:g}, {d.y:g}): {math.dist((d.x, d.y), (x, y)):.0f} from {what} (at least '
            f'{resources.OIL_CLEAR:g}: oil is outside the camps)'
            for d in _placed(m) if d.template.startswith('OilDerrick')
            for what, x, y in enemy if math.dist((d.x, d.y), (x, y)) < resources.OIL_CLEAR]


def base_has_ore(m):
    """A base has ore to mine within resources.BASE_ORE of it (map-language.md: 开局 1000 以内有一组矿)."""
    from modkit import resources
    ore = [(o.x, o.y) for o in _placed(m) if o.template == 'OreNode']
    return [f'base {k}: no ore within {resources.BASE_ORE:g}' for k, _, x, y in _bases(m)
            if min((math.dist((x, y), n) for n in ore), default=1e9) > resources.BASE_ORE]


def cast_points_clear(m):
    """K3: every place the player casts a spell (Mission.spells: a device's ice marks) is a map site made for it
    (Site.cast > 0; platmap.cast_lint holds the ground and the map's objects off its circle, platprops keeps scenery off),
    the mark is the site itself, and nothing the mission stands on the ground comes within its circle."""
    import platmap
    sites = getattr(m.map, 'SITES', {})
    out = []
    for wp, site in m.spells.items():
        s = sites.get(site)
        if s is None or not s.cast:
            out.append(f'spell mark {wp!r}: site {site!r} is not a cast point (give it Site.cast = platmap.CAST_CLEAR)')
            continue
        if m.waypoints.get(wp) != (s.x, s.y):
            out.append(f'spell mark {wp!r}: not on site {site!r} itself ({m.waypoints.get(wp)} vs {(s.x, s.y)})')
        out += [f'spell mark {wp!r}: {o.template} at ({o.x:g}, {o.y:g}) stands inside the cast circle of {site!r} ({s.cast:g})'
                for o in m.objects if platmap._gap_to(o, s.x, s.y) < s.cast]
    return out


_DESIGN = {}


def map_design(m):
    """K4e: the map's own design lint -- ramps, building sites, structures on flat dry ground, bridges, blocks, gaps,
    the scenery clear of every way and place (platmap.lint, platprops.lint), and every refinery by its ore (ore_lint) --
    on every build, not only in a preview. The map part is held per map module (it does not depend on the mission), the
    ore part reads the mission's objects as well."""
    import platmap
    import platprops
    mod = m.map
    if mod.__name__ not in _DESIGN:
        if hasattr(mod, 'LAYOUT'):
            _DESIGN[mod.__name__] = platmap.lint(mod.LAYOUT, mod.SITES, getattr(mod, 'OBJECTS', []),
                                                 getattr(mod, 'SCENERY', []))
        elif hasattr(mod, 'ground'):
            _DESIGN[mod.__name__] = platprops.lint(None, mod.SITES, getattr(mod, 'OBJECTS', []),
                                                   getattr(mod, 'SCENERY', []), ground=mod.ground())
        else:
            _DESIGN[mod.__name__] = []
    return [f'map {mod.__name__}: {p}' for p in _DESIGN[mod.__name__]] + \
           [f'map {mod.__name__}: {p}' for p in platmap.ore_lint(_placed(m))]


def missing_areas(mission):
    """Trigger areas the scripts name but nobody declared (the map's own areas are replaced by the mission's)."""
    return [p for p in contract(mission) if ' area ' in p]


# A567: benches that mean to put something past the edge, or put it there before A566 and were read so -- mission ->
# the object names (work/re/handoff.md A567: why each reading stands)
OFF_MAP_AS_BENCHED = {
    'CampActsEdg': {'UNIT - CNV A12 DS', 'UNIT - CNV A12 DA'},      # hypothesis D: stores past the edge as s08 / ep01
    'CampA1Stq': {'UNIT - CNV A1Hold House m In 0', 'UNIT - CNV A1Hold House m In 1'},  # garrisoned at s0
    'CampA1Str': {'UNIT - CNV A1Hold House n In 0', 'UNIT - CNV A1Hold House n In 1'},  # garrisoned at s0
    'CampFrNear': {'UNIT - Friendly second'}, 'CampFrSwap': {'UNIT - Friendly MCV'},    # the far MCV of three
}


def off_the_map(m):
    """A566: a unit put past the playable area (in the border round it) takes a script's garrison order but not its
    attack order (engine_pkgx / pkgy / pkgar 450 south of a house at y 400), so what a bench reads there is the border,
    not the rule. Every object and waypoint lies inside the map's playable area (its DIMS, else platmap.CONTAINER)."""
    import platmap
    w, h, b = getattr(m.map, 'DIMS', platmap.CONTAINER)
    east, north = (w - 2 * b) * platmap.CELL, (h - 2 * b) * platmap.CELL
    kept = OFF_MAP_AS_BENCHED.get(m.name, set())
    points = [(f'object {o.template}', o.x, o.y) for o in m.objects if o.name not in kept]
    points += [(f'waypoint {k!r}', x, y) for k, (x, y) in m.waypoints.items()]
    return [f'{what} at ({x:g}, {y:g}): outside the playable area (0-{east:g}, 0-{north:g})'
            for what, x, y in points if not (0 <= x <= east and 0 <= y <= north)]


def contract(mission):
    """What the mission (merged with its check) uses that nobody published -- checked before any build:
    objects placed by raw coordinates, on a site the map lacks or past its playable area; cast parts naming no object; script arguments
    naming an object, waypoint, trigger area, team, player, string or special power nobody declared, a template
    that is neither cast nor one of the mission's units; a named object fired with a power its unit does not
    publish."""
    import mapscript
    m, cat, out = mission, mapscript.catalog(), []
    sites = getattr(m.map, 'SITES', {})
    named = {o.name: o for o in m.objects if o.name}
    named.update({o.name: o for o in getattr(m.map, 'STRONGPOINTS', {}).values()})     # the map's, published
    # a named bridge's BridgeBuilder names its gatehouses (retail j07 'o_bridge_00_GateHouse2'; engine_bridgefix)
    named.update({f'{o.name}_GateHouse{k}': o for o in m.objects if o.name and getattr(o, 'flags', 0) in (16, 32)
                  for k in (1, 2)})
    out += [f'object {o.template} at ({o.x:g}, {o.y:g}): placed by raw coordinates, not by a map site'
            for o in m.objects if not o.site]
    out += [f'object {o.template}: map has no site {o.site!r}' for o in m.objects if o.site and o.site not in sites]
    out += off_the_map(m)
    # an object a script creates by name is declared by that script (the first argument of the CREATE_NAMED_* ones)
    created = {args[0] for s in m.scripts for name, *args in s.do if name in CREATES_NAMED}
    # ... and so is a name a script points at an unnamed unit of a kind (the retail campaign names a building so)
    created |= {args[3] for s in m.scripts for name, *args in s.do if name in (POINTS_AT_UNNAMED, POINTS_AT_ANY)}
    created |= {args[2] for s in m.scripts for name, *args in s.do if name == POINTS_AT_TEAMS}
    created |= {args[0] for s in m.scripts for name, *args in s.do + s.orelse if name == 'SET_UNIT_REFERENCE'}
    out += [f'cast {k}: no object named {r.name!r}' for k, r in m.cast.items()
            if r.name and r.name not in named and r.name not in created]
    # a role's key is no other object's name, and no object is named as a numbered group of roles stands ('guard'
    # beside roles 'guard 1', 'guard 2'): a line naming the object reads the role (Sim.pick), so the player's and
    # autoplay's orders to it would go to another (same-name sweep 11-19b O22 / O23; 0 of 1,098 builds had one).
    # Every name the run holds counts: the mission's, the ones its scripts make, and the named objects the map
    # places itself (its OBJECTS, which the Sim loads beside the mission's; review 1119x P2)
    loaded = {o.name for o in getattr(m.map, 'OBJECTS', ()) if getattr(o, 'name', '')}
    for x in sorted(set(named) | created | loaded):
        if x in m.cast:
            if m.cast[x].name != x:
                out.append(f'cast {x}: the key is another object\'s name (the role is {m.cast[x].name!r})')
        elif [r.name for k, r in m.cast.items() if re.fullmatch(re.escape(x) + r' \d+', k)] not in ([], [x]):
            out.append(f'object {x}: named as the roles {x} 1, {x} 2 ... are (a line naming it reads them)')
    out += [f'mark {k}: no waypoint {w!r}' for k, w in m.marks.items() if w not in m.waypoints]
    powers = {}                         # {ability: units publishing it} (a shared toggle: several kinds, one command)
    for u in m.units:
        for p in u.abilities.values():
            powers.setdefault(p, []).append(u)
    known = {AREA_ARG: ('area', m.areas), TEAM_ARG: ('team', set(getattr(m.map, 'TEAMS', {}).values()) | set(getattr(m.map, 'AI_TEAMS', {}).values())
                                    | set(m.teams.values())),
             WAYPOINT_ARG: ('waypoint', m.waypoints), PLAYER_ARG: ('player', set(getattr(m.map, 'PLAYERS', {}).values()) | PLAYER_MASKS),
             OBJECT_ARG: ('object', set(named) | created | loaded), STRING_ARG: ('string', m.strings), POWER_ARG: ('power', set(powers) | RETAIL_POWERS | spellbook_powers()),
             COMMAND_ARG: ('command button', set(powers) | RETAIL_COMMANDS), OBJECTIVE_ARG: ('objective', {g.name for g in m.objectives}),
             TEMPLATE_ARG: ('template', {r.template for r in m.cast.values()} | {u.id for u in m.units} | m.spawns
                            | {args[1] for s in m.scripts for name, *args in s.do               # an object list
                               if name == 'OBJECTLIST_ADDOBJECTTYPE'})}                          # reads as a type
    known[PATH_ARG] = ('waypoint path', {x for v in getattr(m, 'labels', {}).values() for x in v})
    out += [f'path link {a!r} -> {b!r}: no waypoint {n!r}' for a, b in getattr(m, 'links', ())
            for n in dict.fromkeys((a, b)) if n not in m.waypoints]
    out += [f'path label on {w!r}: no such waypoint' for w in getattr(m, 'labels', {}) if w not in m.waypoints]
    if m.music:
        known[MUSIC_EVENT_ARG] = ('music event', m.music.events)

    def latin(v):
        try:
            v.encode('latin-1')
            return True
        except UnicodeEncodeError:
            return False
    # the map stores names and script arguments as Latin-1 (only the string table's texts are Unicode): a plan's
    # Chinese in a script name would crash the build (2026-10-24)
    out += [f'script name {s.name!r}: not Latin-1' for s in m.scripts if not latin(s.name)]
    seen = collections.Counter(s.name for s in m.scripts)
    out += [f'script name {k!r}: {n} scripts have it' for k, n in seen.items() if n > 1]
    out += [f'{kind} {v!r}: not Latin-1' for kind, vs in (('object', named), ('waypoint', m.waypoints),
                                                          ('area', m.areas)) for v in vs if not latin(v)]
    out += [f'waypoint path {v!r}: not Latin-1' for v in known[PATH_ARG][1] if not latin(v)]
    out += [f'{s.name}: {name} argument {v!r}: not Latin-1' for s in m.scripts for name, *args in s.when + s.do
            for v in args if isinstance(v, str) and not latin(v)]
    out += said_outside_the_outlet(m, cat)
    out += said_lines_kept(m)
    out += said_once_and_on_time(m)
    out += team_orders_land(m) + placed_ai_units_unordered(m, cat) + kind_counts_in_area(m)
    out += camera_outside_the_view(m) + start_camera_inside_the_view(m) + demo_unframed(m)
    out += music_resumes(m) + ending_line_fits(m)
    out += single_orders(m) + pace_released(m)
    out += ore_faces_refinery(m) + ore_in_groups(m) + ore_faces_back(m)
    out += oil_off_the_camps(m) + base_has_ore(m) + cast_points_clear(m) + map_design(m)
    for s in m.scripts:
        for name, *args in s.when + s.do:
            types = cat[name]['args']
            for t, v in zip(types, args):
                if t in known and v not in known[t][1] and v not in THIS_NAMES \
                        and not (t == COMMAND_ARG and RETAIL_BUILD.match(str(v))) \
                        and not ((known[t][0] == 'template' or t == POWER_ARG) and
                                 str(v).lower() in {str(k).lower() for k in known[t][1]}):
                    # a template or power in another case passes: retail a06 / j01 write TYPE_SELECTED's, s03 its
                    # nanoswarm in lower case (benches/ui/presentation/checks.py#engine_eyes all; engine_super x: the game takes the power)
                    out.append(f'{s.name}: {name} {known[t][0]} {v!r} not published')
                if t == SOUND_ARG and str(v).startswith('CNV_') and v not in (m.voice.events if m.voice else ()):
                    out.append(f'{s.name}: {name} voice line {v!r} not in the voice pack')
            own = POWER_ARG if POWER_ARG in types else COMMAND_ARG
            if OBJECT_ARG in types and own in types:                # NAMED_FIRE_SPECIAL_POWER_* / _USE_COMMANDBUTTON_*
                who, power = args[types.index(OBJECT_ARG)], args[types.index(own)]
                if who in named and power in powers and named[who].template not in {u.id for u in powers[power]}:
                    out.append(f'{s.name}: {who} ({named[who].template}) fired {power}, an ability of '
                               f'{"/".join(u.id for u in powers[power])}')
    return out


# What an acceptance check may add to the mission it checks (ADR 0016: the test build is the release build plus
# observation): the action -> the index of the name it writes. Everything here only reads the game into the check's
# own counters, flags, timers and references, or moves the camera as a player can. Not here, and so not allowed:
# anything that acts on units (kill, health, teleport, status, orders, abilities fired by script), money, AI, and the
# view rules -- MAP_REVEAL_ALL_PERM would hide a black start (K5), MAP_SWITCH_BORDER changes the playable area.
OBSERVE = {
    'SET_COUNTER': 1, 'INCREMENT_COUNTER': -1, 'SET_MILLISECOND_TIMER': 1, 'SET_FLAG': 1,
    'SET_UNIT_HEALTH_PERCENTAGE_TO_COUNTER': -1, 'SET_PLAYER_OWNERSHIP_OF_TYPE_COUNTER': -1,
    'SET_PLAYER_MONEY_TO_COUNTER': -1, POINTS_AT_UNNAMED: -1, POINTS_AT_ANY: -1,
    'MOVE_CAMERA_TO': None,
}


def observes(mission, test):
    """Why `test` is not observation only (empty: it is, and may run as an acceptance check on the release build):
    it adds units or objects, uses an action outside OBSERVE, or writes a counter / flag / timer / reference the
    mission's own scripts use (overriding the level, like a switch held off every frame). Waypoints and trigger
    areas it adds are fine: they are geometry, read by its conditions only. A test that acts is a device unit test
    (机关单测): useful, but no evidence for the player's game."""
    out = [f'adds {len(getattr(test, f))} {f}' for f in ('units', 'objects') if getattr(test, f)]
    if test.counters and len(test.counters) + len(mission.countdowns) > 4:          # model.COUNTER_LINES
        out.append(f'{len(test.counters)} counters would push the mission\'s countdowns off the screen')
    used = {a for s in mission.scripts for part in (s.when, s.do) for x in part if isinstance(x, tuple)
            for a in x[1:] if isinstance(a, str)}
    for s in test.scripts:
        for x in s.do:
            if x[0] not in OBSERVE:
                out.append(f'{s.name}: {x[0]} acts on the game')
            elif OBSERVE[x[0]] is not None and x[OBSERVE[x[0]]] in used:
                out.append(f'{s.name}: {x[0]} writes {x[OBSERVE[x[0]]]!r}, which the mission itself uses')
    return out


CONTROL_FREE = ('name', 'facts', 'expect')      # what a control build may change of its original (Mission, Test)


def control_drift(original, control):
    """What a control build changes of its original besides the module it takes out, one line each: [] when it keeps
    to it (review 1119 qq P3 / pp P3 #7: two builds told apart by one module and nothing else -- the same placement,
    scripts, counters, bench calls). original, control: (Mission, Test) each. Free: the mod name, the facts, what it
    expects of its counters. A name may say Off where the original's says On (CNVE177On -> CNVE177Off); an XML text
    may lack one whole element of the original's (the module taken out), nothing else -- and some XML text must."""
    out, took = [], []
    for x, y in zip(original, control):
        _drift(x, y, type(x).__name__, out, took, CONTROL_FREE)
    return out + _took(took, 'the control')


def _off(v):
    return v.replace('On', 'Off') if isinstance(v, str) else v


def arm_drift(parts, a, b, *free):
    """Two arms of one build on one map (review 1119 qq P3, step 2), one line each: [] when the control arm keeps to
    its original -- each object and waypoint whose name says `a` ('E172 On gun', 'CNVE168On'; not 'RevealShroudOnFire') has its
    twin saying `b`, all of them one shift away and alike else (template, side, facing, properties); each unit of
    ours named for `a` has its twin lacking one whole XML element of it, nothing else, and some unit does. parts: the
    resolved Mission and Test; free: more Obj fields that may differ, said (and why) where CONTROL_ARMS declares them.
    Scripts: each condition / action naming one arm's thing has its twin naming the other's (the rest, an arm's
    counter weights, differ by design)."""
    was, now = (re.compile(rf'(?<![a-z]){t}(?![a-z])') for t in (a, b))
    off = lambda v: was.sub(b, v) if isinstance(v, str) else v     # noqa: E731
    out, took, shift = [], [], set()
    things = [(o.name, o.x, o.y, o) for p in parts for o in p.objects] + \
             [(n, x, y, None) for p in parts for n, (x, y) in p.waypoints.items()]
    twins = {n: (x, y, o) for n, x, y, o in things if now.search(n)}
    for n, x, y, o in things:
        if was.search(n):
            if off(n) not in twins:
                out.append(f'{n!r}: no twin {off(n)!r}')
                continue
            tx, ty, t = twins.pop(off(n))
            shift.add((round(tx - x, 3), round(ty - y, 3)))
            if o is not None:
                _drift(o, t, n, out, took, ('x', 'y', 'site') + free, off)
    units = {u.id: u for p in parts for u in p.units}
    for u in [u for u in units.values() if was.search(u.id)]:
        if off(u.id) in units:
            _drift(u, units.pop(off(u.id)), u.id, out, took, (), off)
        else:
            out.append(f'{u.id!r}: no twin {off(u.id)!r}')
    out += [f'{n!r}: no twin saying {a}' for n in list(twins) + [u for u in units if now.search(u)]]
    # a step acting on both arms is shared, and may wait on one arm's state (E880 engine_slaughter_p z: both lanes'
    # second targets placed once the retail lane's drones are home -- the control lane's never come home); so may a
    # step that only observes (OBSERVE: z's count of the retail lane's drones out again)
    both = lambda s: all(i[0] in OBSERVE for i in s.do) or \
        all(any(t.search(str(v)) for i in s.do for v in i) for t in (was, now))     # noqa: E731
    said = lambda t: collections.Counter(repr(tuple(map(off, i))) for p in parts for s in getattr(p, 'scripts', ())  # noqa: E731
                                         for i in ([] if both(s) else s.when) + s.do + s.orelse
                                         if any(t.search(str(v)) for v in i))
    lost, more = said(was) - said(now), said(now) - said(was)      # a condition / action naming an arm's thing has
    out += [f'script {k}: only in arm {a}' for k in sorted(lost)] + \
        [f'script {k}: only in arm {b}' for k in sorted(more)]     # its twin in the other (weights free: tt P3 #7)
    if len(shift) == 1:     # an object named for neither arm inside one arm's box has its alike twin in the other
        (dx, dy), box = next(iter(shift)), {}
        for n, x, y, _ in things:
            for t, sx, sy in ((was, 0, 0), (now, dx, dy)):
                if t.search(n):
                    lo, hi = box.get(t, ((x, y), (x, y)))
                    box[t] = ((min(lo[0], x), min(lo[1], y)), (max(hi[0], x), max(hi[1], y)))
        plain = [o for p in parts for o in p.objects if not (was.search(o.name) or now.search(o.name))]
        inside = lambda o, t: was in box and now in box and all(                        # noqa: E731
            box[t][0][i] <= v <= box[t][1][i] for i, v in enumerate((o.x, o.y)))
        out += sorted({f'{o.name or o.template!r} at ({o.x:g}, {o.y:g}): not as many in the other arm'
                       for o in plain for t, k in ((was, 1), (now, -1)) if inside(o, t)
                       and sum(_alike(o, q, 0, 0) for q in plain) != sum(_alike(o, q, k * dx, k * dy) for q in plain)})
    return out + ([f'arm {b} is not one shift of arm {a}: {sorted(shift)}'] if len(shift) != 1 else []) + \
        _took(took, f'arm {b}')


def _alike(o, q, dx, dy):
    import dataclasses
    return abs(q.x - o.x - dx) < 1e-3 and abs(q.y - o.y - dy) < 1e-3 and \
        dataclasses.replace(o, x=q.x, y=q.y, site=q.site) == q


def _drift(x, y, at, out, took, free=(), off=_off):
    import dataclasses
    import types
    if x is y:
        return
    if isinstance(x, types.ModuleType) and isinstance(y, types.ModuleType):   # a map, or a copy made for one build
        x, y = ({k: v for k, v in vars(m).items() if not k.startswith('__')} for m in (x, y))
    if dataclasses.is_dataclass(x) and type(x) is type(y):
        for f in dataclasses.fields(x):
            if f.name not in free:
                _drift(getattr(x, f.name), getattr(y, f.name), f'{at}.{f.name}', out, took, (), off)
    elif isinstance(x, dict) and isinstance(y, dict):
        keys = {k if k in y else off(k): k for k in x}         # the control's key -> the original's
        for k in sorted(keys.keys() | y.keys(), key=repr):
            if k in keys and k in y:
                _drift(x[keys[k]], y[k], f'{at}[{k!r}]', out, took, (), off)
            else:
                out.append(f'{at}[{k!r}]: only in the ' + ('control' if k in y else 'original'))
    elif isinstance(x, (set, frozenset)) and isinstance(y, (set, frozenset)):
        if {v if v in y else off(v) for v in x} != y:
            out.append(f'{at}: {sorted(x, key=repr)} -> {sorted(y, key=repr)}')
    elif isinstance(x, (list, tuple)) and isinstance(y, (list, tuple)) and len(x) == len(y):
        for k, (a, b) in enumerate(zip(x, y)):
            _drift(a, b, f'{at}[{k}]', out, took, (), off)
    elif (gone := _less_one(x, y, off)):
        took.append((at, gone))
    elif not (x == y or off(x) == y):
        short = lambda v: repr(v) if len(repr(v)) < 80 else repr(v)[:60] + f'... ({len(repr(v))} chars)'
        out.append(f'{at}: {short(x)} -> {short(y)}')


def _less_one(x, y, off=_off):
    """The tag of the one whole element (and all it holds) the XML text y lacks of x, nothing else changed; else None."""
    import xml.etree.ElementTree as ET
    if not (isinstance(x, str) and isinstance(y, str) and x != y and x.lstrip().startswith('<')):
        return None
    try:
        a, b = (ET.fromstring(re.sub(r'^\s*<\?xml[^>]*\?>', '', t)) for t in (x, y))
    except ET.ParseError:
        return None
    return _one_out(a, b, off)


def _one_out(a, b, off):
    """The tag of the one element b lacks of a, else None."""
    if not _same(a, b, off, deep=False):
        return None
    ka, kb = list(a), list(b)
    if len(ka) == len(kb) + 1:
        return next((ka[k].tag for k in range(len(ka))
                     if all(_same(p, q, off) for p, q in zip(ka[:k] + ka[k + 1:], kb))), None)
    odd = [(p, q) for p, q in zip(ka, kb) if not _same(p, q, off)]
    return _one_out(*odd[0], off) if len(ka) == len(kb) and len(odd) == 1 else None


def _took(took, who):
    """[] when the control takes out one module (one tag, from one XML text or several: a recall's copies), else why
    (review tt P3 #7: a second XML pair lacking another element passed)."""
    tags = sorted({t for _, t in took})
    return [f'{who} takes nothing out'] if not tags else [] if len(tags) == 1 else [f'{who} takes out modules {tags}']


def _same(a, b, off, deep=True):
    """Elements a, b alike: tag, attributes (a value may say Off for On), text; with deep, their elements too."""
    if a.tag != b.tag or (a.text or '').strip() != (b.text or '').strip() or a.attrib.keys() != b.attrib.keys() \
            or any(v != b.attrib[k] and off(v) != b.attrib[k] for k, v in a.attrib.items()):
        return False
    return not deep or (len(a) == len(b) and all(_same(p, q, off) for p, q in zip(a, b)))
