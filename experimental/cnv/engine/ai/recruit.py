"""The skirmish AI's recruit view (B 12-07, work/re/sim_split/center_split_plan.md 二 step 8): the AI's movers as
teams.py wants them (Unit), the fight rates the blocks take (dps, fighters), the expected efficiency, and the
units / defenses / army / team point the model asks of the world."""
import math

import engine.data.units as simunits
import engine.combat.range as simrange
from engine.ai.consts import reaches


class Unit:
    """One of the AI's movers as teams.py wants it: template, kindof, surface, pos, team (TeamMaker writes it).
    One object a body for the whole run (teams test membership by identity)."""

    def __init__(self, body, observe=None, hunted=None):
        self.body, self.observe = body, observe     # the observation port, for in_combat's firing / volleys
        self.hunted = hunted                        # serial -> the AI's recorded unit target (Brain.hunt_target)
        self.template = body.template
        self.kindof = set(body.kinds)
        self.surface = 'AIR' if 'AIRCRAFT' in body.kinds else 'AMPHIBIOUS' if 'AMPHIBIOUS' in body.kinds else \
            'WATER' if 'SHIP' in body.kinds else 'LAND'
        self.team = None

    @property
    def pos(self):
        return (self.body.x, self.body.y)

    @pos.setter
    def pos(self, p):                   # a block that "walks" a unit itself: the simulator moves it, not this
        pass

    @property
    def slot_ok(self):                  # a CreateUnits slot never takes a HARVESTER the AI did not make (Brain.units)
        return 'HARVESTER' not in self.kindof or self.body.name.startswith('#made')

    @property
    def facing(self):                   # radians; the aesthetics form-up faces the lead member's heading
        return getattr(self.body, 'angle', None)

    @property
    def radius(self):                   # the bounding radius: the form-up's cell (tactics._form)
        return getattr(self.body, 'radius', None)

    @property
    def moving(self):                   # still on a path, or turning to the facing it was sent with (locomotion.turn; the
        b = self.body                   # form-up waits for every member to stop: bench airev1t, A round 227)
        return bool(b.alive and (getattr(b, 'path', None) or getattr(b, 'face', None) is not None))

    @property
    def in_combat(self):
        """What TeamTemplate.AllowRecruitUnitsInCombat false keeps out (teams.recruit, work/re b220): the unit's own
        attack target, alive, that one of its weapons can hit and reaches (simrange.in_range) at the recruiting
        frame. Its own target: the order's (body.goal) or the one it went after by itself (body.chase); else the one
        it aimed at this tick (firing / volleys: the simulator keeps no auto-acquired target between ticks,
        INFERRED); else the AI's recorded target for it (the hunt state's). A dead target is no target (the K2 cut:
        a stale fire entry on a dead foe kept the Hammers out past the swap); firing, reloading or a pre-attack wait
        decide nothing (bench k2gate0 / k2gate1: a Guardian 60 s in pre-attack at a live foe in range is refused
        with the switch off, taken with it on). The range edge, weapon switching and the team fallback are not
        benched (work/re/misc/k2_recruit_gate_1119.md)."""
        b, observe = self.body, self.observe
        if observe is None or not b.alive:
            return False
        t = next((g for g in (getattr(b, 'goal', None), getattr(b, 'chase', None)) if getattr(g, 'alive', False)),
                 None)
        if t is None:
            t = next((pick for pick, _, a in observe.firing() + observe.volleys() if a is b and pick.alive), None)
        if t is None and self.hunted is not None:
            t = self.hunted(b.serial)
            t = t if getattr(t, 'alive', False) else None
        return t is not None and reaches(observe, b, t)

    def __repr__(self):
        return f'Unit({self.template} {self.body.name})'


class Recruit:
    """Brain's part (a mixin, methods as they were in core.py): what the AI recruits from."""
    # ---- the blocks' outlets
    def dps(self, guns, t):
        """fight's rate of guns on body t: each weapon that can hit it, each damage part its own armour percent
        (simunits ai_parts: the AI sums a weapon's nuggets and its warhead's, l4_efficiency.md 3, read); a weapon
        without parts as fight does."""
        return sum(sum(d * simunits.percent(t.armor, ty) / 100.0 for d, ty in w['ai_parts'])
                   if w.get('ai_parts') else w['dps'] * simunits.percent(t.armor, w['type']) / 100.0
                   for w in guns if self.observe.can_hit(w, t))

    def fighters(self, bodies, template=False):
        """Bodies as tactics.Fighter (fight's rule: rate by Sim.can_hit and the armour, vision = VisionRange).
        template: the rate counts the weapons the AI's template-against-template rate takes (simunits.template_weapons:
        one per slot, none that needs an upgrade or an ObjectStatus; engine line B round 227, read), not the ones
        the body holds -- the expected efficiency's."""
        tc, world, observe = self.host.mod['tactics'], self.world, self.observe
        memo = self.__dict__.setdefault('_template_guns', {})

        def guns_of(b):
            if not template:
                return b.weapons
            if b.template not in memo:
                memo[b.template] = simunits.template_weapons(b.template, world.own)
            return b.weapons if memo[b.template] is None else memo[b.template]

        def rate_of(b):
            guns = guns_of(b)

            return lambda o: self.dps(guns, o.body)

        def fighter(b, i):
            # reach = the engine's longest-range read: the weapon's AttackRange less 5 (sim.Sim.reach_of), no radii
            # (work/re/d/d131_triggers.md 1, read; its height and range-bonus terms not modelled); a member with no weapon 0
            f = tc.Fighter(i, (b.x, b.y), b.hp, b.max_hp, b.speed,
                           max((simrange.reach_of(w) for w in b.weapons if w.get('range')), default=0.0),
                           b.sight or b.vision,
                           'STRUCTURE' in b.kinds, rate_of(b))
            f.body = b
            f.template, f.kinds, f.status = b.template, frozenset(b.kinds), frozenset(b.status)
            f.radius = b.radius                     # the search circle reaches its edge (work/re d149, bench airett)
            f.can_fire = lambda other: any(observe.can_hit(w, other.body) and simrange.in_range(b, other.body, w)
                                           for w in b.weapons)
            return f
        return [fighter(b, self.tid(b)) for b in bodies]

    # ---- what the AI asks of the world
    def expected(self, ai, frame, templates):
        """AIPlayer.expected: {template: tactics.expected_efficiency} (work/re/l/l4_efficiency.md). Mine =
        the AI's living units (category 0xd: INFERRED every non-structure, harvesters too); foes = every enemy
        player's units, weight UnitBuilderEnemyNearbyMultiplier within UnitBuilderEnemyNearbyDistance of the AI's
        home (the engine's "in my base area" test NOT READ, work/re/l/l4_efficiency.md -- INFERRED), else 1; defences = their armed
        structures (category 0x2e: INFERRED); the candidate = a Body of the template never placed. Every enemy, seen
        or not (no vision test read). UnitModifier from the unit builder's rules (work/re/l/l4_unitbuilder.md)."""
        if not self.view.enemies:                   # no enemy player: 0 (read, l4_efficiency.md 1)
            return dict.fromkeys(templates, 0.0)
        tc, pl = self.host.mod['tactics'], self.host.mod['player']
        p = pl.efficiency_params(ai.personality)
        near, mult = p['UnitBuilderEnemyNearbyDistance'], p['UnitBuilderEnemyNearbyMultiplier']
        live = [b for b in self.living() if not b.scenery]
        hx, hy = self.home
        mine = self.fighters([b for b in live if b.owner == self.player and 'STRUCTURE' not in b.kinds], True)
        foe_units = [b for b in live if b.owner in self.view.enemies and 'STRUCTURE' not in b.kinds]
        foes = [(f, mult if math.hypot(b.x - hx, b.y - hy) < near else 1.0)
                for f, b in zip(self.fighters(foe_units, True), foe_units)]
        defences = self.fighters([b for b in live if b.owner in self.view.enemies and 'STRUCTURE' in b.kinds
                                  and b.weapons], True)
        ub = getattr(ai, 'unit_builder', None)
        mods = ub.rules.get('modifiers', {}) if ub else {}
        out = {}
        for t in templates:
            if t not in self._protos:
                self._protos[t] = self._proto(t)
            cand = self.fighters([self._protos[t]], True)[0]
            cost, secs = simunits.production(t, self.world.own)
            off, dfn = mods.get(t, (1.0, 1.0))
            out[t] = tc.expected_efficiency(cand, mine, foes, defences, p, cost, secs, off, dfn)
        return out

    def _proto(self, template):
        """A Body of the template that is not in the world (Sim.add, then taken out again)."""
        return self.systems.proto(template, self.player)

    def units(self, ai, frame):
        out = []
        for b in self.living():
            if b.owner != self.player or 'STRUCTURE' in b.kinds or b.speed <= 0:
                continue
            # IGNORES_SELECT_ALL units are offered too: only a CreateUnits slot naming the template takes them
            # (teams.recruit; retail aiskirm_m team log, A round 191)
            # a HARVESTER the AI's own production did not make (no factory '#made' body): a CreateUnits slot never
            # takes it (Unit.slot_ok) -- bench aiexpb* (D156) the opener's AlliedMiner is taken by SimpleExpansion's
            # slot at f465, a placed miner (aiexpse, D154) and a refinery's free miner (aiexph*, D155) never are;
            # the general path takes it once it is on the player's default team (b.team '', handed over by
            # UNIT_AI_TRANSFER_ALL): retail HarvesterController (IncludeKindOf HARVESTER, AlwaysRecruit) holds the
            # engine_inform_ai miners and its micro arms their toggle (work/re/b/b1125_miner_selfdef.md). A map
            # team's never (that team refuses the general path). INFERRED what the slot path checks
            if 'HARVESTER' in b.kinds and not b.name.startswith('#made') and b.team:
                continue
            if self.observe.boarding(b) or self.host.pullback.busy(b):
                continue
            # by serial, not name (review 11-19 q P2 #1: a unit made again under a dead one's name got the dead
            # one's wrapper, and the orders the AI gave it went to the dead body). The dead ones' stay: a model team
            # may still hold their Unit, and the snapshot builds its `$unit` table from here
            if b.serial not in self.wrappers:
                self.wrappers[b.serial] = Unit(b, self.observe, self.hunt_target)
            out.append(self.wrappers[b.serial])
        return out

    def defenses(self, ai, frame):
        """The AI's own base defences (KindOf FS_BASE_DEFENSE structures), an IsBaseDefenseTeam team's candidates
        (teams.TeamMaker.defenses). INFERRED: the set's garrisons not offered; its order = the bodies' order."""
        out = []
        for b in self.living():
            if b.owner == self.player and 'FS_BASE_DEFENSE' in b.kinds and 'STRUCTURE' in b.kinds:
                if b.serial not in self.wrappers:
                    self.wrappers[b.serial] = Unit(b, self.observe, self.hunt_target)
                out.append(self.wrappers[b.serial])
        return out

    def owned(self, ai, frame):
        """{template: count} the AI owns now, minus those inside a garrison or transport -- what SpecificUnitCap
        counts (D round 89: boarding takes one off, getting out puts it back; walking to a garrison or pulled back
        it still counts)."""
        out = {}
        for b in self.living():
            if b.owner != self.player or 'STRUCTURE' in b.kinds or b.speed <= 0:
                continue
            if self.observe.inside(b) is not None:
                continue
            out[b.template] = out.get(b.template, 0) + 1
        return out

    def army(self, ai, frame):
        """The AI's unit count UnitCap holds (work/re d124_unitcap.md 2): the UNITS registered set -- every SELECTABLE
        non-STRUCTURE object it owns, harvesters, garrisoned, carried and pulled-back units included (those inside a
        garrison or transport stay in the set: d125_refinery_units.md 3, read)."""
        return sum(1 for b in self.living()
                   if b.owner == self.player and 'SELECTABLE' in b.kinds and 'STRUCTURE' not in b.kinds)

    def team_point(self, ai, frame):
        hx, hy = self.home
        foes = [b for b in self.world.living() if 'STRUCTURE' in b.kinds and not b.scenery
                and self.world.enemy(self.player, b.owner)]
        if not foes:
            return None
        f = min(foes, key=lambda b: math.hypot(b.x - hx, b.y - hy))
        return (f.x, f.y)
