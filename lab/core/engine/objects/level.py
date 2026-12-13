"""Creation upgrade -> rank -> veterancy upgrades (engine_levelup a/b/c).

Kill experience (killed: the victim's ExperienceAward to its last attacker, times its player's threat bonus) adds up
on the thing's Body module (engine_threatxp). Rank modifiers except DAMAGE_MULT, elite HEALTH_MULT,
heroic RANGE, Mirage SHROUD_CLEARING/ENEMY_SIGHTED and the measured Mirage heroic clip rate
remain unmodeled. This module does not turn a direct Upgrade_Veterancy_HEROIC
grant into a rank change.

It is given the world (simworld.WORLD_API only). The LevelUpUpgrade modules are the thing's kernel modules
(engine/modules/levelup.py, step M12: their rules and whether each is in force), found by interface; the rank they
give stays on the body (level_rank: the engine's ExperienceTracker is the Object's).
"""
import functools
import os
import xml.etree.ElementTree as ET

import engine.data.units as simunits
from engine.kernel import interfaces


@functools.lru_cache(maxsize=1)
def profiles():
    """Retail target -> rank -> (upgrades, modifiers, RequiredExperience, ExperienceAward), with inheritance."""
    root = ET.parse(os.path.join(simunits.SAGEXML, 'GlobalData', 'ExperienceLevels.xml')).getroot()
    tag = lambda name: '{uri:ea.com:eala:asset}' + name
    nodes = {e.get('id'): e for e in root.findall(tag('ExperienceLevelTemplate'))}

    @functools.lru_cache(maxsize=None)
    def resolved(name):
        e = nodes[name]
        base = resolved(e.get('inheritFrom')) if e.get('inheritFrom') in nodes else (1, (), (), 0.0, 0.0)
        return (int(e.get('Rank', base[0])),
                tuple(x.text.strip() for x in e.findall(tag('Upgrade'))) or base[1],
                tuple(x.text.strip() for x in e.findall(tag('AttributeModifier'))) or base[2],
                float(e.get('RequiredExperience', base[3])), float(e.get('ExperienceAward', base[4])))

    out = {}
    for name, e in nodes.items():
        rank, *rest = resolved(name)
        for target in e.findall(tag('Target')):
            out.setdefault(target.text.strip().lower(), {})[rank] = tuple(rest)
    return out


def receive(world, b, up, on, newly_held):
    """An upgrade `up` given (on) or taken from b: its LevelUpUpgrade modules (interfaces.LevelUp, in block order)."""
    for lm in (b.find(interfaces.LevelUp) if b.modules else ()):
        triggers, gain, cap, permanent = lm.rules()
        if up not in triggers:
            continue
        if not on:
            # engine_levelup b/c: deactivation rearms each retail module without
            # undoing rank, veterancy upgrades or already applied HP scaling.
            if permanent:
                world.gap('升级', 'LevelUpUpgrade/permanent', 'Permanent=true的移除重给未对拍')
            else:
                lm.set_active(False)
            continue
        if lm.active():
            continue
        if not newly_held:
            continue
        profile = profiles().get(b.template.lower(), {})
        if len(triggers) != 1 or gain < 0 or cap <= 0 or not profile:
            world.gap('升级', 'LevelUpUpgrade/trigger', f'{b.template} 的触发或等级表未模拟')
            continue
        old = b.level_rank
        new = max(old, min(cap, old + gain))
        if any(rank not in profile for rank in range(old + 1, new + 1)):
            world.gap('升级', 'LevelUpUpgrade/profile', f'{b.template} 缺等级表')
            continue
        lm.set_active(True)
        rank_up(world, b, profile, new)
        world.used.add('levelup')


def give_xp(world, b, points):
    """For A's UNIT_GIVE_EXPERIENCE_POINTS / TEAM_SET_EXPERIENCE_POINTS: `points` more experience on b; every rank of
    its retail table (profiles: the ExperienceLevelTemplate naming it as Target) whose RequiredExperience is reached
    comes as a LevelUpUpgrade's does. Bench: engine_shot vet (a V4 given 3600 / 7200 / 10800 is ranks 2 / 3 / 4: the
    rank's DAMAGE_MULT, the heroic's RATE_OF_FIRE), engine_heal e (a GI given 1800, its rank 4: the heroic heal). A
    template without a table (a copy) ranks nothing (engine_shot vet's copy read rank 1). The points add up on its Body
    module (engine_threatxp: two kills of 400 make the 600 veteran), at least its rank's own RequiredExperience
    (INFERRED: a rank given otherwise counts from its step)."""
    profile = profiles().get(b.template.lower(), {})
    body = b.find(interfaces.Body)
    body.xp = max(body.xp, profile.get(b.level_rank, ((), (), 0.0))[2]) + points
    new = b.level_rank
    while new + 1 in profile and profile[new + 1][2] <= body.xp:
        new += 1
    if new > b.level_rank:
        rank_up(world, b, profile, new)
        return True


def kill_xp(world, killer, victim, bonus):
    """A kill's experience (Life._out; bench engine_threatxp): the killer (the victim's last attacker, living, another
    player's: INFERRED) given the victim's rank's ExperienceAward x `bonus` (its player's red alert multiplier,
    simtech.on_death). True when that gives it a rank (its modifiers to re-read)."""
    award = profiles().get(victim.template.lower(), {}).get(victim.level_rank, (0,) * 4)[3]
    return bool(award) and give_xp(world, killer, award * bonus)


def rank_up(world, b, profile, new):
    """b from its rank to `new`: each rank's veterancy upgrades and its modifiers not yet held (elite HEALTH_MULT
    1.25 keeps the health fraction; another health multiplier is a gap)."""
    old, b.level_rank = b.level_rank, new
    seen = {mid for rank, (_, mids, *_) in profile.items() if rank <= old for mid in mids}
    for rank in range(old + 1, new + 1):
        upgrades, mids, *_ = profile[rank]
        for modifier_id in mids:
            if modifier_id in seen:
                continue
            seen.add(modifier_id)
            modifier = simunits.modifier(world.xml_of(b.template), modifier_id)
            multipliers = modifier['types'].get('HEALTH_MULT', []) if modifier else []
            if multipliers:
                if modifier_id != 'Unit_Elite' or multipliers != [1.25]:
                    world.gap('升级', 'LevelUpUpgrade/' + modifier_id, '该等级血量倍率未对拍')
                else:
                    # engine_levelhealth a/b: 500 -> 625 max HP; keep health fraction.
                    for multiplier in multipliers:
                        b.set_hp(b.hp * multiplier, b.max_hp * multiplier)     # told, as every write of the health
        for upgrade in upgrades:
            b.upgrades.add(upgrade)
            b.up_since[upgrade] = world.frame_now()


def promote(world, b, cap):
    """Veterancy crate: a veteran became elite. INFERRED: one table step for other ranks, capped by the crate."""
    profile = profiles().get(b.template.lower(), {})
    new = b.level_rank + 1
    if new <= cap and new in profile:
        rank_up(world, b, profile, new)


def damage_modifiers(world, b, xml):
    """Measured rank damage/range, Mirage shroud/sight query and discrete ROF."""
    if b.level_rank <= 1:
        return []
    out, seen = [], set()
    for rank, (_, mids, *_) in profiles().get(b.template.lower(), {}).items():
        if rank > b.level_rank:
            continue
        for mid in mids:
            if mid in seen:
                continue
            seen.add(mid)
            m = simunits.modifier(xml, mid)
            if m is None:
                world.gap('升级', 'LevelUpUpgrade/' + mid, '等级属性修正数据缺失')
                continue
            supported = {'DAMAGE_MULT'}
            if mid == 'Unit_Elite' and m['types'].get('HEALTH_MULT') == [1.25]:
                supported.add('HEALTH_MULT')
            if mid == 'Unit_Heroic' and m['types'].get('RANGE') == [1.25]:
                supported.add('RANGE')  # engine_levelrange a: heroic gun 150 -> 187.5
            if (mid == 'Unit_Heroic' and m['types'].get('SHROUD_CLEARING') == [1.25]
                    and b.template == 'AlliedAntiVehicleVehicleTech3'):
                supported.add('SHROUD_CLEARING')  # engine_levelshroud a: 500 -> 625
            if (mid == 'Unit_Heroic' and m['types'].get('VISION') == [1.25]
                    and b.template == 'AlliedAntiVehicleVehicleTech3'):
                supported.add('VISION')  # engine_levelvision a: supports 200 -> 250
            if (mid == 'Unit_Heroic' and m['types'].get('RATE_OF_FIRE') == [1.2]
                    and b.template == 'AlliedAntiVehicleVehicleTech3' and world.shot_clock):
                supported.add('RATE_OF_FIRE')  # engine_levelrate a; other weapons remain gaps
            unsupported = sorted(set(m['types']) - supported)
            if 'VISION' in supported:
                unsupported.append('VISION/自动索敌及精确边界')  # only the script query was measured
            if m['status']:
                unsupported.append('ObjectStatusToSet')
            if unsupported:
                world.gap('升级', 'LevelUpUpgrade/' + mid, '等级属性修正未模拟：' + ', '.join(unsupported))
            acting = {ty: values for ty, values in m['types'].items()
                      if ty in supported & {'DAMAGE_MULT', 'RANGE', 'RATE_OF_FIRE', 'SHROUD_CLEARING', 'VISION'}}
            if acting:
                out.append(dict(m, types=acting, status=set()))
    return out
