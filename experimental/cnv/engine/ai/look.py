"""The skirmish AI's look (B 12-07, work/re/sim_split/center_split_plan.md 二 step 10): what it sees -- the
bases and base objects, PathToTargetHeuristic's route, its Thing ids, the engine's team names, the living
bodies and enemies, and the view it rebuilds each DT tick (who got hurt, by whom)."""
import math
import types

import engine.data.units as simunits
import engine.world.handle as simworld
import engine.combat.range as simrange
from engine.kernel.module import status_now
from engine.kernel import interfaces as kernel_interfaces
from engine.ai.consts import FPS

# the engine's word for a tactic type in its team names where it is not the type itself (C's team log of
# aiskirmc:m, readings engine_aiskirm: Tactic="Engineer" -> AlliedCaptureTech_MEDIUM_EngineerTactic_0_0)
TACTIC_NAME_WORDS = {'Engineer': 'EngineerTactic'}
PATH_EVERY = 10 * FPS               # INFERRED: a PathToTargetHeuristic answer is kept 10 s (the engine asks every
                                    # evaluation; here a route costs a whole-grid search)


class Look:
    """Brain's part (a mixin, methods as they were in core.py): what the AI sees."""
    def base_of(self, player):
        ys = [b for b in self.world.living() if b.owner == player and 'STRUCTURE' in b.kinds and not b.scenery]
        y = next((b for b in ys if 'CONSTRUCTION_YARD' in b.kinds), ys[0] if ys else None)
        return (y.x, y.y) if y else None

    def base_object(self, player):
        """states.base_object over a player's living, unpacked structures: preferred = CONSTRUCTION_YARD, rank = cost
        (INFERRED: which template bit / value the engine reads is not known)."""
        st, now = self.host.mod['states'], self.world.frame_now()
        ys = [b for b in self.world.living() if b.owner == player and 'STRUCTURE' in b.kinds and not b.scenery
              and (getattr(b, 'unpack_end', None) or 0) <= now]
        return st.base_object(ys, lambda b: 'CONSTRUCTION_YARD' in b.kinds, lambda b: self.host.cost(b.template))

    def path_to_target(self, surface, template, cond):
        """ctx 'path to target' (read, work/re/l/l4_states.md 3): None when it cannot judge (no base of ours, no enemy
        with one); False when a spot is not found or the template has no locomotor for the condition (read, D175
        why=noloco; bench aiopath1 / aiopathr picked the PathExists="true" opening only because that draw is the
        early one below); else whether the simulator's grid of the template's surface joins the two spots.
        cond: the tester's LocomotorSet of that Condition (bench aipttn / aipttp, ptt rows: NORMAL the ground set, a
        condition it has no set for why=noloco res 0; aiptta's SUPERSONIC the AIR set); a set on another surface than
        AIR keeps NORMAL's (INFERRED).
        The opening draw ('make base', the AI's start not set yet) always gets None: on the bench the engine draws
        it at f4 before any base is registered and the heuristic returns "cannot judge" before it looks at the
        tester (D108 / D175 ptt rows why=early:nobase on aipathx, aipclandy; aiopwater and aiopath1 the same
        bench kind; INFERRED that every opening draw is that early). The later states do route (D108 f158)."""
        if self.ai.start is None:
            return None
        key = (surface, template, cond)
        got = self.paths.get(key)
        if got is not None and self.frame - got[0] < PATH_EVERY:
            return got[1]
        st, world = self.host.mod['states'], self.world
        mine = self.base_object(self.player)
        them = st.target_player(self.foes(), self.base_object)
        if mine is None or them is None:
            answer = None
        else:
            own = world.own
            stats = simunits.stats(template, own) if template else {'speed': None}
            if cond != 'NORMAL' and template:   # benches aipttp / aiptta (B 11-25): the set of the written condition
                speed, surf = simunits.locomotor_of(template, own, cond)
                stats = dict(stats, speed=speed, surface='air' if 'AIR' in surf else stats['surface'])
            if not stats.get('speed'):
                answer = False                                   # read (D175 why=noloco): no locomotor -> no way
            else:
                grid = 'water' if surface == 'Water' else 'ground'   # read: cell type Water 7 / Land 0
                ground = world.ground
                ok = lambda p: ground.open(grid, *p)                 # noqa: E731
                theirs = self.base_object(them)
                a = st.spot((mine.x, mine.y), ok, self.path_rng)
                b = st.spot((theirs.x, theirs.y), ok, self.path_rng)
                way = ground.walks(types.SimpleNamespace(surface=stats['surface'], kinds=stats.get('kinds', ())))
                answer = a is not None and b is not None and ground.route(way, a, b) is not None
        self.paths[key] = (self.frame, answer)
        return answer

    def tid(self, b):
        """The model's Thing id of b: one an object, by its serial (11-19 same-name sweep S6: by name, a building made
        again under the name of one the AI saw took the old one's id, and its attacks, captures and garrisons)."""
        if b.serial not in self.ids:
            self.ids[b.serial] = len(self.ids) + 1
        return self.ids[b.serial]

    def body_of(self, tid):
        """The object the AI gave Thing id `tid`, while the world still has it (under its name, dead or not, as
        before); None once it is gone or another object holds its name."""
        serial = next((k for k, v in self.ids.items() if v == tid), None)
        b = self.observe.by_serial(serial) if serial is not None else None
        return b if b is not None and self.world.bodies.get(b.name) is b else None

    def engine_team_names(self):
        """{engine name: model team key}: the name table the engine builds once when the AI is made -- every strategic
        state x every tactic (index a) x every TeamTemplate of it (index b) is '<state>_<Tactic=>_<a>_<b>' (read, A
        round 96 / 99 in work/re: the tactic's TYPE, never its id; bench 11-07..11-11 checks/engine_aiskirm.py g:
        LandDefense_MEDIUM_StaticDefense_0_0 answers, ..._Defense_0_0 never does). The slot (MaxTargets copy) is not in
        the name. INFERRED: a counts every tactic of the state, whatever its Difficulty; the state's name is its
        definition id (the same as the personality's id in every SDK personality the benches run)."""
        if self._team_names is None:
            self._team_names = {}
            for c in self.ai.states.choices:
                st = self.host.data.states[c.target]
                for a, tac in enumerate(st.tactics):
                    for b in range(len(tac.teams)):
                        word = TACTIC_NAME_WORDS.get(tac.kind, tac.kind)
                        self._team_names.setdefault(f'{st.id}_{word}_{a}_{b}', (c.key, tac.id, b))
        return self._team_names

    def team_named(self, team):
        """Sim.team_names for this AI player: (exists, living members) of a team the scripts name, None when the name
        is not this AI's. The pool 'defaultSkirmishTeam<player>' (read, A round 96) is always there and holds the
        player's movers on no model team (INFERRED: harvesters and units in a garrison too -- the bench reads the
        pool's CAN_ATTACK members only). A strategic-state name is there while the model has a team of that key; of
        several (the state's slots share the name) the OLDEST answers, the lowest copy of those made together
        (INFERRED, as Sim.members' reinforcement instances; bench 11-11 aiskirm:m: LandDefense_MEDIUM _0_0 reads a
        steady 8 s125-128 while the model's two other slots' gathering teams expire and are made again every 5 s
        around the started one). Any other '<...>_<a>_<b>' name of this player no body is on (a
        tactic id, an index the table lacks) the engine never finds: absent."""
        owner, _, bare = team.rpartition('/')
        if owner and owner != self.player:
            return None
        if bare == f'defaultSkirmishTeam{self.player}':
            # the world's team: a unit out is in it before the brain sees it (HOOKS 1: unseen too)
            held = {id(u) for t in self.ai.teams.teams.values() for u in t.members}
            return True, [b for b in self.living(unseen=True) if b.owner == self.player
                          and 'STRUCTURE' not in b.kinds and b.speed > 0 and id(self.wrappers.get(b.serial)) not in held]
        key = self.engine_team_names().get(bare)
        if key is None:
            parts = bare.rsplit('_', 2)
            if not (owner and len(parts) == 3 and parts[1].isdigit() and parts[2].isdigit()) or \
                    any(simworld.same_team(b.team, team) for b in self.world.living()):
                return None
            return False, []
        teams = [t for k, t in self.ai.teams.teams.items() if k[:3] == key]
        if not teams:
            return False, []
        first = min(teams, key=lambda t: (-1 if t.made is None else t.made, t.copy))
        return True, [u.body for u in first.members if u.body.alive]

    def living(self, unseen=False):
        """What the AI perceives: the world's living bodies but SpawnBehavior's slaves (a war factory's repair drones,
        AIRCRAFT NOT_AUTOACQUIRABLE SUMMONED). INFERRED from the bench: aiskirm (a/c/i-p) and aiskvinf z were read
        with the player's map-placed war factory and its 3 drones up, and the AI built, ranked and attacked as if
        they were not there; since sim.py spawns them (Codex E 7b9bb57) counting them turned the Peacekeeper's
        expected efficiency against conscripts 0.033 -> 1e-5 (nothing it has hits them) and moved the Cleanup
        attack. Whether the engine's unit category and the target scan skip slaves (work/re/l/l4_efficiency.md) is NOT READ.
        Nor what the world made after the frame the brain is at (HOOKS 1: came; unseen=True keeps it, the world's pool)."""
        return [b for b in self.world.living(unspawned=True) if unseen or self.came(b)]

    def came(self, b):
        """Whether the body was in the world by the brain's frame: the world runs a DT tick before the brain catches
        up, and a body made on the way to frame f has made_at (f - 1) / FPS (the frame's clock moves on in its
        scripts cell); placed before the first frame (made_at 0) or since the tick (by the AI: made_at the world's t)
        always."""
        return b.made_at <= 0 or round(b.made_at * FPS) < self.frame or b.made_at >= self.world.t - 1e-6

    def foes(self):
        """The players this one takes as enemies now (Sim.enemy), in the player list's order (target_player walks it
        from the back)."""
        w, memo = self.world, self.still()  # then the container's objectless players (an AI's enemy list holds them too)
        if 'foes' not in memo:
            memo['foes'] = tuple(p for p in dict.fromkeys((*w.players.values(), *simworld.OBJECTLESS))
                                 if p != self.player and w.enemy(self.player, p))
        return memo['foes']

    def stance(self, owner):
        """The relation the map or a script set from this player to owner: Enemy / Neutral / Friend, None unset."""
        return self.world.relations.get((self.player, owner))

    def still(self):
        """A dict for answers that hold while the world stands still: it moves once a DT tick and the brain thinks
        every frame (core.Brain.tick looks once a tick too), its ground (version) and relations (writes) change only
        then -- a new one when the time, the version or a write changes; a fresh one each call where relations do
        not count their writes (B 12-09 speed: the team maker asked reach of the same idle units every frame)."""
        writes = getattr(self.world.relations, 'writes', None)
        stamp = (self.world.t, self.ground.version, writes)
        if writes is None or self.__dict__.get('_still', (None,))[0] != stamp:   # a test's bare Brain has none
            self._still = (stamp, {})
        return self._still[1]

    def look(self, frame):
        """The view's things (living bodies, including garrisonable scenery, but not other scenery or slaves; the whole map,
        INFERRED) and who got hurt. Rebuilt once a DT tick (bodies move and fight once a tick)."""
        world, tg = self.world, self.host.mod['targets']
        if self.seen_t == (t := world.t):
            return
        self.seen_t = t
        # the enemies follow the relations as they change, no action needed: bench A274 aiallflip, the build picks
        # count s5 from the first pass after PLAYER_RELATES_PLAYER turns it enemy (engine_aiflip)
        self.view.enemies = self.foes()
        # NeutralGarrison's native candidate scan includes retail map houses
        # (aigarron/off); scenery is a placement category, not ineligibility.
        # Other scenery stays outside the target view. Full occupancy and
        # containment eligibility remain gaps; see work/re/c/c_garrison_report.md.
        seen = [(b, self.tid(b)) for b in self.living() if not b.scenery or 'GARRISON' in b.kinds]
        for b, i in seen:
            if b.hp < self.hp.get(i, b.hp):
                self.hurt_at[i] = frame
                if b.owner == self.player:      # the hit's source, as the object's under-attack record keeps it
                    m = b.find(kernel_interfaces.Body)
                    self.hurt_by[i] = m.attacker_serial if m is not None else None
            self.hp[i] = b.hp
        # UnderAttackBy's candidates: the last sources of my objects still under attack (D161's window, last hit + 5 s);
        # bench aiuabl: the tank hits the plant f18, the slot picks it f19. Allies' objects and the source's record
        # once the window shuts INFERRED (work/re/c/c_underattackby_resume_report.md)
        # UnderAttack="true" (friendly heuristics) reads the same record and window (D161; bench aiuaunit, B 12-04)
        hurt = {i for i, at in self.hurt_at.items() if frame - at <= 5 * FPS}
        by = {s for i, s in self.hurt_by.items() if i in hurt}
        things = []
        for b, i in seen:
            owner = b.owner if b.owner != simworld.CIV else ''
            # status_now: AIRBORNE_TARGET while in the air (retail ClosestSurfaceUnitHeuristic forbids it; aitpairf)
            things.append(tg.Thing(i, owner, b.template, frozenset(b.kinds), frozenset(status_now(b)), b.x, b.y,
                                   water=b.surface == 'water', value=float(self.host.cost(b.template)),
                                   shore=world.ground.shore(b.x, b.y, self.view.water_at(b.x, b.y)),
                                   hits=simrange.hits(b.weapons) if b.weapons else frozenset(),
                                   under_attack=i in hurt,
                                   attacking_us=b.serial in by, name=b.name,                     # script name (NamedObject)
                                   occupied='GARRISON' in b.kinds and bool(self.observe.contents(b))))  # EnemyGarrison
        self.view.things = things
        if 'targets' in self.host.blocks:
            # the read target types measure from the AI base centre, which the engine re-averages every few frames over
            # the player's living units, structures not counted (none: a point the brain keeps, INFERRED the yard);
            # work/re/b/b1121_mindist.md
            units = [t for t in things if t.owner == self.player and 'STRUCTURE' not in t.kindof]
            us = [(t.x, t.y) for t in units]
            self.targets.home = (sum(p[0] for p in us) / len(us), sum(p[1] for p in us) / len(us)) if us else self.home
            # ThreatToWater's samples are the units of mine afloat now (or submerged, INFERRED); with none every
            # water threat is 0 and the first candidate wins (work/re/b/b1121_water.md; bench aiwaterthreat: near)
            # ThreatToAir's sample is a unit of mine of KindOf AIRCRAFT (l4_targets_binary 3.1; aiairnone near, aiairsamp far)
            wet = any(t.water or 'SUBMERGED' in t.status for t in units)
            self.view.own_domains = frozenset({'ground'} | ({'water'} if wet else set())
                                              | ({'air'} if any('AIRCRAFT' in t.kindof for t in units) else set()))
        if self.base is not None:
            self._group_bases(things)

    def _group_bases(self, things):
        """The AI's base table (D99, work/re/d/d99_newbase.md, read): a structure of mine joins a base holding one
        within max(its build radius, 600 a yard / 350) + the newcomer's radius; else it starts a base of its own --
        EXPANSION, at that building (benches skprU / allfnever, D98 table: a refinery 767 from the yard is base 1,
        EXPANSION | NO_BUILD_RADIUS, pos = the refinery) -- unless it is a base defence (left out until a base is
        near). INFERRED: the main base's seed is its centre as a yard; once placed in id order, a building stays; an
        expansion goes with its last building; the OF_TYPE bits are not kept."""
        df, at = self.host.mod['defense'], self.__dict__.setdefault('_base_at', {})
        mine = [t for t in things if t.owner == self.player and 'STRUCTURE' in t.kindof
                and not {'GARRISON', 'CIVILIAN_BUILDING'} <= t.kindof]      # the program skips a civilian house
        by_id = {b.id: b for b in self.bases}
        members = {k: [t for t in mine if at.get(t.id) == k] for k in by_id}

        def reach(t):
            return max(self._build_radius(t.template), 600.0 if 'CONSTRUCTION_YARD' in t.kindof else 350.0)
        for t in sorted(mine, key=lambda t: t.id):
            if t.id in at:
                continue
            r = self.radius_of(t.id)
            k = next((k for k, b in by_id.items() if 'MAIN_BASE' in b.types and math.dist(b.centre, (t.x, t.y)) <= 600 + r
                      or any(math.dist((m.x, m.y), (t.x, t.y)) <= reach(m) + r for m in members[k])), None)
            if k is None and 'FS_BASE_DEFENSE' in t.kindof:
                continue
            if k is None:
                k = max([*by_id, *at.values()]) + 1     # ids only grow (a counter on the AI)
                by_id[k] = df.Base(k, (t.x, t.y), (), frozenset({'EXPANSION', 'NO_BUILD_RADIUS'}))
                members[k] = []
            at[t.id] = k
            members[k].append(t)
        self.bases = [df.Base(k, b.centre, tuple(t.id for t in members[k]), b.types) for k, b in by_id.items()
                      if 'MAIN_BASE' in b.types or members[k]]     # fresh each look: DefenseBlock keeps its own by id
        self.base = next(b for b in self.bases if b.id == self.base.id)     # still one of the table (a snapshot's alias)
