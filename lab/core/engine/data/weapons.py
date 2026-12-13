"""A unit's weapons from the game's data: the WeaponTemplates (retail, and a mission's own) read into fields
(_weapons), each resolved into damage per second and a shot schedule by its clip's rhythm in whole frames (_resolve,
_clip_frames, _shot_times), the unit's weapon slots and sets (fight, template_weapons, weapon_sets), the combat cache
(work/sim_combat_*.json: every retail unit's health, armour and weapons), and the death and special weapons' blasts.
engine.data.units re-exports these names (its old home); the few names of other clusters still there are taken from
it at call time."""
import json
import math
import os
import re
import xml.etree.ElementTree as ET

from engine.data.merge import module_blocks
from engine.data.modifiers import modifier
from engine.data.source import SAGEXML, _campaign_overrides, _inherited, _reads, _xml, labpaths, number, parent
from engine.ports.templates import attr as _attr, blocks as _blocks, num as _num, secs as _secs


COMBAT_CACHE = os.path.join(labpaths.WORK, 'sim_combat_v67.json')    # v67: campaign override MaxHealth (A600; a stray v66 file exists); v65: direct DamageScalarDetails (A599 scalars); v64: FiringDuration / ClipReloadTime ranges at their drawn mean (A599 _drawn; a stray v63 file is the dropped mean patch's); v62: the self-position shot's DamageArc (A571; a stray v61 file exists); v60: first clip's load range and activation (CX256); v59: MaxHealth up the chain (A483); v58: the OCL's drones (A463); v57: self_shell (A441); v56: the Molotov's contained nugget (WindowBlastFX is art, A432); v55: CanFireWhileMoving (A405); v54: direct DeathType (E280); v53: King Oni's arc shocks (A393); v52: PsyonicBlast's infantry shock (A391); v51: inherited armour (A387 h); v50: the dog's pounce (A386); v49: the SPN's StatusBitFlagsExclude (A374); v48: the shotgun's self-centred arc shock (A363); v47: the grapple nugget (E226); v46: the lift's retail filter; v45: the link guns' ally filter; v44: + taper (DamageDealtAtSelfPosition); v43: weapons from the data port (W1), the cache keeps `sets`; v42: the leech nugget's AI-only damage; v41: Rush infantry/status combination; v40: isolated forbidden object-status gate
                                                                    # (Flags ATTACK_NEEDS_LINE_OF_SIGHT)


def _weapon_files():
    out = []
    for root, _, files in os.walk(SAGEXML):
        for f in files:
            if f.endswith('.xml'):
                p = os.path.join(root, f)
                try:
                    text = open(p, encoding='utf-8', errors='replace').read()
                except OSError:
                    continue
                if '<WeaponTemplate' in text:
                    out.append(text)
    return out


HIT_NUGGETS = ('DamageNugget', 'LineDamageNugget')     # nuggets whose Damage takes health off what they hit (a
                                                        # LineDamageNugget: the sniper rifles, the wave-force beams)


def _weapons(texts, base_table=None):
    """Weapon template id -> {range, damage, type, shots, cycle, anti, warhead, los}; a projectile's damage is its
    warhead's (filled in by _resolve). A template with inheritFrom takes what it does not write from its parent
    (the flak trooper's anti-air SovietAntiVehicleFlakLauncher_Aircraft writes only its range and anti mask: without
    this it had no damage and never fired at aircraft; bench 2026-11-08 engine_air flak*). A template that inherits
    from its own id (Includes/CampaignOverrides: the conscript's AK47, the tesla trooper's gun, the Apollo's cannon,
    the Century bomber's bombs) changes what it writes on the earlier template of that id, it does not replace it.
    base_table: resolved templates (the retail ones) a parent not among `texts` is looked up in (a mission's own
    weapon inheriting a retail one)."""
    defs = []                                           # (id, what it writes, parent) in file order
    for text in texts:
        for head, body in _blocks(text, 'WeaponTemplate'):
            wid = _attr(head, 'id')
            if not wid:
                continue
            bare = re.sub(r'<!--.*?-->', '', body, flags=re.S)
            dmg = [(_num(_attr(h, 'Damage')), _attr(h, 'DamageType', ''), _attr(h, 'DeathType')) for tag in HIT_NUGGETS
                   for h, _ in _blocks(bare, tag) if _attr(h, 'Damage') is not None]
            war = [_attr(h, 'WarheadTemplate') for h, _ in _blocks(bare, 'ProjectileNugget')]
            projectiles = [_attr(h, 'ProjectileTemplate') for h, _ in _blocks(bare, 'ProjectileNugget')]
            fire = re.search(r'<FiringDuration\b[^>]*MinSeconds="([^"]+)"(?:\s+MaxSeconds="([^"]+)")?', body)
            reload_ = next((h for h, _ in _blocks(bare, 'ClipReloadTime')), '')
            delay = re.search(r'<DelayBetweenShots\b[^>]*MinSeconds="([^"]+)"', body)
            pre = re.search(r'<PreAttackDelay\b[^>]*MinSeconds="([^"]+)"', body)
            ocl = [_attr(h, 'WeaponOCL') for h, _ in _blocks(bare, 'WeaponOCLNugget')]
            # the cryo beam's freeze: a SecondaryDamageNugget's Amount a shot, not one that needs an upgrade (the
            # Allied High Technology one)
            sd = [_num(_attr(h, 'Amount')) for h, i in _blocks(bare, 'SecondaryDamageNugget')
                  if '<RequiredUpgrade' not in (i or '')]
            got = {}                                            # only what this template writes
            if any(projectiles):
                got['projectile'] = next(p for p in projectiles if p)
            supp = [(_num(_attr(h, 'Radius')), _num(_attr(h, 'Suppression')),
                     _secs(_attr(h, 'DurationSeconds', '0s')))
                    for h, _ in _blocks(bare, 'SuppressionNugget')]
            if supp:
                got['suppression'] = supp
            # Only the unfiltered, single-target form is explained by round 1.
            # Retain unsupported forms as gaps instead of applying them to everyone.
            mods, unsupported = [], []
            lifts = []
            for h, inner in _blocks(bare, 'ActivateLiftObjectNugget'):
                filters = list(_blocks(inner, 'SpecialObjectFilter'))
                f, fi = filters[0] if len(filters) == 1 else ('', '')
                rest = re.sub(r'<SpecialObjectFilter\b.*?(?:/>|>.*?</SpecialObjectFilter>)', '', inner, flags=re.S)
                things = re.findall(r'<ExcludeThing>\s*([^<>\s]+)\s*</ExcludeThing>', fi)
                if (rest.strip() or re.sub(r'<ExcludeThing>[^<]*</ExcludeThing>', '', fi).strip() or len(filters) > 1
                        or (filters and _attr(f, 'Rule', 'ANY') != 'ANY')
                        or set(re.findall(r'(\w+)\s*=', f)) - {'Rule', 'Include', 'Exclude', 'StatusBitFlagsExclude'}
                        or set(re.findall(r'(\w+)\s*=', h)) - {'id', 'Lifetime'}):
                    unsupported.append('ActivateLiftObjectNugget')
                else:   # ExcludeThing and StatusBitFlagsExclude: the retail filters (engine_liftground)
                    lifts.append(dict(include=_attr(f, 'Include', '').split(), exclude=_attr(f, 'Exclude', '').split(),
                                      things=[t.lower() for t in things],
                                      status=_attr(f, 'StatusBitFlagsExclude', '').split()))
            if lifts:
                got['lift'] = lifts
            grapples = [dict(forbidden=_attr(h, 'ForbiddenTargetObjectStatus', '').split(),
                             include=_attr(f, 'Include', '').split(), exclude=_attr(f, 'Exclude', '').split())
                        for h, inner in _blocks(bare, 'GrapplingHookNugget')
                        for f in [next((fh for fh, _ in _blocks(inner, 'SpecialObjectFilter')), '')]]
            if grapples:        # the caster's GrapplingHookUpdate pulls (E226)
                got['grapple'] = grapples
            impacts, delayed_impacts = [], []
            for h, inner in _blocks(bare, 'MetaImpactNugget'):
                # Retail Omega writes Amount/Radius/Z with spaces around '='.
                h = re.sub(r'(\w+)\s*=\s*"', r'\1="', h)
                # Delayed payloads feed only the isolated expiry interface.
                # Never send them through immediate Physics: observation and
                # landing phases remain unresolved, as do other variants.
                unsupported.append('MetaImpactNugget')
                fields = set(re.findall(r'(\w+)\s*=', h))
                # Only the measured Sickle / magnetic ground filter spellings are enabled. Other
                # predicates and delayed filtered shocks remain explicit gaps.
                target_filter = None
                forbidden = _attr(h, 'ForbiddenTargetModelCondition', '').split()
                stunned = set(forbidden) == {'STUNNED', 'STUNNED_STANDING_UP', 'STUNNED_FLAILING'}
                children = list(_blocks(inner or '', 'SpecialObjectFilter'))
                if len(children) == 1:
                    fh, fi = children[0]
                    attrs = dict(re.findall(r'(\w+)\s*=\s*"([^"]*)"', fh))
                    relation = attrs.get('Relationship')
                    status_exclude = attrs.get('StatusBitFlagsExclude')
                    sickle_attrs = dict(Rule='ANY', Relationship=relation, Include='INFANTRY')
                    if status_exclude is not None:
                        sickle_attrs['StatusBitFlagsExclude'] = status_exclude
                    if (not fi.strip() and attrs == sickle_attrs
                            and status_exclude in (None, 'NO_COLLISIONS')
                            and relation in ('ENEMIES', 'ALLIES')
                            # CampKSG b removed only the ENEMIES exclusion.
                            and (status_exclude is not None or relation == 'ENEMIES')
                            and stunned
                            and not re.sub(r'<SpecialObjectFilter\b[^>]*>.*?</SpecialObjectFilter>',
                                           '', inner, flags=re.S).strip()
                            and 'ShockwaveDelaySeconds' not in fields):
                        target_filter = dict(relation=relation, forbidden=forbidden,
                                             status_exclude=(status_exclude or '').split())
                    things = re.findall(r'<IncludeThing>\s*([^<>\s]+)\s*</IncludeThing>', fi)
                    if (attrs == dict(Rule='ALL', Exclude='AIRCRAFT INFANTRY',
                                      StatusBitFlagsExclude='UNDER_IRON_CURTAIN')
                            and set(things) == {'SovietScoutVehicle', 'SovietHeavyAntiVehicleInfantry'}
                            and len(things) == 2 and not forbidden
                            and not re.sub(r'<IncludeThing>\s*[^<>\s]+\s*</IncludeThing>', '', fi).strip()
                            and len(children) == 1
                            and not re.sub(r'<SpecialObjectFilter\b[^>]*>.*?</SpecialObjectFilter>',
                                           '', inner, flags=re.S).strip()
                            and 'ShockwaveDelaySeconds' not in fields
                            and _num(_attr(h, 'ShockWaveZMult', '1')) == 0):
                        target_filter = dict(magnetic_ground=True, include_templates=things)
                    # CampKKG: exact retail Rush infantry selector with its
                    # scripted status gate; King Oni's three stun conditions as the Sickle's (A393).
                    if (attrs == dict(Rule='ANY', Include='INFANTRY') and not fi.strip()
                            and (not forbidden or stunned)
                            and not re.sub(r'<SpecialObjectFilter\b[^>]*>.*?</SpecialObjectFilter>',
                                           '', inner, flags=re.S).strip()
                            and _attr(h, 'ForbiddenTargetObjectStatus') == 'LEECHED_TARGET_ACTIVE'
                            and not fields & {'ShockwaveDelaySeconds', 'InvertShockWave'}):
                        target_filter = dict(rush_infantry=True)
                    # A391 engine_knock_psy a: retail PsyonicBlast's Rule NONE + Include INFANTRY shocks the man,
                    # not a 0-resistance tank (NONE + a list = the list, as aitfnone's team filter)
                    if (attrs == dict(Rule='NONE', Include='INFANTRY', StatusBitFlagsExclude='NO_COLLISIONS')
                            and not fi.strip() and not forbidden and len(children) == 1
                            and _attr(h, 'ShockWaveClearRadius', 'false') == 'false'):
                        target_filter = dict(kinds=['INFANTRY'], status_exclude=['NO_COLLISIONS'])
                # CampKOG isolates this status, CampKKG adds only infantry.
                # Native leech lifecycle and other combinations remain gaps.
                object_gate = (_attr(h, 'ForbiddenTargetObjectStatus') == 'LEECHED_TARGET_ACTIVE'
                               and (not forbidden or stunned)
                               and ((not target_filter and not (inner or '').strip())
                                    or target_filter == dict(rush_infantry=True)
                                    or (target_filter or {}).get('relation') == 'ENEMIES')
                               and 'ShockwaveDelaySeconds' not in fields
                               and 'InvertShockWave' not in fields)
                # A363: the retail shotgun (Arc 5d + Forbidden STUNNED_FLAILING, no filter); its arc runs about the
                # shooter's line, so meta_impact.launch takes it only from a DamageDealtAtSelfPosition weapon.
                # engine_knock_arc b: Forbidden STUNNED_FLAILING alone shocks every standing man.
                shotgun = (not (inner or '').strip() and forbidden == ['STUNNED_FLAILING']
                           and re.fullmatch(r'\d+(\.\d+)?d', _attr(h, 'ShockWaveArc', '0d')) is not None
                           and not fields & {'ShockwaveDelaySeconds', 'InvertShockWave'})
                # A393 engine_knock_oni: King Oni's melee / rush arcs over its infantry filters; engine_knock_kami:
                # the kamikaze's, no filter
                oni = (object_gate and stunned and (target_filter is not None or not (inner or '').strip())
                       and re.fullmatch(r'\d+(\.\d+)?d', _attr(h, 'ShockWaveArc', '0d')) is not None)
                if ((not (inner or '').strip() and not forbidden) or target_filter or shotgun or oni) and fields <= {
                        'id', 'ShockWaveAmount', 'ShockWaveRadius', 'ShockWaveZMult', 'ShockWaveTaperOff',
                        'ShockwaveDelaySeconds', 'InvertShockWave',
                        *(['ShockWaveArc'] if shotgun or oni else []),
                        *(['ShockWaveClearRadius'] if _attr(h, 'ShockWaveClearRadius') == 'false' else []),   # default
                        *(['ForbiddenTargetObjectStatus'] if object_gate else []),
                        *(['ForbiddenTargetModelCondition'] if target_filter or shotgun or oni else [])} and all(
                        _attr(h, field) is not None for field in
                        ('ShockWaveAmount', 'ShockWaveRadius')):
                    seconds = _secs(_attr(h, 'ShockwaveDelaySeconds', '0s'))
                    if not math.isfinite(seconds) or seconds < 0:
                        continue
                    invert = _attr(h, 'InvertShockWave', 'false')
                    if invert not in ('true', 'false') or ('InvertShockWave' in fields and (
                            seconds > 0 or (target_filter and not target_filter.get('magnetic_ground'))
                            or _num(_attr(h, 'ShockWaveZMult', '1')) != 0)):
                        continue  # Only measured immediate horizontal inversion spellings.
                    effect = dict(amount=_num(_attr(h, 'ShockWaveAmount')),
                                  radius=_num(_attr(h, 'ShockWaveRadius')),
                                  zmult=_num(_attr(h, 'ShockWaveZMult', '1')),
                                  taper=_num(_attr(h, 'ShockWaveTaperOff', '0')))
                    if object_gate:
                        effect['forbidden_status'] = ['LEECHED_TARGET_ACTIVE']
                    if shotgun or oni:
                        effect['forbid_flailing'] = True
                    if oni:         # INFERRED as the Sickle's: lying / getting up = the landing hold
                        effect['forbid_stunned'] = True
                    if (shotgun or oni) and 'ShockWaveArc' in fields:
                        effect['arc'] = float(_attr(h, 'ShockWaveArc')[:-1])
                    if 'InvertShockWave' in fields:
                        effect['invert'] = invert == 'true'
                    if target_filter:
                        effect['target_filter'] = target_filter
                    if seconds > 0:
                        delayed_impacts.append(dict(effect, delay_seconds=seconds))
                    else:
                        impacts.append(effect)
            if impacts:
                got['meta_impacts'] = impacts
            if delayed_impacts:
                got['delayed_meta_impacts'] = delayed_impacts
            informs = []
            for h, inner in _blocks(bare, 'InformTargetNugget'):
                # engine_inform_radius: plain radius broadcasts launch data.
                # Filters and the whole AI response remain incomplete.
                if not (inner or '').strip() and set(re.findall(r'(\w+)\s*=', h)) <= {
                        'id', 'MinTimeToImpactFudgeFactor', 'MaxTimeToImpactFudgeFactor', 'Radius'}:
                    informs.append(dict(min=_num(_attr(h, 'MinTimeToImpactFudgeFactor', '0.85')),
                                        max=_num(_attr(h, 'MaxTimeToImpactFudgeFactor', '1.15'))))
                    if _attr(h, 'Radius') is not None:
                        informs[-1]['radius'] = _num(_attr(h, 'Radius'))
            if informs:
                got['inform'] = informs
            if any(_blocks(bare, 'InformTargetNugget')):
                # engine_inform_ai: an AI miner can react before the slow shell hits.
                # Partial launch/table/armor execution is modeled; full replay,
                # history, radius boundaries and filter variants remain gaps.
                unsupported.append('InformTargetNugget')
            for h, inner in _blocks(bare, 'AttributeModifierNugget'):
                target_filter = None
                filters = list(_blocks(inner, 'SpecialObjectFilter'))
                if len(filters) == 1:
                    fh, fi = filters[0]
                    attrs = dict(re.findall(r'(\w+)\s*=\s*"([^"]*)"', fh))
                    excluded = re.findall(r'<ExcludeThing>\s*([^<>\s]+)\s*</ExcludeThing>', fi)
                    leftover = re.sub(r'<ExcludeThing>\s*[^<>\s]+\s*</ExcludeThing>', '', fi).strip()
                    # Only this retail recipe is explained. Do not broaden to
                    # other rules, relationships, nested selectors or gates.
                    if (attrs == dict(Rule='ANY', Exclude='INFANTRY',
                            Include='VEHICLE SHIP AIRCRAFT FS_BASE_DEFENSE',
                            StatusBitFlagsExclude='UNDER_IRON_CURTAIN')
                            and len(excluded) == 3 and set(excluded) == {
                                'JapanRisingBalloon', 'JapanFallingBalloonBomb', 'JapanBalloonBomb'}
                            and not leftover and _attr(h, 'AttributeModifierName') == 'AttributeMod_WeaponScrambler'
                            and not re.sub(r'<SpecialObjectFilter\b.*?</SpecialObjectFilter>', '', inner, flags=re.S).strip()):
                        target_filter = dict(rule='ANY', kinds=attrs['Include'].split(),
                                             unkinds=['INFANTRY'], exclude=[v.lower() for v in excluded],
                                             status_exclude=['UNDER_IRON_CURTAIN'])
                        inner = ''
                    elif (attrs == dict(Rule='ALL', Exclude='STRUCTURE VEHICLE AIRCRAFT') and not leftover
                            and _attr(h, 'AttributeModifierName') == 'AlliedScoutInfantryMaulAttributeModifier'):
                        # the dog's leap holds its prey (engine_dogbite a: 1.5 s SPEED 0); the dog's own 0.5 s
                        # IGNORE_AI_COMMAND (AttributeModifierOwnerName) is not modelled (INFERRED: it is in the air)
                        target_filter = dict(rule='ALL', kinds=[], unkinds=attrs['Exclude'].split(),
                                             exclude=[v.lower() for v in excluded],
                                             status_exclude=(_attr(h, 'ForbiddenTargetObjectStatus') or '').split())
                        inner, h = '', f'<AttributeModifierNugget AttributeModifierName="{_attr(h, "AttributeModifierName")}"'
                    elif attrs == dict(Rule='NONE', Relationship='ALLIES') and len(included := re.findall(
                            r'<IncludeThing>\s*([^<>\s]+)\s*</IncludeThing>', fi)) == 1 and not re.sub(
                            r'<IncludeThing>\s*[^<>\s]+\s*</IncludeThing>', '', fi).strip():
                        # the link guns' (prism, tesla): an ally of the one template (engine/modules/assist.py)
                        target_filter = dict(include=[included[0].lower()], status_exclude=[])
                        inner = re.sub(r'<SpecialObjectFilter\b.*?</SpecialObjectFilter>', '', inner, flags=re.S)
                required = re.findall(r'<RequiredUpgrade>\s*([^<>\s]+)\s*</RequiredUpgrade>', inner)
                forbidden = re.findall(r'<ForbiddenUpgrade>\s*([^<>\s]+)\s*</ForbiddenUpgrade>', inner)
                rest = re.sub(r'<(RequiredUpgrade|ForbiddenUpgrade)>\s*[^<>\s]+\s*</\1>', '', inner).strip()
                if rest or len(required) + len(forbidden) > 1 or any(_attr(h, field) is not None for field in
                        ('AttributeModifierOwnerName', 'ForbiddenTargetObjectStatus', 'RequiredTargetObjectStatus',
                         'AntiCategories', 'DamageArc')) or _num(_attr(h, 'Radius', '0'), float('nan')) != 0:
                    unsupported.append('AttributeModifierNugget')
                elif _attr(h, 'AttributeModifierName'):
                    mid = _attr(h, 'AttributeModifierName')
                    mods.append(dict(modifier=mid, required_upgrade=required[0] if required else '',
                                     forbidden_upgrade=forbidden[0] if forbidden else '')
                                if required or forbidden else
                                dict(modifier=mid, required_upgrade='', forbidden_upgrade='',
                                     target_filter=target_filter) if target_filter else mid)
            if mods:
                got['hit_modifiers'] = mods
            lines = list(_blocks(bare, 'LineDamageNugget'))
            if lines:
                h, inner = lines[0]
                if len(lines) != 1 or len(dmg) != 1 or (inner or '').strip() or _attr(h, 'UseDynamicLineLength') != 'true' or any(
                        _num(_attr(h, field)) for field in ('OffsetAngle', 'LineLengthLeadOut', 'Radius')):
                    unsupported.append('LineDamageNugget')
                else:
                    got['line'] = dict(width=_num(_attr(h, 'LineWidth')), lead=_num(_attr(h, 'LineLengthLeadIn')),
                                       out=_num(_attr(h, 'OverShootDistance')), dynamic=True)
            strips = []
            for h, inner in _blocks(bare, 'StripMaxHealthPercentNugget'):
                if (inner or '').strip() or _num(_attr(h, 'Radius', '0'), float('nan')) != 0:
                    unsupported.append('StripMaxHealthPercentNugget')
                else:
                    strips.append((_num(_attr(h, 'AmountToStrip', '50%').rstrip('%')) / 100,
                                   _attr(h, 'DamageType', 'UNDEFINED')))
            if strips:
                got['strip_max_health'] = strips
            paralysis = []
            for h, inner in _blocks(bare, 'ParalyzeNugget'):
                if (inner or '').strip() or _attr(h, 'ParalyzeType') != 'EMP':
                    unsupported.append('ParalyzeNugget')
                else:
                    paralysis.append(_secs(_attr(h, 'DurationSeconds', '0s')))
            if paralysis:
                got['emp_seconds'] = paralysis
            # a damage line (simsweep): the shooter's LinearDamageUpdate walks one out per shot, Lifetime caps its frames
            sweeps = [_secs(_attr(h, 'Lifetime') or '0s') for h, _ in _blocks(bare, 'ActivateLinearDamageNugget')]
            if sweeps:
                got['sweep'] = sweeps[0]
            rings = [_secs(_attr(h, 'Lifetime') or '1s') for h, _ in _blocks(bare, 'ActivateCircularDamageNugget')]
            if rings:
                got['ring'] = rings[0]

            for h, inner in _blocks(bare, 'LeechPercentMaxHealthDamageNugget'):
                if ((inner or '').strip() or any(d for d, *_ in dmg) or any(war)
                        or _num(_attr(h, 'Radius', '0'), float('nan')) != 0
                        or _secs(_attr(h, 'DelayTimeSeconds', '0s'))):
                    unsupported.append('LeechPercentMaxHealthDamageNugget')
                else:
                    dmg.append((_num(_attr(h, 'Damage')), _attr(h, 'DamageType', 'UNDEFINED'), _attr(h, 'DeathType')))
                    got['leech_percent'] = _num(_attr(h, 'PercentMaxHealthToTake', '100%').rstrip('%')) / 100
            for h, inner in _blocks(bare, 'LeechHealthDamageNugget'):
                if ((inner or '').strip() or any(d for d, *_ in dmg) or any(war)
                        or _num(_attr(h, 'Radius', '0'), float('nan')) != 0
                        or _secs(_attr(h, 'DelayTimeSeconds', '0s'))):
                    unsupported.append('LeechHealthDamageNugget')
                    # the AI's template rate still counts it as a plain damage nugget, its Damage x the target's
                    # armour for its DamageType, filter or not (engine line B round 226, read): the Hammer's beam
                    got.setdefault('ai_damage', []).append((_num(_attr(h, 'Damage')), _attr(h, 'DamageType', 'UNDEFINED')))
                else:
                    dmg.append((_num(_attr(h, 'Damage')), _attr(h, 'DamageType', 'UNDEFINED'), _attr(h, 'DeathType')))
                    got['leech_health'] = _num(_attr(h, 'PercentDamageToHeal', '100%').rstrip('%')) / 100
            special_powers = []
            for h, inner in _blocks(bare, 'SpecialPowerNugget'):
                filters = list(_blocks(inner, 'SpecialObjectFilter'))
                rest = re.sub(r'<SpecialObjectFilter\b.*?(?:/>|>.*?</SpecialObjectFilter>)', '', inner, flags=re.S).strip()
                things = [t.lower() for t in re.findall(r'<ExcludeThing>\s*([^<>\s]+)\s*</ExcludeThing>', filters[0][1])] \
                    if filters else []      # A442: the scrambler's balloon ExcludeThings (as AttachNugget's)
                required = re.findall(r'<RequiredUpgrade>\s*([^<>\s]+)\s*</RequiredUpgrade>', rest)
                forbidden = re.findall(r'<ForbiddenUpgrade>\s*([^<>\s]+)\s*</ForbiddenUpgrade>', rest)
                rest = re.sub(r'<(RequiredUpgrade|ForbiddenUpgrade)>\s*[^<>\s]+\s*</\1>', '', rest).strip()
                if (rest or len(required) + len(forbidden) > 1 or len(filters) > 1 or any(war)
                        or set(re.findall(r'(\w+)\s*=', h)) - {'id', 'SpecialPowerTemplate'}
                        or (filters and (re.sub(r'<ExcludeThing>\s*[^<>\s]+\s*</ExcludeThing>', '', filters[0][1]).strip()
                                         or _attr(filters[0][0], 'Rule', 'ANY') != 'ANY'
                            or set(re.findall(r'(\w+)\s*=', filters[0][0])) - {'Rule', 'Include', 'Exclude',
                                                                                 'StatusBitFlagsExclude'}))):
                    unsupported.append('SpecialPowerNugget')
                else:
                    f = filters[0][0] if filters else ''
                    special_powers.append(dict(power=_attr(h, 'SpecialPowerTemplate'),
                                               include=_attr(f, 'Include', '').split(),
                                               exclude=_attr(f, 'Exclude', '').split(),
                                               status_exclude=_attr(f, 'StatusBitFlagsExclude', '').split(), things=things,
                                               required_upgrade=required[0] if required else '',
                                               forbidden_upgrade=forbidden[0] if forbidden else ''))
            if special_powers:
                got['special_powers'] = special_powers
            attachments = []
            for h, inner in _blocks(bare, 'AttachNugget'):
                filters = list(_blocks(inner, 'SpecialObjectFilter'))
                f, fi = filters[0] if filters else ('', '')
                rest = re.sub(r'<SpecialObjectFilter\b.*?(?:/>|>.*?</SpecialObjectFilter>)', '', inner, flags=re.S)
                if (rest.strip() or len(filters) > 1
                        or set(re.findall(r'(\w+)\s*=', h)) - {'id', 'AttachModuleId', 'ForbiddenTargetObjectStatus', 'Radius'}
                        or not _num(_attr(h, 'Radius', '0'), -1) >= 0
                        or re.sub(r'<ExcludeThing>\s*[^<>\s]+\s*</ExcludeThing>', '', fi).strip()
                        or _attr(f, 'Rule', 'ANY') != 'ANY'
                        or set(re.findall(r'(\w+)\s*=', f)) - {'Rule', 'Include', 'Exclude', 'Relationship',
                                                               'StatusBitFlagsExclude'}):
                    unsupported.append('AttachNugget')
                else:   # Relationship / ExcludeThing: the retail Terror Drone's filter (engine_attachterror a); the
                    # retail C4's Radius 1 and StatusBitFlagsExclude (engine_attachc4): only the hit target (INFERRED);
                    # a Radius over 1 (the magnetic mine's 10) is the area attach of combat/attach.around
                    attachments.append(dict(module=_attr(h, 'AttachModuleId'), radius=_num(_attr(h, 'Radius', '0')),
                                            forbidden=(_attr(h, 'ForbiddenTargetObjectStatus', '') + ' '
                                                       + _attr(f, 'StatusBitFlagsExclude', '')).split(),
                                            include=_attr(f, 'Include', '').split(), exclude=_attr(f, 'Exclude', '').split(),
                                            relation=_attr(f, 'Relationship', '').split(),
                                            things=[t.lower() for t in re.findall(
                                                r'<ExcludeThing>\s*([^<>\s]+)\s*</ExcludeThing>', fi)]))
            if attachments:
                got['attach'] = attachments
            contained = []
            for h, inner in _blocks(bare, 'DamageContainedNugget'):
                filters = list(_blocks(inner, 'DamageObjectFilter'))
                if (len(filters) != 1 or re.sub(r'<DamageObjectFilter\b[^>]*/>', '', inner).strip()
                        or _attr(filters[0][0], 'Rule', 'NONE') != 'NONE'
                        or set(re.findall(r'(\w+)\s*=', filters[0][0])) - {'Rule', 'Include', 'Exclude'}
                        or set(re.findall(r'(\w+)\s*=', h)) - {'id', 'Damage', 'DamageType', 'DeathType', 'MaxUnitsToDamage', 'Radius', 'DelayTimeSeconds',
                                                       'WindowBlastFX'}
                        or _num(_attr(h, 'Radius', '0'), float('nan')) != 0
                        or any(war) or _secs(_attr(h, 'DelayTimeSeconds', '0s'))):
                    unsupported.append('DamageContainedNugget')
                else:
                    f = filters[0][0]
                    contained.append(dict(damage=_num(_attr(h, 'Damage')), type=_attr(h, 'DamageType', 'UNDEFINED'),
                                          maximum=int(_num(_attr(h, 'MaxUnitsToDamage', '100'))),
                                          include=_attr(f, 'Include', '').split(), exclude=_attr(f, 'Exclude', '').split()))
            if contained:
                got['contained'] = contained
            dots = []
            for h, inner in _blocks(bare, 'DOTNugget'):
                if (inner.strip() or any(war) or _num(_attr(h, 'Radius', '0'), float('nan')) != 0
                        or set(re.findall(r'(\w+)\s*=', h)) - {'id', 'Damage', 'DamageType', 'DamageFXType', 'DeathType', 'DamageInterval', 'DamageDuration', 'RemoveIfHealed', 'Radius'}
                        or _secs(_attr(h, 'DamageInterval')) <= 0 or _secs(_attr(h, 'DamageDuration')) < 0):
                    unsupported.append('DOTNugget')
                else:
                    dots.append(dict(damage=_num(_attr(h, 'Damage')), type=_attr(h, 'DamageType', 'UNDEFINED'),
                                     interval=_frames(_secs(_attr(h, 'DamageInterval'))),
                                     duration=_frames(_secs(_attr(h, 'DamageDuration'))),
                                     remove_healed=_attr(h, 'RemoveIfHealed', 'true') == 'true'))
            if dots:
                got['dot'] = dots
            if unsupported:
                got['unmodeled_effects'] = unsupported
            if sd:
                got['sd'] = sd[0]
            if any(ocl):
                got['ocl'] = next(o for o in ocl if o)          # the first (a _VET one follows the plain one)
            if pre:
                got['pre'] = _secs(pre.group(1))
            if _attr(head, 'PreAttackType'):
                got['pretype'] = _attr(head, 'PreAttackType')
            if _attr(head, 'WeaponSpeed'):
                got['weapon_speed'] = _num(_attr(head, 'WeaponSpeed'))
            if _attr(head, 'ProjectileSelf') is not None:     # a melee one flies its shooter (the dog's pounce)
                got['pounce'] = _attr(head, 'ProjectileSelf') == 'true' and _attr(head, 'MeleeWeapon') == 'true'
                got['self_shell'] = _attr(head, 'ProjectileSelf') == 'true' and not got['pounce']
            got['weapon_key'] = wid
            if _attr(head, 'CanFireWhileMoving') is not None:     # schema default false (Sim.aim)
                got['fire_moving'] = _attr(head, 'CanFireWhileMoving') == 'true'
            if _attr(head, 'AttackRange'):
                got['range'] = _num(_attr(head, 'AttackRange'))
            if dmg:
                got['damage'] = sum(d for d, _, _ in dmg)
                got['scalars'] = [s for tag in HIT_NUGGETS for h, inner in _blocks(bare, tag)
                                  if _attr(h, 'Damage') is not None for s in _scalars(inner)]
                if any(t for _, t, _ in dmg):               # an override writing only Damage keeps the type
                    got['type'] = next(t for _, t, _ in dmg if t)
                death_types = {kind for amount, _, kind in dmg if amount > 0}
                if len(death_types) == 1 and None not in death_types:
                    got['death_type'] = death_types.pop()
                elif len(dmg) > 1:
                    got['death_type'] = None              # mixed direct nuggets share one damage scalar in the sim
            taper = [(_num(_attr(h, 'Radius', '0')), _num(_attr(h, 'MinRadius', '0')), _num(_attr(h, 'DamageTaperOff')))
                     for h, _ in _blocks(bare, 'DamageNugget') if _attr(h, 'DamageTaperOff') is not None]
            if _attr(head, 'DamageDealtAtSelfPosition') == 'true' and len(taper) == 1:
                got['taper'] = taper[0]                     # (Radius, MinRadius, DamageTaperOff): combat/damage.py
                arc = [_attr(h, 'DamageArc') for h, _ in _blocks(bare, 'DamageNugget') if _attr(h, 'DamageArc')]
                if arc:
                    got['arc'] = float(arc[0].rstrip('d'))   # degrees either side of the shot (damage.arc_victims)
            if _attr(head, 'DamageDealtAtSelfPosition') is not None:     # an inheritor keeps its parent's
                got['at_self'] = _attr(head, 'DamageDealtAtSelfPosition') == 'true'
            if any(war):
                got['warhead'] = next(w for w in war if w)
            if _attr(head, 'ClipSize'):
                got['shots'] = int(_num(_attr(head, 'ClipSize'), 0.0))
                got['finite_clip'] = got['shots'] > 0
            instant = _attr(head, 'InstantLoadClipOnActivate')
            if instant is not None:
                got['instant_load'] = instant == 'true'
            for k, attr in (('reload', 'MinSeconds'), ('reload_max', 'MaxSeconds')):
                seconds = _attr(reload_, attr)
                if seconds is not None:
                    got[k] = _secs(seconds)
            for k, mt in (('fire', fire), ('delay', delay)):
                if mt:
                    got[k] = _secs(mt.group(1))
            if fire and fire.group(2):
                got['fire_max'] = _secs(fire.group(2))
            if _attr(head, 'RequiredAntiMask'):
                got['anti'] = _attr(head, 'RequiredAntiMask').split()
            if _attr(head, 'Flags') is not None:                # a template that writes Flags writes all of them
                got['los'] = 'ATTACK_NEEDS_LINE_OF_SIGHT' in _attr(head, 'Flags').split()
            defs.append((wid, got, _attr(head, 'inheritFrom')))
    own, parent = {}, {}
    for overrides in (False, True):                     # every override after every first definition, whatever the
        for wid, got, p in defs:                        # file order
            if (p == wid) != overrides:
                continue
            if overrides:
                own[wid] = {**own.get(wid, {}), **got}
                parent.setdefault(wid, wid)     # an override alone in a mission can inherit the retail definition
            else:
                own[wid], parent[wid] = got, p
    base = dict(range=0.0, damage=0.0, type='', shots=1, fire=0.0, reload=0.0, delay=0.0, anti=[], warhead=None, los=False,
                ocl=None, pre=0.0, pretype='PER_SHOT', sd=0.0, reload_max=0.0, instant_load=False,
                finite_clip=False)    # schema ClipSize defaults to 0, separate from the simulator's rate default
    out = {}

    def get(wid, depth=0):
        if wid not in out:
            p = parent.get(wid)
            if p in own and p != wid and depth < 10:
                up = get(p, depth + 1)
            else:
                up = (base_table or {}).get(p, base)
            w = out[wid] = {**up, **own[wid]}
            w['first_clip_frames'] = 0
            if w['finite_clip'] and not w['instant_load']:
                lo, hi = _frames(w['reload']), _frames(max(w['reload'], w['reload_max']))
                # INFERRED: use the whole-frame midpoint, rounding halves up, for the game's random draw.
                w['first_clip_frames'] = (lo + hi + 1) // 2
            w['first_clip_target_pre'] = _frames(w['pre']) if w['pretype'] == 'PER_TARGET' else 0
        return out[wid]
    for wid in own:
        get(wid)
    return out


def _pre_per_clip(w, shots):
    """The PreAttackDelay seconds one clip of `shots` waits: before every shot (PER_SHOT, the default), before the
    clip's first (PER_CLIP), none in a long fight (PER_TARGET / PER_ATTACK: once per target). The game's weapon goes
    CoolDown -> PreFire -> Fire, the pre-attack after the shot delay, not under it (read 1.13, work/re/misc/fire_state.md;
    Generals Weapon::getPreAttackDelay); bench engine_ocl a 2026-11-08: the Athena's round comes every ~5.3 s =
    pre-attack 2 + firing 2 + reload 1.1."""
    kind = w.get('pretype', 'PER_SHOT')
    if kind == 'PER_CLIP' and w['shots'] > 0:
        return w.get('pre', 0.0)
    if kind in ('PER_SHOT', 'PER_CLIP'):
        return w.get('pre', 0.0) * shots
    return 0.0


def _resolve(w, weapons, own=None):
    """A weapon's damage per second: its own damage, else its warhead's, else the round of the objects its OCL makes
    (ocl_round); one clip of `shots` (each after its pre-attack) then the reload."""
    from engine.data.ocl import _ocl_table, ocl_round  # noqa: I001  (ocl imports weapons: kept in the function)
    dmg, typ = w['damage'], w['type']
    # the AI's per-weapon damage (CampaignLab work/re l4_efficiency.md 3, read): every damage nugget on the weapon
    # summed, then its child weapon's -- so a weapon with its own small nugget and a warhead counts both (the attack
    # dog's Maul: 1 UNRESISTABLE + its warhead's 200 MELEE). The combat below keeps "own, else the warhead's".
    parts = [(dmg, typ)] if dmg else []
    if w['warhead'] in weapons and weapons[w['warhead']]['damage']:
        h = weapons[w['warhead']]
        parts.append((h['damage'], h['type']))
    parts += [p for p in w.get('ai_damage', []) if p[0]]    # nuggets only the AI's rate counts (the leech beam)
    if not dmg and w['warhead'] in weapons:
        h = weapons[w['warhead']]
        dmg, typ = h['damage'], h['type']
    if not dmg and w.get('ocl'):
        dmg, typ = ocl_round(w['ocl'], weapons)
    shots = max(w['shots'], 1)
    cycle = _clip_frames(w, shots) / FPS        # whole frames, each part rounded up (engine line C round 6, engine_clip)
    sd = w.get('sd', 0.0)
    if not parts and dmg:
        parts = [(dmg, typ)]
    scatter = None
    if w.get('ocl') and w['damage'] and w['type'] == 'PRISM' and not w.get('projectile'):
        scatter = _regular_scatter(w['ocl'], weapons, own)
    return dict(range=w['range'], dps=round(dmg * shots / cycle, 2) if dmg else 0.0, type=typ, anti=w['anti'],
                ai_parts=[(round(d * shots / cycle, 2), t) for d, t in parts],
                los=w['los'], sd=sd, scalars=w.get('scalars', []) if w['damage'] else
                weapons.get(w['warhead'], {}).get('scalars', []), sdps=round(sd * shots / cycle, 2) if sd > 0 else 0.0,
                dmg=dmg, cycle=cycle, sched=_shot_times(w, shots), projectile=w.get('projectile'),
                **({'regular_scatter': scatter} if scatter else {}),
                **({'death_type': w['death_type']} if w['damage'] and w.get('death_type') else {}),
                suppression=w.get('suppression', weapons.get(w.get('warhead'), {}).get('suppression', [])),
                hit_modifiers=w.get('hit_modifiers', weapons.get(w.get('warhead'), {}).get('hit_modifiers', [])),
                line=w.get('line', weapons.get(w.get('warhead'), {}).get('line')),
                strip_max_health=w.get('strip_max_health', weapons.get(w.get('warhead'), {}).get('strip_max_health', [])),
                emp_seconds=w.get('emp_seconds', weapons.get(w.get('warhead'), {}).get('emp_seconds', [])),
                leech_percent=w.get('leech_percent', 0.0), leech_health=w.get('leech_health', 0.0),
                sweep=w.get('sweep'), ring=w.get('ring'), dot=w.get('dot', []),
                contained=w.get('contained', weapons.get(w.get('warhead'), {}).get('contained', [])),
                special_powers=w.get('special_powers', weapons.get(w.get('warhead'), {}).get('special_powers', [])),
                attach=w.get('attach', weapons.get(w.get('warhead'), {}).get('attach', [])),
                lift=w.get('lift', weapons.get(w.get('warhead'), {}).get('lift', [])),
                **({'grapple': w['grapple']} if w.get('grapple') else {}),
                inform=w.get('inform', []), weapon_speed=w.get('weapon_speed', 999999.0),
                weapon_key=w.get('weapon_key'), **({'taper': w['taper']} if w.get('taper') else {}),
                **({'arc': w['arc']} if 'arc' in w else {}),
                **({'at_self': True} if w.get('at_self') else {}),
                **({'still': True} if not w.get('fire_moving') else {}),     # not on its way (Sim.aim)
                **({'self_shell': True} if w.get('self_shell') else {}),     # the burst drone's leap (A441)
                **({'drones': [t for n, t in _ocl_table().get(w['ocl'], []) for _ in range(n)]}
                   if w.get('ocl') and not dmg else {}),        # the carrier's: made, not a damage round (A463)
                **({'pounce': dict(speed=w['weapon_speed'], dmg=weapons[w['warhead']]['damage'],
                                   type=weapons[w['warhead']]['type'], weapon_key=w['warhead'],
                                   landed=[m['modifier'] for m in special_weapon(w['warhead'])['modifiers']])}
                   if w.get('pounce') and w.get('weapon_speed') and w.get('warhead') in weapons else {}),
                meta_impacts=w.get('meta_impacts', weapons.get(w.get('warhead'), {}).get('meta_impacts', [])),
                delayed_meta_impacts=w.get('delayed_meta_impacts',
                    weapons.get(w.get('warhead'), {}).get('delayed_meta_impacts', [])),
                unmodeled_effects=list(dict.fromkeys(w.get('unmodeled_effects', []) +
                    weapons.get(w.get('warhead'), {}).get('unmodeled_effects', []))))


def _shot_times(w, shots):
    """The seconds, from the start of a clip's cycle, at which each of its `shots` lands: shot k after the
    pre-attack delay(s) and k gaps of max(FiringDuration, DelayBetweenShots) before it; the clip's cycle (the reload
    after the last gap) is `_resolve`'s `cycle`. Engine line C round 2: the fight fires by this clock, not a
    continuous damage per second (the mean rate is the same: dmg x shots / cycle)."""
    gap = _gap(w)
    kind = w.get('pretype', 'PER_SHOT')
    pre = _frames(w.get('pre', 0.0))
    out, t = [], 0
    for k in range(shots):
        if kind == 'PER_SHOT' or (kind == 'PER_CLIP' and k == 0):
            t += pre
        out.append(round(t / FPS, 4))
        t += gap
    return out


FPS = 15.0


def _frames(seconds):
    """A duration in whole frames, rounded up (engine_clip, bench 2026-11-09: every part of the weapon's rhythm is
    ceil(seconds x 15): pre-attack, firing, reload). The 1e-6 keeps 1.2 x 15 = 18.000000000000004 at 18."""
    return int(math.ceil(seconds * FPS - 1e-6))


def _drawn(lo, hi, floor=0.0):
    """The mean frames of ceil(max(s, floor) x 15), s drawn evenly in lo..hi seconds each time (A599 engine_akclip:
    the AK47's FiringDuration 0.1-0.3 gives gaps of 2-5 frames shot to shot, mean 3.5; its reload 0.3-0.5, 5-8, mean
    6.5: a clip 3 x (2 + 3.5) + 6.5 = 23, bench 23.2). lo == hi: _frames, whole."""
    if hi <= lo:
        return _frames(max(lo, floor))
    a, b, least = lo * FPS, hi * FPS, _frames(floor)
    return sum(max(k, least) * (min(k, b) - max(k - 1, a))
               for k in range(int(math.floor(a)) + 1, _frames(hi) + 1)) / (b - a)


def _gap(w):
    """A shot's frames after its pre-attack: max(FiringDuration drawn in Min..Max, DelayBetweenShots, 0.1)."""
    floor = max(w['delay'], 0.1)
    return _drawn(w['fire'], max(w['fire'], w.get('fire_max', 0.0)), floor)


def _clip_frames(w, shots):
    """Frames of one cycle of a clip of `shots` shots: each shot = its pre-attack (PER_SHOT; once for a PER_CLIP clip
    -- the bench's coilpc reads as the coil) + max(FiringDuration, DelayBetweenShots, 0.1), then the reload after the
    last; a Min..Max range at its drawn mean (_drawn). engine_clip: clip3p gap 13 = 8 + 5, the clip's end 43 = 13 + 30;
    coil 48 = 38 + 8 + 2."""
    gap = _gap(w)
    kind = w.get('pretype', 'PER_SHOT')
    pre = _frames(w.get('pre', 0.0))
    if w['shots'] <= 0:                         # an unlimited clip: no reload
        return gap + (pre if kind in ('PER_SHOT', 'PER_CLIP') else 0)
    n = shots * gap + _drawn(w['reload'], max(w['reload'], w['reload_max']))
    if kind == 'PER_SHOT':
        n += shots * pre
    elif kind == 'PER_CLIP':
        n += pre
    return n


def read_fight(text, armors, template=None, own=None):
    """One unit's max health and armour from its XML, and `sets`: whether that text writes a WeaponSetUpdate of its
    own (comments left out). fight() reads the weapons from the template data port (step W1, ADR 0029) only then,
    as read_fight read them before: from the unit's own file, never inherited -- 25 retail templates inherit theirs
    (the tutorial tanks, A08's dogs, the Emperor mecha, the Rushmore heads ...) and hold no weapon (Sim.add notes the
    gap); reading the inherited ones is a change of behaviour of its own. The armour where the text writes none: the
    first unconditioned ArmorSet up the template's inheritFrom chain (A387 h: a1mc's MJ_PalaceWall01 inherits
    StructureArmor, SNIPER 0 %, so Tanya walks up with her C4 instead of shooting it down with her pistols)."""
    from engine.data.module_reads import max_health  # noqa: I001  (in-function: module_reads imports this module)
    def default(xml):
        return next((m.group(1) for m in re.finditer(r'<ArmorSet\b[^>]*\bArmor="([^"]+)"[^>]*>', xml or '')
                     if 'Conditions=' not in m.group(0)), None)
    arm = re.search(r'<ArmorSet\b[^>]*\bArmor="([^"]+)"', text) or re.search(r'\bArmor="([^"]+)"', text)
    name = arm.group(1) if arm else template and _inherited(template, own, default, None)
    hp = number(text, 'MaxHealth')      # none of its own: up the chain as the armour (A483: OD_Warehouse01's 3000)
    if template and not (own or {}).get(template):      # a campaign override's (the Vindicator's, the drone's 200)
        hp = number(_campaign_overrides().get(template.lower(), ''), 'MaxHealth') or hp
    return dict(hp=max_health(template, own) if hp is None and template else hp,
                armor=armors.get(name, {}) if name else {},
                sets=bool(re.search(r'<WeaponSetUpdate\b', re.sub(r'<!--.*?-->', '', text, flags=re.S))))


def _regular_scatter(ocl, weapons, own):
    """Fold the regular Mirage node's dispatch into a shot, excluding visual objects and veteran nodes."""
    from engine.data.ocl import ocl_objects  # noqa: I001  (ocl imports weapons: kept in the function)
    for template, _, _ in ocl_objects(ocl, own):
        for head, body in module_blocks(template, 'WeaponScatterEffectUpdate', own):
            if _attr(head, 'id') != 'Regular_ScatterEffect':
                continue
            child = weapons.get(_attr(head, 'WeaponTemplate'))
            settings = next((h for h, _ in _blocks(body, 'ScatterSettings')), '')
            filt = next((h for h, _ in _blocks(body, 'Filter')), '')
            amount = int(_num(_attr(settings, 'ScatterAmount'), 0))
            if not child or child['type'] != 'PRISM' or amount <= 0 or _attr(filt, 'Rule') != 'ALL':
                continue
            # X181 measures 0 and 7 frames. Truncating other delays is INFERRED.
            delay = int(_secs(_attr(settings, 'ScatterDelay', '0s')) * FPS)
            return dict(amount=amount, delay=delay, exclude=_attr(filt, 'Exclude', '').split(),
                        range=child['range'], dmg=child['damage'], type=child['type'], anti=child['anti'])
    return None


_fight = None


def _fight_data():
    from engine.data.armor import _armors  # noqa: I001  (armor, stats import weapons: kept in the function)
    from engine.data.stats import _cached, require_data, units
    global _fight
    if _fight is None:
        def build():
            require_data()
            weapons, armors = _weapons(_weapon_files()), _armors()
            got = {t: read_fight(open(path, encoding='utf-8', errors='replace').read(), armors, t)
                   for t, _, path in units()}
            return dict(units=got, weapons=weapons, armors=armors)
        _fight = _cached(COMBAT_CACHE, build, lambda d: not (d.get('units') and d.get('weapons') and d.get('armors')))
    return _fight


_own_weapons = {}


def weapon_table(own=None):
    """Weapon template id -> its fields (_weapons): the retail ones and the WeaponTemplates the mission's own units'
    XML declare (a unit of ours carries its weapons in its XML: CNV_ChronoLag_Shell, the trains' tesla guns)."""
    d = _fight_data()
    texts = [x for x in (own or {}).values() if '<WeaponTemplate' in x]
    if not texts:
        return d['weapons']
    key = hash(tuple(texts))
    if key not in _own_weapons:
        _own_weapons[key] = {**d['weapons'], **_weapons(texts, d['weapons'])}
    return _own_weapons[key]


def declared_weapons(template, own=None):
    """The weapon template of each WeaponSlot as fight() takes it (the PRIMARY one, else the slot's first: the data
    port's WeaponSetUpdate blocks, engine.modules.weaponset); [] when the XML names none. Sim.add asks it when fight()
    reads no weapon (a gap, not a unit without guns); simcoverage.declared_picks reads the same. Step W1: a slot in
    an XML comment or a block a template Removes is no longer named (the readers before read the text as written:
    the Guardian's commented second turret, the Century bombers' removed set)."""
    from engine.modules import weaponset
    try:
        return [p for d in weaponset.read(module_blocks(template, 'WeaponSetUpdate', own)) for p in d.picks()]
    except (OSError, ValueError, ET.ParseError):        # ParseError: the port's (StructureName's), as fight()
        return []


def weapon_sets(template, own=None):
    """The weapon choice a unit makes by its ObjectStatus (engine line C round 11, engine_weaponset a / b, bench 11-09,
    docs/engine/weaponset.md): per WeaponSlot the list of [need, forbid, weapon] of its <Weapon> lines in XML order
    (need = ObjectStatus bits all present, forbid = ForbiddenObjectStatus bits none present, weapon = the resolved
    template, PRIMARY_WEAPON flagged). A line's Upgrade="X" is one more need, the bit UPGRADE_BIT + X lowercased: the
    line is held only while the object (or its player) has X (pick_weapons' upgrades) -- the IFV's passenger guns
    (Uprade_IFV_*, granted by who rides in: Garrisons.secondary) are not an empty IFV's; before, its slots 3-7 (one
    upgrade line each) gave it a 750-dps pistol and the AI's expected efficiency 7.6 for it vs conscripts (B round
    132). None where no weapon line carries a status or upgrade condition and no slot has two lines (the unit's
    weapons are read_fight's, whatever its status; a slot of two unconditioned lines -- Natasha's rifle and bombing
    call, A374 -- is read here for pick_weapons' other lines). The data port's blocks (engine.modules.weaponset, step W1: slots in the SDK's kind order,
    Hardpoint before Turret -- the Apocalypse's two are never held at once)."""
    from engine.modules import weaponset
    try:
        datas, table = weaponset.read(module_blocks(template, 'WeaponSetUpdate', own)), weapon_table(own)
    except (OSError, ValueError, ET.ParseError):
        return None
    if not any(d.conditioned() or any(len(s.lines) > 1 for s in d.slots) for d in datas):
        return None
    return [[(set(x.need), set(x.forbidden), x.primary, _resolve(table[x.template], table, own) if x.template in table
              else None) for x in s.lines] for d in datas for s in d.slots]


def template_weapons(template, own=None):
    """The weapons the skirmish AI's template-against-template rate counts for a unit (the expected efficiency's
    rates; engine line B round 227, read): per WeaponSlot (Hardpoint, Turret, HierarchicalTurret, Contained -- in
    that order) only one, the first <Weapon> line by Ordering (the asset is sorted by it; XML order among equals)
    that names no Upgrade and no ObjectStatus, or one with ConquerMetricsAlwaysCount="true"; ForbiddenObjectStatus
    is not looked at. A line so picked that cannot hurt or reach still ends its slot. So the Hammer counts its
    leech beam and not its gun (the gun needs GENERIC_TOGGLE_STATE). None where the XML (walked up like
    weapon_sets: the data port's blocks, engine.modules.weaponset.WeaponSlot.counted) has no WeaponSetUpdate: the
    caller keeps the unit's own weapons."""
    from engine.modules import weaponset
    try:
        datas, table = weaponset.read(module_blocks(template, 'WeaponSetUpdate', own)), weapon_table(own)
    except (OSError, ValueError, ET.ParseError):
        return None
    if not datas:
        return None
    guns = []
    for x in (x for d in datas for x in d.counted()):
        w = _resolve(table[x.template], table) if x.template in table else None
        if w and (w['dps'] > 0 or w.get('ai_parts') or w.get('sdps', 0) > 0 or w.get('dot') or w.get('lift')
                  or w.get('grapple')) and w['range'] > 0:
            guns.append(w)
    return guns


def fight(template, own=None):
    """{hp, armor {damage type: percent}, weapons [{range, dps, type, anti}]} for a template (own: the mission's
    units' XML, read with the retail weapons and armours and their own weapons); hp None when the data has none. The
    weapons: the PRIMARY one of each WeaponSlot (else its first) of the data port's WeaponSetUpdate blocks that can
    hurt and reach (engine.modules.weaponset), resolved; none when the unit's file writes no WeaponSetUpdate
    (read_fight's `sets`). A retail unit's are read once (_reads), the shape the combat cache gave them (lists, not
    tuples). A block the port cannot parse (retail StructureName's: the port's known parse error) gives none, as the
    reader before read no weapon there."""
    from engine.modules import weaponset
    d = _fight_data()

    def guns(table, own):
        try:
            datas = weaponset.read(module_blocks(template, 'WeaponSetUpdate', own))
        except ET.ParseError:
            return []
        return [w for x in datas for n in x.picks() if n in table for w in (_resolve(table[n], table, own),)
                if weaponset.armed(w)]
    if own and template in own:
        f = read_fight(own[template], d['armors'], template, own)
        return dict(hp=f['hp'], armor=f['armor'], weapons=guns(weapon_table(own), own) if f['sets'] else [])
    name = template.lower()
    u = d['units'].get(name)
    if u is None and ('fight outside', name) not in _reads:     # outside the unit table, as stats(): a campaign unit
        try:                                                    # (EditorSorting CAMPAIGN_UNITS: JapanMechaKing) reads
            text = _xml(template)                               # its own file (A309)
        except (OSError, ValueError):
            text = ''
        _reads['fight outside', name] = read_fight(text, d['armors'], template) if text else None
    u = u or _reads.get(('fight outside', name))
    if u is None:
        return dict(hp=None, armor={}, weapons=[])
    key = ('fight weapons', name)
    if key not in _reads:
        _reads[key] = json.loads(json.dumps(guns(d['weapons'], None))) if u['sets'] else []
    return dict(hp=u['hp'], armor=u['armor'], weapons=_reads[key])


_weapon_blocks = None


def weapon_blasts(weapon, own=None):
    """[(damage, damage type, radius, delay s, affects, allies' scalar, (required upgrades, forbidden upgrades, leech))]
    -- each DamageNugget and LeechPercentMaxHealthDamageNugget (leech: its PercentMaxHealthToTake) of the WeaponTemplate
    `weapon` (the mission's own first, else retail; XML comments not read) as a death weapon fires it (step B5c: a
    FireWeaponWhenDead's DeathWeapon, engine/modules/fireweaponwhendead.py; simbody.Life.fire / wreck_blasts): it goes
    off where the body died, `delay` after (the nugget's DelayTimeSeconds), hurting what of `affects`
    (RadiusDamageAffects: ALLIES ENEMIES NEUTRALS, relative to the dead one's owner) lies within the radius, centre to
    centre. INFERRED: no falloff inside the radius (the game's DamageNugget has none without DamageArc / a
    ScalarFalloff), SpecialObjectFilter not read. A weapon no file has: []. Not cached here (the caller keeps it)."""
    global _weapon_blocks
    if _weapon_blocks is None:
        _weapon_blocks = {}
        for text in _weapon_files():
            for head, body in _blocks(re.sub(r'<!--.*?-->', '', text, flags=re.S), 'WeaponTemplate'):
                _weapon_blocks.setdefault(_attr(head, 'id'), (head, body))
    mine = {}
    for text in (own or {}).values():
        for head, body in _blocks(text or '', 'WeaponTemplate'):
            mine[_attr(head, 'id')] = (head, body)
    whead, wbody = mine.get(weapon) or _weapon_blocks.get(weapon, ('', ''))
    affects = frozenset((_attr(whead, 'RadiusDamageAffects') or 'ENEMIES NEUTRALS').split())
    ups = lambda tag, nb: frozenset(u.lower() for u in re.findall(rf'<{tag}>\s*([^<>\s]+)', nb))
    return [(_num(_attr(nh, 'Damage'), 0.0), _attr(nh, 'DamageType') or '', _num(_attr(nh, 'Radius'), 0.0),
             _secs(_attr(nh, 'DelayTimeSeconds') or '0s'), affects, _ally_scalar(nb),
             (ups('RequiredUpgrade', nb), ups('ForbiddenUpgrade', nb), _pct(_attr(nh, 'PercentMaxHealthToTake') or '0')))
            for nh, nb in _blocks(wbody, '(?:LeechPercentMaxHealth)?DamageNugget')]


def _ally_scalar(nugget):
    """A DamageNugget's DamageScalarDetails for its allies (Filter Rule ALL Relationship ALLIES: the plane's crash,
    NormalAircraftDeathWeapon 50 %), 1.0 without one; other filters are not read (INFERRED: own units count as allies,
    as the death blasts' relation does)."""
    for m in re.finditer(r'<DamageScalarDetails\b([^>]*)>(.*?)</DamageScalarDetails>', nugget or '', re.S):
        scalar = re.search(r'Scalar\s*=\s*"([^"]*)"', m.group(1))
        rule, rel = re.search(r'Rule\s*=\s*"([^"]*)"', m.group(2)), re.search(r'Relationship\s*=\s*"([^"]*)"', m.group(2))
        if scalar and rule and rel and rule.group(1) == 'ALL' and rel.group(1).split() == ['ALLIES']:
            return _pct(scalar.group(1))
    return 1.0


def _scalars(nugget):
    """A direct DamageNugget's DamageScalarDetails, each [scalar, Rule, Include, Exclude, IncludeThing (lower),
    Relationship] (combat/damage.scalar matches them: the multi-function tower's missile x2.5 on INFANTRY, the
    campaign's x5). Not read: a scalar's RequiredUpgrade (none in the retail data), the filter's StatusBitFlags."""
    out = []
    for m in re.finditer(r'<DamageScalarDetails\b([^>]*)>(.*?)</DamageScalarDetails>', nugget or '', re.S):
        f = re.search(r'<Filter\b([^>]*)>', m.group(2))
        if f:
            a = dict(re.findall(r'(\w+)\s*=\s*"([^"]*)"', f.group(1)))
            scalar = re.search(r'Scalar\s*=\s*"([^"]*)"', m.group(1))      # written `Scalar= "250%"`
            out.append([_pct(scalar.group(1) if scalar else '100%'),a.get('Rule', 'NONE'), a.get('Include', '').split(),
                        a.get('Exclude', '').split(), [t.lower() for t in re.findall(r'<IncludeThing>\s*([^<>\s]+)',
                                                                                         m.group(2))],
                        a.get('Relationship', '')])
    return out


def _pct(v):
    return float(v.strip().rstrip('%')) / 100.0 if v.strip().endswith('%') else float(v)


def self_projectile_speed(weapon, own=None):
    """WeaponSpeed of a ProjectileSelf="true" weapon (the unit itself flies: the Sickle's leap 300), else None."""
    special_weapon(weapon, own)                 # fills _weapon_blocks
    head = (_weapon_blocks.get(weapon) or ('', ''))[0]
    if (_attr(head, 'ProjectileSelf') or '').lower() != 'true':
        return None
    return _num(_attr(head, 'WeaponSpeed'), 0.0) or None


def special_weapon(weapon, own=None):
    """What a special ability's weapon does where it goes off (weapon_fire_ability): dict(affects (RadiusDamageAffects),
    damage [(damage, type, radius, delay s)] from its DamageNuggets, paralyze [dict(kind (ParalyzeType), radius,
    seconds, include (KindOf), relation, exclude (templates, lower), forbidden_upgrade, rule, unkinds (Exclude),
    status_exclude, things (IncludeThing, lower))] from its ParalyzeNuggets, the
    one SpecialObjectFilter each), modifiers [dict(modifier, the upgrade gate, include / unkinds, status_exclude)] from
    its AttributeModifierNuggets. Not read: MetaImpactNugget (the blast's shockwave: a push, gap)."""
    global _weapon_blocks
    if _weapon_blocks is None:
        _weapon_blocks = {}
        for text in _weapon_files():
            for head, body in _blocks(re.sub(r'<!--.*?-->', '', text, flags=re.S), 'WeaponTemplate'):
                _weapon_blocks.setdefault(_attr(head, 'id'), (head, body))
    mine = {}
    for text in (own or {}).values():
        for head, body in _blocks(text or '', 'WeaponTemplate'):
            mine[_attr(head, 'id')] = (head, body)
    whead, wbody = mine.get(weapon) or _weapon_blocks.get(weapon, ('', ''))
    wbody = re.sub(r'<!--.*?-->', '', wbody or '', flags=re.S)
    out = dict(affects=frozenset((_attr(whead, 'RadiusDamageAffects') or 'ENEMIES NEUTRALS').split()), damage=[],
               paralyze=[], modifiers=[])
    for nh, _ in _blocks(wbody, 'DamageNugget'):
        out['damage'].append((_num(_attr(nh, 'Damage'), 0.0), _attr(nh, 'DamageType') or '',
                              _num(_attr(nh, 'Radius'), 0.0), _secs(_attr(nh, 'DelayTimeSeconds') or '0s')))
    for nh, inner in _blocks(wbody, 'ParalyzeNugget'):
        fh, fi = next(_blocks(inner or '', 'SpecialObjectFilter'), ('', ''))
        forbidden = re.findall(r'<ForbiddenUpgrade>\s*([^<>\s]+)', inner or '')
        required = re.findall(r'<RequiredUpgrade>\s*([^<>\s]+)', inner or '')
        out['paralyze'].append(dict(
            required_upgrade=required[0] if required else '',
            kind=_attr(nh, 'ParalyzeType') or 'EMP', radius=_num(_attr(nh, 'Radius'), 0.0),
            seconds=_secs(_attr(nh, 'DurationSeconds') or '0s'),
            include=frozenset((_attr(fh, 'Include') or '').split()), relation=_attr(fh, 'Relationship') or '',
            exclude=frozenset(x.lower() for x in re.findall(r'<ExcludeThing>\s*([^<>\s]+)', fi or '')),
            forbidden_upgrade=forbidden[0] if forbidden else '', rule=_attr(fh, 'Rule') or 'ANY',
            unkinds=frozenset((_attr(fh, 'Exclude') or '').split()),
            status_exclude=frozenset((_attr(fh, 'StatusBitFlagsExclude') or '').split()),
            things=frozenset(x.lower() for x in re.findall(r'<IncludeThing>\s*([^<>\s]+)', fi or ''))))
    for nh, inner in _blocks(wbody, 'AttributeModifierNugget'):     # on the target (the shrink ray: engine_acts_shr)
        fh, _ = next(_blocks(inner or '', 'SpecialObjectFilter'), ('', ''))
        gate = [(re.findall(rf'<{g}>\s*([^<>\s]+)', inner or '') or [''])[0]
                for g in ('RequiredUpgrade', 'ForbiddenUpgrade')]
        mid = _attr(nh, 'AttributeModifierName')
        src = next((text for text in (own or {}).values() if text and  # a mission's own, else retail's
                    any(_attr(h, 'id') == mid for h, _ in _blocks(text, 'AttributeModifier'))), '')
        kinds = {k: frozenset((_attr(fh, a) or '').split())
                 for k, a in (('include', 'Include'), ('unkinds', 'Exclude'), ('status_exclude', 'StatusBitFlagsExclude'))}
        out['modifiers'].append(dict(modifier=mid, xml=src, mod=modifier(src, mid), required_upgrade=gate[0],
                                     forbidden_upgrade=gate[1], **kinds))
    return out

