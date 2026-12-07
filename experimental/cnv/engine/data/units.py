r"""What the plan simulator (sim.py) needs of a unit, from the game's own data: how fast it goes, on what (ground,
water, both, air), how far it sees, its KindOf. Retail templates from the SDK's SageXML (the index mapstudy keeps:
work\sagexml_gameobjects.json gives each template's file and KindOf; the file its LocomotorSet's NORMAL Speed and its
VisionRange / ShroudClearingRange, defines resolved; each field from the nearest template up the inheritFrom chain that
writes it, resolve()), cached in work\sim_units_v7.json. Our own units (a mission's Unit: its XML) are read the same
way, over the retail templates they inherit from; a template found nowhere gets its kind's default (DEFAULTS) and is
listed as guessed.
"""
import math
import os
import re
import struct
import xml.etree.ElementTree as ET

from engine.data.source import (  # noqa: F401  (the old home's names: template location, the chain, defines)
    DEFINE, GLOBAL_DEFINES, HERE, INDEX, SAGEXML, _chain, _inherited, _reads, _sdk_source, _text, _xml, defines,
    edit_kinds, equivalent_to, expand, labpaths, number, parent, retail_xml, xml_chain)
# the block readers are the template port's (public there; review ss #5: one duration parser, '500ms' too)
from engine.ports.templates import attr as _attr, blocks as _blocks, num as _num, secs as _secs  # noqa: F401
from engine.data.merge import BODY, _ModuleTemplates, module_blocks  # noqa: F401  (the effective module tree)
from engine.data.weapons import (  # noqa: F401  (weapons, the fire rhythm, the combat cache)
    _ally_scalar, _clip_frames, COMBAT_CACHE, declared_weapons, fight, _fight_data, FPS, _frames, HIT_NUGGETS,
    _own_weapons, _pct, _pre_per_clip, read_fight, _regular_scatter, _resolve, self_projectile_speed, _shot_times,
    special_weapon, template_weapons, weapon_blasts, _weapon_files, weapon_sets, weapon_table, _weapons)
from engine.data.armor import (  # noqa: F401  (armour)
    ARMOR, ARMOR_DEFAULT, _armors, flank, FLANK_KEYS, frozen_armor, percent)
from engine.data.modifiers import (  # noqa: F401  (attribute modifiers, status bits)
    ACTING_BITS, ACTING_TYPES, effect, modifier, _retail_modifier_blocks, RETAIL_MODIFIERS, shielded, speed_scale,
    stack, status_bits, _triggers, upgrade_mods)
from engine.data.production import (  # noqa: F401  (production, command sets, upgrades)
    build_button, built, command_set, COMMAND_SETS, COMMANDS, _commands, energy, exit_of, menu, needs, production,
    _ProductionTemplates, _read_commands, tech_receivers, upgrade_cost, upgrade_menu, upgrade_needs, _upgrade_table,
    upgrade_type, UPGRADES, _with_includes)
from engine.data.ocl import (  # noqa: F401  (object creation lists)
    empty_ocl, _game_object, iron_curtain_ocl, _ocl, ocl_objects, ocl_power, ocl_round, _ocl_table, ocl_wrecks,
    _wreck_memo)
from engine.data.stats import (  # noqa: F401  (movement and vision: the units table)
    _block_of, _build, CACHE, _cached, CLEAR_HEIGHT, DEFAULTS, fly_height, _head, kind_of, locomotor_of, LOCOMOTORS,
    MissingData, _own_fields, _radii, radius, read_xml, require_data, resolve, _resolved, _retail_radius, stats,
    _surfaces, table, turning, _turning_memo, units)
from engine.data.powers import (  # noqa: F401  (special powers)
    assemble, command_power, movement_power, nugget_disguise_power, nugget_self_power, PACK_EXTRA_FRAMES, power_rules,
    power_target_type, press_records, replace_self, replace_unpack_frames, _retail_power_heads, self_module_power,
    weapon_fire_ability)

def queue_dock(template, own=None):
    """Whether the effective template supplies QueueDock (E164, work/re/e164_queuedock.md).

    Only module presence is consumed here; bone positions and waiting places remain gaps.
    """
    def read(xml):
        text = re.sub(r'<!--.*?-->', '', xml or '', flags=re.S)
        return bool(list(_blocks(text, 'QueueDockBehavior')))
    return _inherited(template, own, read, False)


def lift_module(template, own=None):
    """D50 timing interface, see work/re/d50_lift_release.md.

    Only explicit timer fields are supported; no guessed XSD defaults (an absent LiftVelocity /
    MaxElevationFromGround rises 0). soft: a SoftLandingWeapon is set (LiftTimers' landing). crash: the
    AirplaneCrashWeapon an aircraft hit fires on itself (engine/combat/lift.py), None without one.
    """
    def read(xml):
        modules = list(_blocks(re.sub(r'<!--.*?-->', '', xml or '', flags=re.S), 'LiftObjectUpdate'))
        if not modules:
            return None
        h, inner = modules[0]
        if len(modules) != 1 or inner.strip() or any(_attr(h, k) is None for k in ('TimeIncrement', 'MaxTimeLifted')):
            return False
        return dict(increment=int(_secs(_attr(h, 'TimeIncrement')) * FPS),
                    maximum=int(_secs(_attr(h, 'MaxTimeLifted')) * FPS),
                    rise=_num(_attr(h, 'LiftVelocity') or '0', 0.0),
                    top=_num(_attr(h, 'MaxElevationFromGround') or '0', 0.0),
                    soft=_attr(h, 'SoftLandingWeapon') is not None, crash=_attr(h, 'AirplaneCrashWeapon'))
    return _chain(template, own, read)


SOFT_TOP = 28.0   # the highest lift whose soft landing clears LIFTED: 28 clears, 40 / 60 keep it (INFERRED edge)


class LiftTimers:
    """Caster-owned target ledger, D50. Release does not clear object status.

    A positive counter is decremented, the target rising `rise` a frame to `top`; a zero counter releases on its
    next update. New entries use increment directly, only renewal clamps to max. A released lift with a
    SoftLandingWeapon from no higher than SOFT_TOP falls knock-back's curve (meta_impact_fall: 20 frames from 28)
    and its LIFTED_INTO_AIR goes the frame after it lands (`landed`, the host clears): bench 11-11
    engine_lift_probe, 28 up lifted 28 frames from the hit (7 + 20 + 1), 36 for 15 frames capped at 28;
    40 and 60 up never cleared (D52's 0.1 s modifier on landing; why the higher falls keep it is not read).
    """
    def __init__(self):
        self.remaining, self.height, self.landing, self.landed = {}, {}, {}, []

    def hit(self, caster, target, increment, maximum, rise=0.0, top=0.0, soft=False, serial=None):
        key = (caster, target)
        self.remaining[key] = (min(maximum, self.remaining[key] + increment)
                               if key in self.remaining else increment)
        self.height.setdefault(key, [0.0, rise, top, soft, serial])

    def tick(self, fall=lambda serial, z: len(meta_impact_fall((0.0, 0.0, z), (0.0, 0.0, 0.0), 0.0)[0])):
        """fall(target's serial, height): its fall's frames (the host's: the curve from where it is, the 20 grid's
        snap included -- 20 frames from 28 at the probe's spot, 18 at the origin); `landed`: the serials landed."""
        released, self.landed = [], []
        for target, (left, serial) in list(self.landing.items()):
            if left > 1:
                self.landing[target] = (left - 1, serial)
            else:
                self.landed.append(serial)
                del self.landing[target]
        for key, left in list(self.remaining.items()):
            h = self.height[key]
            if left > 0:
                self.remaining[key] -= 1
                h[0] = min(h[2], h[0] + h[1])
            else:
                released.append(key)
                del self.remaining[key], self.height[key]
                if h[3] and h[0] <= SOFT_TOP:
                    self.landing[key[1]] = (fall(h[4], h[0]), h[4])
        return released


def meta_impact_delay_frames(seconds):
    """D39: float32 seconds * 15, rounded to float32 before ceil.

    In particular 1.2s gives 18, not ceil(double(float32(1.2))*15)=19.
    Only ordinary positive delays at normal game speed are supported.
    """
    if not math.isfinite(seconds) or seconds <= 0:
        raise ValueError('MetaImpact delay must be finite and positive')
    def f32(value):
        return struct.unpack('<f', struct.pack('<f', value))[0]
    return math.ceil(f32(f32(seconds) * FPS))


class MetaImpactDelayQueue:
    """Isolated phase-1 expiry output, never a Physics/landing replay.

    Supply collision frame and selected payload explicitly. At c the entry is
    inserted after phase 1; c+1 first decrements D, and strict-negative expiry
    emits at c+D+1. due(frame) consumes ready events once, including skipped
    frames. Returned tuples are (expiry frame, effect, caller payload).
    Filters, Speed, time scaling, victim lifetime and Physics remain gaps.
    """

    def __init__(self, pending=None):
        self.pending = [] if pending is None else pending      # a host's own list (Damage.impact_delays)

    def enqueue(self, collision_frame, effect, payload):
        when = collision_frame + meta_impact_delay_frames(effect['delay_seconds']) + 1
        self.pending.append((when, dict(effect), payload))

    def due(self, frame):
        ready = sorted((event for event in self.pending if event[0] <= frame), key=lambda event: event[0])
        self.pending[:] = [event for event in self.pending if event[0] > frame]
        return ready


def meta_impact_velocity(effect, position, centre, height, *, detonation, resistance=0.0):
    """Ordinary immediate shock, world units/frame, before grounded lift.

    engine_knock_probe land/late: the direction uses the victim's half-height,
    but radial attenuation uses its feet. Instant hits do not push. This is a
    numerical interface for an already selected victim. Filters, delays and
    cyclonic/clear variants remain outside the ordinary execution slice.
    INFERRED: an exactly centred target uses the engine's vertical fallback;
    actual projectile collision noise can give it a different direction.
    """
    if not detonation or resistance >= 1:
        return (0.0, 0.0, 0.0)
    delta = [position[i] - centre[i] for i in range(3)]
    delta[2] += height / 2
    if effect.get('invert'):
        # engine_knock_invert a/b: inverse direction, same radial attenuation.
        # Only horizontal (ZMult=0), immediate unfiltered XML is enabled.
        delta = [-x for x in delta]
    if all(abs(x) <= 1e-4 for x in delta):
        delta = [0.0, 0.0, 1.0]
    length = math.sqrt(sum(x * x for x in delta))
    radius = effect['radius']
    distance = math.dist(position, centre)
    falloff = min(1.0, 1 - distance / radius + effect['taper']) if radius > 0 else 1.0
    scale = effect['amount'] / FPS * (1 - resistance) * falloff / length
    return (delta[0] * scale, delta[1] * scale, delta[2] * scale * effect['zmult'])


def meta_impact_ground_launch(position, velocity):
    """Grounded launch parameters, not the duration of flight.

    Default Physics gravity multiplier 1; floor-to-20 landing grid INFERRED.
    n is a landing parameter, never the flight duration.
    No airborne relaunch, terrain search, standing time or fall damage here.
    """
    if not any(velocity):
        return dict(steps=0, height=0.0, landing=tuple(position))
    vz = max(velocity[2], math.sqrt(sum(v * v for v in velocity)) / 4)
    n = max(1, int(2 * vz / (64 / FPS ** 2)))
    return dict(steps=n, height=n * vz / 4,
                landing=(math.floor((position[0] + velocity[0] * n) / 20) * 20,
                         math.floor((position[1] + velocity[1] * n) / 20) * 20,
                         position[2]))


def meta_impact_trajectory(position, velocity, landing=None):
    """Default Physics on level ground, sampled once per frame (land/late).

    Ordinary grounded launch only: no bounce, terrain obstruction or relaunch.
    Length is integrated numerically; ceil(L/b)+1, clamped to 3..128 points.
    The indent percentages are 33/66, not exact thirds.
    landing: the end the engine moved the body's own landing to (a cell it can stand on, Physics P3, bench 11-11
    engine_knock_water man / far): the curve is rebuilt to it with the launch's height a and step b unchanged (the
    engine's `build ... a= b=` line) -- man 2060 -> 2080, 5 points, apex 223.0; far 2060 -> 2500, 28 points.
    A landing lower than the launch by d (bench 11-11 engine_knock_water tank / ramp, ra3ext.log probe lines fitted to
    0.005): the first control stays 1.3 a over the launch, the second is 1.3 max(0, a - d) over it -- tank's direct
    hit (a 16.3, d 9.4) 221.47, ramp's and tank's wet ones (a < d) at the launch height. A landing higher than the
    launch (bench 11-11 engine_knock_water climb, the wet Hammer up the table's ramp, 212.5 -> 268.75, a 9.49): both
    controls 1.3 a over the LANDING (281.09; its 18 probe points fitted to 0.005), the curve over the ramp's slope.
    """
    plan = meta_impact_ground_launch(position, velocity)
    if not plan['steps']:
        return [tuple(position)]
    end, a, n = plan['landing'] if landing is None else landing, max(plan['height'], 0.5), plan['steps']
    b = max(64 / FPS**2, (math.hypot(velocity[0]*n, velocity[1]*n) + 2*plan['height']) / n)
    return _knock_curve(position, end, a, b)


def meta_impact_fall(position, velocity, ground, gravity=1.0):
    """A body set falling in the air (Physics P5, bench 11-11 engine_crash_fall: a shot-down Apollo's wreck, made
    LIKE_EXISTING INHERIT_VELOCITY x 0.5 175 over level ground, ra3ext's `shock` / `build` lines and its probe
    points): the same curve as a knock-back, its numbers from the fall. T = the free fall's frames from the drop d
    under g = 64/225 x the body's OWN GravityMultiplier (the wreck's: the live plane's 30 never comes in, it is gone);
    n = ceil(T) + 1 (37 / 8), the landing = start + velocity x n to the nearest 20 (round 180, below), a = n vz / 4,
    the step b = (horizontal speed x n + 2a + d) / n (12.2286 / 29.3680 as logged). Plain lands in 30 points (29
    frames), GM 30 in 8 (7 frames), a hovering plane's (v 0.1) in 38. Returns (points, landing)."""
    d = max(0.0, position[2] - ground)
    g = 64 / FPS**2 * gravity
    vz = velocity[2]
    t = (vz + math.sqrt(vz * vz + 2 * g * d)) / g
    h = math.hypot(velocity[0], velocity[1])
    # Round 180 (bench 11-12 engine_crash_hit, CampCHHit_mcp_1112_111034): a hovering plane's wreck, v (0.1, 0, 0),
    # logged land 3000 and b 4.8297 = (0.1 x 37 + 175) / 37 -- n is not from the landing's distance (0 there) but
    # ceil(T) + 1 (37 / 37 / 8 for hover / plain / GM 30), and the landing is start + v n to the NEAREST 20 (3003.7 ->
    # 3000, 3162.5 -> 3160, 2945 -> 2940): all three logged lines, the old rule (start + v T rounded up) missed hover's
    n = math.ceil(t - 1e-9) + 1
    end = tuple(round((position[i] + velocity[i] * n) / 20) * 20 for i in (0, 1)) + (ground,)
    a = n * vz / 4
    return _knock_curve(position, end, max(a, 0.5), (h * n + 2 * a + d) / n), end   # a's floor 0.5 as a knock's


def _knock_curve(position, end, a, b):
    """The knock curve from `position` to `end`: a cubic, its controls at 33 / 66 of the way, the first 1.3 a over
    the start, the second 1.3 max(0, a - drop) over it (both 1.3 a over a higher end), sampled at ceil(length / b)
    + 1 points (3 .. 128)."""
    drop = max(0.0, position[2] - end[2])
    first, second = position[2] + 1.3 * a, position[2] + 1.3 * max(0.0, a - drop)
    if end[2] > position[2]:
        first = second = end[2] + 1.3 * a
    controls = [position,
                (position[0] + .33 * (end[0] - position[0]),
                 position[1] + .33 * (end[1] - position[1]), first),
                (position[0] + .66 * (end[0] - position[0]),
                 position[1] + .66 * (end[1] - position[1]), second), end]

    def point(t):
        weights = ((1-t)**3, 3*(1-t)**2*t, 3*(1-t)*t*t, t**3)
        return tuple(sum(w*p[i] for w, p in zip(weights, controls)) for i in range(3))

    # Converge the polyline length rather than choosing a duration from bench values.
    count, previous = 16, 0.0
    while True:
        points = [point(i/count) for i in range(count+1)]
        length = sum(math.dist(p, q) for p, q in zip(points, points[1:]))
        if abs(length - previous) < 1e-5 or count >= 16384:
            break
        previous, count = length, count * 2
    size = min(128, max(3, math.ceil(length/b) + 1))
    return [point(i/(size-1)) for i in range(size)]


# PhysicsBehavior.xsd defaults (every campaign template's Physics: work/re/a_physics_plan.md): after a knock-back
# lands the body lies ShockStunnedTimeLow..High, then gets up for ShockStandingTime
SHOCK_STUNNED, SHOCK_STANDING = 1.0, 1.5


def meta_impact_landing_hold():
    """Frames a knocked-back body keeps still from its first frame on the ground (default Physics only, as
    meta_impact_body): bench 11-11 engine_knock_probe stand, a move order given in the air is kept and the first step
    comes 38 frames after the landing = ceil((1 + 1.5) x 15). ceil of the sum and the sum of the ceils (15 + 23) are
    both 38 here: which one RA3 takes is not told apart. Holds moving only; firing while knocked is not measured."""
    return _frames(SHOCK_STUNNED + SHOCK_STANDING)


# An attack order kept through the knock walks later than a move order: first step at landing + 50, not + 38 (bench
# 11-11 engine_knock_water farfire, the Hammer ~158 degrees round from his flight, and farwalk, straight ahead: both
# 249 from a landing at 199 -- not a turn). Which engine wait it is (the attack state's own re-think) is INFERRED.
KNOCK_ATTACK_WAIT = 12


def meta_impact_resistance(template, own=None):
    """The object's ShockwaveResistance (GameObject attribute, inherited; schema default 0): BaseVehicle 90,
    BaseRepairDrone 120, JapanMechaKing 101, infantry 0. A shock whose nugget amount is under it launches nothing
    (Physics P3 gate, bench 11-11 engine_knock_water: 89 and edge's first try at 60 nobody, 90 and 91 all three): the
    raw ShockWaveAmount, before the distance falloff -- the dry Hammer flew at 90 with 0.63 of it (57)."""
    def read(xml):
        head = re.search(r'<GameObject\b[^>]*>', xml)
        value = _attr(head.group(0), 'ShockwaveResistance') if head else None
        return None if value is None else _num(value)
    return _inherited(template, own, read, None) or 0.0


def meta_impact_body(template, own=None):
    """Height for an unmodified Physics module, None for unsupported/no Physics.

    Restrict the first execution slice to the probe's default module. Overrides
    (including resistance, gravity and alternate curve branches) remain gaps.
    """
    physics = _inherited(template, own, lambda xml: next(_blocks(xml, 'Physics'), None), None)
    if physics is None or (physics[1] or '').strip() or set(re.findall(r'(\w+)\s*=', physics[0])) - {'id'}:
        return None
    def height(xml):
        geometry = next(_blocks(xml, 'Geometry'), None)
        shape = next(_blocks(geometry[1] or '', 'Shape'), None) if geometry else None
        # Retail Tesla Trooper spells this as Height = "15.0".
        value = re.search(r'\bHeight\s*=\s*"([^"]*)"', shape[0]) if shape else None
        return _num(value.group(1)) if value else None
    return _inherited(template, own, height, None)


def bridge_generation_counts(template, length, own=None, *, head=None):
    """Count-only model for the two measured HB_Bridge_02 lengths (270/700).

    No world bodies/positions, pathing, health sharing or repair are generated.
    Other lengths/configurations return None: rounding beyond these samples is
    INFERRED. Read the XML or use the caller's resolved BridgeBuilder block so
    overrides cannot silently reuse retail results.
    """
    if template != 'HB_Bridge_02' or length not in (270, 700):
        return None
    def read(xml):
        return next((attrs for attrs, _ in _blocks(re.sub(r'<!--.*?-->', '', xml or '', flags=re.S),
                                                   'BridgeBuilder')), None)
    head = _chain(template, own, read) if head is None else head
    if not head:
        return None
    data = {key: _attr(head, key) for key in (
        'EndCap', 'EndCap2', 'EndCapLen', 'CenterPiece', 'CenterPieceLen',
        'CenterPieceB', 'CenterPieceBLen', 'GateHouse', 'GateHouse2', 'Width')}
    fields = ('EndCap', 'EndCap2', 'CenterPiece', 'CenterPieceB', 'GateHouse')
    suffixes = ('End', 'End2', 'Center', 'Center2', 'GateHouse')
    if any(data[k] != 'HB_Bridge_02_' + v for k, v in zip(fields, suffixes)):
        return None
    if tuple(_num(data[k]) for k in ('EndCapLen', 'CenterPieceLen', 'CenterPieceBLen')) != (75, 150, 150) \
            or data['GateHouse2'] not in (None, data['GateHouse']) or _num(data['Width']) != 190:
        return None
    # Only the measured sample points; no unmeasured rounding law is assumed.
    counts = (1, 1, 1, 0, 2) if length == 270 else (1, 1, 2, 2, 2)
    return {data[k]: n for k, n in zip(fields, counts)}


def bridge_pair_generation_counts(start, end, length, own=None):
    """Count-only retail mixed-pair baseline, HB start / Bridge1a end, 270/700.

    No world creation or geometry. Only the exact measured pair/configuration is
    supported; end-marker template usage does not imply its builder creates parts.
    engine_bridgebuilder_b:b reads 1322/12/1322/33 (2026-11-11); Bridge1 parts zero.
    """
    if (start, end) != ('HB_Bridge_02', 'Bridge1a'):
        return None
    counts = bridge_generation_counts(start, length, own)
    if counts is None:
        return None
    def read(xml):
        for head, _ in _blocks(re.sub(r'<!--.*?-->', '', xml or '', flags=re.S), 'BridgeBuilder'):
            return {key: _attr(head, key) for key in (
                'EndCap', 'EndCap2', 'EndCapLen', 'CenterPiece', 'CenterPieceLen',
                'CenterPieceB', 'CenterPieceBLen', 'GateHouse', 'GateHouse2', 'Width')}
        return None
    data = _chain(end, own, read)
    expected = dict(EndCap='Bridge1_End', EndCap2='Bridge1_End2',
                    CenterPiece='Bridge1_Center2', CenterPieceB='Bridge1_Center2',
                    GateHouse='Bridge1_GateHouse')
    if not data or any(data[k] != v for k, v in expected.items()):
        return None
    if tuple(_num(data[k]) for k in ('EndCapLen', 'CenterPieceLen', 'CenterPieceBLen', 'Width')) \
            != (25, 50, 50, 180) or data['GateHouse2'] not in (None, data['GateHouse']):
        return None
    return dict(counts, **{'Bridge1_' + suffix: 0 for suffix in
                          ('End', 'End2', 'Center', 'Center2', 'GateHouse')})


def manager_proxy_health(template, own=None):
    """Whole-proxy effective HP of a template whose Body is a ManagerBody (the caller asks for one only: Sim.add, by
    the port's ManagerBody blocks); INFERRED from engine_managerbody a / b.

    HB_Bridge_02 at lengths 270 / 700 loses 20 percent to 200 script damage,
    independent of length, and lethal damage leaves a live 1-percent proxy.
    Use the retail center body's MaxHealth (1000), not ManagerBody's XML 1.
    Mapping that observable floor to exactly 1% HP is INFERRED (a counter-side
    minimum of 1 could hide lower internal HP); internal HP,
    other bridge configurations, segment damage/sharing and repairs are unbenched.
    This creates no bridge pieces and does not sum their health.
    """
    def read(xml):
        for head, _ in _blocks(re.sub(r'<!--.*?-->', '', xml or '', flags=re.S), 'BridgeBuilder'):
            center = _attr(head, 'CenterPiece')
            return max_health(center, own) if center else None
        return None
    return _chain(template, own, read)


def wall_builder_start(template, own=None):
    """Startup only: wallinitover:a observed a same-id status override retaining the inherited startup flag.

    WALL_SEGMENT and NO_ATTACK statuses are measured alone and together.
    wallinitmodel:a measured default and overridden model conditions on preplaced
    walls. wallinitoffmod:a measured named spawn with a same-id override that
    disables both inherited model conditions. Other flags,
    combinations and creation paths are INFERRED. Construction, connections and
    limits are gaps.
    """
    for head, _ in module_blocks(template, 'WallBuilderBehavior', own):
        return {'secondary': _attr(head, 'StartInSecondaryModel', 'false').lower() in ('true', '1'),
                'status': frozenset(_attr(head, 'SecondaryObjectStatus', 'WALL_SEGMENT').split()),
                'conditions': frozenset(_attr(head, 'SecondaryModelConditions', 'WALL_SEGMENT').split())}
    return None


def lose_health(template, own=None):
    """The template's state-gated LoseHealthUpdate: (DamagePerSecond, the ObjectStatusValidation RequiredStatus set),
    None without one. Bench 11-14 engine_acts_tgl (round 223): the Kirov's afterburners (GENERIC_TOGGLE_STATE) take
    200 a second of its 6000 from the press until the next press, 100 % -> 60 % over 12 s; HealthTrigger 0 % read as
    no floor; engine_drain a: the Dreadnought's 101 % drains from full health. One without a RequiredStatus is not
    modelled. The third item is the ForbiddenStatus set (engine_drain a: UNDER_IRON_CURTAIN holds the drain)."""
    def read(xml):
        for head, inner in _blocks(re.sub(r'<!--.*?-->', '', xml or '', flags=re.S), 'LoseHealthUpdate'):
            v, _ = next(_blocks(inner, 'ObjectStatusValidation'), ('', ''))
            need = frozenset((_attr(v, 'RequiredStatus') or '').split())
            if need:
                return (_num(_attr(head, 'DamagePerSecond'), 0.0), need,
                        frozenset((_attr(v, 'ForbiddenStatus') or '').split()))
        return None
    try:
        return _inherited(template, own, read, None)
    except (OSError, ValueError):
        return None


def invis_broadcast(template, own=None):
    """The mirage tank's InvisibilityBroadcastUpdate (engine line C round 9, engine_stealth a / b, bench 11-05,
    docs/engine/stealth.md 1-2): {'range': BroadcastRange, 'period': UpdatePeriod frames, 'self': AffectsSelf,
    'relation' / 'include' / 'exclude' (the BroadcastObjectFilter: Relationship, Include KindOf, StatusBitFlagsExclude),
    'needs': ObjectStatusValidation RequiredStatus -- the broadcaster must carry them}; None without the module."""
    def read(xml):
        for head, inner in _blocks(re.sub(r'<!--.*?-->', '', xml or '', flags=re.S), 'InvisibilityBroadcastUpdate'):
            f, _ = next(_blocks(inner, 'BroadcastObjectFilter'), ('', ''))
            v, _ = next(_blocks(inner, 'ObjectStatusValidation'), ('', ''))
            return {'range': _num(_attr(head, 'BroadcastRange'), 0.0),
                    'period': max(1, int(round(_secs(_attr(head, 'UpdatePeriod') or '1s') * LIFE_FPS))),
                    'self': (_attr(head, 'AffectsSelf', 'false') or '').lower() == 'true',
                    'relation': set((_attr(f, 'Relationship') or 'ALLIES ENEMIES NEUTRAL').split()),
                    'include': set((_attr(f, 'Include') or '').split()),
                    'exclude': set((_attr(f, 'StatusBitFlagsExclude') or '').split()),
                    'needs': set((_attr(v, 'RequiredStatus') or '').split())}
        return None
    try:
        return _inherited(template, own, read, None)
    except (OSError, ValueError):
        return None


_flee_memo = {}


def run_off_map(template, own=None):
    """The waypoint name a template's RunOffMapBehavior runs to (RunOffMapWaypointName), '' for the module with none
    named, None without the module (a structure: it does not run -- docs/engine/runoffmap.md 1, bench 11-06 engine_runoffmap
    c). BaseInfantry and BaseVehicle both carry it with RequiresSpecificTrigger true: PLAYER_SET_ALL_UNITS_TO_FLEE starts
    it (RequiresSpecificTrigger false would start it at birth: nobody writes that, not modelled)."""
    key = (template, (own or {}).get(template))
    if key not in _flee_memo:
        def read(xml):
            for head, _ in _blocks(re.sub(r'<!--.*?-->', '', xml or '', flags=re.S), 'RunOffMapBehavior'):
                if _attr(head, 'RequiresSpecificTrigger') == 'false':
                    return None
                return _attr(head, 'RunOffMapWaypointName') or ''
            return None
        try:
            _flee_memo[key] = _chain(template, own, read)
        except (OSError, ValueError):
            _flee_memo[key] = None
    return _flee_memo[key]


def pick_weapons(slots, status, upgrades=(), lines=False):
    """The weapons a unit holds under `status` with `upgrades` (the object's and its player's upgrade names): per
    slot the first line (a PRIMARY_WEAPON one before the rest) whose need bits are all set and forbid bits none set;
    one that cannot hurt or reach (the target painter) is no gun. lines: (the guns, per gun the slot's other lines
    the status allows that are guns or call a power -- a SpecialPowerNugget, A374) -- the slot fires the first of the gun and these that can take the target
    (engine.orders.target.picks; A371, engine_liftair a: the crewed turret's PRIMARY ground lift, its SECONDARY air
    lift at a plane; the others in XML order, INFERRED)."""
    from engine.modules import weaponset
    if upgrades:
        status = set(status) | {weaponset.UPGRADE_BIT + u.lower() for u in upgrades}
    guns, others = [], []
    for s in slots:
        ok = [w for need, forbid, prim, w in sorted(s, key=lambda e: not e[2]) if need <= status and not forbid & status]
        if ok and weaponset.armed(ok[0]):
            guns.append(ok[0])
            others.append(tuple(w for w in ok[1:] if weaponset.armed(w) or w.get('special_powers')))
    return (guns, others) if lines else guns


LIFE_FPS = 15                   # the game's logic frames a second (bench 2026-10-28, probe align)


def _dies_of(head, death):
    """A DieMuxData's DeathTypes takes this death type: 'ALL' less its '-X's, or the types it names; never one of
    its DeathTypesForbidden."""
    no = re.search(r'DeathTypesForbidden="([^"]*)"', head)
    if no and death in no.group(1).split():
        return False
    m = re.search(r'\bDeathTypes="([^"]*)"', head)
    words = (m.group(1) if m else 'ALL').split()
    if 'ALL' in words:
        return f'-{death}' not in words
    return death in words or f'+{death}' in words


_prop_memo = {}


def prop_death(template, own=None):
    """What a script kill does to a PropBody (the caller asks for one only: Sim.add, by its Body module's kind --
    the reader before step B2b, prop_body, also said whether the Body was one): 'dies' when a DestroyDie / SlowDeath
    up the chain takes a NORMAL death, else 'stays'. Bench 11-10 engine_propbody a / b / c: a PropBody has no
    health (the percent reads 0, NAMED_DAMAGE 10 changes nothing), a Hammer told to attack never fires (UNATTACKABLE),
    and NAMED_KILL leaves a street segment (PropBody only) standing for good; a tree / lantern (SlowDeath only for
    TOPPLED) topples where it stands and is gone its ToppleUpdate delay + 1 frames later (61 / 121), never dying."""
    key = (template, (own or {}).get(template))
    if key not in _prop_memo:
        def destroyer(xml):
            text = re.sub(r'<!--.*?-->', '', xml or '', flags=re.S)
            for tag in ('DestroyDie', 'SlowDeath'):
                for _, inner in _blocks(text, tag):
                    if _dies_of(next((h for h, _ in _blocks(inner, 'DieMuxData')), ''), 'NORMAL'):
                        return True
            return None
        _prop_memo[key] = 'dies' if _chain(template, own, destroyer) else 'stays'
    return _prop_memo[key]


_hp_memo = {}


def max_health(template, own=None):
    """MaxHealth from the nearest template up the inheritFrom chain that writes it (a define spelled out), None when
    none does: a civilian house writes none of its own (AM_Apartments_01 -> BaseCivilianStructureMedium's
    =$CIV_HEALTH_MEDIUM, 3000; bench 11-05 engine_garrison hp: NAMED_DAMAGE 2600 left 13 %)."""
    key = (template, (own or {}).get(template))
    if key not in _hp_memo:
        def read(xml):
            return number(re.sub(r'<!--.*?-->', '', xml or '', flags=re.S), 'MaxHealth')
        try:
            _hp_memo[key] = _chain(template, own, read)
        except (OSError, ValueError):
            _hp_memo[key] = None
    return _hp_memo[key]


def crash_frames(position, velocity, ground, gravity=1.0):
    """(frames, landing) of a falling wreck made at `position` with `velocity` (a frame) over level `ground`: frames
    from the kill to its death weapon's hit = its curve's points (meta_impact_fall) - 1. Bench 11-12 engine_crash_hit:
    the flying plane's wreck (30 points) hits its tank 30 counted frames after the kill, the hovering ones' (38
    points) 38 -- the script's count runs one frame past the hit (the sim's count of frames + 1)."""
    points, end = meta_impact_fall(position, velocity, ground, gravity)
    return len(points) - 1, end


def engineer_contain(template, own=None):
    """Nearest EngineerContain, including retail xi:includes, or None.

    Only the three-engineer NONE filter (optionally Relationship=ALLIES) is
    implemented. Other filters/replacements are surfaced as unsupported.
    """
    def read(xml):
        text = re.sub(r'<!--.*?-->', '', xml or '', flags=re.S)
        def include(m):
            path = os.path.join(SAGEXML, *m.group(1).split('/'))
            return open(path, encoding='utf-8').read() if os.path.isfile(path) else m.group(0)
        text = re.sub(r'<xi:include\b[^>]*href="DATA:([^"]+)"[^>]*/>', include, text)
        block = next(_blocks(text, 'EngineerContain'), None)
        if block is None:
            return None
        head, inner = block
        fh, fi = next(_blocks(inner, 'CanEnterFilter'), ('', ''))
        allowed = frozenset(x.strip().lower() for x in re.findall(r'<IncludeThing>([^<]+)</IncludeThing>', fi))
        relations = frozenset((_attr(fh, 'Relationship') or '').split())
        supported = (_attr(fh, 'Rule') == 'NONE' and bool(allowed)
                     and set(re.findall(r'(\w+)\s*=', fh)) <= {'Rule', 'Relationship'}
                     and not re.sub(r'<IncludeThing>[^<]+</IncludeThing>', '', fi).strip()
                     and relations <= {'ALLIES'}
                     and not _attr(head, 'ReplaceWith'))
        return dict(enabled=_attr(head, 'ImmediatelyEnabled', 'false').lower() == 'true',   # bridge: a gatehouse's
                    bridge=_attr(head, 'id') == 'ModuleTag_EngineerContainBridge',      # (engine_bridgefix a)
                    allowed=allowed, relations=relations, supported=supported,
                    status=frozenset(_attr(head, 'ObjectStatusToSet', 'NO_REFUND').split()))
    return _chain(template, own, read)


_acquire = {}


def acquire(template, own=None):
    """The words of a template's AIUpdate AutoAcquireEnemiesWhenIdle (YES = takes enemies by itself when idle,
    ATTACK_BUILDINGS = buildings too); [] when it writes none (Generals' default 0: no idle acquiring). Retail
    2026-11-08: of the 56 armed templates 50 YES, 4 NO (tech-building guns), 2 none (Riptide, Bullfrog); one squad
    'YES ATTACK_BUILDINGS'."""
    if own and template in own:
        m = re.search(r'\bAutoAcquireEnemiesWhenIdle="([^"]*)"', own[template])
        return m.group(1).split() if m else []
    key = template.lower()
    if not _acquire:
        _acquire[None] = {t: p for t, _, p in units()}
    if key not in _acquire:
        path = _acquire[None].get(key)
        text = open(path, encoding='utf-8', errors='replace').read() if path else ''
        m = re.search(r'\bAutoAcquireEnemiesWhenIdle="([^"]*)"', text)
        _acquire[key] = m.group(1).split() if m else (['YES'] if not path else [])
    return _acquire[key]


def assigned_repair_rate(template, power, own=None):
    """E67 explicit dispatch only; retail drone configuration, no allocation model.

    Custom drone XML/dispatch flags remain unmeasured. The rate comes from the
    retail passive healing module, rather than the observed final percentage.
    `power`: the SpecialPowerTemplate a plain AssignSlavesTargetObjectSpecialPower module of the template serves
    (simassign asks its modules: step M13).
    """
    if power != 'SpecialPower_TargetedRepairVehicle' or not module_blocks(template, 'SpawnBehavior', own):
        return None
    if any(k in (own or {}) for k in ('AlliedWarFactoryRepairDrone', 'BaseRepairDrone')):
        return None
    def healing(xml):
        for head, _ in _blocks(xml or '', 'PassiveAreaEffectBehavior'):
            if _attr(head, 'AffectAttached') == 'true':
                return _num(_attr(head, 'HealingPointsPerSecond'))
        return None
    return _chain('AlliedWarFactoryRepairDrone', own, healing)


def passive_area(template, own=None):
    """E70 retail engineer aura only; other PassiveAreaEffect configurations are gaps.

    Return (radius, fraction/second, beneficiary cap) for the measured shape.
    E145: explicit default zero and a one-beneficiary cap are measured; larger
    caps and beneficiary selection order remain gaps.
    Nearest group wins, including unsupported overrides. Attachment/drone healing
    is deliberately outside this independent area-healing slice.
    """
    import xml.etree.ElementTree as ET

    def read(xml):
        blocks = list(_blocks(re.sub(r'<!--.*?-->', '', xml or '', flags=re.S),
                              'PassiveAreaEffectBehavior'))
        if not blocks:
            return None
        if len(blocks) != 1:
            return False
        head, inner = blocks[0]
        node = ET.fromstring('<PassiveAreaEffectBehavior ' + head + '>' + inner +
                             '</PassiveAreaEffectBehavior>')
        attrs = dict(node.attrib)
        attrs.pop('id', None)
        radius = attrs.pop('EffectRadius', None)
        cap = attrs.pop('MaxBeneficiaries', '0')
        if cap not in ('0', '1'):
            return False
        if attrs != dict(HealingPercentPerSecond='10%', AffectWoundedOnly='true',
                         AffectUnderAttack='true', DisabledTypesToProcess='HELD'):
            return False
        children = list(node)
        if len(children) != 2:
            return False
        filt, state = children
        if (filt.tag != 'AllowFilter' or dict(filt.attrib) != dict(
                Rule='ANY', Relationship='ALLIES', Include='INFANTRY') or
                [(c.tag, (c.text or '').strip(), dict(c.attrib), len(c)) for c in filt] != [
                    ('ExcludeThing', 'SovietScoutVehicle', {}, 0)] or
                state.tag != 'ObjectStatusValidation' or len(state) or
                dict(state.attrib) != dict(RequiredStatus='GENERIC_TOGGLE_STATE')):
            return False
        value = number('EffectRadius="' + (radius or '') + '"', 'EffectRadius')
        return (value, .1, int(cap)) if value == 100 else False

    return _chain(template, own, read)


def hit_reaction(template, own=None):
    """E172: zero-threshold heavy HIT_REACTION with status validation.

    The shielded Peacekeeper and the conscript's BITTEN / GoIdle case are measured.
    Nonzero thresholds, light/medium reactions and IgnoreIdleCheck turning remain gaps.
    """
    def read(xml):
        for head, inner in _blocks(re.sub(r'<!--.*?-->', '', xml or '', flags=re.S), 'HitReactionBehavior'):
            if (_attr(head, 'xai:joinAction') == 'Remove'
                    or _num(_attr(head, 'HeavyDamageHitReactionThreshold', '0')) != 0
                    or any(_num(_attr(head, k, '0')) != 0 for k in
                           ('LightDamageHitReactionThreshold', 'MediumDamageHitReactionThreshold'))
                    or any(_secs(_attr(head, k, '0s')) != 0 for k in
                           ('LightDamageHitReactionLifeTimer', 'MediumDamageHitReactionLifeTimer'))):
                return False
            validation = next(_blocks(inner, 'ObjectStatusValidation'), ('', ''))[0]
            return dict(seconds=_secs(_attr(head, 'HeavyDamageHitReactionLifeTimer', '0s')),
                        death_types=set(_attr(head, 'RequiredDeathTypes', '').split()),
                        go_idle=_attr(head, 'GoIdleWhenDamaged') == 'true',
                        rotate=_attr(head, 'RotateToSourceWhenDamaged', 'false') == 'true',
                        required=set(_attr(validation, 'RequiredStatus', '').split()),
                        forbidden=set(_attr(validation, 'ForbiddenStatus', '').split()))
        return None
    return _chain(template, own, read) or None


def self_projectile_ground_weapon(template, own=None):
    """Ground-hit payload of the real Sickle's BezierProjectile (knock_sickle).

    Only dispatch after landing is measured here; curved flight and landing
    coordinates are still supplied by the existing INFERRED leap scheduler.
    """
    def read(xml):
        head, _ = next(_blocks(xml, 'BezierProjectile'), ('', ''))
        return _attr(head, 'GroundHitWeapon') or None
    return _inherited(template, own, read, None)


