"""The skirmish AI's building (B 12-07, work/re/sim_split/center_split_plan.md 二 step 5): its factories and
yards, what it may build or upgrade now (the model's offers), and the yard / unit queues it places and orders
from frame by frame (yard_due, put, unit_due)."""
import math
import struct

import engine.data.units as simunits
import engine.world.handle as simworld
from engine.ports.command import Command
from engine.ai.consts import FPS
from engine.ai.spots import WAIT

PLACE_DELAY = 1                     # bench aiopen f1-f3 (opening.PLACE_DELAY): owned 1 frame after the head is full
# where a refinery the AI set down gives its miner: this far ahead along its facing (bench aiskirm mn, B 12-10,
# CampAISkirmMn_mcp_1210_124143: refinery 4468.5,2934.9 hd 2.356 at f1060, miner 4442.0,2961.4 at f1120). It decides
# which node the miner takes (the nearest): 60 south (before) sent both aiskirm miners to one node, one stuck for good
MINER_AHEAD = 37.5


def f32(x):
    return struct.unpack('f', struct.pack('f', x))[0]


def node_facing(bodies, x, y):
    """The facing (radians) the AI sets a refinery down with at (x, y): toward the ore node nearest it, in 45-degree
    steps; None = no node. Bench aiskirm / aiskin0c / aiskirmrc (the team trail's tstate hd, B 11-27): six refineries,
    searched spots and fallen-back ones, each its nearest node's direction to the step (140 -> 135, -133 -> -135, 34 ->
    45, -31 -> -45; facing the yard would give 180 / 90 / 90 on the last three). The step INFERRED: every AI structure there
    stands at a multiple of 45."""
    n = min((b for b in bodies if 'orenode' in b.template.lower()), default=None,
            key=lambda b: math.hypot(b.x - x, b.y - y))
    return None if n is None else round(math.atan2(n.y - y, n.x - x) / (math.pi / 4)) * math.pi / 4


class Build:
    """Brain's part (a mixin, methods as they were in core.py, its two runs one after the other): building."""
    def is_structure(self, t):
        return 'STRUCTURE' in self.host.kinds(t)

    def factories(self):
        """Sim.factories with the menus cached (simunits.menu parses the XML on each call)."""
        return [b for b in self.world.living() if b.owner == self.player and 'STRUCTURE' in b.kinds and not b.scenery
                and self.host.menu(b.template)]

    def conyard_exits(self):
        """[(x, y)]: the NaturalRallyPoint of each of the player's yards (the CONYARDS set: KindOf CONSTRUCTION_YARD,
        SAME_PLAYER), map-placed ones too; a yard writing none gives none. UnpackBuildingPlacement keeps its spots
        MinDistanceFromConyardEntrance off them (read; that the point is the rally one INFERRED, bench aiplbm)."""
        out = []
        for b in self.yards(teamed=True):
            rally = simunits.exit_of(b.template, self.world.own)[1]
            if rally is not None:
                c, s = math.cos(b.angle), math.sin(b.angle)
                out.append((b.x + rally[0] * c - rally[1] * s, b.y + rally[0] * s + rally[1] * c))
        return out

    def no_conyard(self, ai, frame, template):
        """AIPlayer.no_conyard (the no-conyard emergency, d126): no CONYARDS (KindOf CONSTRUCTION_YARD), no MCVS
        (KindOf MCV) of the player's, and `template` neither waiting nor in a factory's queue."""
        if any(b.owner == self.player and ('CONSTRUCTION_YARD' in b.kinds or 'MCV' in b.kinds)
               for b in self.living()):
            return False
        return template not in self.unit_q and not any(template in self.systems.making(f) for f in self.factories())

    def danger(self, ai, frame, distance):
        """AIPlayer.danger (the conyard-in-danger emergency, A504): [(yard, engineer, hit, health)] for each of the
        player's yards -- an enemy ENGINEER within `distance` of it, hurt within the under-attack window (the Things'
        2 s; script damage counts: bench aicdh), its health ratio. Every yard taken as able to pack (INFERRED)."""
        foes = [b for b in self.living() if 'ENGINEER' in b.kinds and b.owner in self.view.enemies]
        return [(y, any(math.hypot(b.x - y.x, b.y - y.y) <= distance for b in foes),
                 frame - self.hurt_at.get(self.tid(y), -10 ** 9) <= 2 * FPS, y.hp / y.max_hp if y.max_hp else 1.0)
                for y in self.yards(teamed=True)]

    def economy(self, ai, frame):
        """AIPlayer.economy (the no-income emergency): a HARVESTER and a REFINERY of the player's."""
        mine = [b for b in self.living() if b.owner == self.player]
        return any('HARVESTER' in b.kinds for b in mine) and any('REFINERY' in b.kinds for b in mine)

    def cancel_all(self, ai, frame):
        """AIPlayer.cancel_all: every yard and factory job the brain has queued taken off, what it paid given back."""
        for q in self.yard_q.values():
            for j in q:
                self.systems.credit(self.player, j['paid'])
        self.yard_q.clear()
        self.unit_q.clear()
        for f in self.factories():
            self.systems.cancel(f)

    def sell_for(self, ai, frame, amount):
        """AIPlayer.sell_for: structures sold till their refunds make `amount` -- a power plant first while another
        stands, then the rest but the yards and the last plant (INFERRED from aiopenpoort / aiopenpoortp)."""
        mine = [b for b in self.living() if b.owner == self.player and 'STRUCTURE' in b.kinds
                and 'SOLD' not in b.script_status and 'CONSTRUCTION_YARD' not in b.kinds]
        plants = [b for b in mine if self.ai.energy_of(b.template) > 0]
        rest = [b for b in mine if b not in plants]
        before = self.systems.held(self.player)
        for b in plants[1:] + rest:
            if self.systems.held(self.player) - before >= amount:
                return
            self.give('sell', b)

    def yards(self, teamed=False):
        """The player's yards handed to the AI: on no map team (bench aistart:a, no library, woken by SKIRMISH_AI_START
        alone: the yard left on teamSoviet_1 builds nothing in 60 s; aistartx:a, the yard handed by UNIT_AI_TRANSFER
        first, opens as aiskirm); teamed: those on a map team too."""
        return [b for b in self.world.living() if b.owner == self.player and 'CONSTRUCTION_YARD' in b.kinds
                and (teamed or not b.team)]

    def queue_of(self, template):
        """fn(yard) -> the yard_q key a structure goes in: a base defence (FS_BASE_DEFENSE) in the yard's own
        defence queue beside the structures' (bench 2026-11-10 engine_aiskirm v: aiskacd's two towers, s49 / s69,
        leave the opening's structures on aiskacp's timeline, 4th s50 -> s49, 5th s71 -> s69 -- INFERRED a second
        queue, the sidebar's defence tab); anything else in the yard's own. Keyed by the yard object's serial, not
        its name (review 11-19 q P2 #2: by name, a yard made again under a dead one's name took over its orders).
        INFERRED, no bench reading: a yard packed and unpacked is a new object under the old name, so its queue
        ends with the packing."""
        if 'FS_BASE_DEFENSE' in self.host.kinds(template):
            return lambda y: (y.serial, 'defense')
        return lambda y: y.serial

    def put_yard_jobs(self, yard, rows):
        """SimAI.put_yard_jobs for a yard of this brain's: its two queues made the rows' (as build queues a job, at the
        row's progress, paid and full); a why for each row left out (not a structure), None for one placed."""
        out = []
        for key in (yard.serial, (yard.serial, 'defense')):
            self.yard_q.pop(key, None)
        for row in rows:
            t = row['template']
            if not self.is_structure(t):
                out.append(f'a yard builds no {t} (not a structure)')
                continue
            cost, secs = simunits.production(t, self.world.own)
            self.yard_q.setdefault(self.queue_of(t)(yard), []).append(
                {'template': t, 'cost': cost, 'frames': max(1, int(round(secs * FPS))), 'progress': row['progress'],
                 'paid': row['paid'], 'full': row['full']})
            out.append(None)
        return out

    def present(self, serial):
        """The object of `serial` while it is alive and still the one the world holds under its name; None once it
        is gone, dead, or another object took its name (Sim.add over a living one)."""
        b = self.observe.by_serial(serial)
        return b if b is not None and b.alive and self.world.bodies.get(b.name) is b else None

    def build_offers(self, ai, frame, templates):
        """AIPlayer.build_offers: of `templates`, the structures the AI could order now -- a yard, can_build, and
        nothing waiting in that template's queue (one order a queue at a time, INFERRED) -- as (template, cost,
        kinds)."""
        world, systems, ys = self.world, self.systems, self.yards()
        if not ys or self.player in self.settings.base_construction_disabled:   # bench aibgate:a (A269)
            return []
        out = []
        for t in templates:
            if not self.is_structure(t) or not systems.can_build(self.player, t):
                continue
            q = self.queue_of(t)
            if all(self.yard_q.get(q(y)) for y in ys):
                continue
            out.append((t, simunits.production(t, world.own)[0], frozenset(self.host.kinds(t))))
        return out

    def power_now(self, ai, frame):
        """AIPlayer.power: (supply, demand) as Sim.power (a structure still unpacking on neither side), the energy of
        everything in the AI's yard queues (built or not, till it is placed) and of its structures still being built
        where they stand (no yard time: a Soviet one's unpacking is its building -- "queued or being built"; without
        it the AI ordered 13 plants in 10 s, Infinity Isle seed 1, while the bench's Soviet built 4 in 12 minutes),
        and the structure templates it owns."""
        own, mine = self.world.own, [b for b in self.world.living() if b.owner == self.player]
        sup, dem = self.systems.power(self.player)
        queued = sum(simunits.energy(j['template'], own) for q in self.yard_q.values() for j in q) + \
            sum(simunits.energy(b.template, own) for b in mine
                if b.unpack_end is not None and frame < b.unpack_end and not simunits.production(b.template, own)[1])
        owned = {b.template for b in mine if 'STRUCTURE' in b.kinds}
        return sup, dem, queued, owned

    def build(self, template):
        """AIPlayer.builder: True once the order is taken (queued), False when nothing of the AI's can make it now."""
        world, systems = self.world, self.systems
        if self.is_structure(template):
            ys = self.yards()
            if not ys or self.player in self.settings.base_construction_disabled \
                    or not systems.can_build(self.player, template):
                return False        # base-disabled: bench aibgate:a (A269), no structure order taken till enabled
            q = self.queue_of(template)
            y = min(ys, key=lambda y: len(self.yard_q.get(q(y), [])))
            cost, secs = simunits.production(template, world.own)
            self.yard_q.setdefault(q(y), []).append(
                {'template': template, 'cost': cost, 'frames': max(1, int(round(secs * FPS))), 'progress': 0.0,
                 'paid': 0, 'full': None})
            world.note('AI', f'{world.who(self.player)} 建造场排 {template}（{cost}，{secs:g} 秒）')
            return True
        if not systems.can_build(self.player, template) or \
                not any(template in self.host.menu(f.template) for f in self.factories()):
            return False
        self.unit_q.append(template)
        self.order_units(self.frame)
        return True

    def upgrade_offers(self, ai, frame, upgrades):
        """AIPlayer.upgrade_offers: {upgrade: cost} of `upgrades` a structure of the AI's buys now (Sim.upgrade_sellers:
        its GameDependency met, not held, not in a queue)."""
        systems = self.systems
        return {u: simunits.upgrade_cost(u)[0] for u in upgrades if systems.upgrade_sellers(self.player, u)}

    def upgrade(self, upgrade):
        """AIPlayer.upgrader: queue the upgrade at the structure that buys it (Sim.order_build; paid as it builds)."""
        return bool(self.systems.upgrade_sellers(self.player, upgrade)) and \
            self.commands.do(Command('build', f'ai:{self.player}', player=self.player, template=upgrade))[0]

    def offers(self, ai, frame):
        """AIPlayer.offers: the units the AI's live factories can build now (Sim.offers), as teams.Offer with the unit
        builder's candidate state (work/re/l/l4_unitbuilder.md): 0 = an unpacked factory that makes it has an empty queue and nothing of
        unit_q it would take, 1 = all such factories are busy; a unit only unpacking factories make is left out
        (state 2, cannot build now)."""
        tm = self.host.mod['teams']
        systems, frame = self.systems, self.frame
        ready = [f for f in self.factories() if frame >= self.made.get(f.serial, -10 ** 9) + self.host.unpack(f.template)]
        out = []
        for t, _, _ in systems.offers(self.player):
            fs = [f for f in ready if t in self.host.menu(f.template)]
            if not fs:
                continue
            idles = tuple(f.name for f in fs if not self.factory_busy(f)
                          and not any(q in self.host.menu(f.template) for q in self.unit_q))
            idle = bool(idles)
            kinds = self.host.kinds(t)
            surface = 'AIR' if 'AIRCRAFT' in kinds else 'AMPHIBIOUS' if 'AMPHIBIOUS' in kinds else \
                'WATER' if 'SHIP' in kinds else 'LAND'
            out.append(tm.Offer(t, frozenset(kinds), surface, state=0 if idle else 1,
                                standard=self.host.standard(t), cost=self.host.cost(t),
                                **({'facilities': idles} if 'facilities' in tm.Offer.__dataclass_fields__ else {})))
        return out

    def near_factory(self, ai, frame, template, distance):
        """AIPlayer.near_factory (BuildEntry.BlockIfThingNearFactory, work/re/d/d59_b_fields.md 2): for each ready,
        idle factory of the player that builds `template` (as offers' state 0), the living things (the factory
        itself too, scenery not) whose 2D distance to its centre <= distance + their radius, each with its
        relationship to the player: SAME_PLAYER, NEUTRAL (the civilian player or a Neutral relation), ENEMIES,
        else ALLIES. bench 2026-11-12 engine_aiskirm y aiskblkn / aiskblkf / aiskblkr."""
        world, systems = self.world, self.systems
        ready = [f for f in self.factories() if self.frame >= self.made.get(f.serial, -10 ** 9)
                 + self.host.unpack(f.template) and template in self.host.menu(f.template)
                 and not self.factory_busy(f) and not any(q in self.host.menu(f.template) for q in self.unit_q)]
        if not ready:
            return []
        live = [b for b in self.living() if not b.scenery]

        def rel(owner):
            if owner == self.player:
                return 'SAME_PLAYER'
            if owner == simworld.CIV or self.stance(owner) == 'Neutral':
                return 'NEUTRAL'
            return 'ENEMIES' if owner in self.view.enemies else 'ALLIES'
        return [[(b.template, rel(b.owner)) for b in live
                 if math.hypot(b.x - f.x, b.y - f.y) <= distance + (b.radius or 0.0)] for f in ready]

    def owing(self, ai):
        """AIPlayer.owing: what its factories' jobs and its yards' structures (not the defences') still take."""
        return self.systems.owed(self.player) + sum(j['cost'] - j['paid'] for k, q in self.yard_q.items()
                                                    if not isinstance(k, tuple) for j in q)

    def yard_due(self, frame):
        world, systems = self.world, self.systems
        for name in list(self.yard_q):
            y, q = self.present(name[0] if isinstance(name, tuple) else name), self.yard_q[name]
            if y is None or not q:
                del self.yard_q[name]
                continue
            job = q[0]
            if job['full'] is not None:
                # a paused AI (PLAYER_TOGGLE_SKIRMISH_AI 0) places nothing: aipause:a's third structure, done while
                # paused, came down at f1280, just after the 85 s resume
                if frame >= job['full'] + PLACE_DELAY and self.player not in self.settings.ai_paused and \
                        systems.instal(self.player, job, 100.0) and \
                        self.put(y, job['template'], frame, job):  # unpaid: waits for its rest; unplaced: next frame
                    q.pop(0)
                    self.yard_rest[name] = frame + 1
                continue
            if frame <= self.yard_rest.get(name, -1):    # the yard takes up the next the frame after (bench: 153
                continue                                # frames between two 10 s structures = 1 + 151 + 1)
            step = f32(100.0 / job['frames'])
            nxt = f32(job['progress'] + step)
            if not systems.instal(self.player, job, nxt):           # the AI port's PlayerSystems
                continue
            job['progress'] = nxt
            if nxt >= 100.0:
                job['full'] = frame

    def put(self, yard, template, frame, job=None):
        """Set the structure down; False = the general placement's tries failed this frame (job['tries'] counts)."""
        world = self.world
        spot, a = None, None
        if 'REFINERY' in self.host.kinds(template) and hasattr(self.ai, 'refinery_spot'):
            spot = self.refinery_spot(template)     # the search's spot, or the yard's (F1)
        elif 'FS_BASE_DEFENSE' in self.host.kinds(template):
            spot = self.tower_spot(yard, template)
        else:
            spot = self.general_spot(yard, template, (job or {}).get('tries', 0))
            if spot == WAIT:
                if job is not None:
                    job['tries'] = job.get('tries', 0) + 1
                    return False
                spot = None
            elif spot:
                spot, a = spot[:2], spot[2]
        x, y = spot or self.spot(yard, template)
        name = simworld.free_name(world, '#ai', template)
        if 'REFINERY' in self.host.kinds(template):
            a = node_facing(world.living(), x, y)
        turn = (('angle', a),) if a is not None else ()
        self.commands.do(Command('place', f'ai:{self.player}', player=self.player, template=template,
                                       pos=(float(x), float(y)), args=(('name', name), ('team', yard.team)) + turn))
        placed = world.bodies.get(name)         # set down whole by the command, now (CommandPort._place)
        if placed is not None:
            self.made[placed.serial] = frame
        self.trace.append((frame, 'own', template))
        world.note('AI', f'{world.who(self.player)} 放下 {template}')
        ref = 'REFINERY' in self.host.kinds(template) and a is not None
        gx, gy = (x + MINER_AHEAD * math.cos(a), y + MINER_AHEAD * math.sin(a)) if ref else (x, y + 60.0)
        self.systems.bring(frame + self.host.unpack(template), template, self.player, gx, gy, yard.team)
        return True

    def later_due(self, frame):
        for b in self.systems.brought(self.player, frame):     # a refinery's free miner (the production rules')
            self.made[b.serial] = frame
            self.trace.append((frame, 'out', b.template))

    # ---- units, one at a time a factory
    def unit_due(self, frame):
        self.later = set()
        for b in self.world.living():               # what came out of a factory since: the trace
            if b.owner == self.player and b.name.startswith('#made') and b.serial not in self.made:
                if not self.came(b):
                    self.later.add(b.made_by)   # out later in the tick: its factory busy till then (HOOKS 1)
                    continue
                self.made[b.serial] = frame
                self.trace.append((frame, 'out', b.template))
                self.give('fill_body', b)       # a body simunits does not know (HOOKS 6)
        self.order_units(frame)

    def factory_busy(self, f):
        """A job in its queue, or its last unit out later in the tick than the brain's frame (HOOKS 1)."""
        return self.systems.busy(f) or f.name in self.later

    def order_units(self, frame):
        """unit_q's units ordered at free, unpacked factories that make them: as they come out and the frame the AI
        wants one (bench aicr1c: brain f151, a Guardian out f312 = progress from f152)."""
        systems = self.systems
        for t in list(self.unit_q):
            free = [f for f in self.factories() if t in self.host.menu(f.template)
                    and frame >= self.made.get(f.serial, -10 ** 9) + self.host.unpack(f.template)
                    and not self.factory_busy(f)
                    and systems.can_build(self.player, t, f)]   # its tier there (review 1120aa: order_build's own test)
            if free and self.commands.do(Command(          # at the free one it picked, by serial (same-name 11-19b
                    'build', f'ai:{self.player}', player=self.player, template=t,   # N03: not the shortest queue,
                    target=free[0].name, args=(('target_serial', free[0].serial),)))[0]:   # one still unpacking)
                self.unit_q.remove(t)
