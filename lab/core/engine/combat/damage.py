"""DamageNugget (step N1): a direct hit's damage through the victim's armor and the flank scalar."""
import math

from engine.combat.line_damage import foes
from engine.combat.registry import nugget, standing


def tapered(dmg, taper, by, victim):
    """A DamageDealtAtSelfPosition weapon's damage to `victim` (weapon['taper'] = Radius, MinRadius, DamageTaperOff):
    Damage at MinRadius down to DamageTaperOff at Radius by the ground distance from the shooter less the victim's
    bounding circle, clamped (docs/engine/weapons.md, the splash taper). INFERRED: dealt at the shooter's position
    there is no aimed victim to take it whole (bench aigarrbld: a Peacekeeper's 40 took 25 off the plant a shot)."""
    hi, lo, off = taper
    if hi - lo < 1e-3:
        return dmg
    d = min(hi, max(lo, math.hypot(victim.x - by.x, victim.y - by.y) - victim.radius))
    return dmg - (dmg - off) * (d - lo) / (hi - lo)


def scalar(scalars, victim, rel='ENEMIES'):
    """The DamageNugget's DamageScalarDetails factor on `victim`, standing `rel` to the shooter (weapon['scalars']:
    data/weapons._scalars): the product of those whose Filter takes it -- its Relationship, none of Exclude, then an
    IncludeThing, or by Rule ALL every one, ANY / NONE one of Include. INFERRED: NONE's Include taken as ANY's (the
    tower's `Rule="NONE" Include="INFANTRY"` x2.5; a NONE without Include takes nothing, as bench engine_fwupdate's
    ParalyzeNugget), several that match multiply (the retail ones on one nugget never overlap)."""
    k = 1.0
    for s, rule, include, exclude, things, relation in scalars:
        if relation and rel.rstrip('S') not in {r.rstrip('S') for r in relation.split()}:
            continue
        if victim.kinds.intersection(exclude):
            continue
        if victim.template.lower() in things or rule == 'ALL' or victim.kinds.intersection(include):
            k *= s
    return k


def arc_victims(w, by, target, candidates):
    """The others a DamageDealtAtSelfPosition shot with a DamageArc (w['arc'], degrees) hits beside its aimed target:
    each of `candidates` (living enemies it can hit) within the nugget's Radius of the shooter less its bounding circle (as `tapered`),
    its centre within the arc either side of the line to the target. A571 ① (bench engine_pkgar pk, engine_pkvoid
    v): six Peacekeepers kill five conscripts stacked on an emptied house's centre in seconds, losing none. INFERRED:
    the arc a half-angle like ShockWaveArc's (engine_knock_self); centre, not extent, in the arc."""
    if 'arc' not in w or not w.get('taper'):
        return []
    base = math.atan2(target.y - by.y, target.x - by.x)
    out = []
    for c in candidates:
        if c is target or c is by or not c.alive:
            continue
        d = math.hypot(c.x - by.x, c.y - by.y)
        off = abs((math.atan2(c.y - by.y, c.x - by.x) - base + math.pi) % (2 * math.pi) - math.pi)
        if d - c.radius <= w['taper'][0] and (d < 1e-6 or math.degrees(off) <= w['arc']):
            out.append(c)
    return out


@nugget('DamageArc', 'aim')
class DamageArc:
    """A self-position shot's arc adds its other victims (arc_victims) to the volley's."""

    def payload(self, weapon):
        return True if 'arc' in weapon and weapon.get('taper') else None

    def apply(self, context, _):
        context.victims = context.victims + arc_victims(context.weapon, context.by, context.target, foes(context))


@nugget('Damage', 'victim')
class Damage:
    """Every volley deals its resolved damage (`dmg`, `type`: the weapon's own, else one warhead's, else its OCL's;
    simunits._resolve) to each victim through its armor, taken and the flank (the host's `scalar`), a zero too: the
    entry still names the shooter."""

    def payload(self, weapon):
        return (weapon['dmg'], weapon['type'], weapon.get('taper'), weapon.get('scalars'))

    def apply(self, context, payload):
        dmg, damage_type, taper, scalars = payload
        victim = context.victim
        if taper:
            dmg = tapered(dmg, taper, context.by, victim)
        if scalars:
            dmg *= scalar(scalars, victim, standing(context.world, context.by.owner, victim))
        amount = context.n * dmg * context.by.dealt * context.boost * context.hit(victim, damage_type)
        context.add(victim, amount)
        kind = context.weapon.get('death_type')
        if amount > 0 and kind and context.death_hits is not None:
            context.death_hits.setdefault(victim.serial, {})[kind] = context.by
