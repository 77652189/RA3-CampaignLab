"""The skirmish AI's orders (B 12-07, work/re/sim_split/center_split_plan.md 二 step 7): the blocks' outlets
(order, give through the command port), the tactics' fight / act / approach, the garrison and stand hooks, and
the aim a unit was ordered at."""
import math

from engine.ports.command import Command

EXPANSIONS ={'SimpleExpansion', 'ExactExpansion'}     # the act kinds whose members unpack (Brain.approach)


class Orders:
    """Brain's part (a mixin, methods as they were in core.py, its runs one after the other): orders."""
    def order(self, u, kind, arg):
        """TacticsBlock / DefenseBlock: 'move' or 'attack-move' to a point -> Sim.order_move; the point may carry a
        facing, (x, y, radians): the unit turns to it once there (the form-up slots)."""
        b = u.body
        if kind == 'hunt':
            state = self.__dict__.setdefault('_hunt_goals', {}).setdefault(
                b.serial, self.host.mod['micro'].HuntGoal())     # per object: same-name sweep S6b
            state.expire(lambda t: t is not None and t.alive,
                         arrived=self.hunt_arrived(b, state))
            if state.state != 16 or not b.alive:
                return
            t = self.body_of(arg)
            if t is None:
                return
        if self.host.record:                    # HOOKS 9: every order the blocks give, as given
            by_id = kind in ('attack', 'enter', 'hunt')
            t = self.body_of(arg) if by_id else None
            self.rec['orders'].append({'frame': self.frame, 'member': b.name, 'alive': b.alive, 'kind': kind,
                                       'target': t.name if t is not None else None,
                                       'target_id': arg if by_id else None,
                                       'point': None if by_id else (float(arg[0]), float(arg[1]))})
        if not b.alive:
            return
        if kind == 'hunt':
            state.command(t)
            self.give('attack_move', b, pos=(t.x, t.y), args=(('drop_target', True),))
            return
        if kind == 'attack':                    # the team state's 0 / 6: attack the current enemy (a Thing id)
            if getattr(b, 'unpack_here', False) and b.building is not None:
                return      # a SimpleExpansion miner armed to unpack walks on (bench aiexpb*, D157; INFERRED)
            t = self.body_of(arg)
            if t is not None:
                state = self.__dict__.get('_hunt_goals', {}).get(b.serial)
                if state is not None:
                    state.state, state.target = 26, t
                if t.owner == self.player and t in self.observe.garrisons(b, True):
                    # "attacking" one's own base defense = entering it (d133_airevk2.md 1: the team state 6's 0x210
                    # at the AI's own turret, bench aibdi0 / aibdi2)
                    self.give('enter', b, target=t, args=(('via', 'garrison'),))
                    return
                self.give('attack', b, target=t)
            return
        if kind == 'enter':                     # EnterGarrisons / EnterBaseDefenses: into a building (a Thing id)
            t = self.body_of(arg)
            if t is not None:
                if not self.host.pullback.send(b, t):   # the pullbacks (L8) give their return through the port
                    self.give('enter', b, target=t, args=(('via', 'garrison'),))
            return
        face = float(arg[2]) if len(arg) > 2 and arg[2] is not None else None
        crush = self.__dict__.get('_crush_to', {}).pop(b.serial, None)
        if kind == 'move' and crush == (float(arg[0]), float(arg[1])):     # the crush move: onto the man as he
            self.give('move', b, pos=crush, args=(('drop_target', True), ('exact', True)))  # stands (order_move)
            return
        slot = self.__dict__.get('_exp_slots', {}).get(b.name)
        if kind == 'move' and slot is not None and math.hypot(float(arg[0]) - slot[0][0],
                                                              float(arg[1]) - slot[0][1]) < 1.0:
            _, arg, face = slot                 # SimpleExpansion's formation move: this member's slot (D168)
        x, y = float(arg[0]), float(arg[1])     # StaticDefense's attack-move onto its own structure's point: stand
        around = kind == 'attack-move' and any(  # round it (simpath.free_spot), not stacked on its centre
            o.owner == self.player and 'STRUCTURE' in o.kinds and math.hypot(o.x - x, o.y - y) <= o.radius
            for o in self.living())
        self.give('attack_move' if kind == 'attack-move' else 'move', b, pos=(x, y),
                  args=(('drop_target', True),) + ((('face', face),) if face is not None else ())
                  + ((('around', True),) if around else ()))

    def give(self, kind, b, **kw):
        """One order of the AI's to its unit b through the command port (R3 13f-1): by serial, as the AI picked it
        (a script reference of the same name cannot take its place, as the proxy's: review 11-19 h #1). (ok, why)."""
        args = (('objects', 'serial'),) + kw.pop('args', ())
        t = kw.get('target')
        if t is not None and not isinstance(t, str):    # an object the AI picked: by serial, its name for the record
            kw['target'], args = t.name, args + (('target_serial', t.serial),)
        return self.commands.do(Command(kind, f'ai:{self.player}', units=(b.serial,), args=args, **kw))

    def fight(self, ai, team):
        """TacticsBlock's fight hook (the team state, work/re/l/l4_gather.md): the members and every living enemy body as
        Fighters; rate = the sum of the dps of the weapons that can hit the other, times its armour (Sim.can_hit /
        the firing rule); vision = its VisionRange alone (Body.sight, work/re/l/l2_vision.md; not the shroud clearing range)."""
        foes = [b for b in self.living()
                if not b.scenery and b.owner != self.player and b.owner in self.view.enemies]
        live = [u for u in team.members if u.body.alive]
        mem = self.fighters([u.body for u in live])
        for f, u in zip(mem, live):
            f.unit = u                          # the member it stands for (state 2's pick, Crush, ReverseMove)
            t = self.ordered_aim(u.body)
            f.aim = None if t is None else (t.x, t.y)
        return mem, self.fighters(foes)

    def act(self, team, kind, thing):
        """TacticsBlock's act hook (go-and-act family): True once the tactic's thing is done. Engineer: every living
        member the target's EngineerContain admits is sent to capture it (Sim.order_capture; the capture itself is
        Sim.capture_due, the engineer consumed); done once the target is the AI's, or once it is gone or no member
        is left to take it (INFERRED: what the engine does then not read). Bench aiskirm:et 2026-11-13: the engineer
        at the derrick s216, the derrick s1's and the team gone s222 (line A round 204). The other act kinds keep
        the block's default (done on arrival).
        SimpleExpansion is approach's (TacticsBlock.EN_ROUTE); a model without that hook falls back to it here with
        no Distance (driven to the node and unpacked there, the script's path)."""
        if kind in EXPANSIONS:      # ExactExpansion: the egg unpacks at its spot (bench aiplb600 / aiplb1500)
            return self.approach(team, kind, thing, None)
        if kind not in ('Engineer', 'GarrisonBuilding'):
            return True
        t = self.body_of(thing.id) if thing is not None else None
        if t is None or not t.alive or t.owner == self.player:
            return True
        if kind == 'GarrisonBuilding':          # every living member into the house (INFERRED: bench aigarrbld,
            live = [u for u in team.members if u.body.alive]    # the shop the AI's at s56.7 with both alive)
            for u in live:
                if u.body.goal is not t:
                    self.order(u, 'enter', thing.id)
            return not live
        live = [u.body for u in team.members if u.body.alive and self.systems.engineer_entry(u.body, t)]
        for b in live:
            if b.mode != 'capture' or b.goal is not t:
                self.give('capture', b, target=t)
        return not live

    def approach(self, team, kind, thing, distance):
        """TacticsBlock's approach hook (EN_ROUTE kinds, every think from the go order on). SimpleExpansion: each
        living member with an unpack button (the AlliedMiner, the state's CreateUnits) is armed once to unpack where
        it stands the first frame it is within `distance` (Tactic.Distance) of the Expansion node, while the team's
        move order walks it on (Sim.order_unpack here=True, send=False); a walk that never brings it that close
        never unpacks. Done once an armed member is no longer armed (unpacked or dead) and none is left armed, or
        when no member can unpack. Bench D round 156 (benches/ai/production/scenes.py#aisimpleexp_bench aiexpb*): 400 -> unpack f995 at
        397 from the node, 200 -> f1061 at 194, 50 -> the walk ends 98 away, no unpack to f1936. INFERRED: the done
        rule (the team is empty from f1070 on the bench, the miner replaced itself)."""
        if kind not in EXPANSIONS or thing is None:
            return True
        p = (float(thing.x), float(thing.y))
        made = self.__dict__.setdefault('_exp_teams', [])   # [(team, node)], found by identity (a Team is not
        k = next((k for k, (t, _) in enumerate(made) if t is team), None)   # hashable; the snapshot keeps it by
        if k is None or made[k][1] != p:        # its snapshot_key); the go order's formation split, once a node (D168)
            if k is None:
                made.append((team, p))
            else:
                made[k] = (team, p)
            slots = self.expansion_slots(team, p)
            self.__dict__.setdefault('_exp_slots', {}).update(slots)
            for u in team.members:
                if u.body.alive and u.body.name in slots:
                    self.order(u, 'move', p)
        armed = was = False
        ordered = self.__dict__.setdefault('_unpack_ordered', set())  # the serials of the members armed once
        for u in team.members:
            b = u.body
            if b.serial in ordered:
                was = True
            if not b.alive:
                continue
            if b.building is not None and b.serial in ordered:
                armed = True
            elif b.serial not in ordered and \
                    self.give('unpack', b, pos=p, args=(('stand', distance), ('here', distance is not None),
                                                        ('send', distance is None)))[0]:
                ordered.add(b.serial)
                was = True
                armed = b.building is not None or armed
        return not armed if was else True

    def garrisons(self, u, own_defenses):
        """TacticsBlock's houses / defenses hooks: [(id, (x, y))] u could be sent into, the list's order; [] when it
        cannot garrison (INFANTRY, not SKIRMISH_AI_DONT_GARRISON: template flag bits, work/re/l/l4_gather.md). Full ones
        are listed too (bench aibdpre)."""
        b = u.body
        if not b.alive or 'INFANTRY' not in b.kinds or 'SKIRMISH_AI_DONT_GARRISON' in b.kinds:
            return []
        return [(self.tid(g), (g.x, g.y)) for g in self.observe.garrisons(b, own_defenses)]

    def busy(self, team):
        return any(self.observe.fighting(u.body) for u in team.members)

    def stand(self, team, p, r, outer):
        """Consume the model's aesthetics gates; formation member destinations remain a gap.
        INFERRED (D round 137): no aesthetics before 'make base' -- its idle clock starts at the AI's start. A
        FriendlyStructure team forms before the wake (bench aibdi*, f21), yet aidist2000's guardian (wake s10, 10 s
        PatrolIdleTime) is still in the 900 circle at s20 on the bench."""
        if self.ai.start is None:
            return
        # EngineModel is optional and versioned separately from this repository.
        if not hasattr(self.tactics, 'stand'):
            n = max(1, len(team.members))
            for k, u in enumerate(team.members):
                a = 2 * math.pi * k / n
                self.order(u, 'move', (p[0] + r * math.cos(a), p[1] + r * math.sin(a)))
            return
        members, foes = self.fight(self.ai, team)
        harvesters = [(b.x, b.y) for b in self.living()
                      if b.owner == self.player and 'HARVESTER' in b.kinds]
        run_of = getattr(self.tactics, 'run_of', None)      # a model before 11b-4c keyed its runs by id(team)
        run = run_of(team) if run_of is not None else self.tactics.runs.get(id(team))
        if run is None:
            return
        state = self.tactics.state_of(self.ai, team.state)
        attr = lambda key, default: self.defense.attrs.get(state, run.tactic.id, 'AestheticsManager' + key, default)
        self.tactics.stand(team, p, r, outer, self.frame, members, foes, harvesters,
                           round(self.host.mod['micro'].seconds(attr('PatrolIdleTime', '10s')) * 15),
                           float(attr('MinDistanceFromHarvester', '300')))

    def radius_of(self, tid):
        b = self.body_of(tid)
        sh = self.world.blocks(b) if b else None
        return sh[2] if sh and len(sh) == 3 else 40.0

    def ordered_aim(self, b):
        """Fighter.aim (ReverseMove's gate 3: the target the member is really attacking, work/re/d131 1):
        its ordered or chased living enemy, else None -- no nearest-in-range fallback (bench airevt1: members
        standing in a turret's range with no target of their own never backed off)."""
        if not b.alive:
            return None
        state = self.__dict__.get('_hunt_goals', {}).get(b.serial)
        if state is not None:
            return state.target if state.target is not None and state.target.alive else None
        return next((t for t in (b.goal, getattr(b, 'chase', None))
                     if self.observe.is_thing(t) and t.alive and t.owner in self.view.enemies), None)

    def aim_of(self, b, reach):
        """The unit's current target for the micro (work/re/l/l4_micro_heur.md; RUSH_ATTACK reads it): its ordered or
        chased enemy, else the nearest living enemy within its longest weapon range
        (INFERRED legacy proxy). Hunt members instead keep a persistent object goal."""
        state = self.__dict__.get('_hunt_goals', {}).get(b.serial)
        if state is not None:
            return state.target if state.target is not None and state.target.alive else None
        for t in (b.goal, getattr(b, 'chase', None)):
            if self.observe.is_thing(t) and t.alive and t.owner in self.view.enemies:
                return t
        memo = self.still()
        if ('aim pool', self.frame) not in memo:    # the enemies by their place in living(), once a frame
            memo['aim pool', self.frame] = [(k, t) for k, t in enumerate(self.living())
                                            if not t.scenery and t.owner in self.view.enemies]
        near = [(math.hypot(t.x - b.x, t.y - b.y), k, t) for k, t in memo['aim pool', self.frame]]
        near = [n for n in near if n[0] - n[2].radius <= reach]
        return min(near)[2] if near else None
