"""Armour from the game's data: GlobalData/Armor.xml's ArmorTemplates, inheritFrom resolved (_armors), the percent a
damage type gets through (percent), the side / rear scalars (flank), and a template's frozen / toggled ArmorSet
(frozen_armor). engine.data.units re-exports these names (its old home)."""
import math
import os
import re

from engine.data.source import SAGEXML, _inherited, campaign_text
from engine.data.weapons import _fight_data
from engine.ports.templates import attr as _attr, blocks as _blocks, num as _num


ARMOR = os.path.join(SAGEXML, 'GlobalData', 'Armor.xml')


ARMOR_DEFAULT = 100.0           # a damage type an armour does not name: taken in full (a guess)


def percent(armor, dtype):
    """The percent of `dtype` damage an armour ({type: percent}, '*': its ArmorTemplate Default) takes: the type's own
    line, else the Default (CryoBeamFrozenArmor 90000: a frozen unit breaks at a touch; InvulnerableArmor 0), else
    ARMOR_DEFAULT."""
    return armor.get(dtype, armor.get('*', ARMOR_DEFAULT))


FLANK_KEYS = {'<side': 'SideDamageScalar', '<rear': 'RearDamageScalar'}    # in an armour dict, beside the types


def flank(armor, facing, dx, dy):
    """The side / rear scalar an armour takes a hit with (docs/engine/weapons.md, bench engine_shot flank 40 / 40 /
    42 / 44 %; read: the angle from the victim's facing to the direction to its attacker): over 135 degrees its
    RearDamageScalar, over 45 its SideDamageScalar, else 1 -- and 1 with the attacker at the victim's own place
    (dx, dy: the attacker less the victim)."""
    if math.hypot(dx, dy) < 1e-9:
        return 1.0
    off = abs((math.atan2(dy, dx) - facing + math.pi) % (2 * math.pi) - math.pi)
    key = '<rear' if off > math.radians(135) else '<side' if off > math.radians(45) else None
    return armor.get(key, 100.0) / 100.0 if key else 1.0


def _armors():
    text = open(ARMOR, encoding='utf-8', errors='replace').read() if os.path.exists(ARMOR) else ''
    text += campaign_text()             # its JapanScoutInfantryArmor replaces the retail one (A600)
    raw = {}
    for head, body in _blocks(text, 'ArmorTemplate'):
        own = {_attr(h, 'Damage'): _num(_attr(h, 'Percent'), 100.0) for h, _ in _blocks(body, 'Armor')}
        if _attr(head, 'Default') is not None:          # the types it does not name (percent: '*')
            own['*'] = _num(_attr(head, 'Default'), ARMOR_DEFAULT)
        for key, att in FLANK_KEYS.items():             # the side / rear scalars (flank), inherited as the percents
            if _attr(head, att) is not None:
                own[key] = _num(_attr(head, att), 100.0)
        raw[_attr(head, 'id')] = (_attr(head, 'inheritFrom'), own)
    out = {}

    def get(a, depth=0):
        if a in out:
            return out[a]
        if a not in raw or depth > 10:
            return {}
        base, own = raw[a]
        out[a] = {**get(base, depth + 1), **own} if base else dict(own)
        return out[a]
    for a in raw:
        get(a)
    return out


def frozen_armor(template, own=None, condition='SECONDARY_DAMAGE'):
    """The armour {type: percent} of a template's ArmorSet with Conditions SECONDARY_DAMAGE, from its own XML else what
    it inherits from (the retail units inherit it from BaseVehicle / BaseInfantry / BaseStructure; INFERRED that a
    unit's own ArmorSet does not drop the base's frozen one: frozen units break at a touch in the game); None where
    none is found. Its SecondaryDamageTracker is a kernel module (engine/modules/freeze.py, step M11). condition: a
    ToggleState's ArmorSet (the shielded Peacekeeper's PLAYER_UPGRADE, bench engine_hitreaction_r)."""
    def frozen(xml):
        m = re.search(r'<ArmorSet\b[^>]*\bArmor="([^"]+)"[^>]*\bConditions="[^"]*' + condition, xml or '')
        return m.group(1) if m else None
    try:
        a = _inherited(template, own, frozen, None)
    except (OSError, ValueError):
        return None
    return _fight_data()['armors'].get(a) if a else None

