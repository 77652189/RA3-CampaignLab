"""Production (sim.Sim.production; S7b): the factories' queues by the factory's serial, run a frame at a time (due),
and what the ports and the host ask of them -- the AI whether one is idle, the UI its jobs, the proxy what the player
still owes; and the builders' structures (at_site, pack, put_down: an MCV, an engineer's core, a yard packing).
Sim.order_build picks the factory and queues (queue), the exchange file's simbattlefield sets a factory's queue (put);
the host lends the money, the build frames (its power), what a done job makes (a unit out of the door, an upgrade),
the removal of a replaced builder and the EMP book. Rows come out read only (readonly.view)."""
import math

import numpy as np

import engine.world.handle as simworld
from engine.data import units as simunits
from engine.kernel import interfaces
from engine.objects import modifier as simmodifier
from engine.ports import templates
from engine.ports.readonly import view

REPLACE_FRAMES = 6             # a ReplaceSelfSpecialAbility at its point: the replacement 6 frames on (engine_build a)

PEERS = frozenset({'wallet', 'build_frames', 'upgrade_done', 'produce_out', 'banned', 'unit_construction_disabled',
                   '_life', 'emp_book', 'script_disabled'})


def f32(x):
    return float(np.float32(x))


def snap(own, bodies, template, x, y):
    """AssistedPlacementBehavior (A444, bench engine_assistplace_e b): a click within SnappingDistance of a pad -- a
    RequirementObjectFilter Include object's AssistedPlacementInfoBehavior SuggestedOffset, turned with it -- goes to
    the nearest pad, facing its object (FACING_TOWARDS; FACING_AWAY the other way); without the module it stays, its
    facing default. (x, y, angle or None). INFERRED: the pad exactly, the facing unstepped; ALLOW_SHROUDED, Rule and
    Exclude not read."""
    hint = simunits.module_blocks(template, 'AssistedPlacementBehavior', own)
    if not hint:
        return x, y, None
    head, inner = hint[0]
    kinds, pads = templates.words(templates.child(inner, 'RequirementObjectFilter'), 'Include'), []
    for b in bodies:
        info = simunits.module_blocks(b.template, 'AssistedPlacementInfoBehavior', own) \
            if b.alive and kinds & set(b.kinds) else ()
        if info:
            off = templates.child(info[0][1], 'SuggestedOffset')
            ox, oy = (templates.num(templates.attr(off, k)) for k in 'xy')
            dx, dy = ox * math.cos(b.angle) - oy * math.sin(b.angle), ox * math.sin(b.angle) + oy * math.cos(b.angle)
            pads.append((math.hypot(b.x + dx - x, b.y + dy - y), b, dx, dy))
    d, b, dx, dy = min(pads, key=lambda p: p[0], default=(math.inf, None, 0, 0))
    if d > templates.num(templates.attr(head, 'SnappingDistance')):
        return x, y, None
    away = math.pi if 'FACING_AWAY' in templates.words(head, 'PlacementHint') else 0.0
    return b.x + dx, b.y + dy, math.atan2(-dy, -dx) + away


class Peers:
    """What production may reach on its host (the Sim): the names in PEERS, read when used."""
    __slots__ = ('host',)

    def __init__(self, host):
        object.__setattr__(self, 'host', host)

    def __getattr__(self, name):
        if name not in PEERS:
            raise AttributeError(f'simproduce.Peers: {name} is not lent (PEERS)')
        return getattr(self.host, name)


class Production:
    def __init__(self, world, peers, relation_items):
        self.world, self.peers = world, peers
        self.relation_items = relation_items
        self.queues = {}                # factory serial -> [job] (Sim.order_build's), in the order first queued
        self.produced_to = None         # the last frame due ran
        self.placing = []               # (frame, structure, owner, team, x, y, by): a builder's, to put down (R5)
        self.pack_hold = {}             # a yard packing's frames held after, by serial (review 1119p #3: unsorted)
        self.gifts = []                 # (due, unit, owner, x, y, team): free units brought, out when due (bring)
        self.fresh = []                 # (serial, job) queued since due last ran (catch_up)

    @property
    def own(self):                     # the mission's own XML, the host's (one read point)
        return self.world.own

    def _factory(self, serial):
        return simworld.held(self.world, self.world.world.numbered.get(serial))

    def queue(self, serial, job):
        """Sim.order_build's job at the end of the factory's queue."""
        self.queues.setdefault(serial, []).append(job)
        self.fresh.append((serial, job))

    def put(self, serial, jobs):
        """The factory's queue set to `jobs` (simbattlefield's file), last in the order; none: no queue."""
        self.queues.pop(serial, None)
        if jobs:
            self.queues[serial] = jobs

    def due(self, frame):
        """Each factory's queue up to `frame`, a frame at a time: the first job not yet full goes on 100 / frames
        (single float, so a 150-frame build fills at the 151st), paying up to ceil(cost x progress / 100) -- a frame
        the owner cannot pay the difference stands still; only the queue's head is built, so the next job starts the
        frame the one before leaves (an upgrade the frame after it fills, a unit at the door: bench engine_unitban a,
        the second engineer 10 frames late); a full one comes out DoorOpeningTime later at the factory's UnitCreatePoint (turned with it), on the factory's team,
        and walks to its NaturalRallyPoint (bench 2026-11-05 engine_production a-d: 150 / 151 frames, 54 paid at
        the 16th, a 250 budget stalls at 3 left, out 10 frames after full). A banned unit's job
        (ALLOW_DISALLOW_ONE_BUILDING 0) stands, keeps what it paid and goes on when let go -- not cancelled, not
        refunded (bench 2026-11-09 engine_production g). A factory a script disabled (NAMED_SET_DISABLED, any type)
        pays nothing and makes nothing, click or press (bench engine_baseban e; its queue kept: INFERRED). A factory gone takes its queue (keyed by serial: O31)."""
        start = frame if self.produced_to is None else self.produced_to + 1
        self.produced_to, self.fresh = frame, []
        if not self.queues:
            return
        for fr in range(start, frame + 1):
            for serial in list(self.queues):
                self._step(serial, fr)

    def catch_up(self, owner, frame):
        """The owner's jobs queued since due last ran, each while it heads its factory's queue, built on from `frame` + 1
        to the frame due reached: an order the AI gave at `frame` after the world had run the whole DT tick (it is
        ticked frame by frame after) starts the frame after it was given, as one given between the frames does (bench
        aicr1c / aicr3c 12-10: a Guardian ordered f151 is out f312, 161 frames a Guardian; without it 165)."""
        if self.produced_to is None:
            return
        mine = [(s, j) for s, j in self.fresh if j['owner'] == owner]
        self.fresh = [(s, j) for s, j in self.fresh if j['owner'] != owner]
        for serial, job in mine:
            for fr in range(frame + 1, self.produced_to + 1):
                if not (q := self.queues.get(serial)) or q[0] is not job:
                    break               # gone (cancelled, or a job ahead of it)
                self._step(serial, fr)

    def _step(self, serial, fr):
        """Frame `fr` of one factory's queue (due's rules)."""
        peers = self.peers
        wallet, f, q = peers.wallet, self._factory(serial), self.queues[serial]
        if f is None or not f.alive or not q:
            del self.queues[serial]
            return
        if serial in peers.script_disabled:
            return                      # NAMED_SET_DISABLED on: nothing paid, nothing out (engine_baseban e)
        create, rally, door = simunits.exit_of(f.template, self.own)
        for job in [j for j in q if j['full'] is not None and fr >= j['full'] + (0 if 'upgrade' in j else door)
                    and not self.waits(f, j)]:
            if not wallet.instal(job['owner'], job, 100.0):
                continue                # a file's full job not paid up (simbattlefield) waits for its rest
            q.remove(job)
            if 'upgrade' in job:
                peers.upgrade_done(f, job)
            else:
                peers.produce_out(f, job, create, rally)
        job = q[0] if q and q[0]['full'] is None else None   # one at the door holds the line
        if job is None or self.held(job):
            return                      # banned: the first job stands, paid so far kept, the queue behind it too
        step = f32(100.0 / peers.build_frames(job['secs'], job['owner']))
        nxt = f32(job['progress'] + step)
        if not wallet.instal(job['owner'], job, nxt):
            return
        if job['progress'] == 0.0 and 'upgrade' not in job:
            job['academy_friendships'] = self._academy_friendships(job['owner'])
        job['progress'] = nxt
        if nxt >= 100.0:
            job['full'] = fr

    def waits(self, f, job):
        """A yard's structure (CONSTRUCTION_YARD_CONSTRUCT) full in the queue waits there to be placed, holding the line
        (bench engine_place a: the Allied plant full at s13.7, none until the place click)."""
        return job['template'] in simunits.menu(f.template, self.own, f.upgrades, yard=True)

    def place(self, owner, template, x, y):
        """The player's place click (A444): the full `template` waiting at the head of one of owner's yards' queues
        taken off; (its name, x, y, angle or None) where it goes (snap), the wall pieces it joins (wall); None: none waits."""
        for serial, q in self.queues.items():
            f = self._factory(serial)
            if f is not None and q and q[0]['owner'] == owner and q[0]['template'] == template and \
                    q[0]['full'] is not None and self.waits(f, q[0]):
                q.pop(0)
                bodies = list(self.world.bodies.values())
                spot = snap(self.own, bodies, template, x, y)
                return (simworld.free_name(self.world, '#placed', template),) + spot + (
                    self.wall(bodies, owner, template, *spot[:2]),)
        return None

    def wall(self, bodies, owner, template, x, y):
        """A589: a player's wall hub set down round(d / its width) - 1 cells (1 .. MaxNumSegments) from the owner's
        nearest hub of its template is joined by that many of the filter's other template, evenly between, each paid
        its cost: [(name, template, x, y)] (engine_wallinit wallbuildon d / wallmax10: 2 for 20, 9960; wallmax1 and no
        module: none, 9980). INFERRED: the nearest hub (the drag's start in the game), the spots (wallmax10's far
        middle area saw none), none when the money is short."""
        wall = simunits.wall_builder_start(template, self.own)
        hubs = [b for b in bodies if b.alive and b.owner == owner and b.template == template]
        if not (wall and wall['connect'] and hubs):
            return []
        hub = min(hubs, key=lambda b: math.hypot(b.x - x, b.y - y))
        n, piece = round(math.hypot(hub.x - x, hub.y - y) / (2 * hub.radius or 1)) - 1, wall['connect'][0]
        cost, wallet = n * simunits.production(piece, self.own)[0], self.peers.wallet
        if not 0 < n <= wall['max'] or wallet.held(owner) < cost:
            return []
        wallet.charge(owner, cost)
        return [(simworld.free_name(self.world, '#placed', f'{piece} {i}'), piece,
                 hub.x + (x - hub.x) * i / (n + 1), hub.y + (y - hub.y) * i / (n + 1)) for i in range(1, n + 1)]

    def jobs(self, serial):
        """The factory's jobs in order, read only ({'template', 'owner', 'cost', 'secs', 'progress' (per cent,
        float32), 'paid', 'full' (the frame it filled or None)}, an upgrade's also 'upgrade', 'kind'); () for none."""
        return view(self.queues.get(serial, ()))

    def busy(self, serial):
        """Whether the factory has a job queued."""
        return bool(self.queues.get(serial))

    def _academy_friendships(self, owner):
        return frozenset(pair for pair, relation in self.relation_items()
                         if owner in pair and relation == 'Friend')

    def initialize_recruit(self, factory, recruit, living, job):
        recruit.team, recruit.angle = factory.team, factory.angle
        friendships = job.get('academy_friendships')
        if friendships is None:        # an already-progressed job loaded from a battlefield snapshot
            friendships = self._academy_friendships(recruit.owner)
        for upgrade in self._academy_upgrades(factory, recruit.owner, living, friendships):
            simmodifier.upgrade(self.world, recruit, upgrade, True)

    def _academy_upgrades(self, factory, owner, living, friendships):
        """X65: one captured academy makes the owning player's new barracks recruit a veteran.

        X78: losing the sole academy before ordering stops the recruit's grant.
        X85: transferring the sole captured academy before ordering moves the grant to its new owner.
        X86: transferring it during payment also leaves the previous owner's recruit regular.
        X87: two captured stock academies owned by the same player make the recruit elite.
        X88: three captured stock academies owned by the same player make the recruit heroic.
        X89: four captured stock academies still make the recruit heroic.
        X90: a preowned stock academy without a capture gives no rank.
        X91: one captured stock academy also promotes a mutually friendly player's recruit.
        X92: script-transferring a neutral stock academy grants rank without engineer capture.
        X93: one-way friendship from academy owner to recruit owner is enough;
        friendship in the reverse direction alone gives no rank.
        X94: flipping that friendship once after payment begins leaves the recruit's
        eligibility as it was before the flip.
        X95: one active stock academy per player gives both fresh recruits elite
        rank for mutual friends and veteran rank for mutual enemies.
        X96: with that split pair, friendship in either direction gives both elite.
        X97–X98: three matching active academies split two to one give both heroic
        with friendship in either direction; mutual enemies use their own academies.
        X99: three matching active academies under one owner also give a mutual ally
        without academies heroic rank. A mutual enemy gets no grant.
        X100: for those three academies, friendship from the academy owner alone
        is sufficient. Friendship from the recruit owner alone gives no grant.
        X101: two matching active academies under one owner give a mutual ally
        without academies elite rank. A mutual enemy gets no grant.
        X102: two matching active academies also stack for a player with no
        academy when only the academy owner sets friendship.
        X103: four matching active academies under one owner grant heroic rank
        to a mutual ally without academies.
        X104: with four academies under one owner, friendship from that owner
        alone also grants heroic rank to a recruit whose owner has no academy.
        X105: four matching active academies split three to one give both mutual
        allies heroic rank. Mutual enemies use their own academies.
        X106: either direction of one-way friendship also gives both heroic rank
        in the three-to-one split.
        X107–X108: four matching active academies split two to two stack with
        friendship in either direction. Mutual enemies use their own academies.
        INFERRED: sample friendship at first production progress (at exit for loaded
        jobs without a sample), check the living academy owner at exit, and translate
        each reached tier once. Exact sampling, other shared counts or configurations,
        other inactive transfers, mixed tables and five or more academies are gaps.
        """
        academies = [(body.owner, tiers) for body in living if 'GRANTS_VETERANCY' in body.kinds
                     for academy in body.find(interfaces.CaptureVeterancy)
                     if (tiers := academy.active_tiers()) is not None]
        grants = [tiers for holder, tiers in academies if holder == owner]
        holders = {holder for holder, _ in academies}
        split_stack = (bool(grants) and len(holders) == 2
                       and all(tiers == grants[0] for _, tiers in academies)
                       and 2 <= len(academies) <= 4)
        shared = [tiers for holder, tiers in academies if holder != owner
                  and ((holder, owner) in friendships or (split_stack and (owner, holder) in friendships))]
        if not grants:
            same_owner_stack = (len(shared) == len(academies) and 2 <= len(shared) <= 4
                                and all(academy == academies[0] for academy in academies))
            if len(shared) != 1 and not same_owner_stack:
                return
            grants = shared
        elif split_stack or (len(grants) == len(shared) == 1 and grants[0] == shared[0]):
            grants += shared
        ownership = len(grants)
        if not 1 <= ownership <= 4:
            return
        reached = {upgrade for amount, upgrade in grants[0] if amount in range(1, ownership + 1)}
        for _, production in simunits.module_blocks(factory.template, 'ProductionUpdate', self.own):
            for _, upgrades in templates.blocks(production, 'GiveUpgradeToProduced'):
                for rule, _ in templates.blocks(upgrades, 'UpgradeTranslate'):
                    grant = templates.attr(rule, 'RequiredUpgrade')
                    if grant and grant in reached:
                        reached.remove(grant)
                        yield templates.attr(rule, 'ProvidedUpgrade')

    def owed(self, player):
        """What the player's queued jobs will still take (due pays frame by frame)."""
        return sum(j['cost'] - j['paid'] for q in self.queues.values() for j in q if j['owner'] == player)

    def buying(self, player, upgrade):
        """Whether an upgrade (lower case) is queued for the player anywhere."""
        return any(j.get('upgrade', '').lower() == upgrade for q in self.queues.values() for j in q
                   if j['owner'] == player)

    def admits(self, f, template):
        """Whether factory f takes an order for `template` (Sim.order_build): a LIMITED_PRODUCTION_AIRCRAFT only while
        f's ParkingPlaceBehavior spots (engine/modules/parking.py; none: 0) outnumber the planes of that kind it made
        still alive and those in its queue (bench engine_parking: 4 of 5 presses made, none without the module)."""
        kind = 'LIMITED_PRODUCTION_AIRCRAFT'
        if kind not in simunits.stats(template, self.own)['kinds']:
            return True
        kept = sum(1 for b in self.world.bodies.values() if b.alive and b.made_by == f.name and kind in b.kinds) + sum(
            1 for j in self.queues.get(f.serial, ()) if kind in simunits.stats(j['template'], self.own)['kinds'])
        return kept < sum(p.spots for p in f.find(interfaces.Parking))

    def held(self, job):
        """A unit job not full that stands for a ban: its unit off the owner's menu (ALLOW_DISALLOW_ONE_BUILDING 0) or
        the owner's unit construction disabled -- paid so far kept, the queue behind it too; an upgrade's never.
        The global gate was measured with AlliedEngineer only (bench 2026-11-09 engine_production g): applying it to
        other unit templates is INFERRED; upgrade queues and UI request eligibility are not measured."""
        return job['full'] is None and 'upgrade' not in job and (
            (job['owner'], job['template'].lower()) in self.peers.banned
            or job['owner'] in self.peers.unit_construction_disabled)

    def at_site(self, b, walked):
        """R5: a builder within his stand of the spot he was told to build at stops; the structure is made there the
        frame after he got there (`walked` this tick before that: bench 2026-11-07 engine_life, the ice core one frame
        after an order given within range). False while he is still short of it."""
        structure, (x, y), stand = b.building
        if math.hypot(b.x - x, b.y - y) > stand + 1e-6:
            return False
        if getattr(b, 'unpack_here', False):    # order_unpack here=True: the structure where b stands (D157)
            x, y = b.x, b.y
        world = self.world
        got = world.frame_now() + (math.ceil(round(walked / b.speed * simunits.LIFE_FPS, 6)) if walked else 0)
        self.placing.append((got + (REPLACE_FRAMES if b.replace else 1), structure, b.owner, b.team, x, y, b))
        b.building, b.path, b.dest = None, [], None
        world.note('技能', f'{world.label(b)} 到位，造 {structure}')
        return True

    def pack(self, b, into, frames, hold):
        """A yard packing (a script's button): b turns into `into` `frames` on, standing still `hold` frames after."""
        self.pack_hold[b.serial] = hold
        self.placing.append((self.world.frame_now() + frames, into, b.owner, b.team, b.x, b.y, b))   # by the thing

    def bring(self, due, structure, owner, x, y, team):
        """A structure the skirmish AI's yard set down whole brings its free unit -- a refinery its miner, by name
        (INFERRED, bench aiopen 采矿车) -- out at `due` (its UnpackTime on, the giver's: bench aiopen 667 = refinery
        + 60), at (x, y) on `team` (the giver works the spot out); another structure nothing."""
        if 'REFINERY' in simunits.stats(structure, self.own)['kinds']:
            unit = structure.replace('Refinery', 'Miner')
            if simunits.table().get(unit.lower()):
                self.gifts.append((due, unit, owner, x, y, team))

    def brought(self, frame, owner):
        """The owner's free units due by `frame` made, in the order brought (its giver's tick asks: Brain.later_due)."""
        world, out = self.world, []
        for g in [g for g in self.gifts if g[0] <= frame and g[2] == owner]:
            self.gifts.remove(g)
            _, t, _, x, y, team = g
            out.append(world.add(simworld.free_name(world, '#ai', t), t, owner, x, y, by='skirmish AI',
                                 at=world.t, team=team))
        return out

    def put_down(self, frame):
        """The structures builders (the things that got there) put down by `frame` (at_site, pack); a replaced one
        gone. Its own frame phase (simloop's build), apart from the factories' due."""
        world = self.world
        for d in [d for d in self.placing if d[0] <= frame]:
            del self.placing[next(i for i, e in enumerate(self.placing) if e is d)]
            _, structure, owner, team, x, y, was = d
            by = was.name
            if was.replace:                         # engine_unpack: the replacement takes its name and health share
                bodies = world.bodies
                if not was.alive or bodies.get(by) is not was:
                    continue
                share = was.hp / was.max_hp if was.max_hp else 1.0
                self.peers._life().delete(world, was, f'展开成 {structure}')
                bodies[simworld.free_name(world, '#packed', by)] = bodies.pop(by)
                n = world.add(by, structure, owner, was.x, was.y, by=by, at=world.t)
                n.set_hp(n.max_hp * share, tell=False)
                hold = self.pack_hold.pop(was.serial, 0)
                if hold:                    # DISABLE_NEW_OBJECT_DURING_UNPACK: stands still (engine_pack), as EMP'd
                    self.peers.emp_book()[n.serial] = world.frame_now() + hold
            else:
                n = world.add(simworld.free_name(world, '#built', f'by {by}'), structure, owner, x, y, by=by, at=world.t)
            n.team = team
            if world.blocks(n):
                world.reblock()
