r"""What the plan simulator (sim.py) needs of a unit, from the game's own data: how fast it goes, on what (ground,
water, both, air), how far it sees, its KindOf. Retail templates from the SDK's SageXML (the index mapstudy keeps:
work\sagexml_gameobjects.json gives each template's file and KindOf; the file its LocomotorSet's NORMAL Speed and its
VisionRange / ShroudClearingRange, defines resolved; each field from the nearest template up the inheritFrom chain that
writes it, resolve()), cached in work\sim_units_v7.json. Our own units (a mission's Unit: its XML) are read the same
way, over the retail templates they inherit from; a template found nowhere gets its kind's default (DEFAULTS) and is
listed as guessed.
"""
import math
import struct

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
from engine.data.module_reads import (  # noqa: F401  (the modules' own small readers)
    _acquire, acquire, assigned_repair_rate, bridge_generation_counts, bridge_pair_generation_counts, _dies_of,
    engineer_contain, _flee_memo, hit_reaction, _hp_memo, invis_broadcast, LIFE_FPS, lift_module, lose_health,
    manager_proxy_health, max_health, meta_impact_body, meta_impact_resistance, passive_area, pick_weapons,
    prop_death, _prop_memo, queue_dock, run_off_map, self_projectile_ground_weapon, wall_builder_start)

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


def crash_frames(position, velocity, ground, gravity=1.0):
    """(frames, landing) of a falling wreck made at `position` with `velocity` (a frame) over level `ground`: frames
    from the kill to its death weapon's hit = its curve's points (meta_impact_fall) - 1. Bench 11-12 engine_crash_hit:
    the flying plane's wreck (30 points) hits its tank 30 counted frames after the kill, the hovering ones' (38
    points) 38 -- the script's count runs one frame past the hit (the sim's count of frames + 1)."""
    points, end = meta_impact_fall(position, velocity, ground, gravity)
    return len(points) - 1, end


