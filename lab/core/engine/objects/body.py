"""L2 body: health lost by itself, death and removal (ADR 0029, docs/engine/sim-layers.md; bench docs/engine/sell.md).

`Life` kills a body (`kill`: its Die modules told -- its spawn's refill, its garrison, its FireWeaponWhenDead's weapon
(`fire`) and an aircraft's falling wreck (`create`, `air_crash`) queued as death blasts) or deletes it (`delete`: no death) -- the one entry each (step B4b) --, sells a structure
(`sell`: the refund; its StructureSellUpdate module deletes it later, as a lifetime's and a toppled prop's modules end
theirs -- the expire cell's modules since steps M1, M2, M10) and runs LoseHealthUpdate (`lose_health`), over the world
it is given (simworld.WORLD_API only). The peers it needs are handed in by the caller (the kernel World's kill / remove, the script's sell, the frame's lose_health): the garrison (simgarrison, L2), the
death-blast queue (L2 queues, L3's death_blast_due fires them), the ground's height, the template's toggles and the
modifiers (L2), `destroy` itself for a lifetime's death, and the money's `credit` (L4) for a sale's refund -- this
module never imports them.
Fields it owns: its own `lose_of`, `blasts_of`, `made_of`; on a body `alive`, `deleted`, `died_at`.
Two entries for the skirmish AI, which writes no body field itself: `last_until` (a lifetime the reader missed) and
`fill` (the stats of a body simunits does not know, from the model's library).
"""
import math
import re

import engine.data.units as simunits
import engine.ports.templates as tport
import engine.objects.knock as simknock
import engine.objects.level as simlevel
import engine.objects.modifier as simmodifier
import engine.world.handle as simworld
from engine.kernel import interfaces, module
from engine.modules import locomotor
import engine.world.living as simliving

SELL_PERCENT = 0.5              # SellPercentage (SDK default); SellTime: engine/modules/sell.py
HOVER_DRIFT = 0.2               # a frame: a hovering plane's velocity (air_crash)


def _attached_object(ocl, own):
    """X140: one ground-aligned object made with IGNORE_ALL_OBJECTS and ATTACH_TO_SOURCE."""
    got = simunits._ocl(ocl, own) if ocl else None
    if not got or tport.attr(got[0], 'Flags'):
        return None
    match = re.fullmatch(r'\s*<CreateObject\b([^<>]*)>\s*<CreateObject>(\w+)</CreateObject>'
                         r'\s*</CreateObject>\s*', got[1])
    if not match:
        return None
    head, template = match.groups()
    attrs = dict(re.findall(r'(\w+)="([^"]*)"', head))
    if (attrs.keys() == {'Options', 'Disposition'} and attrs['Disposition'] == 'ON_GROUND_ALIGNED'
            and set(attrs['Options'].split()) == {'IGNORE_ALL_OBJECTS', 'ATTACH_TO_SOURCE'}):
        return template
    return None


def top(ground_z, own, b):
    """b's height: its z, else the ground's under it + its PreferredHeight (simunits.fly_height; 0 on the ground)."""
    return b.z if b.z is not None else ground_z(b.x, b.y) + simunits.fly_height(b.template, own)


def aim_pitch(ground_z, own, b, target):
    """The height part of the unit direction from b to `target` for b's AimWeapon (interfaces.Aim; Sim.shots_due), 0.0
    without one or a target."""
    if target is None or b.find(interfaces.Aim) is None:
        return 0.0
    dz = top(ground_z, own, target) - top(ground_z, own, b)
    return dz / (math.hypot(target.x - b.x, target.y - b.y, dz) or 1.0)


def dying(b, now, named_frame, script_memory):
    """Whether a body is still dying, including the order-frame signal when queried by NAMED_DYING."""
    if b is None or b.alive:
        return False
    if b.deleted:
        marked_at, removed = script_memory.get('TEAM_DELETE_LIVING', (None, ()))
        return named_frame is not None and marked_at == named_frame and b.serial in removed
    return 'DESTROYED' not in b.engine_status and now - b.died_at <= b.linger + 1e-9


class Life:
    def __init__(self):
        self.lose_of = {}              # template -> simunits.lose_health rule
        self.blasts_of = {}            # death weapon -> simunits.weapon_blasts (the world's own templates are fixed)
        self.made_of = {}              # (ObjectCreationList, fight) -> what Life.leave makes

    def create(self, world, b, ocl, airborne, death_blasts, ground_z, fight=False):
        """The kernel's make (World.create) for a CreateObjectDie (engine/modules/createobjectdie.py, step B5b): a
        death in the air makes its wrecks fall (air_crash), a death of age or in a fight leaves (leave)."""
        if airborne:
            self.air_crash(world, b, ocl, death_blasts, ground_z, fight == module.PLAYER_GONE)
        else:
            self.leave(world, b, ocl, fight)

    def _create_at_source(self, world, source, template, name):
        return world.add(name, template, source.owner, source.x, source.y, by=source.name, at=world.t)

    def leave(self, world, b, ocl, fight=False):
        """What a death of age leaves (b killed, NAMED_DESTROYED, gone from areas at once -- bench 2026-11-07
        engine_life, no body lingers): each object its ObjectCreationList lists made where it stood, that frame, its
        owner's, team's and facing (the ice core's wall), at its nugget's health share (simunits.ocl_objects); a
        death in a fight only the list's infantry (bench 11-22 aigarrbld: a power plant's Peacekeeper; in retail
        only the structures' BuildingDestruction / BuildingSuicide lists make any -- the rubble, debris and effects
        of the others are not made, INFERRED)."""
        own = world.own
        if (ocl, fight) not in self.made_of:
            self.made_of[ocl, fight] = [(t, share) for t, share, live in simunits.ocl_objects(ocl, own)
                                        if (not fight or 'INFANTRY' in simunits.resolve(t, own)['kinds'])
                                        and not (live and fight == module.PLAYER_GONE)]
        for tmpl, share in self.made_of[ocl, fight]:
            n = self._create_at_source(world, b, tmpl, simworld.free_name(world, '#left', f'of {b.name}'))
            n.team, n.angle = b.team, b.angle
            if share < 1.0:
                n.set_hp(n.max_hp * share)
            world.note('留下', f'{tmpl}（{world.label(b)} {"被摧毁" if fight else "寿命到了"}）')
            if world.blocks(n):
                world.reblock()

    def sell(self, world, b, garrison, modify, credit):
        """SELL_OBJECT (bench 2026-11-06 engine_sell, docs/engine/sell.md): a living structure that is not unpacking
        and not already sold is paid at once -- round(round(cost x 50%) x health share) -- and carries SOLD; 30 frames
        later it is deleted (no death, no ruin); meanwhile it still counts as power and can still be killed (then the
        money stays paid and it is just dead). Anything else: nothing happens. KindOf NOT_SELLABLE is refused. Not read: a
        template's RefundValue, the factory's queue. Only a template with a StructureSellUpdate sells (up its inheritFrom
        chain, the template data port simunits.module_blocks; in the SDK only BaseStructure.xml has one;
        bench 11-17 engine_garrison del: SELL_OBJECT on a civilian house, which has none, leaves it standing, unsold,
        owned and still manned, no refund). The garrison empties in the sale's frame (simgarrison; bench 11-17
        engine_sell g: a SovietBunker's peacekeeper ENCLOSED 9 frames, out from the sale on)."""
        if b is None or not b.alive or 'STRUCTURE' not in b.kinds or 'NOT_SELLABLE' in b.kinds:
            return                              # bench 11-24 blackcanyon lock: the NOT_SELLABLE copy stays
        m = b.find(interfaces.Sell)             # StructureSellUpdate (engine/modules/sell.py, step M10)
        if m is None or m.gone_frame() is not None:
            return
        garrison.empty(b)
        now = world.frame_now()
        if b.unpack_end is not None and now < b.unpack_end:
            return                                                  # engine_sell c: refused while it unpacks
        world.used.add('sell')
        cost = simunits.production(b.template, world.own)[0]
        refund = math.floor(math.floor(cost * SELL_PERCENT + 0.5) * (b.hp / b.max_hp if b.max_hp else 1.0) + 0.5)
        credit(b.owner, refund)
        b.script_status.add('SOLD')
        modify(b)
        m.start_sale(now)
        world.note('出售', f'{world.label(b)}（退 {refund}）')

    def kill(self, world, b, why, death='NORMAL', cause=''):
        """The one death entry (World.kill, step B4b): b killed -- its Die modules told (module.Death, `death` its
        death type: a crush's CRUSHED lies its SlowDeath out; `cause` 'lifetime' a death of age: its CreateObjectDie
        leaves its list, World.create; an aircraft's makes its wreck fall; its FireWeaponWhenDead fires, World.fire),
        then its Destroy modules (_out); an immortal body takes lethal damage instead, and a prop that cannot die falls
        or stays."""
        if not b.alive:
            return
        if b.immortal:
            # Object::kill (also script KILL, crushing etc.) is lethal damage;
            # only direct deletion bypasses the body's internalChangeHealth.
            b.damage(b.max_hp)
            return
        if b.prop and (b.topple or b.prop == 'stays'):
            # engine_propbody b (bench 11-10): a killed topple prop falls where it stands (no fall time) and is gone
            # its delay later, never dying (expire; 61 / 121 frames counted with the kill's); a PropBody with nothing
            # to take its death stays for good
            if b.topple:
                b.find(interfaces.Topple).fall_where_it_stands(world.frame_now())
            return
        self._out(world, b, why, False, death, cause)
        b.set_hp(0.0, tell=False)
        if simunits.prop_death(b.template, world.own) == 'stays':
            # engine_block gk (bench 11-22): a killed GV_Ring02 (no DestroyDie / SlowDeath up its chain) stays where
            # it stood with NO_COLLISIONS, still one of its player's objects to a status count
            b.engine_status.add('NO_COLLISIONS')
            b.status = b.status | {'NO_COLLISIONS'}
        self._gone(world, b, why, False)

    def fire(self, world, b, weapon, death_blasts, at=None, ups=frozenset(), links=None):
        """The kernel's fire (World.fire) for a FireWeaponWhenDead (engine/modules/fireweaponwhendead.py, step B5c;
        bench 11-05 engine_spawn_refill): each DamageNugget of the WeaponTemplate `weapon` (simunits.weapon_blasts)
        queued to go off where b died (or at `at`), its delay after, as b's (simdamage.death_blast_due); each EMP
        ParalyzeNugget (simunits.special_weapon: a FireWeaponUpdate's short circuit, E218) a pulse there at once. A
        nugget's Required / ForbiddenUpgrade read against `ups` (World.upgrades: b's and its player's; review 1125 G:
        the harpoon's crush leeches with the Crush Puppies power, else kills plain)."""
        (x, y), now = at or (b.x, b.y), world.frame_now()
        blasts, pulses, powers, texts, area, attached = self._weapon(world, weapon)
        for dmg, typ, reach, after, affects, ally, (need, ban, leech) in blasts:
            if need <= ups and not ban & ups:
                world.used.add('death weapon')
                death_blasts.append((now + simunits._frames(after), x, y, dmg, typ, reach,
                                     affects, b.owner, b, ally, False, None, 1.0, None, leech))
        for p in pulses:
            death_blasts.append((now, x, y, 0.0, 'EMP', p['radius'], frozenset(), b.owner, b, 1.0, False, None, 1.0, p))
        for p in powers:
            # a SpecialPowerNugget casts b's own power at (x, y): the Liberty's deck store / send (A427, the jump's
            # Source / DestinationWeapon, engine/modules/teleport.py TeleportAbility)
            for m in b.find(interfaces.Store):
                if m.power() == p:
                    m.store((x, y), texts)
            for m in b.find(interfaces.Teleport):
                if m.power() == p:
                    m.begin((x, y), lag=0)
        if area:    # an AttachNugget with a Radius (the magnetic mine's): chained there at once (combat/attach.around)
            death_blasts.append((now, x, y, 0.0, 'ATTACH', 0.0, frozenset(), b.owner, b, 1.0, False, None, 1.0,
                                 dict(attach=area)))
        if attached and b.alive and at is None and links is not None:
            # X140/X169/X184: creation copies the owner's ID; later carrier transfers leave it alone.
            child = self._create_at_source(world, b, attached, simworld.free_name(world, '#attached', f'to {b.name}'))
            links[child.serial] = (child, b, {'ocl_source': True})

    def delete(self, world, b, why, named_observation=None):
        """The one deletion entry (World.remove, step B4b): b taken out, no death -- no lethal damage, no death weapon,
        no Die module told; its Destroy modules take its spawned children and passengers with it (_out)."""
        if b.alive:
            self._out(world, b, why, True)
            self._gone(world, b, why, True)
            if named_observation is not None:
                frame, script_memory = named_observation
                marked_at, removed = script_memory.get('TEAM_DELETE_LIVING', (None, None))
                if marked_at != frame:
                    removed = set()
                    script_memory['TEAM_DELETE_LIVING'] = (frame, removed)
                removed.add(b.serial)
        elif not b.deleted and 'DESTROYED' not in b.engine_status:
            # a dead one still about (lying, or stayed): deleted -- no longer counted (review tt P2 #4: NAMED_KILL then
            # NAMED_DELETE) nor dying, even in that frame (tt closure P2; Sim.dying); its death kept (NAMED_DESTROYED);
            # its lie ends here, so its name is gone from areas after this frame (review vv P3; Sim.present)
            for m in b.find(interfaces.SlowDeath):
                m.cut(world.t - b.died_at)
            b.engine_status = b.engine_status - {'NO_COLLISIONS'} | {'DESTROYED'}
            b.status = b.status - {'NO_COLLISIONS'}
            self._gone(world, b, why, True)

    def _out(self, world, b, why, delete, death='NORMAL', cause=''):
        """What a death and a deletion share: b out of the fight -- the only write of a body's alive / deleted /
        died_at (guard 10, tests/guards/test_kernel.py) -- then its modules told, the one broadcast of a thing's end
        (step B4c, the private model's Object.die then destroyObject): a death begins its SlowDeath modules' lie,
        then tells its Die modules (module.Death),
        both tell its Destroy modules, each in module order -- the SpawnBehavior's queue emptied and its children
        deleted, the SlavedUpdate's maker told of the death, the Contain's passengers out (World.vacate)."""
        b.alive, b.deleted, b.path, b.died_at = False, delete, [], world.t
        if not delete and b.last_by is not None and b.last_hit is not None:
            world.kills.append((b.last_hit, b.last_by, b.template, b.name))     # cond_retail: who killed what
        if not delete:
            body = b.find(interfaces.Body)      # the players' threat, the killer's experience (engine_threatxp)
            killer = body and body.last_attacker()
            killer = killer if killer and killer.alive and killer.owner != b.owner else None
            bonus = body.world.death_threat(b, killer) if body and body.world else 1.0
            if killer and simlevel.kill_xp(world, killer, b, bonus):
                simmodifier.modify(world, killer)
            info = module.Death(world.frame_now(), why, death, cause, module.status_now(b))
            for m in b.find(interfaces.SlowDeath):      # its lie first: every Die module reads it (B5 review e #7)
                m.begin(info)
            for m in b.find(interfaces.Die):
                m.on_die(info)
        for m in b.find(interfaces.Destroy):
            m.on_destroy()

    def _gone(self, world, b, why, delete):
        world.note('删除' if delete else '摧毁', f'{world.label(b)}（{why}）')
        world.change()
        # The measured bridge center has no blocking footprint, but its death changes the deck.
        if world.blocks(b) or b.template == 'HB_Bridge_02_Center':
            world.reblock()

    def air_crash(self, world, b, ocl, death_blasts, ground_z, gone=False):
        """Physics P5 (benches/body_death/state/checks.py#engine_crash_fall): an aircraft killed in the air is gone at once and its airborne
        CreateObjectDie (engine/modules/createobjectdie.py: its list `ocl`, simunits.ocl_wrecks) makes a wreck
        LIKE_EXISTING with its velocity x the OCL's VelocityScale;
        a wreck that falls (KillWhenRestingOnGround) dies where it comes to rest (simknock.crash_frames: the fall's
        curve, its own GravityMultiplier) and its FireWeaponWhenDead goes off there (the Apollo's / MiG's
        NormalAircraftDeathWeapon: 150 EXPLOSIVE radius 20, allies 50 %), on the ground only. The plane is at its
        locomotor's PreferredHeight over the ground (simunits.fly_height; bench 174.94), flying at its speed towards
        its path's next point, else still (a hovering one). Of a CHOOSE_ONE list (the game draws one: the Apollo's
        Collapse or Dying) the first that falls and has a weapon (INFERRED choice: the crash that can hurt, the run
        repeatable). INFERRED: level ground (the landing's own height not looked up), the death on the frame it rests,
        the nugget's MetaImpact (ShockWave 50, radius 50) not dispatched. `gone`: PLAYER_KILL's death -- a nugget whose
        Options hold REQUIRES_LIVE_PLAYER makes nothing (review yy #9, as Life.leave; INFERRED)."""
        got = simunits.ocl_wrecks(ocl, world.own)
        if not got:
            return
        choose, wrecks = got
        wrecks = [w for w in wrecks if not (gone and w['live'])]
        blasts = {w['template']: self.wreck_blasts(world, w['template']) for w in wrecks}
        hits = [w for w in wrecks if w['falls'] and blasts[w['template']]]
        if choose and len(wrecks) > 1:
            world.used.add('crash choice')
            hits = hits[:1]
        if not hits:
            return
        ground, z = ground_z(b.x, b.y), top(ground_z, world.own, b)
        # still (hovering): HOVER_DRIFT along its facing (bench 11-12 engine_crash_hit: both hovering Apollos' wrecks
        # logged v (0.1, 0, 0) = 0.5 x 0.2 facing east; INFERRED for other planes and facings)
        vx, vy = HOVER_DRIFT * math.cos(b.angle), HOVER_DRIFT * math.sin(b.angle)
        if b.path and b.speed > 0 and not b.engaged:
            tx, ty = b.path[0]
            d = math.hypot(tx - b.x, ty - b.y)
            if d > 0:
                vx, vy = (tx - b.x) / d * b.speed / simunits.LIFE_FPS, (ty - b.y) / d * b.speed / simunits.LIFE_FPS
        for w in hits:
            frames, end = simknock.crash_frames((b.x, b.y, z), (vx * w['scale'], vy * w['scale'], 0.0), ground,
                                                w['gravity'])
            if abs(ground_z(end[0], end[1]) - ground) > 1e-3:
                world.gap('Physics', w['template'], '坠机残骸落到不同高度的地面：落点和时刻按起点地面算')
            world.used.add('air crash')
            for dmg, typ, reach, after, affects, ally, _ in blasts[w['template']]:
                death_blasts.append((world.frame_now() + frames + simunits._frames(after), end[0], end[1], dmg,
                                     typ, reach, affects, b.owner, b, ally, True, (end[0] - b.x, end[1] - b.y)))

    def blasts(self, world, weapon):
        """A death weapon's DamageNuggets (simunits.weapon_blasts), read once a world."""
        return self._weapon(world, weapon)[0]

    def _weapon(self, world, weapon):
        """(its DamageNuggets, its EMP ParalyzeNuggets: simunits.special_weapon, its SpecialPowerNuggets' powers, the
        mission's own XML texts, its AttachNuggets with a Radius over 1, its attached OCL object), read once a world."""
        if weapon not in self.blasts_of:
            own = world.own
            w = simunits.weapon_table(own).get(weapon, {})
            self.blasts_of[weapon] = (simunits.weapon_blasts(weapon, own),
                                      [p for p in simunits.special_weapon(weapon, own)['paralyze'] if p['kind'] == 'EMP'],
                                      [p['power'] for p in w.get('special_powers', ())],
                                      tuple((own or {}).values()),
                                      [a for a in w.get('attach', ()) if a.get('radius', 0) > 1],
                                      _attached_object(w.get('ocl'), own))
        return self.blasts_of[weapon]

    def wreck_blasts(self, world, template):
        """A falling wreck's death weapons, the wreck being no thing in the simulator: the DamageNuggets (blasts) of
        the DeathWeapon of each FireWeaponWhenDead of its template (World.data_of: the module's own parse,
        engine/modules/fireweaponwhendead.py) that a NORMAL death of a thing with no status sets off (INFERRED: a
        wreck resting on the ground, KillWhenRestingOnGround, dies NORMAL), in module order."""
        return [n for d in world.world.data_of(template, 'FireWeaponWhenDead') if d.fires('NORMAL')
                for n in self.blasts(world, d.weapon)]

    def _loses(self, world, b):
        """living's where= for lose_health: a template with a drain (lose_of keeps the rule)."""
        if b.template not in self.lose_of:
            self.lose_of[b.template] = simunits.lose_health(b.template, world.own)
        rule = self.lose_of[b.template]
        return bool(rule and rule[0])

    def lose_health(self, world, frame, toggles_of):
        """LoseHealthUpdate gated by an ObjectStatusValidation (simunits.lose_health): DamagePerSecond / fps a frame
        while the body's own toggle (its ToggleState's bits) carries every RequiredStatus and it has no ForbiddenStatus
        (engine_acts_tgl KV: the Kirov's afterburners, pressed, drained 200/s). A script's UNIT_CHANGE_OBJECT_STATUS bit
        alone starts nothing (E146 engine_objectbatch a / b: the dreadnought's drain on a tank, GENERIC_TOGGLE_STATE
        given by script at 8 s and read back true, held 100 % to s25 with HealthTrigger 101 % and 0 % alike) --
        engine_drain a: the retail Dreadnought too -- the press drains (its ToggleState names the module), the script bit
        does not, UNDER_IRON_CURTAIN stops it."""
        cache = self.lose_of
        for b in simliving.having(world, self._loses):
            if not b.alive:
                continue
            rule = cache[b.template]
            if rule[2] & set(b.status):
                continue
            toggled = set()
            for i, tm in enumerate(toggles_of(b)):
                toggled |= tm['states'][b.toggle_at.get(i, 0) % len(tm['states'])]['status']
            if rule[1] <= toggled & set(b.status):
                b.damage(rule[0] / world.fps)
                world.used.add('lose health')


def last_until(world, b, frame):
    """A lifetime the template data port left out (retail LifetimeUpdate, simunits.OWN_ONLY), set from outside: the
    body dies at `frame` as any other (engine/modules/lifetime.py), its module attached now when it has none. The
    skirmish AI's dodge read of a retail fixed LifetimeUpdate does this (the command port's set_lifetime; INFERRED:
    the frame it first sees the body as its birth)."""
    m = b.find(interfaces.Lifetime) if b.modules else None
    if m is None:
        m = world.world.attach(b, 'LifetimeUpdate')
    m.set_die_frame(frame)


def _normal_speed(lib, tpl):
    """The speed of the template's normal LocomotorSet in the library: Condition NORMAL, else id DefaultLocomotor, else
    the first (INFERRED; a library template merges its unnamed sets, the ships leaving the factory keep only theirs);
    the Speed written on the set, else its locomotor's own."""
    sets = tpl.find('LocomotorSet')
    pick = (next((s for s in sets if s.attrs.get('Condition', '').upper() == 'NORMAL'), None)
            or next((s for s in sets if s.attrs.get('id') == 'DefaultLocomotor'), None) or (sets[0] if sets else None))
    if pick is None:
        return 0.0
    if 'Speed' in pick.attrs:
        return float(pick.attrs['Speed'])
    loc = lib.locomotor(pick.attrs.get('Locomotor', ''))
    return float(loc.attrs.get('Speed', 0)) if loc is not None else 0.0


def fill(world, b, lib):
    """A body simunits knows nothing of (its table misses the second GameObject of a file, such as the Riptide's
    AlliedAntiInfantryVehicle_Ground the war factory's button makes: speed 0, no KindOf -- HOOKS 6): KindOf and
    speed from the model's library `lib`, health / armour / weapons from the template of the name without its last
    '_' part when simunits knows that one (INFERRED: the same unit; the weapons fixed, its WeaponSet module armed
    -- attached when it has none). The skirmish AI's fill_body (the command port) for what its factories made."""
    own = world.own
    if 'all' not in (b.guessed or []):
        return
    tpl = lib.template(b.template)
    if tpl is None:
        return
    b.kinds = frozenset(tpl.kinds)
    locomotor.write(world.world, b, speed=_normal_speed(lib, tpl),
                    surface='both' if 'AMPHIBIOUS' in tpl.kinds else 'air' if 'AIRCRAFT' in tpl.kinds else b.surface)
    base = b.template.rsplit('_', 1)[0]
    if base != b.template:
        st, f = simunits.stats(base, own), simunits.fight(base, own)
        if f['hp']:
            b.set_hp(f['hp'], f['hp'], tell=False)
            b.armor = f['armor']
            m = b.find(interfaces.WeaponSet) if b.modules else None
            if m is None and f['weapons']:
                m = world.world.attach(b, 'WeaponSetUpdate')
            if m is not None:
                m.hold(f['weapons'])
        locomotor.write(world.world, b, surface=st['surface'])
        b.sight = st['vision'] or b.sight
    b.guessed = ['all: simai.fill']
