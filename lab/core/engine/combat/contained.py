"""DamageContainedNugget (step N2): a hit on a house damages the eligible passengers inside it, not the house."""
from engine.combat.registry import nugget


def victims(held, effect):
    """The passengers one contained effect ({damage, type, maximum, include, exclude}) hits: the first `maximum` living
    ones of `held` (the host's garrison, in its own order: GUESSED entry order, the bench asserts only the total
    health) whose kinds pass the filter."""
    eligible = [p for p in held if p.alive
                and (not effect['include'] or set(effect['include']) & p.kinds)
                and not set(effect['exclude']) & p.kinds]
    return eligible[:max(0, effect['maximum'])]


def coarse(held, w, by, armor):
    """The coarse tick's share (no hit events): [(passenger, damage per second, by)] for the aimed fire, each contained
    effect's damage x the weapon's shots a second (dps / dmg) x the shooter's dealt, through armor(passenger, type)
    (A459: A1's P1 kept its man at full health on the coarse tick while the bench's Molotovs burned him out at 94 %)."""
    if not w.get('contained') or not w.get('dmg'):
        return []
    return [(p, effect['damage'] * w['dps'] / w['dmg'] * by.dealt * armor(p, effect['type']), by)
            for effect in w['contained'] for p in victims(held, effect)]


@nugget('DamageContained', 'hit')
class DamageContained:
    """Each contained effect hits its victims(), each through its own armor and taken (the host's plain scalar: no
    flank)."""

    def payload(self, weapon):
        return weapon.get('contained') or None

    def apply(self, context, effects):
        t, by, n = context.target, context.by, context.n
        for effect in effects:
            for passenger in victims(context.held(t), effect):
                context.add(passenger, n * effect['damage'] * by.dealt * context.armor(passenger, effect['type']))
