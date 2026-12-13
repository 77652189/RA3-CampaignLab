"""LineDamageNugget (step N1): a dynamic line picks the victims the volley's direct damage goes to."""
import math

from engine.combat.registry import nugget


def foes(context):
    """The living enemies the volley's weapon can hit (LineDamage's and damage.DamageArc's candidates)."""
    by = context.by
    return [c for c in context.world.living() if c is not by and context.world.hostile(by, c)
            and context.can_hit(context.weapon, c)]


@nugget('LineDamage', 'aim')
class LineDamage:
    """UseDynamicLineLength: the line runs from the shooter through the aimed target, as long as their flat distance,
    from `lead` behind the shooter to `out` past it; a living enemy the weapon can hit, its centre within
    width / 2 + its radius across, is a victim, in the world's order (GUESSED edge geometry: circle extent; the bench
    round 1 centres avoid edges). Not dynamic, or the shooter on the target: the aimed target alone."""

    def payload(self, weapon):
        return weapon.get('line') or None

    def apply(self, context, line):
        if not line['dynamic']:
            return
        t, by = context.target, context.by
        dx, dy = t.x - by.x, t.y - by.y
        length = math.hypot(dx, dy)
        if not length:
            return
        ux, uy = dx / length, dy / length
        victims = []
        for candidate in foes(context):
            cx, cy = candidate.x - by.x, candidate.y - by.y
            along, across = cx * ux + cy * uy, abs(cx * uy - cy * ux)
            if -line['lead'] <= along <= length + line['out'] and across <= line['width'] / 2 + candidate.radius:
                victims.append(candidate)
        context.victims = victims
