"""AttachUpdate (bench engine_attach a; moved from simunits.attach_modules in step M7, ADR 0029,
docs/engine/sim-modules.md 4): what an AttachNugget of its thing's weapon may stick it to -- the direct teleport /
stick / status subset only.

A block is supported when it has no inner XML, its Flags hold STICK_TO_PARENT and TELEPORT and nothing beyond those
and ONE_ATTACH_PER_PARENT, and its attributes are no more than id, Flags, Range, CloseEnoughRange, ParentStatus and
AttachedObjectStatus; anything else is False (unsupported), so recognising a module id cannot silently implement
leech, death, repair, idle-detach or autonomous scanning. Several inherited groups and the distance boundary are
unbenched. Who attaches by a nugget stays outside (the combat family's AttachNugget: simdamage, reading the rules
through the body's attachment_rules forward; the attachments themselves: Sim.attachments).

One more shape, the retail repair drone's (BaseRepairDrone, REPAIR: the whole block compared), is an update of its own
(E66 / E181, checks/engine_assignslaves.py): a drone holding none takes the nearest hurt vehicle / aircraft of its
owner or a friendly player within Range of its slaver that no other drone or AssignSlaves dispatch mends (BOOBY_TRAPPED ones first), marks
it TARGETED_FOR_REPAIR, after InitialAttachDelay plus the straight flight to the geometry-adjusted CloseEnoughRange attaches (the
parent UNDERGOING_REPAIR, the drone ATTACHED, riding it), mends it its PassiveAreaEffectBehavior's
HealingPointsPerSecond once a SurveyDelayFrames (20: 26.7 HP a pulse, E235 d) and lets go -- both statuses cleared -- once it is whole, dead, ineligible or out of Range
of the slaver. An AssignSlaves press sends an idle one the same way (send). Constant flight speed, planar
geometry and acquisition from the simulator's idle position are INFERRED (E988 observed approach from patrol).
E989 measured the repair owner's Friend check at acquisition. E990 observed continued repair after Friend became
Neutral during healing. Scanning every frame, nearest as best, and diplomacy changes before attachment or to Enemy
are INFERRED."""
import math
import re
import xml.etree.ElementTree as ET

from engine.kernel import factory, interfaces, module
from engine.ports import templates

FLAGS = frozenset({'STICK_TO_PARENT', 'TELEPORT'})
MORE_FLAGS = frozenset({'ONE_ATTACH_PER_PARENT'})
ATTRS = frozenset({'id', 'Flags', 'Range', 'CloseEnoughRange', 'ParentStatus', 'AttachedObjectStatus'})
KEEP = ('Range', 'InitialAttachDelay')     # free: the war factory's drone 200 / 0.25 s, the crane's 300 / 4 s
REPAIR = dict(CloseEnoughRange='20.0', ParentStatusToPrefer='BOOBY_TRAPPED',
              ParentStatus='TARGETED_FOR_REPAIR', ParentStatusAttached='UNDERGOING_REPAIR',
              ForbiddenParentStatus='NOT_IN_WORLD', Flags=frozenset(
                  'STICK_TO_PARENT DETACH_WHEN_PARENT_OUT_OF_SLAVE_RANGE PARENT_MUST_BE_FULL_HEALTH_TO_DETACH '
                  'SCAN_FOR_NEW_PARENT_WHEN_DETACHED FIND_BEST_PARENT UNCONTAINED_ONLY ONE_ATTACH_PER_PARENT '
                  'USE_GEOMETRY DETACH_WHEN_PARENT_HEALED'.split()))
REPAIR_KIDS = [('ObjectFilter', dict(Rule='ANY', Include='VEHICLE AIRCRAFT HUGE_VEHICLE',
                                     StatusBitFlagsExclude='NOT_IN_WORLD', Relationship='ALLIES'), 0)]
# the retail Terror Drone's block (SovietScoutVehicle; engine_attachterror a): attaches like the simple shape and its
# child dies with a parent killed by another (a script's NAMED_KILL) and with a parent UNDERGOING_REPAIR unless the
# child itself is UNDER_IRON_CURTAIN (engine_attachterror f / g; the parent's curtain does not spare it); a parent it eats
# itself (INTERNAL_DESTRUCTION) frees it to take the next car (h). Bounce and unmanned detach are not modelled (gap)
TERROR = dict(ParentStatus='VEHICLE_ATTACHED BOOBY_TRAPPED', CloseEnoughRange='5', Range='10',
              AttachedObjectStatus='IGNORE_AI_COMMAND ENCLOSED NON_AUTOACQUIRABLE UNATTACKABLE',
              AttachedModelConditions='HIDDEN', Flags=frozenset(
                  'ONE_ATTACH_PER_PARENT STICK_TO_PARENT ADD_BOUNCE_TO_PARENT DIE_WHEN_PARENT_HAS_FORBIDDEN_STATUS '
                  'DIE_WHEN_PARENT_DIES_FROM_NOT_ME TELEPORT DETACH_WHEN_PARENT_UNMANNED'.split()),
              ParentDeathTypeToListenFor='INTERNAL_DESTRUCTION', ParentOwnerAttachmentEvaEvent='UnitInfected',
              ForbiddenParentStatus='UNDERGOING_REPAIR', IgnoreForbiddenParentStatusStatus='UNDER_IRON_CURTAIN',
              BounceTimeout='0.5s')
TERROR_KIDS = [('ObjectFilter', dict(Rule='ANY', Include='VEHICLE', Relationship='ENEMIES ALLIES NEUTRAL'), 0)]
# the retail Tanya C4 block (AlliedCommandoTech1; engine_attachc4 a / b): ParentStatus goes on the parent at the hit even
# when ForbiddenParentStatus then refuses the link (a: MARCH_OF_DEATH without ATTACHED; b, the attribute deleted: the
# link). DETACH_WHEN_IDLE and the detonation's owner modifier are not modelled; the parent's death frees the child
C4 = dict(CloseEnoughRange='1', Range='5', ParentStatus='MARCH_OF_DEATH',
          AttachedObjectStatus='IGNORE_AI_COMMAND ENCLOSED NON_AUTOACQUIRABLE UNATTACKABLE',
          AttachedModelConditions='HIDDEN',
          Flags=frozenset('ONE_ATTACH_PER_PARENT STICK_TO_PARENT TELEPORT DETACH_WHEN_IDLE'.split()))
C4_KIDS = [('ObjectFilter', dict(Rule='ANY', Include='STRUCTURE VEHICLE', StatusBitFlagsExclude='AIRBORNE_TARGET',
                                 Relationship='ENEMIES ALLIES NEUTRAL'), 0)]
# the retail magnetic mine's block (SovietMagneticBomb; engine_attachmine a / b): its own FireWeaponUpdate's area attach
# (combat/attach.around) picks the parent, this filter too; nothing on the parent, ATTACHED on the mine
MINE = dict(Range='10', Flags=frozenset('STICK_TO_PARENT USE_GEOMETRY TELEPORT'.split()))
MINE_KIDS = [('ObjectFilter', dict(Rule='ANY', Include='VEHICLE STRUCTURE', Exclude='AIRCRAFT'), 0)]
# the retail burst drone's block (JapanScoutInfantry; engine_burst a, A441): ATTACHED and NON_AUTOACQUIRABLE on the
# drone, VEHICLE_ATTACHED on the parent; leech, move-order detach and the detach FX are not modelled (gap)
DRONE = dict(AttachedObjectStatus='NON_AUTOACQUIRABLE NO_COLLISIONS', ParentStatus='VEHICLE_ATTACHED',
             CloseEnoughRange='5.0', DetachFXList='FX_JAP_BurstDrone_Detach', Flags=frozenset(
                 'ONE_ATTACH_PER_PARENT TELEPORT TELEPORT_AND_ALIGN_WITH_PARENT STICK_TO_PARENT '
                 'LEECH_DAMAGE_FROM_PARENT MOVE_ORDER_FORCES_DETACH USE_GEOMETRY'.split()))
DRONE_KIDS = [('ObjectFilter', dict(Rule='ANY', Include='VEHICLE HUGE_VEHICLE',
                                    Relationship='ENEMIES ALLIES NEUTRAL'), 0)]
PARENT_KINDS = frozenset({'VEHICLE', 'AIRCRAFT', 'HUGE_VEHICLE'})
FPS = 15
SPEED = 150.0       # BaseRepairDrone's LocomotorSet Speed: REPAIR's only retail user (another drone's: INFERRED)
SURVEY = 20         # PassiveAreaEffectBehavior's SurveyDelayFrames default (the schema): it heals once a survey
PHASE = 2           # E235 d: both arms' first pulse at script frame 142 (attached f136 / f138): INFERRED world clock


def _native(head, inner, want, kids, keep=()):
    """The block's attributes (Flags a set, `keep` popped first) if it is `want` with the children `kids`; else None."""
    try:
        node = ET.fromstring('<AttachUpdate ' + head + '>' + inner + '</AttachUpdate>')
    except ET.ParseError:
        return None
    attrs = dict(node.attrib)
    attrs.pop('id', None)
    kept = {k: attrs.pop(k, None) for k in keep}
    attrs['Flags'] = frozenset(attrs.get('Flags', '').split())
    if attrs != want or [(c.tag, dict(c.attrib), len(c)) for c in node] != kids:
        return None
    return {**attrs, **kept}


def retail_shape(head, inner):
    """Which modelled retail block this AttachUpdate is, matched as parse does: 'TERROR', 'C4' (its
    ForbiddenParentStatus free), 'MINE', 'DRONE', 'REPAIR' (KEEP free); None for any other."""
    shapes = dict(TERROR=(TERROR, TERROR_KIDS, ()), C4=(C4, C4_KIDS, ('ForbiddenParentStatus',)),
                  MINE=(MINE, MINE_KIDS, ()), DRONE=(DRONE, DRONE_KIDS, ()), REPAIR=(REPAIR, REPAIR_KIDS, KEEP))
    return next((name for name, shape in shapes.items() if _native(head, inner, *shape) is not None), None)


def _repair(head, inner):
    """The retail repair drone's block: {range, close, delay (frames)}; None for any other."""
    attrs = _native(head, inner, REPAIR, REPAIR_KIDS, keep=KEEP)
    if attrs is None:
        return None
    return dict(range=templates.num(attrs['Range']), close=templates.num(attrs['CloseEnoughRange']),
                delay=math.ceil(templates.secs(attrs['InitialAttachDelay']) * FPS - 1e-6))


class AttachData(module.ModuleData):
    def __init__(self, id=None, rule=False, repair=None):
        self.id = id                    # its module id (what an AttachNugget names)
        self.rule = rule                # {flags, range, child, parent}, or False: a shape not modelled
        self.repair = repair            # REPAIR's {range, close, delay}; None: not the drone's block

    @classmethod
    def parse(cls, head, inner):
        repair = _repair(head, inner)
        if repair:
            return cls(templates.attr(head, 'id'), False, repair)
        if _native(head, inner, TERROR, TERROR_KIDS):
            return cls(templates.attr(head, 'id'), dict(
                # range None: no gate at the hit -- the bench's drone dispatches at its weapon's 25 past the parent's
                # edge (49 centre to centre) and attaches; whether Range 10 gates a closer hit is unread (INFERRED)
                flags=set(TERROR['Flags']), range=None, die_with_parent=True,
                die_forbidden={TERROR['ForbiddenParentStatus']}, ignore={TERROR['IgnoreForbiddenParentStatusStatus']},
                child=set(TERROR['AttachedObjectStatus'].split()) | {'ATTACHED'},
                parent=set(TERROR['ParentStatus'].split())))
        c4 = _native(head, inner, C4, C4_KIDS, keep=('ForbiddenParentStatus',))
        if c4:      # range None as TERROR's (the gun's AttackRange 1 is edge to edge; Range 5 unread, INFERRED)
            return cls(templates.attr(head, 'id'), dict(
                flags=set(C4['Flags']), range=None, forbidden_parent=set((c4['ForbiddenParentStatus'] or '').split()),
                child=set(C4['AttachedObjectStatus'].split()) | {'ATTACHED'}, parent={'MARCH_OF_DEATH'}))
        if _native(head, inner, MINE, MINE_KIDS):
            return cls(templates.attr(head, 'id'), dict(flags=set(MINE['Flags']), range=templates.num(MINE['Range']),
                                                        include={'VEHICLE', 'STRUCTURE'}, exclude={'AIRCRAFT'},
                                                        child={'ATTACHED'}, parent=set()))
        if _native(head, inner, DRONE, DRONE_KIDS):     # NO_COLLISIONS never given (engine_attach_nocoll n); only
            # a drone on its parent links (CloseEnoughRange, centres: the leap lands on it, engine_burst a; a shot from
            # off it never does, engine_attach_parent a order / removed; A443, INFERRED where between)
            return cls(templates.attr(head, 'id'), dict(flags=set(DRONE['Flags']),
                                                        range=templates.num(DRONE['CloseEnoughRange']),
                                                        child={'ATTACHED', 'NON_AUTOACQUIRABLE'},
                                                        parent={'VEHICLE_ATTACHED'}))
        flags = set(templates.attr(head, 'Flags', 'STICK_TO_PARENT TELEPORT USE_GEOMETRY').split())
        if (inner.strip() or not FLAGS <= flags or flags - FLAGS - MORE_FLAGS
                or set(re.findall(r'(\w+)\s*=', head)) - ATTRS):
            return cls(templates.attr(head, 'id'), False)
        return cls(templates.attr(head, 'id'), dict(
            flags=flags, range=templates.num(templates.attr(head, 'Range')),
            # engine_attach_nocoll n: NO_COLLISIONS listed there is never given (alone or in either order)
            child=set(templates.attr(head, 'AttachedObjectStatus', '').split()) - {'NO_COLLISIONS'} | {'ATTACHED'},
            parent=set(templates.attr(head, 'ParentStatus', '').split())))


@factory.module('AttachUpdate')
class Attach(module.Module, interfaces.Attach, interfaces.Update, interfaces.Create):
    """Its module id and rule (the shape simunits.attach_modules gave: {flags, range, child, parent} or False). The
    repair drone's block runs in the assignments cell (held: the parent it flies to or mends; due: the frame it
    attaches; on: attached); any other sleeps."""
    DATA = AttachData
    PHASE = 'assignments'
    STATE = ('held', 'due', 'on', 'born')
    RECORDED = ()
    ALIGN = {'drone repair': '部分对齐：自动贴上受损的同主及维修方视为友好的车辆（E66 / E181 / E987 / E989）；'
                             'E988 抵达车心前贴附，E990–E993 接近或贴附中转中立或敌对均继续维修；'
                             '平面距离估算、每帧扫描、最近即最佳为 INFERRED'}
    held, due, on, born = None, 0, False, 0

    def on_create(self, frame):
        self.born = frame

    def on_build_complete(self):
        pass

    def module_id(self):
        return self.data.id

    def rule(self):
        return self.data.rule

    def repairing(self):
        return self.held

    def _fits(self, p, home, *, keeping=False):
        owner = self.thing.owner
        relation = self.world.player_relation(owner, p.owner)
        # E990–E993: the repair owner's switch to Neutral or Enemy preserves an accepted job.
        allowed = p.owner == owner or relation == 'Friend' or (keeping and (self.on or relation in ('Neutral', 'Enemy')))
        return (p.alive and not p.deleted and allowed and p.kinds & PARENT_KINDS
                and 'NOT_IN_WORLD' not in p.status
                and math.hypot(p.x - home.x, p.y - home.y) - p.radius <= self.data.repair['range'])

    def send(self, p):
        """Fly to and mend `p` (an AssignSlaves press: E235 c / d) as if its scan had found it; False: not an idle
        repair drone."""
        if not self.data.repair or self.held is not None or not self.thing.alive:
            return False
        self.held, self.on, self.due = p, False, None
        p.status.add('TARGETED_FOR_REPAIR')
        return True

    def _let_go(self):
        self.held.status.difference_update({'TARGETED_FOR_REPAIR', 'UNDERGOING_REPAIR'})
        self.thing.status.discard('ATTACHED')
        self.held, self.on = None, False

    def _choose(self, home):
        living = self.world.living()
        held = [m.repairing() for t in living for m in t.find(interfaces.Attach)]
        held += [m.target() for t in living for m in t.find(interfaces.Assign)]
        taken = {p.serial for p in held if p is not None}
        d = self.thing
        return min((p for p in living if p.hp < p.max_hp and p.serial not in taken and self._fits(p, home)),
                   key=lambda p: ('BOOBY_TRAPPED' not in p.status, math.hypot(p.x - d.x, p.y - d.y)), default=None)

    def _heal(self):
        """(HealingPointsPerSecond, SurveyDelayFrames) of its PassiveAreaEffectBehavior that AffectAttached."""
        return next(((templates.num(templates.attr(h, 'HealingPointsPerSecond'), 0.0),
                      int(templates.num(templates.attr(h, 'SurveyDelayFrames'), SURVEY)))
                     for h, _ in self.world.blocks_of(self.thing.template, 'PassiveAreaEffectBehavior')
                     if templates.attr(h, 'AffectAttached') == 'true'), (0.0, SURVEY))

    def update(self, frame):
        d, rule = self.thing, self.data.repair
        slaved = d.find(interfaces.Slaved)
        home = slaved.slaver() if slaved else None
        if not rule or not d.alive or home is None or not home.alive:
            if self.held is not None:
                self._let_go()
            return interfaces.SLEEP
        if self.held is not None and (not self._fits(self.held, home, keeping=True)
                                      or self.held.hp >= self.held.max_hp):
            self._let_go()
        p = self.held
        if p is None:
            p = self._choose(home)
            if p is None:
                return 1
            self.send(p)
        if self.due is None:
            # E988 / E987: the target enters repair before the drone reaches its centre. Planar radii are INFERRED.
            travel = max(0.0, math.hypot(p.x - d.x, p.y - d.y) - p.radius - d.radius - rule['close'])
            # A590 engine_cranedrone c: InitialAttachDelay runs from the drone's making, not each pick -- the crane's
            # 4 s drone, made at f0, flies at the f120 damage on f122 as the war factory's 0.25 s one (E988)
            self.due = max(frame, self.born + rule['delay']) + math.ceil(travel / SPEED * FPS)
        if not self.on:
            if frame < self.due:
                return 1
            self.on = True
            p.status.add('UNDERGOING_REPAIR')
            d.status.add('ATTACHED')
        d.x, d.y = p.x, p.y
        rate, survey = self._heal()
        if frame % survey == PHASE:
            p.mend(rate * survey / FPS)
            self.world.used.add('drone repair')
        if p.hp >= p.max_hp:
            self._let_go()
        return 1
