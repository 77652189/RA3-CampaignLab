"""The small readers each module keeps of the game's data: one module's fields of a template (QueueDock, the lift,
ShockwaveResistance and the Physics height, the bridge's generation counts, ManagerBody and PropBody, the wall
builder, LoseHealth, the invisibility broadcast, RunOffMap, MaxHealth, EngineerContain, AutoAcquireEnemiesWhenIdle,
the drones' repair rate, the engineer's aura, HIT_REACTION, the Sickle's ground payload), the weapons a unit holds
under its status (pick_weapons) and the logic frame rate (LIFE_FPS). Each moves to its own engine/modules/<name>.py
later; engine.data.units re-exports these names (its old home)."""
import os
import re
import xml.etree.ElementTree as ET

from engine.data.merge import module_blocks
from engine.data.source import SAGEXML, _chain, _inherited, number
from engine.data.stats import units
from engine.data.weapons import FPS
from engine.ports.templates import attr as _attr, blocks as _blocks, num as _num, secs as _secs


def queue_dock(template, own=None):
    """Whether the effective template supplies QueueDock (E164, work/re/e/e164_queuedock.md).

    Only module presence is consumed here; bone positions and waiting places remain gaps.
    """
    def read(xml):
        text = re.sub(r'<!--.*?-->', '', xml or '', flags=re.S)
        return bool(list(_blocks(text, 'QueueDockBehavior')))
    return _inherited(template, own, read, False)


def lift_module(template, own=None):
    """D50 timing interface, see work/re/d/d50_lift_release.md.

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
    limits: 'max' / 'connect', MaxNumSegments and the ConnectingObjectFilter's other templates (A589).
    """
    for head, inner in module_blocks(template, 'WallBuilderBehavior', own):
        return {'max': int(_num(_attr(head, 'MaxNumSegments'), 0)),
                'connect': [t for t in re.findall(r'<IncludeThing>\s*(\w+)', inner) if t != template],
                'secondary': _attr(head, 'StartInSecondaryModel', 'false').lower() in ('true', '1'),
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
