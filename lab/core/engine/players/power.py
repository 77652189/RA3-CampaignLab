"""Player supply and demand from completed, living objects."""
from engine.data import units


def energetic(world, body):
    """having's test for the balance: a body that makes or takes power (none other counts)."""
    return units.energy(body.template, world.own) != 0


def balance(owner, bodies, now, relations, energies, template_overrides, emp_disabled):
    """Supply and demand from objects; base power and infiltration are added by the caller.

    Disabled producers supply none (engine_infilpow g: script EMP; weapon EMP INFERRED).

    X66/X109/X110: a captured neutral plant supplies a player its owner
    sets to Friend, including one-way Friend/Neutral. With one coil of
    its own, the owner can supply one ally at 450 demand but not 525.
    Giving each ally the full EnergyProduction and recalculating on changes are INFERRED.
    """
    supply, demand = 0, 0
    for body in bodies:
        if body.unpack_end is not None and now < body.unpack_end:
            continue
        own = body.owner == owner
        if not own and relations.get((body.owner, owner)) != 'Friend':
            continue
        energy = energies.get(body.template)
        if energy is None:
            energy = energies[body.template] = units.energy(body.template, template_overrides)
        if energy > 0 and not emp_disabled(body):
            if own or units.module_blocks(body.template, 'DistributeEnergyToAlliesBehavior', template_overrides):
                supply += energy
        elif energy < 0 and own:
            demand -= energy
    return supply, demand
