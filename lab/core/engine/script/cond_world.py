"""L6 script conditions on the world (ADR 0029, docs/engine/sim-layers.md; L0): flags, counters, the platform, hot
spots, and teams (made, emptied, where their members are, what hit them, whether they can get somewhere). TIMER_EXPIRED
is the script executor's own (engine/script/executor.py: the timers are its table).

Each condition is `fn(sim, name, a)`, moved verbatim out of Sim.cond's chain; simcond.cond looks them up in
CONDITIONS. None back: not taken (a gap)."""
import math

import engine.combat.range as simrange
import engine.orders.seq as simseq
from engine.data.units import LIFE_FPS
from engine.kernel import interfaces
from engine.script.cond_object import attacker
from engine.script.common import CMP, SURFACES, map_team_active, players_of, team_center, team_crew
from engine.world.handle import inside, same_team


def flag(sim, name, a):
    return int(sim.flags.get(a[0], 0)) == int(a[1])


def counter(sim, name, a):
    return CMP[a[1]](sim.counters.get(a[0], 0), a[2])


def _map_team_bodies(sim, team):
    if sim.team_active(team):
        return [b for b in sim.bodies.values() if same_team(b.team, team)]


def _has_present_member(sim, bodies):
    return any(sim.present(b) for b in bodies)


def team_destroyed(sim, name, a):
    # INFERRED (Generals evaluateIsDestroyed: the team has no object left; not read in RA3): the dying count
    # as there, as PLAYER_HAS_OBJECT_COMPARISON's; a team nobody was ever in is not destroyed
    sim.used.add('team destroyed')
    crew = team_crew(sim, a[0])
    ever = None if crew is None else _map_team_bodies(sim, a[0])
    if ever is None:    # an AI's team (its pool too) never reads destroyed (review 1122rr #1, INFERRED)
        return False
    if not ever:
        return not crew
    if all(b.instance >= 1 for b in ever):
        # bench 11-13 engine_conds team: a reinforcement team emptied by TEAM_KILL never reads destroyed
        # (队形&64), a map team TEAM_KILLed does (&128). INFERRED: an emptied instance made by a script is
        # gone, and the name finds no team (while one lives it is not destroyed either)
        return False
    return not _has_present_member(sim, ever)


def team_compare_num_members(sim, name, a):
    # (team, op, n) the living members (bench 11-08 engine_scripts1 xfer
    crew = team_crew(sim, a[0])       # 队里几个 2 -> 0 at the hand-over; engine_aixfer 队)
    return crew is not None and CMP[a[1]](len(crew) + sim.hidden_members(a[0]), a[2])


def eval_team_health(sim, name, a):
    team, op, threshold = a
    crew = team_crew(sim, team)
    if crew is None:
        return False  # INFERRED for a missing or never-populated team.
    # engine_teamhealth: 100 with members regardless of HP, 0 after transfer or cleanup.
    # INFERRED: use name-cache linger as the team removal boundary; AI wrecks are a gap.
    present = bool(crew) or _has_present_member(sim, _map_team_bodies(sim, team) or ())
    return CMP[op](100 if present else 0, threshold)


def distance_between_team(sim, name, a):
    # engine_team_distance:a measured ground teams and a never-filled team. INFERRED: ignore height,
    # use the usual living members and instance lookup, and treat other missing or emptied teams alike.
    first, second = team_crew(sim, a[0]), team_crew(sim, a[1])
    if not first or not second:
        return False
    x, y = team_center(first)
    tx, ty = team_center(second)
    return CMP[a[2]](math.hypot(x - tx, y - ty), a[3])


def team_has_fewer_than_x_units_with_kindof(sim, name, a):
    # (team, n, kind): fewer than n living members with the KindOf (bench 11-11 aiskirm:m 池兵: the AI pool's
    # CAN_ATTACK members 0 while the defense team holds the eight, 2 at s134). INFERRED: the dying are not
    # counted (as TEAM_COMPARE_NUM_MEMBERS here)
    sim.used.add('team kindof')
    crew, kind = team_crew(sim, a[0]), a[2][2] if isinstance(a[2], tuple) else a[2]
    return crew is not None and sum(1 for b in crew if kind in b.kinds) < int(a[1])


def current_platform(sim, name, a):
    # the game we run is the PC one
    return str(a[0]).upper() == 'PC'


def player_triggered_script_event(sim, name, a):
    # a human's order raises it (ATTACK_MOVE_ISSUED ...): the simulator takes none, so never (engine_conds pf; retail's
    # one use, s01, sits behind CURRENT_PLATFORM('360') in every clause, false on PC). A clicked one INFERRED
    return False


def team_has_units(sim, name, a):
    # retail batch 1 (round 207, benches/script/control/checks.py#engine_conds; d115_script_semantics.md where it says 码)
    # 码: any instance of the team's prototype with a living member that is no STRUCTURE / PROJECTILE /
    # IGNORE_FOR_VICTORY (a dying one is DESTROYED: not counted); no such team: false
    return any(not ({'STRUCTURE', 'PROJECTILE', 'IGNORE_FOR_VICTORY'} & set(b.kinds))
               for b in team_crew(sim, a[0], every=True) or ())


def team_inside_area_partially(sim, name, a):
    # retail batch 1 (round 207, benches/script/control/checks.py#engine_conds; d115_script_semantics.md where it says 码)
    # 码: no such team (common.team_crew): false. The members considered (living, not INERT / MOVE_ONLY; k a
    # bit of the AI module's set);
    # PARTIALLY = one of them inside, ENTIRELY = all and one at least. Bench 11-13 engine_conds team: a
    # Guardian passes k 0 only (状态&16 / &32 / &128, k 3 / 7 / 1, never on). D 119 (码 + the retail uses): k is
    # a Locomotor Surface's index (GROUND 0, WATER 1, CLIFF 2, AIR 3 ... DEEP_WATER 7), a member counted when
    # its locomotor goes on that surface -- a ship without GROUND never for k 0 (INFERRED until engine_conds
    # sight). The game reads each object's area record, updated when its whole-number position changes
    # (Generals): INFERRED the same as where it stands
    k = int(a[2])
    crew = [b for b in team_crew(sim, a[0]) or () if not ({'INERT', 'MOVE_ONLY'} & set(b.kinds))]
    if k != 0:
        sim.used.add('team area k')
    face = SURFACES[k] if 0 <= k < len(SURFACES) else None
    crew = [b for b in crew if face in sim.surfaces(b)]
    ins = [inside(sim.areas[a[1]], b.x, b.y) for b in crew]
    return any(ins) if name.endswith('PARTIALLY') else bool(ins) and all(ins)


def team_created(sim, name, a):
    # retail batch 1 (round 207, benches/script/control/checks.py#engine_conds; d115_script_semantics.md where it says 码)
    # bench 11-13 engine_conds team: one frame after a script made it (建队帧 1: Sim.reinforce, which makes the
    # team there too), a map team never (队形&32 off all along); which frame of the two INFERRED -- the one after
    f = next((v for k, v in sim.made_frame.items() if same_team(k, a[0])), None)
    return f is not None and sim.frame_now() == f + 1


def team_some_have_object_status(sim, name, a):
    # retail batch 1 (round 207, benches/script/control/checks.py#engine_conds; d115_script_semantics.md where it says 码)
    # INFERRED (Generals evaluateTeamHasObjectStatus): the living members' bit; ALL holds on an empty team, not
    # on none (common.team_crew)
    crew, st = team_crew(sim, a[0]), a[1][2] if isinstance(a[1], tuple) else a[1]
    has = [st in b.status for b in crew or ()]
    return crew is not None and (any(has) if name.startswith('TEAM_SOME') else all(has))


def team_attacked_by_player(sim, name, a):
    # retail batch 1 (round 207, benches/script/control/checks.py#engine_conds; d115_script_semantics.md where it says 码)
    # 码 (the player one): a living member's last damage recorded that player (its owner then, the attacker
    # gone or not); no such team (common.team_crew): false. The object type one INFERRED: the attacker's template
    crew = team_crew(sim, a[0]) or ()
    if name == 'TEAM_ATTACKED_BY_PLAYER':
        return any(b.last_by is not None and b.last_hit == a[1] for b in crew)
    want = sim.of_types(a[1])
    return any(b.last_by is not None and attacker(sim, b) is not None
               and attacker(sim, b).template.lower() in want for b in crew)


def team_is_attacked_and_cannot_retaliate_any(sim, name, a):
    # j04 'Japan02 - Counter Update' (round 321, work/re a321): 码 -- a living member with an AI, its AI idle, hit
    # in the last 5 s (round(speed x 15 x 5) frames) by an object that still stands, which it cannot hit with any
    # weapon (the possible-to-attack filter: able now, or after moving if it moves), or can but has neither in
    # range nor a way to it. j04's statues (no AI) never. INFERRED: an AI = a unit that moves or is armed; the
    # program's range and path tests as Sim.in_range / the ground's route
    now, g = sim.frame_now(), sim.ground
    for b in team_crew(sim, a[0]) or ():
        m, by = b.find(interfaces.Body) if b.modules else None, attacker(sim, b)
        if not (b.speed or b.weapons) or m is None or m.hit_frame is None or now > m.hit_frame + 5 * LIFE_FPS \
                or by is None or not by.alive or not simseq.idle(sim, b):
            continue
        ws = [w for w in b.weapons if sim.can_hit(w, by)] if 'NO_ATTACK' not in b.status else []
        way = b.speed and (b.surface == 'air' or g.route(g.walks(b), (b.x, b.y), (by.x, by.y)) is not None)
        if not ws or not (way or any(simrange.in_range(b, by, w) for w in ws)):
            return True
    return False


def mission_hot_spot_active(sim, name, a):
    # retail batch 2 (round 210, benches/script/control/checks.py#engine_conds sight; d115_script_semantics.md 4-6)
    # 码: the hot spot's on byte; a name the map lacks: false
    return sim.hotspots.get(str(a[0]), False)


def team_can_path_to_waypoint(sim, name, a):
    # retail batch 4 (round 238, benches/script/orders/checks.py#engine_sighted all)
    # (team, waypoint): every living member has a way to the waypoint itself -- engine_cast all (round 242,
    # bench 11-15 CampCastAll_mcp_1115_040813) 路 21 -> 5: two Guardians to land yes, to the trench's water
    # no (no snap to the bank), a lone Bullfrog to the water yes, a Guardian + a Bullfrog to the water no, an
    # emptied team no. INFERRED: all members (a leader-only check -- the Guardian -- reads the same here)
    crew, q = sim.members(a[0]), sim.point(a[1])
    g = sim.ground
    return bool(crew) and q is not None and all(
        b.surface == 'air' or (g.open(g.walks(b), *q) and g.route(g.walks(b), (b.x, b.y), q) is not None)
        for b in crew)


def team_outside_area_entirely(sim, name, a):
    # retail batch 6 (round 245, benches/script/orders/checks.py#engine_enter all)
    # (team, area, k): not (INSIDE_ENTIRELY or INSIDE_PARTIALLY), Generals evaluateTeamOutsideAreaEntirely --
    # 区外 11 / 30 / 15: a team never made (absent) reads outside, k 1 (a Guardian has no WATER) outside all
    # along, the emptied team outside everything
    return not (team_inside_area_partially(sim, 'TEAM_INSIDE_AREA_ENTIRELY', a)
                or team_inside_area_partially(sim, 'TEAM_INSIDE_AREA_PARTIALLY', a))


def team_crossed_area_partially(sim, name, a):
    # engine_enter:all measures entry, and :exit measures one ground member crossing out.
    # INFERRED: other surfaces and member filters follow team entry. Membership changes and
    # crossings while no script samples the condition are gaps.
    return sim.team_entered(a, exiting=name == 'TEAM_EXITED_AREA_PARTIALLY')


def team_owned_by_player(sim, name, a):
    # engine_scripts1:owner: the map team keeps its owner even after all members transfer out.
    # INFERRED: player masks and bare names use the shared script lookups. AI-only teams are a gap.
    return any(map_team_active(sim, a[1], player) for player in players_of(sim, a[0]))


CONDITIONS = {
    'FLAG': flag,
    'COUNTER': counter,
    'TEAM_DESTROYED': team_destroyed,
    'TEAM_COMPARE_NUM_MEMBERS': team_compare_num_members,
    'EVAL_TEAM_HEALTH': eval_team_health,
    'DISTANCE_BETWEEN_TEAM': distance_between_team,
    'TEAM_HAS_FEWER_THAN_X_UNITS_WITH_KINDOF': team_has_fewer_than_x_units_with_kindof,
    'CURRENT_PLATFORM': current_platform,
    'PLAYER_TRIGGERED_SCRIPT_EVENT': player_triggered_script_event,
    'TEAM_HAS_UNITS': team_has_units,
    'TEAM_OWNED_BY_PLAYER': team_owned_by_player,
    'TEAM_INSIDE_AREA_PARTIALLY': team_inside_area_partially,
    'TEAM_INSIDE_AREA_ENTIRELY': team_inside_area_partially,
    'TEAM_CREATED': team_created,
    'TEAM_SOME_HAVE_OBJECT_STATUS': team_some_have_object_status,
    'TEAM_ALL_HAS_OBJECT_STATUS': team_some_have_object_status,
    'TEAM_ATTACKED_BY_PLAYER': team_attacked_by_player,
    'TEAM_ATTACKED_BY_OBJECTTYPE': team_attacked_by_player,
    'TEAM_IS_ATTACKED_AND_CANNOT_RETALIATE_ANY': team_is_attacked_and_cannot_retaliate_any,
    'MISSION_HOT_SPOT_ACTIVE': mission_hot_spot_active,
    'TEAM_CAN_PATH_TO_WAYPOINT': team_can_path_to_waypoint,
    'TEAM_OUTSIDE_AREA_ENTIRELY': team_outside_area_entirely,
    'TEAM_ENTERED_AREA_PARTIALLY': team_crossed_area_partially,
    'TEAM_EXITED_AREA_PARTIALLY': team_crossed_area_partially,
}
