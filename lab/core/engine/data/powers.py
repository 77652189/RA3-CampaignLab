"""Special powers from the game's data: a SpecialPowerTemplate's rules (power_rules, power_target_type; the retail
ones by id, _retail_power_heads), the power a command button fires (command_power) and what the template's ability
module for it does -- replace itself (replace_self, replace_unpack_frames), fire a weapon (weapon_fire_ability), move
(movement_power), assemble a structure (assemble), a self-targeted modifier (self_module_power, nugget_self_power) or
a disguise (nugget_disguise_power) -- and what a script's press records (press_records). engine.data.units re-exports
these names (its old home)."""
import os
import re
import xml.etree.ElementTree as ET

from engine.data.module_reads import LIFE_FPS
from engine.data.ocl import _ocl
from engine.data.production import COMMANDS
from engine.data.source import SAGEXML, _chain, _inherited, campaign_text, expand, xml_chain
from engine.data.weapons import _frames, template_weapons, weapon_table
from engine.ports.templates import attr as _attr, blocks as _blocks, num as _num, secs as _secs


def assemble(template, power, own=None):
    """(stand, structure) of a mission unit's AssembleStructureSpecialAbilityUpdate for that special power (the ice
    engineer's freeze), else None: he walks to within `stand` (StartAbilityRange) of the target and builds
    `structure` there (bench 2026-11-07 engine_life, R5)."""
    xml = (own or {}).get(template) or ''
    for head, inner in _blocks(xml, 'AssembleStructureSpecialAbilityUpdate'):
        if _attr(head, 'SpecialPowerTemplate') == power:
            m = re.search(r'<StructureTemplate>\s*([^<\s]+)', inner)
            return _num(_attr(head, 'StartAbilityRange'), 0.0), m.group(1) if m else None
    return None


_retail_powers = None


def _retail_power_heads():
    """id -> attributes text of every SpecialPowerTemplate in the SDK's GlobalData/SpecialPowerTemplates.xml."""
    global _retail_powers
    if _retail_powers is None:
        _retail_powers = {}
        p = os.path.join(SAGEXML, 'GlobalData', 'SpecialPowerTemplates.xml')
        text = open(p, encoding='utf-8', errors='replace').read() if os.path.exists(p) else ''
        for head, _ in _blocks(text, 'SpecialPowerTemplate'):
            m = re.search(r'\bid="([^"]*)"', head)
            if m:
                _retail_powers.setdefault(m.group(1), head)
        for head, _ in _blocks(campaign_text(), 'SpecialPowerTemplate'):     # the campaign's over them (A600: the
            m = re.search(r'\bid="([^"]*)"', head)                           # paradrop 300 s, satellite 180 s ...),
            _retail_powers[m.group(1)] = head + ' ' + _retail_powers.get(m.group(1), '')    # its attributes first
    return _retail_powers


def power_rules(template, power, own=None):
    """The SpecialPowerTemplate for `power` of unit `template`: {'reload': frames (ReloadTime x 15, rounded twice --
    RA3 1.13, work/re/l/l2_specialpower.md; docs/engine/specialpower.md 1 -- at least 1), 'forbidden': ForbiddenObjectRange, 'flags': set of
    Flags, 'reach': MaxCastRange or 0}, else None. A mission unit's own XML first; else a retail power (the SDK's
    GlobalData/SpecialPowerTemplates.xml -- the superweapons: proton collider 360 s ...) when the template's XML (own or
    retail) names it, so a unit without the power still gets None."""
    xml = (own or {}).get(template) or ''
    heads = [h for h, _ in _blocks(xml, 'SpecialPowerTemplate')]
    if not any(re.search(r'\bid="([^"]*)"', h).group(1) == power for h in heads):
        # Campaign self-overrides keep the power on their retail parent (E206).
        body = '\n'.join(body for _, body in xml_chain(template, own))
        if f'"{power}"' in body and power in _retail_power_heads():
            heads = [_retail_power_heads()[power]]
    for head in heads:
        if re.search(r'\bid="([^"]*)"', head).group(1) == power:
            secs = _secs(_attr(head, 'ReloadTime'))
            return {'reload': max(1, int(round(secs * 15))) if secs else 0,
                    'forbidden': _num(_attr(head, 'ForbiddenObjectRange'), 0.0),
                    'flags': set((_attr(head, 'Flags') or '').split()),
                    'reach': _num(_attr(head, 'MaxCastRange'), 0.0)}
    return None


def nugget_disguise_power(template, power, own=None):
    """engine_spndisguise / engine_spntrans: retail direct-hit DISGUISED bit only.

    The consumer is modules/disguise.py (UnpackTime, the identity enemies
    acquire by); rendering, retargeting and cancellation remain gaps.
    Reject unmeasured handler/power shapes rather than treating them as buffs.
    """
    def handler(xml):
        for h, inner in _blocks(re.sub(r'<!--.*?-->', '', xml or '', flags=re.S), 'SpecialDisguiseUpdate'):
            if _attr(h, 'SpecialPowerTemplate') == power:
                node = ET.fromstring('<SpecialDisguiseUpdate ' + h + '/>')
                attrs = dict(node.attrib)
                attrs.pop('id', None)
                expected = dict(SpecialPowerTemplate=power, TriggerInstantlyOnCreate='false',
                                OpacityTarget='0.5', DisguiseFX='FX_None')
                if power == 'SpecialPower_JapanLightTransportVehicleDisguise':
                    expected.update(OpacityTarget='0.0', DisguiseFX='FX_JAP_SuddenDisguise',
                                    UnpackTime='1s', UnpackSound='JAP_SuddenTransport_DisguiseOnMS',
                                    FaceTarget='false')
                return not inner.strip() and attrs == expected
        return None

    active = _chain(template, own, handler)
    if active is None:
        return dict(noop=True, reach=0.)  # measured module-deletion control
    if not active:
        return False
    # Resolve the power's filter from data. Local overrides are not the retail
    # configuration measured by this check, so keep them explicit gaps.
    if any(_attr(h, 'id') == power for xml in (own or {}).values()
           for h, _ in _blocks(xml, 'SpecialPowerTemplate')):
        return False
    text = open(os.path.join(SAGEXML, 'GlobalData', 'SpecialPowerTemplates.xml'), encoding='utf-8').read()
    for h, inner in _blocks(text, 'SpecialPowerTemplate'):
        if _attr(h, 'id') != power:
            continue
        node = ET.fromstring('<SpecialPowerTemplate ' + h + '>' + inner + '</SpecialPowerTemplate>')
        if (set(node.attrib) - {'id', 'TargetType', 'InitiateSound', 'Flags', 'WaypointModeTerminal',
                                       'NameOfVoiceNameToUseAsInitiateIntendToDoVoice'}
                or node.get('TargetType') != 'OBJECT'
                or set(node.get('Flags', '').split()) != {
                    'NEEDS_OBJECT_FILTER', 'DO_NOT_REACQUIRE_TARGET', 'CAN_NOT_BE_SCRAMBLED'}
                or node.get('WaypointModeTerminal') != 'false' or len(node) != 1):
            return False
        f = node[0]
        expected_filter = dict(Rule='ANY', Relationship='ALLIES ENEMIES NEUTRAL', Include='INFANTRY')
        if power == 'SpecialPower_JapanLightTransportVehicleDisguise':
            expected_filter = dict(Rule='ANY', Include='VEHICLE')
        if (f.tag != 'ObjectFilter' or dict(f.attrib) != expected_filter
                or any(c.tag != 'ExcludeThing' or c.attrib or len(c) for c in f)):
            return False
        return dict(disguise=True, reach=0., include=f.get('Include').split(),
                    exclude_templates=[(c.text or '').strip().lower() for c in f])
    return False


def nugget_self_power(template, power, own=None):
    """engine_spn/spnret: direct zero-reload self modifier or passive retail module.

    None: no matching module (native no-op). False: present but its handler
    is outside this probe. Only the measured retail disguise bit is consumed;
    other disguise/beam configurations must not become buffs. A zero-reload
    OCLSpecialPower of one ParabolicCurve gives its run ({curve, reach}, A375).
    """
    def companion(xml):
        xml = re.sub(r'<!--.*?-->', '', xml or '', flags=re.S)
        return True if any(other != 'SpecialPower' and _attr(attrs, 'SpecialPowerTemplate') == power
                           for _, behaviors in _blocks(xml, 'Behaviors')
                           for other, attrs in re.findall(r'<(\w+)\b([^<>]*)>', behaviors)) else None

    def curve(ocl):
        # A375 (engine_oclmonitor_e): an OCL of one ParabolicCurve -> its run (InitialDelay / ApproachTime frames,
        # TRACK_TARGET_OBJECT, End / StartDistanceFromTarget, the made thing's first weapon's warhead); else False
        m = re.fullmatch(r'\s*<ParabolicCurve\b([^<>]*?)/>\s*', (_ocl(ocl, own) or ('', ''))[1])
        guns = m and template_weapons(_attr(m.group(1), 'CreateObject'), own)
        bomb = guns and weapon_table(own).get(guns[0]['weapon_key'], {}).get('warhead')
        a = m and m.group(1)
        return bool(bomb) and dict(
            delay=_frames(_secs(_attr(a, 'InitialDelay', '0s'))), approach=_frames(_secs(_attr(a, 'ApproachTime', '0s'))),
            track='TRACK_TARGET_OBJECT' in (_attr(a, 'Options') or '').split(), bomb=bomb,
            plane=_attr(a, 'CreateObject'), start=float(_attr(a, 'StartDistanceFromTarget', '0')),
            out=float(_attr(a, 'EndDistanceFromTarget', '0')) / (float(_attr(a, 'StartDistanceFromTarget', '0')) or 1))

    def read(xml):
        xml = re.sub(r'<!--.*?-->', '', xml or '', flags=re.S)
        for tag in ('SpecialPower', 'ActivateModuleSpecialPower', 'OCLSpecialPower'):
            for h, inner in _blocks(xml, tag):
                if _attr(h, 'SpecialPowerTemplate') != power:
                    continue
                if tag == 'OCLSpecialPower':
                    run = curve(_attr(h, 'OCL'))
                    rules = power_rules(template, power, own)
                    return dict(curve=run, reach=rules['reach']) if run and rules and not rules['reload'] else False
                if power in ('SpecialPower_InfantryDisguise', 'SpecialPower_JapanLightTransportVehicleDisguise'):
                    if (tag != 'SpecialPower' or inner.strip()
                            or _attr(h, 'UpdateModuleStartsAttack') != 'true'
                            or set(re.findall(r'(\w+)\s*=', h)) - {
                                'id', 'SpecialPowerTemplate', 'UpdateModuleStartsAttack'}):
                        return False
                    return nugget_disguise_power(template, power, own)
                rules = power_rules(template, power, own)
                # engine_spnret: the retail painter's active module has no effect
                # consumer; its BeamSpecialAbilityUpdate is commented out. Never
                # infer a no-op when an active companion handler names this power.
                # A442 engine_spnscr d: so has the hydrofoil scrambler's (TriggerFX is a look; CANNOT_LEAVE_ENCLOSURE
                # only binds a contained caster, INFERRED)
                if (tag == 'SpecialPower' and not inner.strip() and rules and not rules['reload']
                        and rules['flags'] <= {'CANNOT_LEAVE_ENCLOSURE'} and _attr(h, 'UpdateModuleStartsAttack') == 'false'
                        and not (set(re.findall(r'(\w+)\s*=', h)) -
                                 {'id', 'SpecialPowerTemplate', 'UpdateModuleStartsAttack', 'TriggerFX'})
                        and not _chain(template, own, companion)):
                    return dict(noop=True, reach=rules['reach'])
                # A441 engine_burst a: the burst drone's dummy (IdleWhenStartingPower alone) idles its caster
                if (tag == 'SpecialPower' and not inner.strip() and rules and not rules['reload']
                        and not rules['flags'] and _attr(h, 'IdleWhenStartingPower') == 'true'
                        and set(re.findall(r'(\w+)\s*=', h)) == {'id', 'SpecialPowerTemplate', 'IdleWhenStartingPower'}
                        and not _chain(template, own, companion)):
                    return dict(idle=True, reach=rules['reach'])
                if (tag != 'SpecialPower' or inner.strip() or not rules or rules['reload'] or rules['flags']
                        or set(re.findall(r'(\w+)\s*=', h)) - {'id', 'SpecialPowerTemplate', 'AttributeModifier', 'AttributeModifierAffectsSelf'}
                        or _attr(h, 'AttributeModifierAffectsSelf', 'false') != 'true'
                        or not _attr(h, 'AttributeModifier')):
                    return False
                return dict(modifier=_attr(h, 'AttributeModifier'), reach=rules['reach'])
        return None
    return _chain(template, own, read)


_command_powers = None


def command_power(button, own=None):
    """The special power a SPECIAL_POWER command button fires (LogicCommand's <SpecialPower>), else None."""
    global _command_powers
    if _command_powers is None:
        _command_powers = {}
        text = open(COMMANDS, encoding='utf-8', errors='replace').read() if os.path.exists(COMMANDS) else ''
        for head, inner in _blocks(text, 'LogicCommand'):
            m = re.search(r'<SpecialPower>\s*([^<\s]+)', inner)
            if _attr(head, 'id') and m:
                _command_powers[_attr(head, 'id')] = m.group(1)
    for xml in (own or {}).values():
        for head, inner in _blocks(xml or '', 'LogicCommand'):
            m = re.search(r'<SpecialPower>\s*([^<\s]+)', inner)
            if _attr(head, 'id') == button and m:
                return m.group(1)
    return _command_powers.get(button)


def replace_self(template, button, own=None):
    """(stand, replacement) of the template's ReplaceSelfSpecialAbility the button fires (the MCVs', the Japanese eggs',
    the Allied miner's SpecialPower_UnpackReplaceSelf), else None: at a point it drives there and turns into the
    replacement (bench 2026-11-10 engine_unpack, 2026-11-05 engine_build a)."""
    power = command_power(button, own)
    if not power:
        return None

    def read(xml):
        for head, inner in _blocks(xml, 'ReplaceSelfSpecialAbility'):
            if _attr(head, 'SpecialPowerTemplate') == power:
                m = re.search(r'<ReplacementTemplate>\s*([^<\s]+)', inner)
                if m:
                    return _num(_attr(head, 'StartAbilityRange'), 0.0), m.group(1)
        return None
    return _inherited(template, own, read, None)


PACK_EXTRA_FRAMES = 14         # frames the packed MCV stands beyond NewObjectUnpackTime: INFERRED, fitted to
                               # engine_pack a / s / j (bench 11-11: out of the 40 square at 50 / 51 / 54, sim
                               # with 30 alone 38; arrival 14 frames late alike) -- not read in the code


def replace_unpack_frames(template, button, own=None):
    """Frames the replacement stands still after a ReplaceSelfSpecialAbility with DISABLE_NEW_OBJECT_DURING_UNPACK
    (a yard packing into its MCV): NewObjectUnpackTime x 15 + PACK_EXTRA_FRAMES; 0 without the option."""
    power = command_power(button, own)

    def read(xml):
        for head, _ in _blocks(xml, 'ReplaceSelfSpecialAbility'):
            if _attr(head, 'SpecialPowerTemplate') == power:
                if 'DISABLE_NEW_OBJECT_DURING_UNPACK' not in (_attr(head, 'ReplaceOptions') or ''):
                    return 0
                secs = _secs(expand(_attr(head, 'NewObjectUnpackTime', '0s')))     # the Allied yard's is a define
                return int(round(secs * LIFE_FPS)) + PACK_EXTRA_FRAMES
        return None
    return _inherited(template, own, read, None) or 0


def weapon_fire_ability(template, button, own=None):
    """The template's WeaponFireSpecialAbilityUpdate the button fires (its SpecialPowerTemplate is the button's
    power), else None: dict(weapon, unpack / pack / freeze frames, range (StartAbilityRange), options, busy_pack).
    Yuriko's blast, Natasha's pilot snipe, the dog's bark (bench 11-11 engine_wfire)."""
    power = command_power(button, own)
    if not power:
        return None

    def read(xml):
        for head, _ in _blocks(xml, 'WeaponFireSpecialAbilityUpdate'):
            if _attr(head, 'SpecialPowerTemplate') == power and _attr(head, 'SpecialWeapon'):
                opts = (_attr(head, 'Options') or '').split()
                return dict(weapon=_attr(head, 'SpecialWeapon'), power=power,
                            unpack=_frames(_secs(expand(_attr(head, 'UnpackTime', '0s')))),
                            pack=_frames(_secs(expand(_attr(head, 'PackTime', '0s')))),
                            freeze=_frames(_secs(expand(_attr(head, 'FreezeAfterTriggerDuration', '0s')))),
                            range=_num(_attr(head, 'StartAbilityRange'), 0.0), options=opts,
                            busy_pack='BUSY_DURING_PACK' in opts)
        return None
    return _chain(template, own, read)


def movement_power(template, button, own=None):
    """Targeted MovementSpecialPower data for a waypoint press (E171 Oni rush).

    Only the in-range static-point path is measured. Object targeting, approach,
    cooldowns, collision/bounce and exact activation/exit timing remain gaps.
    """
    power = command_power(button, own)
    if not power:
        return None

    def read(xml):
        xml = re.sub(r'<!--.*?-->', '', xml or '', flags=re.S)
        for head, _ in _blocks(xml, 'MovementSpecialPower'):
            if _attr(head, 'SpecialPowerTemplate') != power or _attr(head, 'MovementType') != 'TARGETED':
                continue
            tpl = _retail_power_heads().get(power, '')
            return dict(duration=_frames(_secs(expand(_attr(head, 'Duration', '0s')))),
                        bits=set((_attr(head, 'ObjectStatus') or '').split()),
                        locomotor=_attr(head, 'LocomotorSet'),
                        modifier=_attr(head, 'AttributeModifier') if
                        _attr(head, 'AttributeModifierAffectsSelf', 'false') == 'true' else '',
                        minimum=float(_attr(tpl, 'MinCastRange', '0')),
                        maximum=float(_attr(tpl, 'MaxCastRange', '0')))
        return None
    return _chain(template, own, read)


def self_module_power(template, button, own=None):
    """The template's self-targeted power the button fires with AttributeModifierAffectsSelf="true": dict(
    modifier (its AttributeModifier id), trigger (the SpecialAbilityUpdate of that power: SetObjectStatusOnTrigger
    bits), pack (its PackTime frames)), else None. The shinobi's smoke bomb (NON_AUTOACQUIRABLE 10 s, UNATTACKABLE
    through the 0.5 s pack), the Tsunami's energized armor (GENERIC_TOGGLE_STATE, SPEED 125 % 10 s): engine_acts_mix.
    E153 engine_activate also reads SELF_POSITION links to an initially inactive
    ShieldSphereUpdate: shields contains its ObjectStatus bits and Duration frames.
    This covers status lifetime only; absorption, caps and early termination are gaps.
    MovementSpecialPower with MovementType NONE keeps the current move and supplies its exit timing (X29 sprint)."""
    power = command_power(button, own)
    if not power:
        return None

    def read(xml):
        xml = re.sub(r'<!--.*?-->', '', xml or '', flags=re.S)
        for head, inner in _blocks(xml, 'ActivateModuleSpecialPower'):
            if _attr(head, 'SpecialPowerTemplate') != power:
                continue
            modifier = (_attr(head, 'AttributeModifier') or '') if \
                _attr(head, 'AttributeModifierAffectsSelf', 'false') == 'true' else ''
            shields = []
            for link, _ in _blocks(inner, 'Modules'):
                if _attr(link, 'TriggerType') != 'SELF_POSITION' or \
                        _attr(link, 'TriggerAtTargetPosition', 'false') != 'false':
                    continue
                for shield, _ in _blocks(xml, 'ShieldSphereUpdate'):
                    if _attr(shield, 'id') == _attr(link, 'ModuleId') and \
                            _attr(shield, 'InitiallyActive', 'false') == 'false':
                        shields.append((_attr(shield, 'id'), set((_attr(shield, 'ObjectStatus') or '').split()),
                                        _frames(_secs(expand(_attr(shield, 'Duration', '0s'))))))
            if not modifier and not shields:
                continue
            trig, pack, hold, keep = set(), 0, 0, True
            for h, _ in _blocks(xml, 'SpecialAbilityUpdate'):
                if _attr(h, 'SpecialPowerTemplate') == power:
                    trig = set((_attr(h, 'SetObjectStatusOnTrigger') or '').split())
                    pack = _frames(_secs(expand(_attr(h, 'PackTime', '0s'))))
                    hold = pack + _frames(_secs(expand(_attr(h, 'UnpackTime', '0s'))))
                    keep = 'RECONSTITUTE_STORED_COMMAND' in (_attr(h, 'Options') or '').split()
            return dict(modifier=modifier, power=power, trigger=trig, pack=pack, shields=shields, hold=hold, keep=keep)
        for head, _ in _blocks(xml, 'MovementSpecialPower'):
            modifier = _attr(head, 'AttributeModifier')
            if (_attr(head, 'SpecialPowerTemplate') == power and _attr(head, 'MovementType') == 'NONE'
                    and _attr(head, 'AttributeModifierAffectsSelf') == 'true' and modifier):
                return dict(modifier=modifier, power=power, trigger=set(), pack=0, shields=[], hold=0, keep=True,
                            duration=_frames(_secs(expand(_attr(head, 'Duration', '0s')))),
                            exit_busy=_frames(_secs(expand(_attr(head, 'BusyDurationOnExit', '0s')))))
        return None
    return _chain(template, own, read)


def press_records(template, button, own=None):
    """(power, n): the PLAYER_TRIGGERED_SPECIAL_POWER entries a script's press of the button records at once, else None.
    engine_cast all (round 242, bench 11-15 CampCastAll_mcp_1115_040813): Tanya's time belt read twice by one reader
    (名 +16 = 8 x 2) -- her SpecialPower module has UpdateModuleStartsAttack="false" (it records at the press) and a
    ReconstituteStateSpecialAbility of the same power records again (INFERRED: at the press too). King Oni's
    shockwave and the bear's roar (UpdateModuleStartsAttack="true") record once, when their weapon fires (wfire)."""
    power = command_power(button, own)
    if not power:
        return None

    def read(xml):
        xml = re.sub(r'<!--.*?-->', '', xml or '', flags=re.S)
        starts = [h for h, _ in _blocks(xml, 'SpecialPower') if _attr(h, 'SpecialPowerTemplate') == power
                  and _attr(h, 'UpdateModuleStartsAttack', 'false') == 'false']
        if not starts:
            return None
        again = [h for h, _ in _blocks(xml, 'ReconstituteStateSpecialAbility')
                 if _attr(h, 'SpecialPowerTemplate') == power]
        return (power, 1 + bool(again))
    return _chain(template, own, read)


def power_target_type(power):
    """The retail SpecialPowerTemplate's TargetType (NONE / LOCATION / OBJECT ...), '' when not found."""
    return _attr(_retail_power_heads().get(power, ''), 'TargetType') or ''
