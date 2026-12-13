"""战斗 (a_sim_split_plan cluster 6): who can hit whom, aiming and shots, ranges, the auto-kill, attachments."""
import math

import numpy as np

import engine.combat.range as simrange
import engine.data.units as simunits
import engine.objects.body as simbody
from engine.combat import attach as simattach, contained as simcontained, host as simdamage, grapple as simgrapple
from engine.combat.damage import arc_victims, scalar as damage_scalar
from engine.kernel import interfaces as kernel_interfaces
from engine.kernel import module as kernel_module, world as kernel_world
from engine.modules import weaponset as kernel_weaponset
from engine.orders import target as simtarget
from engine.world.handle import DT, GAP_UPGRADE, GAP_WEAPON, inside

ATTACK_SLACK = 10.0             # R3: an attacker stops this far inside its range of the target (a guess; the bench
#                                 says 0-1.5 -- grid spots on the edge -- but the fight readings were matched on 10: kept)
REACH = 300.0                  # 自动打掉: an enemy this close to something of the player's is being fought


def _local(s, x, y):
    """A point in a bar's own frame (u along its length, v across)."""
    cx, cy, a = s[0], s[1], s[2]
    dx, dy = x - cx, y - cy
    return dx * math.cos(a) + dy * math.sin(a), -dx * math.sin(a) + dy * math.cos(a)


def _in_shape(s, x, y):
    """Whether a point is within a `Sim.blocks` footprint: (x, y, r) a round, (x, y, angle, length, thick) a bar."""
    if len(s) == 3:
        return (x - s[0]) ** 2 + (y - s[1]) ** 2 <= s[2] ** 2
    u, v = _local(s, x, y)
    return abs(u) <= s[3] / 2 and abs(v) <= s[4] / 2


def _line_hits(s, x0, y0, x1, y1):
    """Whether the segment (x0, y0)-(x1, y1) crosses a `Sim.blocks` footprint."""
    if len(s) == 3:
        cx, cy, r = s
        dx, dy = x1 - x0, y1 - y0
        n = dx * dx + dy * dy
        k = 0.0 if n == 0 else min(max(((cx - x0) * dx + (cy - y0) * dy) / n, 0.0), 1.0)
        return (x0 + k * dx - cx) ** 2 + (y0 + k * dy - cy) ** 2 <= r * r
    (u0, v0), (u1, v1) = _local(s, x0, y0), _local(s, x1, y1)
    lo, hi = 0.0, 1.0                                   # Liang-Barsky clip against |u| <= L/2, |v| <= T/2
    for p0, p1, h in ((u0, u1, s[3] / 2), (v0, v1, s[4] / 2)):
        d = p1 - p0
        if d == 0:
            if abs(p0) > h:
                return False
            continue
        ta, tb = (-h - p0) / d, (h - p0) / d
        lo, hi = max(lo, min(ta, tb)), min(hi, max(ta, tb))
        if lo > hi:
            return False
    return True


class FightPart:
    def reach(self, b, target):
        """R3: how near (centre to centre) an attacker goes to its target: the longest range of its weapons that can
        hit it, plus both bounding radii (R8, `in_range`), less ATTACK_SLACK (0: it has none -- it goes to the target
        itself)."""
        r = [self.reach_of(w) for w in b.weapons if self.can_hit(w, target)]
        return max(simrange.centre_reach(b, target, max(r)) - ATTACK_SLACK, 1.0) if r else 0.0

    def can_hit(self, w, t):
        """A weapon's anti mask against a target (simrange.takes). A weapon that does nothing to the target's armour
        (its damage type at 0 %: Tanya's pistol, SNIPER, at every faction building) cannot take it at all, ordered or
        not (Generals WeaponSet::getAbleToUseWeaponAgainstTarget: estimateWeaponDamage 0 -> ATTACKRESULT_INVALID_SHOT;
        the a6 Tanya who stood firing at a building, 2026-11-08)."""
        if w['type'] == 'HEALING' or simunits.percent(t.armor, w['type']) <= 0:     # a repair gun: host.mend
            return False
        return simrange.takes(w, t)

    def shot_blocked(self, a, t, w):
        """Line of fire (docs/engine/pathing.md 7c; bench 2026-11-08 engine_seal idle / row / cut): a weapon with
        ATTACK_NEEDS_LINE_OF_SIGHT in its Flags (simunits `los`: the peacekeeper's shotgun, tank cannons, the IFV's
        missiles; not the Athena's lob) does not shoot through a structure's footprint, whoever owns it; terrain in
        between does not stop it. E277: ST_SOVIETFENCE01 and CC_WOODFENCE01 let fire through. Ignore footprints
        of the shooter, target or a structure they stand inside. Here the footprints are `blocks`'s
        shapes and the line is tested against them exactly (INFERRED: the cell walk, not read in RA3's program).
        A target in the air is never blocked (bench 2026-11-08 engine_seal aa / aaopen: an IFV's missiles at a
        Twinblade over the player's row the same as with no row)."""
        if not w.get('los') or t.surface == 'air':
            return False
        return self.line_blocked(a.x, a.y, t, (h := self.garrison.where.get(a.serial)) or a, inside=h is None)  # seat

    def line_blocked(self, x, y, t, a=None, inside=True):
        """A structure's footprint on the line from (x, y) to t (shot_blocked's; inside: skip one it starts in)."""
        if getattr(self, '_fire_obstacles', None) is None:
            self._fire_obstacles = [(b, s) for b in self.living() for s in (self.blocks(b),) if s]
        for b, s in self._fire_obstacles:
            if b is a or b is t or b.template.lower() in ('st_sovietfence01', 'cc_woodfence01') or \
                    (inside and _in_shape(s, x, y)) or _in_shape(s, t.x, t.y):
                continue
            if _line_hits(s, x, y, t.x, t.y):
                return True
        return False

    def fire_spot(self, a, t):
        """Where an attacker told to attack t goes when every weapon of its that can hit t has its line blocked (bench
        2026-11-08 engine_seal attack: a peacekeeper ordered onto an MCV behind the player's row walks round the
        row's north end and fires from there, s10; the row's far side never reached). Generals AIAttackState asks
        Pathfinder::findAttackPath for a cell in range with a clear view. Here: points on rings round t inside its
        longest such weapon's reach, the line clear and a way there, the shortest way taken (INFERRED: rings, 10
        degree steps; a tie goes north). None: no such point."""
        ws = [w for w in a.weapons if self.can_hit(w, t) and w.get('los')]
        if not ws or t.surface == 'air':
            return None
        far = max(self.reach_of(w) for w in ws) + a.radius + t.radius - 1.0
        cands = []
        for f in (1.0, 0.8, 0.6, 0.4):
            r = max(far * f, t.radius + a.radius + 1.0)
            for k in range(36):
                x, y = t.x + r * math.cos(math.radians(10 * k)), t.y + r * math.sin(math.radians(10 * k))
                if not self.line_blocked(x, y, t, a) and \
                        not any(b is not t and _in_shape(sh, x, y) for b, sh in self._fire_obstacles):
                    cands.append((math.hypot(x - a.x, y - a.y), -y, x, y))
        best, ground = None, self.ground
        for _, _, x, y in sorted(cands)[:12]:
            way = ground.route(ground.walks(a), (a.x, a.y), (x, y))
            if way is None:
                continue
            n = sum(math.hypot(q[0] - p[0], q[1] - p[1]) for p, q in zip([(a.x, a.y)] + way[:-1], way))
            if best is None or (round(n / 10.0), -y) < best[0]:
                best = ((round(n / 10.0), -y), (x, y))
        return best and best[1]

    def fight_field(self):
        """(live, armed, targets) for this moment's fight: who is in it, who can fire, who can be shot."""
        live = [b for b in self.living() if not b.scenery and self.on_map(b)]     # off the border: out of the fight
        flying = self.__dict__.get('impact_flights', {})
        # a knocked body fires its kept order lying (landing hold: feet only), not in the air (Physics P4, bench 11-11
        # engine_knock_probe fire: first hit ~300-316, the landing 300; bench 11-11 engine_knock_water farfire: ~20 up
        # and in 2-D reach for frames ~182..196, no fire in the air)
        armed = [b for b in live if b.weapons and 'NO_ATTACK' not in b.status    # NO_ATTACK: holds its fire
                 and b.serial not in flying
                 and not getattr(b, 'ground_fire', None)     # NAMED_FORCE_ATTACK_WAYPOINT: busy at the ground
                 and not self.emp_disabled(b) and not self.unpowered(b)
                 and not self.infiltrators.attack_blocked(b)
                 and not (b.hold_fire and (b.hold_paused or not isinstance(b.goal, kernel_module.Thing)))]
        cloaked = self.cloaked(live)
        targets = [b for b in live if 'UNATTACKABLE' not in b.status and b.serial not in cloaked]
        return live, armed, targets

    def aim(self, a, targets, aimable, tx, ty):
        """`a`'s pick for each of its weapons where it stands (fight): the aimed fire into self.firing / volleys /
        chilling, engaged when it is attack-moving. None: no foe at all; else (fired, the foes' centre distances,
        their indexes in targets). The picks are engine.orders.target's."""
        got = simtarget.picks(a, targets, aimable, tx, ty, self)
        if got is None:
            return None
        fired = False
        for w, pick in zip(got[3], got[2]):         # the line each slot fires at its pick; CanFireWhileMoving false
            if pick is None or w.get('still') and a.path and a.mode != 'attack':     # walking: none (gri400)
                continue
            if a.vision and w['range'] > a.vision:
                a.fired_at = self.t                 # a bombarder firing shows itself
            for effect in w.get('unmodeled_effects', []):
                self.gap(GAP_WEAPON, effect, '武器第1轮尚未解释此效果的筛选、几何或时序')
            if not self.shot_clock and (w.get('hit_modifiers') or w.get('line') or w.get('strip_max_health') or w.get('emp_seconds')
                                       or w.get('sweep') or w.get('ring') or w.get('contained') and not w['dmg'] or w.get('dot') or w.get('attach') or w.get('lift') or w.get('meta_impacts')):
                self.gap(GAP_WEAPON, 'weapon effects', '逐发武器效果仅在离散命中时钟中模拟')
            if w.get('grapple') and not self.shot_clock:    # no hit events: the aim hooks (review 1125 G)
                simgrapple.hook(a, pick, w['grapple'])
            self.first_shot(a, w, pick)
            if w['dps'] or w.get('suppression') or w.get('special_powers') or w.get('drones') or (self.shot_clock and (w.get('sdps') or w.get('dot') or w.get('attach') or w.get('lift') or w.get('grapple') or w.get('meta_impacts'))):
                if 'sched' in w and (self.shot_clock or w.get('special_powers') or w.get('pounce') or w.get('drones')):
                    self.volleys.append((pick, w, a))
                else:
                    # Continuous DPS has no hits: each tick leaves its shots' pressure as one field a nugget, the value
                    # scaled by DT / cycle (A573: Javelins on conscripts 3.75 a hit, ARMOR 75 % suppressed, at the bench)
                    now, k = self.frame_now(), DT / w['cycle']
                    self.suppression_fields += [(now + simunits._frames(s), v * k, pick.x, pick.y, r)
                                                for r, v, s in w.get('suppression', ())]
                    self.firing += [(v, w['dps'] * a.dealt * (1.0 if w['type'] == 'UNRESISTABLE' else simunits.percent(
                        v.armor, w['type']) / 100.0 * v.taken) * simdamage.flank_of(v, a) * simdamage.taper_of(w, v, a)
                        * damage_scalar(w.get('scalars', ()), v), a)     # DamageScalarDetails (A599)
                        for v in [pick] + arc_victims(w, a, pick, [c for c in targets if 'arc' in w and
                                                                   self.hostile(a, c) and self.can_hit(w, c)])] + \
                        simcontained.coarse(self.garrison.held(pick), w, a, simdamage.armor_scalar)    # passengers (A459)
            if w.get('sdps') and not self.shot_clock:
                self.chilling.append((pick, w['sdps'] * a.dealt, a))
            fired = True
            a.aiupdate.engage()
        return fired, got[0], got[1]

    def first_shot(self, a, w, pick):
        """A PreAttackType PER_TARGET weapon waits its PreAttackDelay (whole frames, simunits._frames) before its first
        shot at a new target, not before every shot (simunits._pre_per_clip keeps it out of the cycle; Generals
        Weapon::getPreAttackDelay). Bench 2026-11-07 `cnv_check a4 smash`: the King Oni's beam (PER_TARGET 0.75 s,
        a 175 shot every 1.8 s, 11.7 % of the wall) took it 100 -> 76 -> 53 -> 41 -> 18 -> 6 at s67 / 70 / 73 / 76 /
        79 / 82: its first shot falls in s67.0-67.6, more than the delay after it had the wall in range (A round 233).
        INFERRED: the gate is per shooter and target (deal), a shooter's other weapons on that target wait with it.
        The last target and the gate are the shooter's WeaponSet's (step W3: WeaponSet.lock_on)."""
        wt = simunits.weapon_table(self.own).get(w.get('weapon_key'), {})
        if wt.get('pretype') != 'PER_TARGET' or not wt.get('pre'):
            return
        m = kernel_weaponset.of(self.world, a, self.clock.frame)
        held = m.pre_lock(w.get('weapon_key'))
        if held is None or held[0] is not pick:
            m.lock_on(w.get('weapon_key'), pick, self.t + simunits._frames(wt['pre']) / simunits.FPS)

    def range_targets(self, b):
        """For move: the foes an attack-mover on its way would stop for, [(foe, the centre distance it fires
        from)], out of reach where it stands (the tick's fight found nothing for it); None when it does not stop
        for any (not attack-moving, not in the tick's fight). Bench 2026-11-10 engine_wayatk team (A
        round 230): the tanks get in range mid-tick; held for the next tick's fight they hit a tick late (s7, the
        bench s4: LAG 2). Generals AIAttackMoveToState looks for a target every frame its attack machine is idle.
        The same picks as aim's (the order's target, or one it takes by itself); INFERRED: the foe stands still for
        the tick, the line of fire is taken where it would stop."""
        if (not self.combat or b.mode != 'attack' or b.engaged or b.speed <= 0
                or not any(a is b for a in self._field[1])):
            return None
        out = []
        for t in self._field[2]:
            if t is b or not t.alive or not self.hostile(b, t) or not self.side_sees(b.owner, t) or \
                    (b.goal is not t and (not simtarget.takes_by_itself(b, t, self)       # the order's, or one
                                          or 'NON_AUTOACQUIRABLE' in t.status)):          # it takes by itself
                continue
            for w in b.weapons:
                if self.can_hit(w, t) and not self.in_range(b, t, w):
                    out.append((t, w, simrange.centre_reach(b, t, self.reach_of(w))))   # a box: along b's line
        return out

    def range_entry(self, b, reach, tx, ty, length):
        """How far b goes toward (tx, ty), at most `length`, before a foe of range_targets is in range and its line
        of fire is clear from there; None: none on this stretch. It stops a hair inside (fight's in_range holds)."""
        dx, dy = (tx - b.x) / math.hypot(tx - b.x, ty - b.y), (ty - b.y) / math.hypot(tx - b.x, ty - b.y)
        hits = []
        for t, w, r in reach:
            r -= 1e-6
            fx, fy = b.x - t.x, b.y - t.y
            half = fx * dx + fy * dy                    # |f + s u| = r: s^2 + 2 half s + (|f|^2 - r^2) = 0
            c = fx * fx + fy * fy - r * r
            disc = half * half - c
            if c <= 0 or disc < 0:
                continue
            s = -half - math.sqrt(disc)
            if 0 <= s <= length:
                hits.append((s, t, w))
        x, y = b.x, b.y
        try:
            for s, t, w in sorted(hits, key=lambda h: h[0]):
                b.x, b.y = x + dx * s, y + dy * s
                if not self.shot_blocked(b, t, w):
                    return s
        finally:
            b.x, b.y = x, y
        return None

    def aim_due(self):
        """The attack-movers move stopped in range mid-tick aim from their frame (aim), not the next tick's."""
        for key, (at, b) in list(self.mid_aims.items()):
            if self.t < at - 1e-9:
                continue
            del self.mid_aims[key]
            if not b.alive or b.engaged or any(a is b for _, _, a in self.firing + self.volleys):
                continue                        # already firing this tick (a plain mover fires on its way)
            targets = [t for t in self._field[2] if t.alive]
            if not targets:
                continue
            self.aim(b, targets, {t.serial for t in targets},
                     np.array([t.x for t in targets]), np.array([t.y for t in targets]))
            if self.firing or self.volleys:
                self.used.add('combat')

    @property
    def incoming(self):
        """{target.serial: [(source, weapon key, damage, hit frame, expiry frame)]}: simdamage.Damage's notifications."""
        return self._harm().incoming

    @property
    def projectile_hits(self):
        """[(frame, target, damage, attacker, weapon, centre)]: simdamage.Damage's projectile arrivals to come."""
        return self._harm().projectile_hits

    def toggles_of(self, b):
        """The rules of b's template's toggle modules (engine/modules/toggle.py, step M5), in their blocks' order --
        the data its modules get (World.data_of), kept: Sim.add reads the first states before the modules are made.
        A Sim built without __init__ reads them through a world of its own."""
        cache = self.__dict__.setdefault('_toggles', {})
        if b.template not in cache:
            world = self.__dict__.get('world') or kernel_world.World(
                lambda t, tag: simunits.module_blocks(t, tag, self.own))
            cache[b.template] = [d.rules() for d in world.data_of(b.template, 'ToggleStatusSpecialAbilityUpdate')]
        return cache[b.template]

    def attachment_tick(self):
        """engine_attach a: teleport the child and keep it with its moving parent.

        Script-killed simple parents leave the child alive (engine_attach_parent a); the retail Terror Drone dies
        with its parent (engine_attachterror a). Single-end removal clears link status on the survivor (engine_attach
        child/parent delete probes). Other status combinations, detach/leech/repair and other lethal causes are gaps.
        """
        if not self.attachments and not self._attachment_marked:
            return
        bits = {}
        for key, (child, parent, rule) in list(self.attachments.items()):
            if rule.get('ocl_source'):
                simattach.follow_source(self.world, self.attachments, key, child, parent)
                continue
            if simattach.ends_gone(self.world, child, parent, rule):
                del self.attachments[key]
                simattach.cancel_interrupted_c4(child, parent, rule)
                if (rule.get('die_with_parent') and child.alive and not parent.alive and not parent.deleted
                        and parent.last_by != child.name):  # engine_attachterror a: NAMED_KILL (cause INFERRED)
                    self.world.kill(child, '附着的父对象被别人杀死')
                measured_delete = (rule['child'] == {'ATTACHED', 'ENCLOSED', 'UNATTACKABLE'}
                                   and rule['parent'] == {'VEHICLE_ATTACHED'}
                                   and ((child.deleted and parent.alive)
                                        or (parent.deleted and child.alive)))
                if (parent.deleted or child.deleted) and not measured_delete:
                    self.gap(GAP_WEAPON, 'AttachNugget', '仅ENCLOSED/UNATTACKABLE简单模块单端直接删除后的存活另一端状态已量；其他删除清理INFERRED')
                continue
            child.x, child.y, child.path = parent.x, parent.y, []
            bits.setdefault(child.serial, (child, set()))[1].update(rule['child'])
            bits.setdefault(parent.serial, (parent, set()))[1].update(rule['parent'])
        for key, b in {**self._attachment_marked, **{k: v[0] for k, v in bits.items()}}.items():
            want = bits[key][1] if key in bits else set()
            if self.bodies.get(b.name) is b and b.attachment_status != want:
                b.attachment_status = want
                self.world.modify(b)
        self._attachment_marked = {k: v[0] for k, v in bits.items()}

    def shots_due(self, b, w, dt, target=None):
        """Clip-clock shots in [self.t, self.t + dt). After an aim gap a spent cycle restarts with preattack.
        A cycle still running keeps its clock (WeaponSet.clip_clock; bench: coil kills one tank per ~125 frames)."""
        t0, t1 = self.t, self.t + dt
        eps = 1e-6
        m = kernel_weaponset.of(self.world, b, self.clock.frame)
        # Keep clocks across range-scaled copies, by template key (or slot for a keyless weapon).
        key = w.get('weapon_key') or next((k for k, x in enumerate(b.weapons) if x is w), -1)
        c = m.clip_clock(key)
        first_load = None
        if c is None and w.get('weapon_key') and (weapon := simunits.weapon_table(self.own).get(key)):
            first_load = m.first_clip_ready(weapon, target, self.clock.frame, t0)
            if first_load is not None and self.clock.frame < first_load:
                return 0
        cycle = w['cycle']
        if b.level_rate != 1.0:
            if (w.get('weapon_key') == 'AlliedAntiVehicleVehicleTech3PrismCannon_Veteran'
                    and w['sched'] == [0.0] and abs(cycle * 15 - 25) < eps):
                # engine_levelrate a measures the effective cycle only. The
                # 25 -> 20 frames does not identify which sub-timer scales or
                # how it rounds. Pre-delays, other clips and mid-cycle changes
                # are unmeasured; do not extrapolate a general rounding rule.
                cycle = 20 / 15
            else:
                self.gap(GAP_UPGRADE, 'LevelUpUpgrade/rate-clock', '该武器的等级射速计时未对拍')
        if c is None or (t0 - c[1] > dt * 1.5 and c[0] + cycle <= t0 + eps):
            c = m.start_clip(key, w, t0, c, cycle, simbody.aim_pitch(self.ground.z, self.own, b, target),
                             just_loaded=self.clock.frame == first_load)
        else:
            c[1] = t0
            while c[0] + cycle <= t0 + eps:             # chained: the next cycle starts where this one ends
                c[0] += cycle
        m.set_clip_clock(key, c)
        n = 0
        while True:
            for at in w['sched']:
                when = c[0] + at
                if t0 - eps <= when < t1 - eps:
                    n += 1
            if c[0] + cycle < t1 - eps:                 # the window reaches into the next cycle
                c[0] += cycle
                continue
            break
        return n

    def cold_of(self, b):
        """(b's SecondaryDamageTracker rules, engine/modules/freeze.py -- None: none; simunits.frozen_armor, a template)."""
        m = b.find(kernel_interfaces.Freeze) if b.modules else None
        if b.template not in self.__dict__.setdefault('_cold', {}):
            self._cold[b.template] = simunits.frozen_armor(b.template, self.own)
        return (m and m.rules()), self._cold[b.template]

    def emp_disabled(self, b):
        """EMP pauses movement and new fire (engine_emp phase / engine_empfire a).

        Recheck at each damage frame too: fight's cached aim may predate the hit.
        Already launched projectiles and DOTs keep their own delivery events.
        """
        return (self.frame_now() < self.__dict__.get('emp_until', {}).get(b.serial, 0)
                or b.serial in self.__dict__.get('script_disabled', {}))

    def mark_first_death(self, t, by):
        """The fight's first death (first_death: run time, body, killer), kept once."""
        if self.first_death is None:
            self.first_death = (self.t, t, by)

    def auto_kill_due(self):
        """A check's '自动打掉' (auto_kill s): an enemy unit within REACH of the player's things that long dies.
        After each coarse move (simloop cell auto_kill)."""
        if self.auto_kill is None:
            return
        mine = [b for b in self.living() if b.owner == self.human]
        for b in self.living():
            if not self.enemy(self.human, b.owner) or b.scenery or b.speed <= 0 or 'UNATTACKABLE' in b.status:
                continue
            close = any(math.hypot(b.x - o.x, b.y - o.y) <= REACH for o in mine)
            b.close_since = (b.close_since if b.close_since is not None else self.t) if close else None
            if close and self.t - b.close_since >= self.auto_kill:
                b.set_last_damage(self.human, None)
                self.world.kill(b, f'自动打掉：在玩家 {REACH:g} 以内 {self.auto_kill:g} 秒')
