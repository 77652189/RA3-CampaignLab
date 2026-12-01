"""WeaponSetUpdate's data (step W1, ADR 0029, docs/engine/sim-modules.md): the
<Weapon> lines of each WeaponSlot* of a block, read from the template data port. Step W1 moves the readers of
simunits (read_fight's weapon per slot, weapon_sets, declared_weapons, template_weapons) and simcoverage.declared_picks
onto it, their answers unchanged; step W2 adds the module that holds a thing's weapons and slots. A WeaponTemplate is a
named resource of its own, not a module: simunits.weapon_table resolves the names these lines give.

The choices the readers make, here on the data (no weapon resolved -- that is the reader's, it knows the table):
- pick: per slot the PRIMARY_WEAPON line, else the slot's first (read_fight's and declared_weapons' choice);
- conditioned: some line names a status or an upgrade (weapon_sets reads nothing for a block set without one);
- counted: per slot, slots by kind (Hardpoint, Turret, HierarchicalTurret, Contained), the first line by Ordering
  (XML order among equals) with no Upgrade and no ObjectStatus, or with ConquerMetricsAlwaysCount (template_weapons:
  the skirmish AI's template rate)."""
import math
import re

from engine.kernel import factory, interfaces, module
from engine.ports import templates

UPGRADE_BIT = 'UPGRADE:'            # a <Weapon Upgrade="X"> line's need is the bit UPGRADE_BIT + x (lower case)
ORDERING = ('PRIMARY_WEAPON', 'SECONDARY_WEAPON', 'TERTIARY_WEAPON', 'QUATERNARY_WEAPON', 'QUINARY_WEAPON',
            'NO_WEAPON')            # the SDK's WeaponSlotType enumeration, the order the asset sorts a slot's lines by
COUNTED_KINDS = ('WeaponSlotHardpoint', 'WeaponSlotTurret', 'WeaponSlotHierarchicalTurret', 'WeaponSlotContained')
_SLOT = re.compile(r'<(WeaponSlot\w*)\b.*?</WeaponSlot\w*>', re.S)


class WeaponLine(module.ModuleData):
    """One <Weapon> line of a slot."""

    def __init__(self, ordering=None, template=None, status=frozenset(), forbidden=frozenset(), upgrades=(),
                 always=False, raw_status='', raw_upgrade=''):
        self.ordering = ordering        # Ordering (PRIMARY_WEAPON ...), None when not written
        self.template = template        # Template: the WeaponTemplate's name, None when not written
        self.status = status            # ObjectStatus: every bit
        self.forbidden = forbidden      # ForbiddenObjectStatus: none of them
        self.upgrades = upgrades        # Upgrade: the names written, in order
        self.always = always            # ConquerMetricsAlwaysCount="true"
        self.raw_status = raw_status    # ObjectStatus as written ('' when not), template_weapons' test
        self.raw_upgrade = raw_upgrade  # Upgrade as written

    @classmethod
    def parse(cls, head, inner=''):
        status, upgrade = templates.attr(head, 'ObjectStatus') or '', templates.attr(head, 'Upgrade') or ''
        return cls(templates.attr(head, 'Ordering'), templates.attr(head, 'Template'), frozenset(status.split()),
                   templates.words(head, 'ForbiddenObjectStatus'), tuple(upgrade.split()),
                   templates.attr(head, 'ConquerMetricsAlwaysCount') == 'true', status, upgrade).seal()

    @property
    def primary(self):
        return self.ordering == 'PRIMARY_WEAPON'

    @property
    def need(self):
        """The bits the line is held under: its ObjectStatus and an upgrade bit a name of its Upgrade."""
        return self.status | {UPGRADE_BIT + u.lower() for u in self.upgrades}

    @property
    def counts(self):
        """The skirmish AI's template rate may count it: ConquerMetricsAlwaysCount, or no Upgrade and no
        ObjectStatus."""
        return self.always or not self.raw_upgrade.strip() and not self.raw_status.strip()


class WeaponSlot(module.ModuleData):
    """One WeaponSlot* element: its kind (the tag) and its lines in XML order."""

    def __init__(self, kind='', lines=(), arc=None):
        self.kind = kind
        self.lines = lines
        self.arc = arc                  # TurretSettings (NaturalTurretAngle, MaxDeflectionAntiClockwise, ..Clockwise),
        #                                 radians; None: it turns all round (both deflections 180d, the default)

    @classmethod
    def parse(cls, head, inner=''):
        """head: the slot's tag; inner: the slot element's text."""
        turret = templates.child(inner, 'TurretSettings')
        deg = lambda name, d: math.radians(templates.num((templates.attr(turret, name) or d).rstrip('d')))
        arc = (deg('NaturalTurretAngle', '0'), deg('MaxDeflectionAntiClockwise', '180'),
               deg('MaxDeflectionClockwise', '180'))
        return cls(head, tuple(WeaponLine.parse(h, i) for h, i in templates.blocks(inner, 'Weapon')),
                   arc if min(arc[1:]) < math.pi else None).seal()

    def pick(self):
        """The PRIMARY_WEAPON line's template, else the first line's (None for a slot with no line)."""
        line = next((x for x in self.lines if x.primary), self.lines[0] if self.lines else None)
        return line.template if line else None

    def counted(self):
        """The first line by Ordering (XML order among equals) the AI's template rate counts, None if none."""
        rank = {o: i for i, o in enumerate(ORDERING)}
        return next((x for x in sorted(self.lines, key=lambda x: rank.get(x.ordering, 0)) if x.counts), None)


class WeaponSetUpdateData(module.ModuleData):
    def __init__(self, slots=()):
        self.slots = slots              # WeaponSlot per WeaponSlot* element, in XML order

    @classmethod
    def parse(cls, head, inner):
        return cls(tuple(WeaponSlot.parse(m.group(1), m.group(0)) for m in _SLOT.finditer(inner or ''))).seal()

    @classmethod
    def join(cls, datas):
        """A template's several blocks as one (WeaponSet.JOINED): their slots in block order."""
        return cls(tuple(s for d in datas for s in d.slots))

    def picks(self):
        """The template each slot holds by read_fight's rule (WeaponSlot.pick), the slots with none left out."""
        return [p for p in (s.pick() for s in self.slots) if p]

    def conditioned(self):
        """Some line names a status (needed or forbidden) or an upgrade."""
        return any(x.need or x.forbidden for s in self.slots for x in s.lines)

    def counted(self):
        """The line each slot gives the AI's template rate, slots by kind (COUNTED_KINDS), XML order within one."""
        return [x for k in COUNTED_KINDS for s in self.slots if s.kind == k for x in (s.counted(),) if x]


@factory.module('WeaponSetUpdate')
class WeaponSet(module.Module, interfaces.WeaponSet, interfaces.Create):
    """The weapons a thing holds and its slots (step W2; the fields `weapons` / `slots` the thing had, by the same
    names in the frame record). The host arms it when it makes the thing (Sim.add, simbody.fill: the template's
    weapons, simunits.fight, and slots, simunits.weapon_sets) and its modifier pass holds what the status picks
    (simmodifier). A thing whose template has no block and that is armed gets one attached (equip). No update of its
    own.
    Step W3: each weapon's firing state, before the host's dicts by (serial, weapon key) (Sim.clocks / pre_locks /
    fire_gate) -- the private model's Weapon keeps its reload and pre-attack clocks per weapon too. The host's fight
    still decides when (Sim.shots_due, Sim.first_shot, simdamage.deal); this keeps what it decided. Not in the frame
    record (the host's dicts never were: RECORDED leaves them out)."""
    DATA = WeaponSetUpdateData
    JOINED = True       # review r P2: two blocks (a child adding a set of another id) make one module, armed with what
    #                     the readers read walking every block (INFERRED: how the game fires two sets is unmeasured)
    STATE =('weapons', 'others', 'slots', 'clocks', 'pre_locks', 'fire_gate', 'boosts', 'created_frame')
    RECORDED = ('weapons', 'slots')
    weapons = []        # the held weapons (never changed in place: a new list each write)
    others = ()         # per held weapon its slot's other lines the status allows (simunits.pick_weapons' lines;
    #                     engine.orders.target.picks fires the first that takes the target), () : none
    slots = None        # simunits.weapon_sets' slots, None: the weapons are fixed
    clocks = None       # weapon key (a keyless one: its slot) -> [this cycle's start, the last window with a target]
    #                     (Sim.shots_due; made on the first)
    pre_locks = None    # weapon key -> (target, second): a PER_TARGET weapon's last target and when its first shot at
    #                     it is due (Sim.first_shot)
    fire_gate = None    # target serial -> no fire dealt at it before this second (simdamage.deal). INFERRED: one gate
    #                     per shooter and target, its other weapons on that target wait with it (first_shot)
    boosts = None       # weapon key -> its next volley's damage factor (start_clip: a charged shot's; spend_boost)
    created_frame = 0   # map placements are created at frame 0 (engine_fire: timers, shift, late)

    def on_create(self, frame):
        self.created_frame = frame

    def on_build_complete(self):
        pass

    def held(self):
        return self.weapons

    def choices(self):
        return self.slots

    def arm(self, weapons, slots, others=()):
        self.weapons, self.slots, self.others = weapons, slots, others

    def hold(self, weapons, others=()):
        self.weapons, self.others = weapons, others

    def lines(self, i):
        """Held weapon `i` and its slot's other lines (others), in the order the slot tries them."""
        return (self.weapons[i],) + (self.others[i] if i < len(self.others) else ())

    def faces(self, i, bearing):
        """Held weapon `i`'s slot (the next slot in order naming its template) turns to `bearing` within its arc
        (WeaponSlot.arc), or no slot's arc of a held weapon does (INFERRED: the body turns, unread). A439
        engine_kingbits: the Mecha King's three katanas (0 / 120 / 240 d, +-5 / 55 / 55) cut one at a time."""
        slots = self.data.slots if self.data is not None else ()
        if not any(s.arc for s in slots):
            return True
        arcs, j = [], 0
        for w in self.weapons:
            while j < len(slots) and all(x.template != w.get('weapon_key') for x in slots[j].lines):
                j += 1
            arcs.append(slots[j].arc if j < len(slots) else None)
            j += 1

        def inside(arc):
            d = (bearing - arc[0] + math.pi) % (2 * math.pi) - math.pi
            return -arc[2] <= d <= arc[1]
        return arcs[i] is None or inside(arcs[i]) or not any(a and inside(a) for a in arcs)

    def clip_clock(self, key):
        return (self.clocks or {}).get(key)

    def first_clip_ready(self, weapon, target, frame, t):
        """The first load runs from creation. A target already aimed at still waits its pre-attack after the load."""
        load = weapon.get('first_clip_frames', 0)
        if not load:
            return None
        ready = self.created_frame + load
        pre_frames = weapon.get('first_clip_target_pre', 0)
        lock = self.pre_lock(weapon.get('weapon_key')) if pre_frames else None
        if lock and lock[0] is target:
            load_time = t + (ready - frame) / 15
            if lock[1] - pre_frames / 15 <= load_time + 1e-6:
                ready += pre_frames
        return ready

    def set_clip_clock(self, key, clock):
        if self.clocks is None:
            self.clocks = {}
        self.clocks[key] = clock

    def start_clip(self, key, weapon, t, old, cycle, pitch=0.0, *, just_loaded=False):
        """Start the clip clock one frame after aim, or on the frame the first load finishes under an active aim.
        AimWeapon can add time at a high `pitch`. ChargeWeaponUpdate moves the start back by the charged share of
        preattack (whole frames) and holds the shot's damage boost."""
        aim = self.thing.find(interfaces.Aim)
        delay = (0 if just_loaded else 1) + (aim.hold(pitch) if aim is not None else 0)
        c = [t + delay / 15, t]
        charge = self.thing.find(interfaces.Charge)
        if charge is not None:
            cut, factor = charge.spend(t, old[0] + cycle if old else None)
            if weapon.get('sched'):
                c[0] -= round(weapon['sched'][0] * cut * 15) / 15
            self.boosts = {**(self.boosts or {}), key: factor}
        return c

    def spend_boost(self, key):
        """The damage factor of weapon `key`'s volley now, spent (start_clip's; 1.0: none)."""
        factor = (self.boosts or {}).get(key, 1.0)
        if self.boosts and key in self.boosts:
            self.boosts = {k: v for k, v in self.boosts.items() if k != key}
        return factor

    def pre_lock(self, key):
        return (self.pre_locks or {}).get(key)

    def lock_on(self, key, target, ready):
        if self.pre_locks is None:
            self.pre_locks, self.fire_gate = {}, {}
        self.pre_locks[key] = (target, ready)
        self.fire_gate[target.serial] = ready

    def gate_until(self, target):
        return (self.fire_gate or {}).get(target.serial, 0.0)


def equip(world, thing, weapons, slots, frame=None, others=()):
    """Arm `thing` (WeaponSet.arm): its module, one attached (World.attach) when its template has no block and it
    has weapons or slots to hold. -> the module, None for a thing with neither and no block."""
    m = thing.find(interfaces.WeaponSet)
    if m is None:
        if not weapons and slots is None:
            return None
        m = world.attach(thing, 'WeaponSetUpdate', frame)
        m.on_create(world.frame if frame is None else frame)
    m.arm(weapons, slots, others)
    return m


def of(world, thing, frame=None):
    """`thing`'s WeaponSet, one attached (World.attach) to a thing that has none -- a weapon made by hand in a test
    fires too (its held weapons stay the default [], as the thing's were)."""
    return thing.find(interfaces.WeaponSet) or world.attach(thing, 'WeaponSetUpdate', frame)


def gate(shooter, target):
    """The second before which `shooter` deals no fire at `target` (first_shot's PER_TARGET wait), 0.0: none."""
    m = shooter.find(interfaces.WeaponSet)
    return m.gate_until(target) if m is not None else 0.0


def boost(shooter, weapon):
    """The damage factor of `shooter`'s volley of `weapon` now (WeaponSet.spend_boost: a charged first shot's), spent;
    1.0 for a shooter without a WeaponSet."""
    m = shooter.find(interfaces.WeaponSet)
    return m.spend_boost(weapon.get('weapon_key')) if m is not None else 1.0


def read(blocks):
    """The data of each WeaponSetUpdate block the template data port gives ([(attributes text, inner XML)])."""
    return [WeaponSetUpdateData.parse(*b) for b in blocks]


def armed(weapon):
    """A resolved weapon (simunits._resolve's dict) that can hurt (damage, a second damage, a DOT, a lift or a hook) and
    reach (range > 0): a gun (an attach too: engine_attachterror a; a shell that is the shooter itself too: the burst
    drone leaps with its nugget deleted, engine_burst a; a power call alone too: the Sudden transport's disguiser,
    engine_acts_dsg d, A443, see power_only); the target painter (a power call with modifiers) is not one."""
    return bool(weapon and (weapon['dps'] > 0 or weapon.get('sdps', 0) > 0 or weapon.get('dot') or weapon.get('lift')
                            or weapon.get('grapple') or weapon.get('attach') or weapon.get('self_shell')
                            or power_only(weapon))
                and weapon['range'] > 0)


def power_only(weapon):
    """A weapon whose payload is a power call alone (no damage, no modifier): fired on an order's target only, never
    on one taken by itself (orders/target.picks; A443 INFERRED: no bench reads an idle spy, AutoAcquireEnemiesWhenIdle
    YES, beside a foe, so it keeps the old idle behaviour). A carrier's drone launcher too (A463; engine_slaughter_u
    d: a quiet Athena, the other OCL-only gun, picks no plant 350 off)."""
    drones = weapon.get('drones')   # a launcher's AI warning does not stop it (engine_slaughter_liberty l, A476)
    rest = [e for e in weapon.get('unmodeled_effects', ()) if not (drones and e == 'InformTargetNugget')]
    return bool((weapon.get('special_powers') or drones) and not weapon['dps'] > 0 and not rest
                and not weapon.get('hit_modifiers') and not (weapon.get('inform') and not drones))  # Natasha's bomber call: not this
