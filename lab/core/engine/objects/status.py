"""L2 object status bits (ADR 0029, docs/engine/sim-layers.md): which bits the simulator acts on, moved out of sim.py
so the action files can read them without importing sim. sim re-exports both (`sim.ACTED_STATUS` still works)."""
from engine.kernel import interfaces

# the object statuses the simulator acts on (tested with `in b.status` in sim.py and the simact_* files; IN_STASIS =
# IMMOBILE NO_ATTACK UNATTACKABLE in simmodifier.modify); tests/test_sim.py checks the list against the source
ACTED_STATUS = frozenset({'SOLD', 'GENERIC_TOGGLE_STATE', 'IMMOBILE', 'NO_ATTACK', 'NO_ATTACK_FROM_AI', 'UNATTACKABLE', 'NON_AUTOACQUIRABLE', 'NO_AUTO_ACQUIRE', 'IN_STASIS', 'UNDER_FROZEN', 'ATTACHED', 'SHROUD_REVEAL_TO_ALL',
                          'NO_COLLISIONS', 'UNDER_IRON_CURTAIN',   # MetaImpact: XML collision exclusion / magnetic status gate (line C)
                          'POINT_DEFENSE_DRONE_ATTACHED',   # a script's drones protocol (act_ability._book_cast)
                          'NO_BRIBE',  # the spy skips a protected victim (DominateEnemy, X40)
                          'MAGNETIZED',   # one black hole pulls it at a time (engine/modules/magnet.py, E225)
                          'BOOBY_TRAPPED', 'NOT_IN_WORLD',   # a repair drone's parent choice (engine/modules/attach.py, E235)
                          'CONTAINER_OCCUPIED',   # automatic targeting of occupied buildings (orders/target.py, A485)
                          'CLONED'})   # left out of a player's object counts (cond_object, act_world; bench A351 agx)
# bits only a woken skirmish AI's own target choice reads (d115 10: its micro-manager), no gap here: the unit's own
# take, a script's order, the player's are untouched (bench 11-13 engine_acts flow 旗&2: an idle enemy fires on it)
AI_ONLY_STATUS = frozenset({'SKIRMISH_AI_DO_NOT_ATTACK', 'SKIRMISH_AI_DO_NOT_TAKE'})   # DO_NOT_TAKE: an engineer still takes it (bench 11-13 engine_acts_u)


def has_model_condition(b, condition, frame):
    """Read the condition on a present object from its scripts and native modules."""
    if condition in b.model_conditions:
        until = b.model_conditions[condition]
        if until is None or frame < until:
            return True
        del b.model_conditions[condition]
    return (any(m.shows(condition, frame) for m in b.find(interfaces.ReadyMonitor))
            or any(m.shows(condition) for m in b.find(interfaces.ToggleEffect)))


def counted(b):
    """Whether a player's object count takes b (PLAYER_HAS_OBJECT_COMPARISON, SET_PLAYER_OWNERSHIP_OF_TYPE_COUNTER):
    SELECTABLE (not the drop bomber) and not CLONED (engine_acts_drop agx 类 1101 / 机 x1x0, fly 型 1110 f45 -> 1100;
    work/re E7-3's unknown status bit). Alive / dead and the type match stay with the callers."""
    return 'SELECTABLE' in b.kinds and 'CLONED' not in b.status
