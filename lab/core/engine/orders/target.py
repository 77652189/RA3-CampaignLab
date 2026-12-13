"""AIUpdate's target rules (command family C1, ADR 0029): whom a shooter takes, no state of their own. The host lends
its queries as `q` (hostile, in_range, can_hit, side_sees, shot_blocked, reach_of, relation; unshot, ai) and keeps what follows a
pick: the fire queues, engaged, the WeaponSet's PER_TARGET lock (Sim.aim, first_shot); chases ask takes_by_itself."""
import math

import numpy as np

import engine.combat.range as simrange
import engine.data.units as simunits
from engine.kernel import interfaces
from engine.modules import weaponset


def takes_by_itself(a, t, q):
    """Whether `a` may take `t` with no order naming it (idle, on a plain move, attack-moving, going after: Generals
    AIUpdateInterface::getNextMoodTarget -> AI::findClosestEnemy): never an unshot template (`q.unshot`: the a4 ice
    nobody shoots, 2026-10-28), a NOT_AUTOACQUIRABLE one (INFERRED by its name; a script's NON_AUTOACQUIRABLE status
    each caller asks where it did: side_sees, asked before it in the chases, keeps its answer for the tick);
    a structure (PartitionFilterRejectBuildings) only when `a` is ATTACK_BUILDINGS or a computer's IMMOBILE one (A382
    engine_a1coil d: s1's idle tesla coil takes the player's plants, NOT_ + AUTO_ACQUIRABLE_BY_AI too; engine_invuln: the
    player's sentry gun leaves the enemy's bunker alone; other immobile shooters INFERRED), `t` a base defence (FS_BASE_DEFENSE)
    or `a`'s side is run by the skirmish AI (`q.ai`, woken: it keeps Generals' computer exception, INFERRED -- the
    bench's s1 had no AI; tests/test_simai), or `t` holds passengers (A485 engine_a1idle idl: idle Javelins and
    conscripts 150 off take an enemy-garrisoned warehouse at once, a garrison put NO_ATTACK too -- no "can it fire"
    test, unlike Generals; A432 mol order: the toggled conscript's Molotov burns it out).
    Bench 2026-11-08 engine_seal: the player's idle peacekeeper leaves the enemy's bunkers alone (erow), the enemy's
    (a computer player's) idle and attack-moving past leaves the player's bunker and plant alone (ebld / ebldam) --
    RA3 drops that exception. An order naming the target (`a.goal`) is not filtered here."""
    state = a.find(interfaces.AIUpdate) if getattr(a, 'modules', None) else None
    if getattr(state, 'script_sleep', False) or t.template in q.unshot:
        return False
    # engine_no_ai_attack: an idle computer Guardian skips the marked target;
    # a named order still hits it. The computer's other autonomous modes and
    # the human side's idle acquisition are INFERRED.
    if 'NO_ATTACK_FROM_AI' in t.status and a.owner != getattr(q, 'human', None):
        return False
    for d in (t.find(interfaces.Disguise) if getattr(t, 'modules', None) else ()):   # it passes for that player
        seen = d.seen_as()                                                           # (modules/disguise.py)
        if seen is not None and q.relation(a.owner, seen) != 'ENEMIES':
            return False
    post = 'IMMOBILE' in a.kinds and a.owner != getattr(q, 'human', None)     # a computer's coil (A382)
    if 'NOT_AUTOACQUIRABLE' in t.kinds and not ('AUTO_ACQUIRABLE_BY_AI' in t.kinds and (a.ai_acquire or post)):
        return False
    if 'STRUCTURE' in t.kinds and not a.ai_acquire:
        return ('ATTACK_BUILDINGS' in a.acquire or 'FS_BASE_DEFENSE' in t.kinds or post
                or a.owner in getattr(q, 'ai', ())
                or 'CONTAINER_OCCUPIED' in t.status)     # A566 engine_pkgar pko: at 30 % too (A564's line was
    return True                                             # the peacekeepers' off-map start)


def every_line(a):
    """Every line of a's slots, as picks fires them (A387 h_c: Tanya's pistol cannot hit a tank, her C4 line can)."""
    m = a.find(interfaces.WeaponSet) if getattr(a, 'modules', None) else None
    return [v for i, w in enumerate(a.weapons) for v in (m.lines(i) if m is not None else (w,))]


def picks(a, targets, aimable, tx, ty, q):
    """`a`'s target for each of its weapons where it stands, out of `targets` (tx, ty: their centres; aimable: their
    serials). None: no foe at all (the aim gives up at once); else (the foes' centre distances, their indexes in
    targets, [a target or None for each weapon], [the line each weapon's slot fires: the first of WeaponSet.lines
    that takes the target, A371]). A weapon takes the order's target when it is in range, can hit it,
    `a`'s side sees it and the line is clear; else, when `a` takes targets by itself now -- an attack-mover always,
    idle or on a plain move only with AutoAcquireEnemiesWhenIdle YES (Generals' calledDuringIdle: the idle state and
    the turret's scan) -- the nearest foe in range it may take (takes_by_itself), can hit, sees, the line clear;
    never while an attack order names a target in the fight the weapon can hit (out of reach or out of sight: the
    four tanks hold on the plant as guards hit them).
    Nearest by centre, ties (two foes made on one point) by list order: the default quicksort broke them by the
    array's length (a4 r121); the scan stops at the biggest foe's radius past the reach (R8). A structure's passenger
    orders by the gap from its seat (A571 H18a; at the centre before it has one) and reaches by the house's box
    (simrange.from_house, A487)."""
    g = a.goal
    done = getattr(a.aiupdate, 'hitting', None)
    finishing = isinstance(g, type(a)) and done is not None and done[0] == g.serial and q.frame_now() <= done[1]
    ks = [k for k, t in enumerate(targets) if t is not a and (q.hostile(a, t) or finishing and t is g)]
    if not ks:
        return None
    h = q.garrison.where.get(a.serial)
    h = h if h is not None and 'STRUCTURE' in h.kinds else None
    o = h or a                                      # a passenger picks from its house (A487 engine_a1pick pri)
    reaches = (lambda t, v, dd=None: q.in_range(a, t, v, dd)) if h is None else (
        lambda t, v, dd=None: simrange.from_house(h, a, t, q.reach_of(v)))
    idx = np.array(ks)
    d = np.hypot(tx[idx] - o.x, ty[idx] - o.y)
    seated = h is not None and (a.x, a.y) != (h.x, h.y)
    # A571 ③ H18a: a seated passenger takes the foe nearest its seat by the gap (a house by its box: A487 a1pick pri)
    # -- bench engine_pkseat s: two peacekeepers 250 off both hit at once, whichever nearer the house's centre;
    # the reach stays the house's. INFERRED: the gap, not the centre (pri's men never took the man outside)
    by = np.array([simrange.gap(a, targets[k], a.x, a.y) for k in ks]) if seated else d
    order, pad = np.argsort(by, kind='stable'), max(targets[k].radius for k in ks)
    if isinstance(g, type(a)) and not q.hostile(a, g) and not getattr(a.aiupdate, 'forced', False) and not finishing:
        g = None    # an unforced order's goal turned neutral: left (A461 bench a1old fall: P5 held 33 %, P1 98 %)
    # -- after the shot in hand and the ones in the air (A576, `hitting`: bench engine_pkvoid f, the Javelins' house
    # 33 -> 24 after its men are out at frame 126, one volley of six ~5; INFERRED: a weapon cycle plus the flight)
    m = a.find(interfaces.WeaponSet) if getattr(a, 'modules', None) else None
    keeps = h is not None and bool(getattr(a, 'modules', None))     # A571 ②: a passenger keeps its own pick (INFERRED)
    last, took = getattr(a.aiupdate, 'victim', None) if keeps else None, None
    out, fired = [], []
    faces = lambda i, t: m is None or m.faces(i, math.atan2(t.y - a.y, t.x - a.x) - a.angle)  # its turret's arc
    for i, w in enumerate(a.weapons):
        lines = m.lines(i) if m is not None else (w,)   # a slot fires the first of its lines that takes the target
        fired.append(w)
        v = next((v for v in lines if isinstance(g, type(a)) and g.alive and g.serial in aimable and reaches(g, v)
                  and q.can_hit(v, g) and (getattr(a.aiupdate, 'blind', False) or q.side_sees(a.owner, g)) and not q.shot_blocked(a, g, v)
                  and faces(i, g)), None)
        if v is not None:
            out.append(g)
            fired[-1] = v
            if not finishing:       # the shot in hand (FiringDuration, not the reload) and its flight; 15 frames a second
                a.aiupdate.hitting = (g.serial, q.frame_now() + math.ceil(15 * (simunits.weapon_table(q.own).get(
                    v.get('weapon_key'), {}).get('fire', 0) + math.hypot(g.x - a.x, g.y - a.y) / (
                    v.get('weapon_speed') or math.inf))))
            continue
        out.append(None)
        if a.mode != 'attack' and ('YES' not in a.acquire or 'NO_AUTO_ACQUIRE' in a.status) \
                or q.garrison.settling(a) or q.frame_now() - getattr(a.aiupdate, 'parked', -9) <= 1:
            continue    # A310 statusbits n; a passenger just in (A472b); area-ordered this frame (A494)
        if isinstance(g, type(a)) and g.alive and g.serial in aimable and any(q.can_hit(v, g) for v in lines) \
                and getattr(a.aiupdate, 'ordered', False):
            continue    # an attack order on a target it can hit: no other (bench aicrush1t ext 11-22, f230-346)
        reach = max(q.reach_of(v) for v in lines)
        kept = [j for j in order if targets[idx[j]] is last][:1]    # A571 ②: what it took last, while it still may
        for j in kept + list(order):
            if by[j] - o.radius * (1 + seated) - pad > reach and j not in kept:     # sorted: nobody nearer after this
                break
            t = targets[idx[j]]
            v = next((v for v in lines if not weaponset.power_only(v) and reaches(t, v, d[j])
                      and takes_by_itself(a, t, q) and 'NON_AUTOACQUIRABLE'
                      not in t.status and q.can_hit(v, t) and q.side_sees(a.owner, t) and not q.shot_blocked(a, t, v)
                      and faces(i, t)), None)
            if v is not None:
                out[-1], fired[-1], took = t, v, t
                break
    if keeps and last is not took:
        a.aiupdate.victim = took
    q.garrison.track(a, out, lambda: any(p is not None and q.shot_blocked(a, p, v) for p, v in zip(out, fired)))
    return d, idx, out, fired
