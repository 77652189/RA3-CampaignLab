"""Garrisons in the simulator: GarrisonContain / ContestableGarrisonContain (sim.Sim.garrison; simai's AI walks its men
in through the same object). The rules are the XML's (GarrisonContain's fields) and the bench's readings
(checks/engine_garrison.py in / hp, bench 11-05, del 11-17; docs/engine/garrison.md):

  who          the PassengerFilter (Include kinds by its Rule, ExcludeThing templates) -- kept for every entry; then the
               relation of the unit to the building (world.relation: no owner = NEUTRAL): AllowEnemiesInside /
               AllowNeutralInside / AllowAlliesInside, own player with AllowOwnPlayerInsideOverride; then fewer than
               ContainMax inside. The script's NAMED_GARRISON_SPECIFIC_BUILDING_INSTANTLY skips the relation and the
               room (garrison.md 1: six into a five-place house; an enemy into the player's, the player's into the
               enemy's), and so does a unit carrying every RequiredClearingObjectStatus bit of a contestable one
  contest      such a unit coming into a ContestableGarrisonContain: the first passenger of another team and not allied
               and the newcomer both die (bench engine_pkgar pk: six riot-shielded peacekeepers walked into five
               conscripts' house, five of each dead in a second, the sixth in; garrison.md 5)
  inside       the passenger stands at the building's spot carrying ObjectStatusOfContained (UNSELECTABLE ENCLOSED
               CAN_ATTACK for a house: ENCLOSED is what the checks count) + INSIDE_STATUS -- in a house with a seat
               table (seat()), at its seat, from which it shoots (A1 bench engine_a1gar e / j / k); the building's owner is the
               first passenger's, empty again the owner it had before (garrison.md 1 / 2: 16 / 15 / 0)
  out          NAMED_EXIT_BUILDING (the unit); a sale, all out in the sale's frame (bench 11-17 engine_sell g, a
               SovietBunker; a house without StructureSellUpdate is not sold at all, engine_garrison del);
               REALLYDAMAGED -- the health at
               or under ActiveBody's MaxHealthReallyDamagedPercentage (default 33.333333 %) without KindOf
               GARRISONABLE_UNTIL_DESTROYED -- orders all out (garrison.md 3: out at 13 %)
  the end      the building killed (a hit or a script's kill, garrison.md 4): KillPassengersOnDeath kills them (the
               Multigunner turret), else they come out alive (DamagePercentToUnits: none of the retail houses writes
               it, not modelled); a deleted building takes them with it (bench 11-17 engine_garrison del: NAMED_DELETE
               on a house with three in, none of them left)
Transports (TransportContain: the Bullfrog, the Riptide, the bomber; bench 11-10 checks/engine_transport.py load):
  in           the script's TEAM_ / NAMED_GARRISON_SPECIFIC_BUILDING_INSTANTLY as into a house -- no room, no relation
               (six into the five-place Bullfrog, Soviet_4's two into the player's); the AI never picks one (places) but
               UseTransports' boarding walks its riders in (below; the riders go after a transport that moves)
  walk in      the script's TEAM_GARRISON_SPECIFIC_BUILDING (not instantly): walks to it and goes in as into a house,
               the room asked (bench 11-13 engine_acts_tel: five of six into the five-place Bullfrog, one a second);
               the relation as a house's (INFERRED). The NAMED_ one still only walks to a transport (sim.py: s01)
  ride         a passenger stands where its transport is, every frame (inside an area with it, ENCLOSED all along)
  eject        a button whose power an EjectPassengersSpecialAbilityUpdate serves, at a waypoint: one out every
               TimePerPassenger from the moment it is pressed (within StartAbilityRange; farther, the transport drives
               in first -- INFERRED), each landing on the spot EJECT_FLIGHT later (out of ENCLOSED at once), AIRBORNE_TARGET till CHUTE
  the end      KillPassengersOnDeath (every retail transport): a killed transport kills them (NAMED_KILL too)
  not          the REALLYDAMAGED walk-out (a house's only), the passengers' fire, the parachute (untargeted) eject
Not modelled: a turret's weapon set by its passenger, clearing weapons, the exit bones (out
at the centre, then to the house's back: out()), EjectSpeed. A passenger aiming moves to the free bone nearest its target (track: j,
n). A passenger's seat is a free bone drawn from the game's logic random stream, a draw an entry in entry
order (engine_a1gar l: the twelve put in back to front read k's seats back to front; m: three script draws first,
other seats); the simulator cannot replay the stream: its n-th entry draws its own n-th draw (the same every run).
L2 (ADR 0029, docs/engine/sim-layers.md): the world is reached only through simworld.WORLD_API (`world`); a body's end is
the kernel World's (kill / remove), its walk simlocomotion.go_to, the enter order's walk L5's order_move handed in as
`move`. This module never imports sim."""
import json
import math
import os
import random
import re
from fractions import Fraction

import engine.data.source as simsource
import engine.data.units as simunits
import engine.ports.templates as tport
import engine.kernel.interfaces as interfaces
import engine.modules.locomotor as locomotor
import engine.objects.locomotion as simlocomotion
import engine.objects.modifier as simmodifier
import engine.objects.topple as simtopple
from engine.objects.body import top
from engine.kernel import interfaces, module

TAGS = ('GarrisonContain', 'ContestableGarrisonContain')
TRANSPORT = ('TransportContain',)
EVACUATE_DELAY = 1.5            # INFERRED from engine_acts_btn EV (round 221): all in 1 s after the press, all out at 2 s
EJECT_FLIGHT = 2.0             # INFERRED from bench 11-10 engine_transport load 跳 (ENCLOSED 3 1 0 at s2-s4, inside
                                # the far square 0 2 3 at s4-s6: out 0.5 s apart, down ~2 s later, 500 away)
CHUTE = 125 / 15                # bench 11-11 engine_freefall: a thrown man is AIRBORNE_TARGET frames 1-125 from the
                                # press (the parachute, ~6 s over the spot after the EJECT_FLIGHT)
REALLY_DAMAGED = 33.333333      # ActiveBody.xsd MaxHealthReallyDamagedPercentage's default (percent)
ENTER_REACH = 20.0              # INFERRED: in at the building's side (its round + this; as Sim.capture_due's)
ARRIVE = 10.0                   # INFERRED: StartAbilityRange 0's "there" (a frame of the bomber's flight, 150 / 15)
SETTLE = 12                     # frames; INFERRED from A472b bench engine_a1fire gar (settling)
BACK = ((0, 0), (20, 0), (-20, 0), (0, 20), (40, 0), (-40, 0), (0, 40), (20, 20), (-20, 20))   # out(): the k-th man
#                                 put out's spot, (along the back, further back); A572 bench engine_pkout y, the first 5
INSIDE_STATUS = frozenset({'IMMOBILE', 'UNATTACKABLE'})     # INFERRED: a passenger neither walks nor is shot at
                                                            # by itself (the building takes the hits)
CIV = 'PlyrCivilian'
BONES = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'data', 'garrison_bones.json')


_memo = {}
with open(BONES, encoding='utf-8') as _f:
    _BONES = {k: [tuple(p) for p in v] for k, v in json.load(_f).items()}


def seats(template):
    """A house's garrison seats: its model's PassengerData BonePrefix bones (BONEGARRISON01..) as (x, y, z) off its
    centre at angle 0 (x east, y north, z up), in their names' hash order. GE_TownHouse01 and the houses our 9 levels place (data/garrison_bones.json, from the static stream: work/re/scripts/garrison_bones.py); () else."""
    return _BONES.get(template.lower(), ())


def really(template, own=None):
    """The REALLYDAMAGED line in percent: the nearest ActiveBody up the chain writing MaxHealthReallyDamagedPercentage,
    else the default (step M14: what simgarrison.spec read beside the garrison block, which is the contain module's)."""
    key = (template, (own or {}).get(template))
    if key not in _memo:
        bodies = []

        def walk(xml):
            bodies.extend(h for h, _ in tport.blocks(re.sub(r'<!--.*?-->', '', xml or '', flags=re.S),
                                                     'ActiveBody'))
        try:
            simunits._chain(template, own, walk)
        except (OSError, ValueError):
            pass
        v = next((tport.attr(h, 'MaxHealthReallyDamagedPercentage') for h in bodies
                  if tport.attr(h, 'MaxHealthReallyDamagedPercentage')), None)
        _memo[key] = float(v.rstrip('%')) if v else REALLY_DAMAGED
    return _memo[key]


def contain(b, tags=TAGS):
    """b's contain module of the nearest of `tags` (GarrisonContain / ContestableGarrisonContain, or TransportContain),
    None without one. A thing has at most one of a tag (the port gathers the chain's into one block) and no template
    has both garrison tags (step M14 census: 3448 retail + 520 own)."""
    for m in b.find(interfaces.Contain) if b is not None and b.modules else ():
        if m.data.TAG in tags:
            return m
    return None


def ejects(command, own=None):
    """The button fires an eject-the-passengers power (SpecialPower_EjectPassengers*: the man cannon, the paradrop)."""
    return str(simunits.command_power(command, own) or '').startswith('SpecialPower_EjectPassengers')


def _gap(u, g, box):
    """u's gap to a transport g's Geometry box (half sides along / across its facing): a rider gets in on touching it
    (Generals AIEnterState: the collision puts it in; bench D241 aiskirm pr: the Riptides' six got in 23-37 off its
    centre, inside its 28.2 x 12.8 box with a man's 7 -- one 26 off its side still out), not 60 off its centre."""
    c, s = math.cos(g.angle), math.sin(g.angle)
    lx, ly = (u.x - g.x) * c + (u.y - g.y) * s, (u.y - g.y) * c - (u.x - g.x) * s
    return math.hypot(max(abs(lx) - box[0], 0.0), max(abs(ly) - box[1], 0.0)) - u.radius


def _at(g, seat):
    """The seat (x, y) off g's centre at angle 0, turned with g: where it is in the world."""
    c, s = math.cos(g.angle), math.sin(g.angle)
    return g.x + seat[0] * c - seat[1] * s, g.y + seat[0] * s + seat[1] * c


class Garrisons:
    def __init__(self, world, move, templates, kill, credit, relation, stand, scripted_emp):
        self.world, self.move = world, move     # WORLD_API only; L5's order_move
        self.templates, self.kill, self.credit = templates, kill, credit
        self.relation, self.stand = relation, stand
        self.scripted_emp = scripted_emp
        self.boxes = {}             # host serial (Thing.serial) -> its contain module (interfaces.Contain: the
                                    # passengers, the owner before, the listener's upgrades), in the order first put
                                    # into (the cell's order); by the thing, not its name: a thing made under a taken
                                    # name has none of the old one's passengers (step B4c-3, INFERRED)
        self.where = {}             # passenger serial -> building body
        self.seat = {}              # passenger serial -> its seat (x, y) off the house's centre at angle 0 (seats())
        self.since = {}             # passenger serial -> its frames left to settle (settling; due counts them down)
        self.outs = {}              # house serial -> its men put out since it was last empty (out(): the k-th's spot)
        self.going = {}             # serial -> (the body, the building body it was sent into) (the AI's walk); both
                                    # by the thing picked, not its name (11-19 same-name sweep: a thing made under the
                                    # name since is neither inside nor on its way, INFERRED)
                                    # recycling also keeps the approach path and whether the order was named
        self.log = []               # (sim seconds, passenger name, building name, script)
        self.ejecting = {}          # host serial -> [the spot, seconds between, reach, next out at]: by the thing, as
                                    # boxes (B5 review g #1: a thing made under its name since neither drops nor takes
                                    # the job)
        self.flying = []            # [lands at, passenger body, the spot] / [parachute off at, body, None]
        self.turned = {}            # host serial -> the ones it had no room for, standing round it (_turn_away)
        self.leaving = []           # emptied hosts whose eject runs them off (RunOffMapWhenDone): L5's flee_due's
        self.low = set()            # held host serials already at / under the REALLYDAMAGED line (hurt: no crossing)

    def _box(self, b):
        """b's contain module a script may put a unit into: a building's garrison, else a TransportContain."""
        if b is None:
            return None
        return ('STRUCTURE' in b.kinds and contain(b)) or contain(b, TRANSPORT)

    def spec(self, b):
        """A building's garrison (what the AI and the walk-in look at): its module's rules, None without one."""
        m = contain(b) if b is not None and 'STRUCTURE' in b.kinds else None
        return m.rules() if m is not None else None

    def box(self, b):
        """Anything a script may put a unit into: a building's garrison, else a TransportContain (its rules)."""
        m = self._box(b)
        return m.rules() if m is not None else None

    def held(self, g):
        """The passengers of the building or transport g (the thing, not its name), in the order they came in."""
        m = self.boxes.get(getattr(g, 'serial', None)) if g is not None else None    # unbuilt: no box
        return m.passengers() if m is not None else []

    def home(self, g):
        """The owner the garrisoned building g goes back to when its last passenger is out (the owner it had before
        its first), None when it holds none or is a transport (which keeps its owner): put keeps it with the first
        passenger, out gives it back with the last."""
        m = self.boxes.get(getattr(g, 'serial', None)) if g is not None else None
        return m.home()[0] if m is not None and m.home() else None

    def set_home(self, g, owner):
        """The garrisoned building g, holding passengers, to go back to `owner` when emptied (a placed file's, S 11d:
        the owner before its first passenger); False when g holds none or is a transport (nothing kept)."""
        m = self.boxes.get(getattr(g, 'serial', None)) if g is not None else None
        if m is None or not m.home():
            return False
        m.give_home()
        m.keep_home(owner)
        return True

    # ---- who
    def fits(self, u, sp):
        """The PassengerFilter."""
        if u.template.lower() in sp['exclude'] or sp['unkinds'] & set(u.kinds):
            return False
        if not sp['kinds']:
            return True
        return sp['kinds'] <= set(u.kinds) if sp['rule'] == 'ALL' else bool(sp['kinds'] & set(u.kinds))

    def clears(self, u, sp):
        return bool(sp['clearing']) and sp['clearing'] <= set(u.status) | u.script_status

    def may(self, u, g):
        """u may go into g by the filter and the relation (not the room: the AI's pass does not look at it, aibdpre)."""
        world = self.world
        sp = self.box(g) if g is not None and g.alive else None
        if sp is None or u.serial in self.where or not self.fits(u, sp):
            return False
        if self.clears(u, sp):
            return True
        rel = world.relation(u.owner, g.owner)
        if rel == 'ALLIES':
            return (sp['own'] and u.owner == g.owner) or sp['allow']['ALLIES']
        return sp['allow'].get(rel, False)

    def places(self, u, own_defenses):
        """The buildings u could be sent into, in the world's order (world.living: made first, first): own_defenses ->
        u's player's base defenses (FS_BASE_DEFENSE, INFERRED), else the other garrisons (aibd0: with EnterGarrisons on
        by default nobody went into the own turrets -- they are not on that list)."""
        world = self.world
        out = []
        for g in world.living():
            if self.spec(g) is None:
                continue
            d = 'FS_BASE_DEFENSE' in g.kinds
            if (d and own_defenses and g.owner == u.owner or not d and not own_defenses) and self.may(u, g):
                out.append(g)
        return out

    def send(self, u, g):
        if u.alive and g.alive:
            self.going[u.serial] = (u, g)
            if u.goal is not None:
                u.aiupdate.command('goal')
            self.move(u, (g.x, g.y), False)
            return True
        return False                        # one of them dead: not sent (the port answers so: review 11-19 k #4)

    def _recycling_friendly(self, u, g):
        # E320/E324/E325: use the Crane owner's relation to the vehicle owner.
        # A fresh Hammer order with a hostile reverse relation is INFERRED.
        return u.owner == g.owner or self.relation((g.owner, u.owner)) == 'Friend'

    def recycle_refund(self, u, g):
        """Soviet Crane refund for a supported entry, or None if entry is refused."""
        # E333/E334: the explicit Scout inclusion applies to right-click and named entry despite NO_GARRISON.
        # E347/E348 verified named entry and right-click for the Guardian.
        # E358/E359 verified the empty Riptide's named entry and right-click. E360 verified named entry with one passenger.
        # E370/E383 verified the Tsunami's named entry from land and across a gentle shore.
        # Right-click is INFERRED; steep-bank routing still differs from the bench (E383 reading).
        # E371/E374 verified named entry and the campaign-cost refund for the empty IFV. Right-click is INFERRED.
        # E379 verified the Imperial ore collector's named entry on land. Right-click and water approaches are INFERRED.
        # E380/E381 verified Mecha Tengu named entry and right-click on land. E382 excludes a Tengu in flight.
        # E459–E461 verified named entry and a 3750 refund for mobile MCVs of all three factions on land.
        # MCV right-click is INFERRED.
        # E498 verified named entry and a 1350 refund for the Assault Destroyer on land.
        # Its water approach and right-click remain gaps.
        # E505 verified named entry and a 750 refund for the Stingray from shallow water.
        # Other terrain and right-click for the Stingray are INFERRED.
        # E511 verified named entry and a 900 refund for the grounded Striker-VX.
        # E512 excludes it in flight on named entry. Right-click remains a gap.
        # E578 verified named entry and a 375 refund for the empty Sudden Transport on land.
        # Loaded, wet-start and right-click cases are INFERRED.
        # E650 verified named entry for the undeployed SovietSurveyor.
        # E837 verified named entry and a 1650 refund for the campaign Tesla Tank.
        # Right-click for that tank is INFERRED.
        stock_vehicle = u.template in ('SovietAntiVehicleVehicleTech1', 'SovietAntiVehicleVehicleTech3',
                               'SovietScoutVehicle', 'AlliedAntiVehicleVehicleTech1', 'AlliedAntiInfantryVehicle',
                               'SovietAntiInfantryVehicle', 'SovietAntiStructureVehicle', 'SovietAntiAirShip',
                               'SovietMiner', 'AlliedMiner', 'JapanMiner', 'AlliedAntiVehicleVehicleTech3',
                               'JapanAntiVehicleVehicleTech3', 'JapanAntiVehicleVehicleTech1', 'AlliedAntiAirVehicleTech1',
                               'JapanAntiInfantryVehicle', 'AlliedAntiStructureVehicle', 'JapanAntiStructureVehicle',
                               'AlliedAntiNavyShipTech1', 'SovietAntiNavyShipTech1', 'JapanAntiAirVehicleTech1',
                               'SovietMCV', 'AlliedMCV', 'JapanMCV', 'JapanLightTransportVehicle', 'SovietSurveyor',
                               'SovietAntiVehicleVehicleTech2')
        # E564: stock Crane accepts the edited Riptide. Other matching transports are INFERRED.
        # E714/E716: stock Cranes accept direct Hammer and V4 derivatives at their own costs.
        # E715 verifies Hammer right-click at a stock Crane; V4 derivative right-click is INFERRED here.
        # E719: the unchanged Crane clone accepts the V4 derivative on named entry.
        # Right-click at a cloned Crane and other direct V4 derivatives there are INFERRED.
        authored_vehicle = False
        if (u.template in self.templates
                and not {'VEHICLE', 'HUGE_VEHICLE'}.isdisjoint(u.kinds) and 'AIRCRAFT' not in u.kinds):
            parent = simunits.parent(self.templates[u.template], u.template)
            authored_vehicle = parent == 'SovietAntiStructureVehicle' or (
                g.template == 'SovietCrane'
                and (contain(u, TRANSPORT) is not None or parent == 'SovietAntiVehicleVehicleTech1'))
        # E794–E797: IncludeThing admits same-owner Peacekeepers and Conscripts on both entry routes.
        # E798/E799: a listed Conscript can also enter a mutually friendly Crane by named order or right-click.
        # E800/E812/E813 verify named entry with a friendly Crane and a neutral or hostile Conscript owner.
        # E801/E814 verify right-click for those relations with IncludeThing alone. Other cross-owner infantry remain gaps.
        listed_infantry = (u.template in ('AlliedAntiInfantryInfantry', 'SovietAntiInfantryInfantry')
                           and g.template != 'SovietCrane'
                           and (u.owner == g.owner or u.template == 'SovietAntiInfantryInfantry'))
        if (not (stock_vehicle or authored_vehicle or listed_infantry)
                or (g.template != 'SovietCrane' and g.template not in self.templates)
                or module.AIRBORNE in (module.status_now(u) | u.script_status)):
            return None
        if not self._recycling_friendly(u, g):
            return None

        def read(xml):
            block = next(tport.blocks(xml, 'SlaughterHordeContain'), None)
            if block is None:
                return None
            head, entry = block
            # E779: omitting the rate still recycles a named Hammer with zero refund.
            # Right-click and other omitted-rate inputs are INFERRED.
            return tport.attr(head, 'CashBackPercent', '0%'), entry

        rate, entry = simunits._chain(g.template, self.templates, read) or (None, '')
        # E757 verifies an edited 80% rate. Other untested nonnegative decimal rates are INFERRED.
        if rate is None or not re.fullmatch(r'-?[0-9]+(?:\.[0-9]+)?%', rate):
            return None
        if g.template != 'SovietCrane':
            # E527–E529: stock Crane rules, with changes to the rate or explicit template lists.
            stock = read(simunits.retail_xml('SovietCrane'))
            if stock is None:
                return None
            _, filter_body = next(tport.blocks(entry, 'CanAlwaysEnterObjectFilter'), ('', ''))
            exclude = r'<ExcludeThing>\s*([^<>\s]+)\s*</ExcludeThing>'
            excluded = {name.lower() for name in re.findall(exclude, filter_body)}
            base_filter = re.sub(exclude, '', filter_body)
            overrides = set()
            if listed_infantry:
                explicit = f'<IncludeThing>{u.template}</IncludeThing>'
                if explicit not in base_filter:
                    return None
                base_filter = base_filter.replace(explicit, '', 1)
                # E804/E805: exact inclusion wins for a same-owner Conscript on both entry routes.
                # E806/E807: both entry routes also work with mutual friendship.
                # E808/E809: both routes work when the Crane owner is friendly and the Conscript owner is neutral.
                if u.template == 'SovietAntiInfantryInfantry':
                    overrides.add(u.template)
            stock_overrides = ('SovietAntiVehicleVehicleTech1', 'JapanLightTransportVehicle',
                               'AlliedAntiAirVehicleTech1', 'SovietAntiStructureVehicle')
            included = set(re.findall(r'<IncludeThing>([^<>]+)</IncludeThing>', filter_body))
            for template in sorted(included):
                # E741: adding only the stock V4 IncludeThing preserves named entry at a friendly Crane.
                # Other vehicles and right-click on this filter are INFERRED.
                if template.lower() not in excluded and template != 'SovietAntiStructureVehicle':
                    continue
                # E722/E723 and E730/E731 verify named entry and right-click for the tested V4
                # derivative and stock V4, respectively. Other derivatives are INFERRED.
                if (template not in stock_overrides
                        and simunits.parent(self.templates.get(template), template) != 'SovietAntiStructureVehicle'):
                    continue
                explicit = f'<IncludeThing>{template}</IncludeThing>'
                base_filter = base_filter.replace(explicit, '', 1)
                overrides.add(template)
            base_entry = entry.replace(filter_body, base_filter, 1)
            scout = 'SovietScoutVehicle'
            inclusion = f'<IncludeThing>{scout}</IncludeThing>'
            matching_entry = base_entry.split() == stock[1].split()
            # E758 verifies named entry for the authored V4 at 80% with the stock filter.
            # Other edited rates, combinations with filter overrides and right-click are INFERRED.
            if not matching_entry and (
                    authored_vehicle or base_entry.split() != stock[1].replace(inclusion, '', 1).split()):
                return None
            # E529/E530/E542/E543: the Terror Drone needs inclusion, which wins over
            # simultaneous exclusion for this template on named entry and right-click.
            if u.template == scout:
                if inclusion not in filter_body:
                    return None
            # E528/E589: exclusion blocks named entry. E544/E545/E591/E592: inclusion overrides
            # exclusion for the Hammer and loaded Sudden Transport on named entry and right-click.
            # E593/E594 confirm both routes for the loaded IFV. Other templates are INFERRED.
            elif u.template.lower() in excluded and u.template not in overrides:
                return None
        percent = Fraction(rate[:-1])
        # E776: at -25%, named entry still recycles the Hammer without a payment or debit.
        # Other negative rates and right-click entry at a negative rate are INFERRED.
        if percent <= 0:
            return 0
        cost, _ = simunits.production(u.template, self.templates)
        # E347: 75% of 950 pays 713. E534/E535: 50% pays 500 for a Hammer on named entry and right-click.
        # E536/E537: 100% pays 1000 for a Hammer on named entry and right-click.
        # E538/E539: 25% pays 250 for a Hammer on named entry and right-click.
        # E671: 125% pays 1250 for a Hammer. E676: 63% of 950 pays 599 on named entry.
        # E677/E679: 62.5% and 62.58% of 950 pay 594 and 595 on named entry.
        # E872: 0.04% and 75.04% of 1000 pay 1 and 751 on named entry. The ceiling rule for other inputs is INFERRED.
        return math.ceil(cost * percent / 100)

    def handle_named_recycle(self, u, g):
        """Handle a named entry when it targets an otherwise eligible recycler."""
        if self.scripted_emp(g):
            # E450: no approach with pre-existing scripted EMP. Refusal at dispatch is INFERRED.
            return self.recycle_refund(u, g) is not None
        return self.send_recycle(u, g)

    def send_recycle(self, u, g):
        if self.recycle_refund(u, g) is None or not self.send(u, g):
            return False
        # INFERRED: replacing the approach path cancels this pending entry.
        self.going[u.serial] = (u, g, u.path)
        return True

    def busy(self, u):
        return u.serial in self.going or u.serial in self.where

    def room(self, t, u):
        """The free slots of t's TransportContain if its PassengerFilter takes u, else 0 (also for t without one)."""
        m = contain(t, ('TransportContain',))
        return m.rules()['max'] - len(self.held(t)) if m is not None and self.fits(u, m.rules()) else 0

    # ---- in and out
    def secondary(self, g):
        """E174: one contained secondary grants matching explicit-template upgrades.

        Bench engine_secondon_e/off_e:a measures AlliedEngineer in a multigunner
        turret, then its exit. Immediate notification is INFERRED; weapon/visual
        dispatch, SelfValidation, kind filters and multiple secondaries remain gaps.
        Keep upgrades that were already present before the listener granted them.
        """
        world = self.world
        box = self.boxes.get(g.serial)
        if box is None:
            return
        for up in box.granted():
            simmodifier.upgrade(world, g, up, False)
        box.set_granted(())
        held = box.passengers()
        if len(held) != 1:
            return

        def read(xml):
            text = re.sub(r'<!--.*?-->', '', simunits._with_includes(xml or ''), flags=re.S)
            modules = list(tport.blocks(text, 'SecondaryObjectListenerModule'))
            if not modules:
                return None
            upgrades = set()
            for head, inner in modules:
                if tport.attr(head, 'Flags') != 'NOTIFY_WEAPON_SET_UPDATE' or '<SelfValidation' in inner:
                    continue
                for _, effect in tport.blocks(inner, 'ObjectEffectTuple'):
                    filt = next(tport.blocks(effect, 'ObjectFilter'), None)
                    if not filt or dict(re.findall(r'(\w+)="([^"]*)"', filt[0])) != {'Rule': 'NONE'}:
                        continue
                    names = re.findall(r'<IncludeThing>\s*([^<]+?)\s*</IncludeThing>', filt[1])
                    # Only the explicit allowlist form; do not guess mixed filters.
                    rest = re.sub(r'<IncludeThing>.*?</IncludeThing>', '', filt[1], flags=re.S).strip()
                    if rest or held[0].template.lower() not in {n.lower() for n in names}:
                        continue
                    upgrades.update(re.findall(r'<UpgradeSelf>\s*([^<]+?)\s*</UpgradeSelf>', effect))
            return upgrades

        upgrades = simunits._chain(g.template, world.own, read) or set()
        added = upgrades - g.upgrades
        for up in added:
            simmodifier.upgrade(world, g, up, True)
        if added:
            box.set_granted(added)

    def put(self, u, g, script=False):
        """u into g now; True when it is inside. script: the script's ..._INSTANTLY (no relation, no room)."""
        world = self.world
        label = world.label
        sp = self.box(g) if g is not None and g.alive else None     # walked in: a transport asks the room too
        if sp is None or u is None or not u.alive or u is g or u.serial in self.where or not self.fits(u, sp):
            return False
        box = self.boxes.setdefault(g.serial, self._box(g))
        held = box.passengers()
        clears = self.clears(u, sp)
        if not script and not clears and (not self.may(u, g) or len(held) >= sp['max']):
            return False
        if clears:                      # the contest: the first of another team, not allied, dies, and the newcomer
            for p in held:              # (bench engine_pkgar pk; no team = its owner's default team, INFERRED)
                if (p.team or p.owner) != (u.team or u.owner) and world.relation(p.owner, u.owner) != 'ALLIES':
                    self.out(p)
                    for b in (p, u):
                        self.kill(b, '清楼同归于尽')
                    return False
        house = sp['tag'] in TAGS                       # a transport keeps its owner
        if not held and house:
            box.keep_home(g.owner)
        bits = (sp['status'] | INSIDE_STATUS) - u.script_status
        free = [s for s in seats(g.template) if s not in [self.seat.get(p.serial) for p in held]] if house else ()
        self.seat[u.serial] = random.Random(f'seat {len(self.log)}').choice(free) if free else (0.0, 0.0)
        self.since[u.serial] = SETTLE
        box.let_in(u, bits)
        self.where[u.serial] = g
        self.going.pop(u.serial, None)
        self.log.append((world.t, u.name, g.name, script))
        self._set_down(u, *self.spot(u, g))
        u.script_status |= bits
        if house:
            g.owner = held[0].owner
        # any occupied container (INFERRED: the IFV's TransportContain writes no ObjectStatusWhileContaining): its
        # default guns forbid it, the crew's Uprade_IFV_* lines take over (engine_liftground high / order)
        g.engine_status.add('CONTAINER_OCCUPIED')
        self.secondary(g)
        for b in (u, g):
            simmodifier.modify(world, b)
        world.note('驻军', f'{label(u)} 进 {label(g)}')
        world.change()
        return True

    def track(self, u, picks, blocked):
        """u's picks this aim (target.picks: a target or None a weapon slot): a house's passenger aiming moves to the
        free bone nearest its target, heights counted -- the house's base + the bone's against the target's own, an
        aircraft's flight too (j: high's con 0 east to bone 08; base, nothing in reach, stays; n: 150 north, 03 and 06
        at 10 up, not 01 at 50 up the nearer on the map; review 1126e: a Twinblade 130 up, the 50-up bone); one with
        its lines clear (blocked(): any pick's from where u stands) before a nearer one behind a neighbour, taken in
        the aim (review 1126e: not fired from the old seat, nor sitting there never firing; INFERRED, not benched)."""
        g = self.where.get(u.serial)
        bones = seats(g.template) if g is not None else ()
        z = self.world.ground.z if bones else None
        for t in picks if bones else ():
            if t is not None and t.alive:
                taken = [self.seat.get(p.serial) for p in self.boxes[g.serial].passengers()]
                at = (t.x, t.y, top(z, self.world.own, t) - z(g.x, g.y))

                def key(s):
                    u.x, u.y = _at(g, s)
                    return blocked(), math.dist((u.x, u.y, s[2]), at)
                self.seat[u.serial] = min([self.seat[u.serial]] + [s for s in bones if s not in taken], key=key)
        if bones:
            u.x, u.y = self.spot(u, g)

    def settling(self, u):
        """u went into a house less than SETTLE frames ago: it takes no target by itself yet (A472b bench
        engine_a1fire gar: two conscripts put in at the start first hit a Javelin in reach at frames 10-16, the
        simulator at 1; the AK's PreAttackDelay is 2 frames). INFERRED: the program's first scan of a passenger not
        read, nor whether one that walked in waits the same."""
        return u.serial in self.since

    def spot(self, u, g):
        """Where the passenger u of g stands: its seat turned with g (a transport's riders, g's spot)."""
        return _at(g, self.seat.get(u.serial, (0.0, 0.0)))

    def _set_down(self, u, x, y):
        """u put at (x, y) with no way left nor where it was sent (its Locomotor's: a man walked in on a plain move
        and seated off the centre is not held_up, he fires; A466 bench a1:hold: the six in P1 clear each wave in 2-3 s)
        and no goal (its AIUpdate's: dropped alone)."""
        u.x, u.y = x, y
        locomotor.write(None, u, path=[], dest=None)
        if u.goal is not None:
            u.aiupdate.command('goal')

    def out(self, u):
        """u out of the building it is in, where the building stands, not at its seat, then a few steps to its back,
        just outside a BOX house (A571 #15 bench engine_pkout o / x, engine_pkoutw w: five out of an apartment land
        20-40 off it on one side, the same side whichever way the attackers came or the men had stood; engine_a1clr p:
        a warehouse's two at its centre, then 60-80 off that side -- each the box's half side along the house's
        facing, behind it). Side by side 20 apart (engine_pkout y: five out of an apartment at its back's middle,
        then +20, -20 along it, the fourth one row further back, the fifth +40; the row 20-30 off its 24.3), the k-th
        man put out at the k-th spot of BACK, the back's middle the half side plus u's radius off the centre, each
        spot the centre of its 10-wide cell, one on an edge the cell past it (a1clr p's 55 + 5: 60-80; INFERRED: the program's free-spot search not read; the order of the
        spots past the fifth). Its NO_ATTACK stays inside (engine_pkout x, engine_pkvoid H / R: muted men put out
        fight, AI or none)."""
        world = self.world
        g = self.where.pop(u.serial, None) if u is not None else None
        if g is None:
            return False
        self.seat.pop(u.serial, None)
        self.since.pop(u.serial, None)
        box = self.boxes.get(g.serial)
        u.script_status -= (box.let_out(u) if box is not None else frozenset()) | {'NO_ATTACK'}
        held = box.passengers() if box is not None else []
        u.x, u.y = g.x, g.y
        if u.alive:
            simmodifier.modify(world, u)
            major, minor = simtopple.shape(g.template)[:2] if 'STRUCTURE' in g.kinds else (0, 0)
            if major and minor:
                k = self.outs[g.serial] = self.outs.get(g.serial, -1) + 1
                s, b = BACK[min(k, len(BACK) - 1)]
                r = major + u.radius + b        # straight out: a way found from inside the box goes round it
                c, n = math.cos(g.angle), math.sin(g.angle)
                to = tuple(math.floor(round(v, 3) / 10) * 10 + 5 for v in (g.x - r * c - s * n, g.y - r * n + s * c))
                locomotor.write(None, u, path=[to], dest=to)
        if not held:
            self.outs.pop(g.serial, None)
        if held:
            g.owner = held[0].owner
        elif box is not None and box.home():
            g.owner = box.give_home()
        if not held:
            g.engine_status.discard('CONTAINER_OCCUPIED')
        self.secondary(g)
        if g.alive:
            simmodifier.modify(world, g)
            for m in g.find(interfaces.Disguise):        # a passenger out takes it off (modules/disguise.py)
                m.take_off()
        world.change()
        return True

    def empty(self, g):
        for u in list(self.held(g)):
            self.out(u)

    def died(self, g, delete=False):
        """World.kill / delete: the building is gone. Killed: KillPassengersOnDeath kills them, else they come out
        alive; deleted: they go with it."""
        held = list(self.held(g))
        if not held:
            return
        sp = self.box(g) or {}
        self.ejecting.pop(g.serial, None)
        for u in held:
            self.out(u)
            if u.alive and (delete or sp.get('kill')):
                (self.world.world.remove if delete else self.world.world.kill)(u, '随楼删掉' if delete else '楼毁乘员同死')
        self.boxes.pop(g.serial, None)

    def eject(self, g, command, where, power=None):
        """The button `command` pressed on g at the spot `where` (or the power itself fired: an OCL's
        FIRE_SPECIAL_POWER): True when an EjectPassengersSpecialAbilityUpdate of g serves its power (then the
        passengers go out one by one in due()). StartAbilityRange 0 with a spot away: it goes there first, out on
        arrival (engine_acts_drop air: the bomber drop's load rides its bombers from the store to the spot)."""
        world = self.world
        own = world.own
        power = power or simunits.command_power(command, own)
        found = []

        def walk(xml):
            for head, _ in tport.blocks(re.sub(r'<!--.*?-->', '', xml or '', flags=re.S),
                                        'EjectPassengersSpecialAbilityUpdate'):
                if power and tport.attr(head, 'SpecialPowerTemplate') == power:
                    found.append(head)
        try:
            simunits._chain(g.template, own, walk)
        except (OSError, ValueError):
            pass
        if not found or g is None or not g.alive:
            return False
        h = found[0]
        per = tport.secs(tport.attr(h, 'TimePerPassenger') or '0.5s')
        reach = tport.num(tport.attr(h, 'StartAbilityRange'), 0.0) or \
            (ARRIVE if math.hypot(where[0] - g.x, where[1] - g.y) > ARRIVE else 0.0)
        self.ejecting[g.serial] = [where, per, reach, None, tport.attr(h, 'RunOffMapWhenDone') == 'true']
        if reach and math.hypot(where[0] - g.x, where[1] - g.y) > reach:
            simlocomotion.go_to(world, g, where)                     # INFERRED: drives in, then throws
        world.note('驻军', f'{world.label(g)} 往外弹乘员')
        return True

    def run_off(self):
        """The living emptied hosts to run off (an eject's RunOffMapWhenDone), handed over once."""
        out, self.leaving = [g for g in self.leaving if g.alive], []
        return out

    def recycling(self, g):
        entry = self.going.get(g.serial, ())
        return len(entry) == 3 and g.path is entry[2]

    def evacuate(self, g):
        """An EVACUATE button (LogicCommand Type EVACUATE: the Twinblade's): every passenger out where g is, together,
        EVACUATE_DELAY after the press (engine_acts_btn EV: all three in a second after the press, all out the next;
        INFERRED: the landing's time, 1-2 s, taken as 1.5). A Riptide or IFV can cancel a named recycling
        order or a plain move, whether loaded or empty."""
        world = self.world
        if g is None or not g.alive:
            return False
        loaded = any(u.alive for u in self.held(g))
        riptide = g.template == 'AlliedAntiInfantryVehicle'
        ifv = g.template == 'AlliedAntiAirVehicleTech1'
        # ag/ap/ar cover recycling; aj/ak, al/am, an/ao and as/at cover movement.
        # The immediate stop and active route tests are INFERRED.
        cancels_entry = (riptide or ifv) and self.recycling(g)
        cancels_move = (riptide or ifv) and g.mode == 'move' and bool(g.path)
        if cancels_entry:
            del self.going[g.serial]
        if cancels_entry or cancels_move:
            self.stand(g)
        if not loaded:
            return cancels_entry or cancels_move
        # only an aircraft lands first: the Sudden transport's DisguisedEvacuate and a civilian building's evacuate
        # had all out within a second of the press (engine_acts_tgl DE / CV, round 223)
        delay = EVACUATE_DELAY if 'AIRCRAFT' in g.kinds else 0.0
        self.ejecting[g.serial] = [(g.x, g.y), 0.0, 0.0, world.t + delay]
        world.note('驻军', f'{world.label(g)} 落地放下乘员')
        return True

    def _throw(self):
        world = self.world
        now = world.t
        for serial, job in list(self.ejecting.items()):
            box = self.boxes.get(serial)                # the host itself, by its serial (never its name: g #1)
            g = box.thing if box is not None else None
            held = [u for u in (box.passengers() if box else ()) if u.alive]
            where, per, reach, at, *off = job
            if g is None or not g.alive or not held:
                del self.ejecting[serial]
                if off and off[0] and g is not None and g.alive:
                    self.leaving.append(g)              # RunOffMapWhenDone: its RunOffMapBehavior takes it off
                continue
            if at is None:
                if reach and math.hypot(where[0] - g.x, where[1] - g.y) > reach:
                    continue
                at = job[3] = now
            if now + 1e-9 >= at:
                u = held[0]
                if off:                                         # an eject's (not an EVACUATE's): the parachute
                    u.engine_status.add(module.AIRBORNE)
                self.out(u)
                self.flying.append([now + EJECT_FLIGHT, u, where])
                if off:
                    self.flying.append([now + CHUTE, u, None])  # its parachute's end: AIRBORNE_TARGET off
                job[3] = at + per
        for f in list(self.flying):
            if now + 1e-9 >= f[0]:
                self.flying.remove(f)
                u = f[1]
                if f[2] is None:
                    u.engine_status.discard(module.AIRBORNE)
                elif u.alive:
                    self._set_down(u, f[2][0], f[2][1])
                if u.alive:
                    simmodifier.modify(world, u)
                    world.change()

    def due(self):
        """Once a frame: the ones sent in that have got there; a building at or under its REALLYDAMAGED line empties;
        the dead inside are let go of."""
        world = self.world
        self.since = {s: n - 1 for s, n in self.since.items() if n > 1}
        for key, (u, g, *recycle) in list(self.going.items()):
            if not u.alive or not g.alive or world.bodies.get(u.name) is not u:     # dead, or out of the world
                del self.going[key]
                continue
            # E447/E449: restored friendship or cleared EMP before inner arrival does not resume recycling.
            # INFERRED: discard the entry on the first blocked tick, leaving the approach path intact.
            if recycle and (u.path is not recycle[0] or not self._recycling_friendly(u, g) or self.scripted_emp(g)):
                del self.going[key]
                continue
            sh = world.blocks(g)
            r = (sh[2] if sh and len(sh) == 3 else 40.0) + ENTER_REACH
            d = math.hypot(g.x - u.x, g.y - u.y)
            box = sh is None and contain(g, TRANSPORT) and simtopple.shape(g.template, self.templates)
            end = u.path[-1] if u.path else (u.x, u.y)      # at its path's end (INFERRED: the grid path stops a
            arrived = math.hypot(end[0] - u.x, end[1] - u.y) < 1.0     # Bullfrog's riders 40 off it, never touching)
            if (_gap(u, g, box) > 0 and (d > r or not arrived) if box and box[0] else d > r and (u.path or d > 2 * r)):
                if not recycle and not u.path and u.goal is None:
                    self.move(u, (g.x, g.y), False)          # stopped short (a fight): on its way again
                elif u.path and math.hypot(u.path[-1][0] - g.x, u.path[-1][1] - g.y) > r and contain(g, TRANSPORT):
                    self.move(u, (g.x, g.y), False)          # a transport moved off (coming to its riders): after it
                continue                                     # (INFERRED, bench aitranst1: all four in 4 s)
            del self.going[key]
            if recycle:
                refund = self.recycle_refund(u, g)
                if refund is not None:
                    # INFERRED: use the garrison reach and ordinary death dispatch.
                    owner = u.owner
                    self.kill(u, '起重机回收')
                    if refund:
                        self.credit(owner, refund)
            elif not self.put(u, g) and not contain(g, TRANSPORT):
                self._turn_away(u, g, r)
        for box in list(self.boxes.values()):
            g, held = box.thing, box.passengers()       # the host itself (a thing made under its name since: not it)
            for u in [u for u in held if not u.alive]:
                self.out(u)
            if not held:
                continue
            if not g.alive:
                self.died(g, g.deleted)
                continue
            for u in held:                              # riding: where the transport is (a house: at the seat)
                u.x, u.y = self.spot(u, g)
            m = g.find(interfaces.Body)                 # only a hit this frame or the last empties it, never health a
            if m and m.hit_frame is not None and m.world.frame - m.hit_frame <= 1:      # script set (A564 pko)
                self.hurt(g)
            (self.low.add if self._under(g) else self.low.discard)(g.serial)
        self._throw()

    def _under(self, g):
        return bool(g.max_hp) and 100.0 * g.hp <= g.max_hp * really(g.template, self.world.own) + 1e-9

    def _turn_away(self, u, g, r):
        """u had no room in g: it does not walk on to the centre but takes its place round the building's side,
        the turned-away spread evenly from u's way in (A459 bench a1:hold 四面: five turned from a one-place house
        stood on more than one side, one on the side opposite their way in; the spots are INFERRED)."""
        turned = self.turned.setdefault(g.serial, [])
        turned[:] = [v for v in turned if v.alive and v.serial not in self.where]
        coming = sum(1 for v, h, *rest in self.going.values() if h is g and not rest)
        a = math.atan2(u.y - g.y, u.x - g.x) + 2 * math.pi * len(turned) / (len(turned) + 1 + coming)
        turned.append(u)
        u.path = []
        simlocomotion.go_to(self.world, u, (g.x + r * math.cos(a), g.y + r * math.sin(a)))

    def hurt(self, g):
        """Crossing the REALLYDAMAGED line (and not GARRISONABLE_UNTIL_DESTROYED): everyone out. A script's damage
        calls it at once; due() catches the fight's hits the frame after (INFERRED: the game's is in the damage). A566
        engine_pkgar pko: a house a script set to 30 % (already under, self.low) is shot to 9 % and keeps its men."""
        world = self.world
        sp = self.spec(g) if self.held(g) else None
        if sp and g.alive and g.hp > 0 and self._under(g) and g.serial not in self.low \
                and 'GARRISONABLE_UNTIL_DESTROYED' not in g.kinds:
            world.note('驻军', f'{world.label(g)} 残血，乘员全出来')
            self.empty(g)


def ocl_transports(ocl, own=None):
    """The OCL's FIRE_SPECIAL_POWER nuggets (the campaign bomber drop's: transports made carrying their InitialPayload
    and casting their eject): [(template, dx, dy, the power fired)], [] for any other list. Looked for in the
    mission's texts and retail's ObjectCreationLists.xml (_ocl), then in any retail file (the drop's list is kept in
    the file of the bomber it makes, which the SageXML index does not name)."""
    got = simunits._ocl(ocl, own) or _ocl_anywhere(ocl)
    out = []
    for ch, cb in re.findall(r'<CreateObject\b(\s[^>]*)>(.*?</CreateObject>)\s*</CreateObject>', got[1] if got else '',
                             re.S):
        made, off = re.search(r'<CreateObject>\s*([^<\s]+)', cb), re.search(r'<Offset\b([^>]*)', cb)
        if made and 'FIRE_SPECIAL_POWER' in (tport.attr(ch, 'Options') or ''):
            out.append((made.group(1), tport.num(tport.attr(off.group(1), 'x') if off else 0),
                        tport.num(tport.attr(off.group(1), 'y') if off else 0),
                        tport.attr(ch, 'FireSpecialPowerTemplate')))
    return out


def _ocl_anywhere(ocl):
    if ('ocl anywhere', ocl) not in simunits._reads:
        simunits.retail_xml('')
        tag = f'id="{ocl}"'
        simunits._reads['ocl anywhere', ocl] = next(
            ((h, b) for p in simsource._retail_files.values() if tag in simunits._text(p)
             for h, b in tport.blocks(re.sub(r'<!--.*?-->', '', simunits._text(p), flags=re.S),
                                           'ObjectCreationList')
             if tport.attr(h, 'id') == ocl), None)
    return simunits._reads['ocl anywhere', ocl]


def initial_payload(template, own=None):
    """Its TransportContain's InitialPayload: [(template, count)], [] without one."""
    def read(xml):
        got = [(tport.attr(h, 'Name'), int(tport.num(tport.attr(h, 'Count'), 1))) for _, tb in
               tport.blocks(re.sub(r'<!--.*?-->', '', xml or '', flags=re.S), 'TransportContain')
               for h, _ in tport.blocks(tb, 'InitialPayload')]
        return got or None
    return simunits._chain(template, own, read) or []
