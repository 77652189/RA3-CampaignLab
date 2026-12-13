"""Compare stock and module-off beacons for the human and another player.

Predict four live objects, with only the hostile stock beacon hidden from
the human after the map is revealed. Discovery is sampled separately
because its latch may disagree with the current drawable visibility.

X169 (12-04): attached stock first visible at f306 and hidden again at f384, while both beacons counted.
X187 (12-04): both carriers take tank fire at f432, and the goal/host-and-control masks go from 3/63 to 0/48 between f469 and f474.
X188 (12-05): tank fire hits the stock carrier; the goal/host-and-control masks go from 3/63 to 2/58 between f468 and f474.
"""
import re
from functools import partial
from pathlib import Path

import labpaths
from modkit import benchscript as s8
from maps import probe_range
from modkit.parts import Mission, Script, Test, Unit, square


STOCK = 'MultiplayerBeacon'
CONTROL = 'CNVX58BeaconOff'
FRIEND = (2, 0.0, 'Friend')
NEUTRAL = (1, 0.0, 'Neutral')
ENEMY = (0, 0.0, 'Enemy')
ARMS = (
    ('own stock', STOCK, 'p1', -100, -90, 1),
    ('own off', CONTROL, 'p1', 100, -90, 2),
    ('enemy stock', STOCK, 's1', -100, 90, 4),
    ('enemy off', CONTROL, 's1', 100, 90, 8),
)
MARKER = 'ChronoTargetMarker'
MARKER_OFF = 'CNVX83MarkerOff'
ATTACHED = 'MultiplayerBeaconAttached'
ATTACHED_OFF = 'CNVX84AttachedOff'
MARKER_ARMS = (
    ('marker stock', MARKER, 's1', -100, -90, 1),
    ('marker off', MARKER_OFF, 's1', 100, -90, 2),
    *ARMS[2:],
)
ATTACHED_ARMS = (
    ('attached stock', ATTACHED, 's1', -100, -90, 1),
    ('attached off', ATTACHED_OFF, 's1', 100, -90, 2),
    *ARMS[2:],
)


def module_off(source, stock, control):
    source = Path(labpaths.SDK3) / 'SageXML' / source
    xml = source.read_text(encoding='ascii')
    declaration = xml.partition('<GameObject')[0]
    host = re.search(rf'<GameObject\s+id="{re.escape(stock)}"[^>]*>.*?</GameObject>', xml, re.S)
    assert host is not None, stock
    xml = (declaration + host[0] + '\n</AssetDeclaration>').replace(f'id="{stock}"', f'id="{control}"', 1)
    xml, removed = re.subn(r'\s*<SelectiveVisibilityBehavior\b[^>]*/>', '', xml)
    assert removed == 1
    return Unit(control, xml)


def mission(swapped=False, name=None):
    beacon_off = module_off('Neutral/Props/MultiplayerBeacon.xml', STOCK, CONTROL)
    name = name or ('CampBeaconSwap' if swapped else 'CampBeaconView')
    m = Mission(name=name, map=probe_range, units=[beacon_off])
    for role, template, side, dx, dy, _ in ARMS:
        m.put(template, 'pace goal', -dx if swapped else dx, dy,
              side=side, role=role, name='X58 ' + role)
    return m


def swapped_mission():
    return mission(swapped=True)


def allied_mission():
    return mission(name='CampBcnFriend')


def hostile_mission():
    return mission(name='CampBcnFoe')


def observer_friend_mission():
    return mission(name='CampBcnObsFr')


def owner_friend_mission():
    return mission(name='CampBcnOwnFr')


def comparison_mission(name, arms, source, prefix):
    _, stock, *_ = arms[0]
    _, control, *_ = arms[1]
    units = [module_off('Neutral/Props/MultiplayerBeacon.xml', STOCK, CONTROL),
             module_off(source, stock, control)]
    m = Mission(name=name, map=probe_range, units=units)
    for role, template, side, dx, dy, _ in arms:
        m.put(template, 'pace goal', dx, dy, side=side, role=role, name=prefix + role)
    return m


def check(m, arms=ARMS):
    t, player = Test(), m.player('p1')
    t.counters = [('X58Alive', '存活位'), ('X58Seen', '发现位')]
    t.scripts = [
        Script('Test - reveal', [], [('MAP_REVEAL_ALL_PERM', player)]),
        Script('Test - clear', [], [('SET_COUNTER', 'X58Alive', 0), ('SET_COUNTER', 'X58Seen', 0)],
               once=False),
    ]
    for role, _, _, _, _, bit in arms:
        name = m.role(role).name
        for counter, condition in (
            ('X58Alive', ('NAMED_NOT_DESTROYED', name)),
            ('X58Seen', ('NAMED_DISCOVERED', player, name)),
        ):
            t.scripts.append(Script(f'Test - {counter} {role}', [condition],
                                    [('INCREMENT_COUNTER', bit, counter)], once=False))
    x, y = m.site('pace goal')
    t.bench = [('bench_camera', dict(x=x, y=y, look=False)),
               ('bench_watch', dict(seconds=8, every=1, sheet=False, lines=2))]
    t.expect = [('存活位', 0, '==', 15)]
    return t


def relation_check(m, observer_to_owner, owner_to_observer, arms=ARMS):
    """Keep the observer and framing fixed while explicitly setting both directions."""
    t = check(m, arms)
    player, other = m.player('p1'), m.player('s1')
    t.scripts[0].do[:0] = [
        ('PLAYER_RELATES_PLAYER', player, other, observer_to_owner),
        ('PLAYER_RELATES_PLAYER', other, player, owner_to_observer),
    ]
    return t


def switch_check(m, arms, observer_changes, initial, every):
    """Switch one direction to Friend and back with both beacon controls in view."""
    t = relation_check(m, *initial, arms=arms)
    player, other = m.player('p1'), m.player('s1')
    source, target = (player, other) if observer_changes else (other, player)
    original = initial[0] if observer_changes else initial[1]
    t.counters += [('X81Frame', '逻辑帧'), ('X81Phase', '关系阶段')]
    t.scripts.append(Script('Test - tick', [], [('INCREMENT_COUNTER', 1, 'X81Frame')], once=False))
    for frame, relation, phase in ((330, FRIEND, 1), (390, original, 2)):
        t.scripts.append(Script(f'Test - relation phase {phase}', [('COUNTER', 'X81Frame', 3, frame)], [
            ('PLAYER_RELATES_PLAYER', source, target, relation),
            ('SET_COUNTER', 'X81Phase', phase),
        ]))
    t.bench[-1][1].update(seconds=90, every=every, lines=4, until='c3>=420')
    t.expect += [('发现位', 0, '==', 15)]
    t.expect += [('关系阶段', 0, 'ever==', phase) for phase in (0, 1, 2)]
    return t


def transfer_check(m, recipient_side, recipient_bit, relations):
    """Change the attached beacon's owner while keeping diplomacy fixed."""
    t = relation_check(m, ENEMY, ENEMY, arms=ATTACHED_ARMS)
    player, other, recipient = (m.player(side) for side in ('p1', 's1', recipient_side))
    if relations:
        t.scripts[0].do[:0] = [
            ('PLAYER_RELATES_PLAYER', player, recipient, relations[0]),
            ('PLAYER_RELATES_PLAYER', recipient, player, relations[1]),
        ]
    name = m.role(ATTACHED_ARMS[0][0]).name
    t.counters += [('X118Frame', '逻辑帧'), ('X118Owned', '具名归属')]
    t.scripts.append(Script('Test - transfer clock', [], [('INCREMENT_COUNTER', 1, 'X118Frame')], once=False))
    for frame, owner in ((330, recipient), (390, other)):
        t.scripts.append(Script(f'Test - transfer {frame}', [('COUNTER', 'X118Frame', 3, frame)], [
            ('NAMED_TRANSFER_OWNERSHIP_PLAYER', name, owner),
        ]))
    t.scripts.append(Script('Test - clear ownership', [], [('SET_COUNTER', 'X118Owned', 0)], once=False))
    for bit, owner in ((recipient_bit, recipient), (2, other)):
        t.scripts.append(Script(f'Test - count owner {bit}', [('NAMED_OWNED_BY_PLAYER', owner, name)],
                                [('INCREMENT_COUNTER', bit, 'X118Owned')], once=False))
    t.bench[-1][1].update(seconds=90, every=0.25, lines=4, until='c3>=420')
    t.expect += [('发现位', 0, '==', 15), ('具名归属', 0, 'ever==', 2), ('具名归属', 0, 'ever==', recipient_bit)]
    return t


LIFECYCLE_ARMS = (('Stock', ATTACHED, -125, 1), ('Off', ATTACHED_OFF, 125, 2))
CARRIER_ATTACKER = 'SovietAntiVehicleVehicleTech3'


def beacon_carrier(lane, beacon):
    name = 'CNVXBeacon' + lane
    weapon, ocl = name + 'Weapon', name + 'OCL'
    xml = f'''<AssetDeclaration xmlns="uri:ea.com:eala:asset">
      <Includes><Include type="instance" source="DATA:Allied/Units/AlliedAntiInfantryVehicle.xml"/></Includes>
      <GameObject id="{name}" inheritFrom="AlliedAntiInfantryVehicle">
        <Behaviors>
          <FireWeaponUpdate id="ModuleTag_Beacon" AliveOnly="true">
            <FireWeaponNugget WeaponName="{weapon}" FireDelay="18.5s" OneShot="true"/>
          </FireWeaponUpdate>
        </Behaviors>
      </GameObject>
      <WeaponTemplate id="{weapon}" AttackRange="1" WeaponSpeed="999999">
        <Nuggets><WeaponOCLNugget WeaponOCL="{ocl}"/></Nuggets>
      </WeaponTemplate>
      <ObjectCreationList id="{ocl}">
        <CreateObject Options="IGNORE_ALL_OBJECTS ATTACH_TO_SOURCE" Disposition="ON_GROUND_ALIGNED">
          <CreateObject>{beacon}</CreateObject>
        </CreateObject>
      </ObjectCreationList>
    </AssetDeclaration>'''
    host = Unit(name, xml)
    host.link += [f'WeaponTemplate:{weapon}', f'ObjectCreationList:{ocl}']
    return host


def lifecycle_mission(name, attackers=()):
    off = module_off('Neutral/Props/MultiplayerBeacon.xml', ATTACHED, ATTACHED_OFF)
    m = Mission(name=name, map=probe_range, units=[off])
    m.ext = True
    m.spawns.update((ATTACHED, ATTACHED_OFF))
    if attackers:
        m.spawns.add(CARRIER_ATTACKER)
        m.crew('BeaconAttackers', 's2')
    for lane, beacon, dx, _ in LIFECYCLE_ARMS:
        host = beacon_carrier(lane, beacon)
        m.units.append(host)
        m.put(host.id, 'pace goal', dx, -110, side='s1', name=lane + ' carrier')
    m.put(ATTACHED, 'pace goal', 0, 0, side='s1', name='Preplaced control')
    return m


# Mod name, observer relation, switches, transfer (frame, lanes), damage, early loss and tank attack lanes.
LIFECYCLE_SCENES = {
    'lifecycle': ('CampBcnBind', FRIEND, (), None, None, None, ()),
    # Foreign stock beacons should draw only during the observer's Friend window.
    'lifecycle_switch': ('CampBcnBindSw', NEUTRAL, ((305, FRIEND), (380, NEUTRAL)), None, None, None, ()),
    'lifecycle_transfer': ('CampBcnBindOwn', ENEMY, (), (375, ('Stock', 'Off')), None, None, ()),
    'lifecycle_damage': ('CampBcnBindDmg', FRIEND, (), None, 5000, None, ()),
    'lifecycle_weapon': ('CampBcnBindGun', FRIEND, (), None, None, None, ('Stock', 'Off')),
    'lifecycle_weapon_single': ('CampBcnBindOne', FRIEND, (), None, None, None, ('Stock',)),
    'lifecycle_early_loss': ('CampBcnEarly', FRIEND, (), None, 5000, 'Stock', ()),
    'lifecycle_early_transfer': ('CampBcnPreOwn', ENEMY, (), (255, ('Stock',)), None, None, ()),
}


def lifecycle_check(m, initial, switches, transfer, damage, early_loss, attackers):
    """Track both OCL beacons through movement and changes to the carrier or its owner."""
    t = Test()
    viewer, owner = m.player('p1'), m.player('s1')
    t.scripts.append(Script('Test - reveal allied beacons', [], [
        ('MAP_REVEAL_ALL_PERM', viewer),
        ('PLAYER_RELATES_PLAYER', viewer, owner, initial),
        ('PLAYER_RELATES_PLAYER', owner, viewer, FRIEND),
    ]))
    x, y = m.site('pace goal')
    area_count = 'PLAYER_HAS_COMPARISON_UNIT_TYPE_IN_TRIGGER_AREA'
    t.areas['Control'] = square(x, y, 35)
    state = [(16, ('NAMED_NOT_DESTROYED', 'Preplaced control')),
             (32, (area_count, owner, 3, 1, ATTACHED, 'Control'))]
    start, end, move, remove, capture, attack = [], [], [], [], [], []
    transfer_frame, transfer_lanes = transfer or (None, ())
    if attackers:
        attacker = m.player('s2')
        t.scripts[0].do += [('PLAYER_RELATES_PLAYER', attacker, owner, ENEMY),
                            ('PLAYER_RELATES_PLAYER', owner, attacker, ENEMY)]
    for lane, beacon, dx, bit in LIFECYCLE_ARMS:
        host = lane + ' carrier'
        a, b = lane + ' start', lane + ' goal'
        t.waypoints[b] = x + dx, y + 110
        t.areas[a] = square(x + dx, y - 110, 52)
        t.areas[b] = square(*t.waypoints[b], 52)
        start.append((bit, (area_count, owner, 3, 1, beacon, a)))
        end.append((bit, (area_count, owner, 3, 1, beacon, b)))
        state += [(bit, ('NAMED_NOT_DESTROYED', host)), (4 * bit, ('NAMED_INSIDE_AREA', host, b))]
        move.append(('MOVE_NAMED_UNIT_TO', host, b))
        if lane in attackers:
            gun = lane + ' attacker'
            t.waypoints[gun] = x + dx, y + 215
            remove.append(('CREATE_NAMED_ON_TEAM_AT_WAYPOINT', gun, CARRIER_ATTACKER, m.teams['BeaconAttackers'], gun))
            attack.append(('NAMED_ATTACK_NAMED', gun, host))
        elif not attackers and (early_loss is None or lane == early_loss):
            remove.append(('NAMED_DELETE', host) if damage is None else ('NAMED_DAMAGE', host, damage))
        if transfer is not None:
            start.append((4 * bit, (area_count, viewer, 3, 1, beacon, a)))
            end.append((4 * bit, (area_count, viewer, 3, 1, beacon, b)))
            state.append((64 * bit, ('NAMED_OWNED_BY_PLAYER', viewer, host)))
            if lane in transfer_lanes:
                capture.append(('NAMED_TRANSFER_OWNERSHIP_PLAYER', host, viewer))
    s8.total(t, 'BeaconStart', '起点信标', start)
    s8.total(t, 'BeaconGoal', '终点信标', end)
    s8.total(t, 'BeaconState', '宿主与对照', state)
    s8.frames(t, 'BeaconFrame', '逻辑帧', [])
    phases = ((255, remove), (325, move)) if early_loss else ((325, move), (400, remove))
    for frame, actions in phases:
        t.scripts.append(Script(f'Test - carrier phase {frame}', [('COUNTER', 'BeaconFrame', 3, frame)], actions))
    if attackers:
        t.scripts.append(Script('Test - attack carriers', [('COUNTER', 'BeaconFrame', 3, 410)], attack))
    if transfer is not None:
        t.scripts.append(Script('Test - transfer carriers', [('COUNTER', 'BeaconFrame', 3, transfer_frame)], capture))
    for frame, relation in switches:
        t.scripts.append(Script(f'Test - observer relation {frame}', [('COUNTER', 'BeaconFrame', 3, frame)], [
            ('PLAYER_RELATES_PLAYER', viewer, owner, relation),
        ]))
    s8.watch(t, 90, every=0.25)
    t.bench[-1][1]['until'] = 'c4>=835' if attackers else 'c4>=435'
    t.bench.insert(0, ('bench_camera', dict(x=x, y=y, look=False)))
    if early_loss:
        survivors = sum(bit for lane, _, _, bit in LIFECYCLE_ARMS if lane != early_loss)
        t.expect = [('宿主与对照', 0, 'ever==', 51), ('宿主与对照', 17.5, '==', 48 + survivors, 18.4),
                    ('起点信标', 18.7, '==', survivors, 21.4), ('终点信标', 24.6, '==', survivors),
                    ('宿主与对照', 24.6, '==', 48 + 5 * survivors), ('起点信标', 24.6, '==', 0)]
        return t
    after = 54 if attackers else 27
    survivors = sum(bit for lane, _, _, bit in LIFECYCLE_ARMS if attackers and lane not in attackers)
    final_state = 48 + survivors + 4 * survivors  # preplaced control, live carriers, carriers at goal
    if transfer_frame == 255:
        t.expect = [('宿主与对照', 16, '==', 51, 16.8), ('宿主与对照', 17.5, '==', 115, 18.4),
                    ('起点信标', 17.5, '==', 0, 18.4), ('宿主与对照', 25, '==', 127, 26),
                    ('宿主与对照', 27, '==', final_state), ('终点信标', 27, '==', 0)]
        return t
    t.expect = [('起点信标', 0, 'ever==', 3), ('终点信标', 0, 'ever==', 3),
                ('宿主与对照', 0, 'ever==', 63), ('宿主与对照', after, '==', final_state),
                ('起点信标', after, '==', 0), ('终点信标', after, '==', survivors)]
    if transfer is not None:
        t.expect.append(('宿主与对照', 25.5, '==', 255, 26.3))
    return t


MISSION = {'engine_selectivevisibility': mission, 'engine_selectivevisibility_swap': swapped_mission,
           'engine_selectivevisibility_ally': allied_mission, 'engine_selectivevisibility_foe': hostile_mission,
           'engine_selectivevisibility_observer_friend': observer_friend_mission,
           'engine_selectivevisibility_owner_friend': owner_friend_mission}
CHECKS = {name: {'a': check} for name in MISSION}
CHECKS['engine_selectivevisibility_ally']['a'] = lambda m: relation_check(m, FRIEND, FRIEND)
CHECKS['engine_selectivevisibility_foe']['a'] = lambda m: relation_check(m, ENEMY, ENEMY)
CHECKS['engine_selectivevisibility_observer_friend']['a'] = lambda m: relation_check(m, FRIEND, ENEMY)
CHECKS['engine_selectivevisibility_owner_friend']['a'] = lambda m: relation_check(m, ENEMY, FRIEND)
for scene, (name, *options, attackers) in LIFECYCLE_SCENES.items():
    key = 'engine_selectivevisibility_' + scene
    MISSION[key] = partial(lifecycle_mission, name, attackers=attackers)
    CHECKS[key] = {'a': lambda m, options=(*options, attackers): lifecycle_check(m, *options)}
SCENES = {
    'observer_switch': (partial(mission, name='CampBcnObsSw'), ARMS, True, (ENEMY, ENEMY), 0.5),
    'owner_switch': (partial(mission, name='CampBcnOwnSw'), ARMS, False, (ENEMY, ENEMY), 0.5),
    # X116 predicts drawable 10 -> 15 -> 10 while the owner's direction stays Friend.
    'attached_neutral': (
        partial(comparison_mission, 'CampAtchNeu', ATTACHED_ARMS, 'Neutral/Props/MultiplayerBeacon.xml', 'X84 '),
        ATTACHED_ARMS, True, (NEUTRAL, FRIEND), 0.25,
    ),
    # X139: same directed switch as X116, with a ChronoTargetMarker in place of the attached beacon.
    'marker_neutral': (
        partial(comparison_mission, 'CampMarkNeu', MARKER_ARMS, 'Allied/Props/ChronoTargetMarker.xml', 'X83 '),
        MARKER_ARMS, True, (NEUTRAL, FRIEND), 0.25,
    ),
}
for scene, (make, *options) in SCENES.items():
    key = 'engine_selectivevisibility_' + scene
    MISSION[key] = make
    CHECKS[key] = {'a': lambda m, options=options: switch_check(m, *options)}

# Mod name, recipient, owner bit, and optional observer/recipient relations.
TRANSFER_SCENES = {
    'attached_transfer': ('CampAtchXfer', 'p1', 1, ()),
    'attached_ally_transfer': ('CampAtchAlly', 's2', 4, (FRIEND, ENEMY)),
    'attached_reverse_transfer': ('CampAtchRev', 's2', 4, (ENEMY, FRIEND)),
}
for scene, (name, *options) in TRANSFER_SCENES.items():
    key = 'engine_selectivevisibility_' + scene
    MISSION[key] = partial(
        comparison_mission, name, ATTACHED_ARMS, 'Neutral/Props/MultiplayerBeacon.xml', 'X84 ',
    )
    CHECKS[key] = {'a': lambda m, options=options: transfer_check(m, *options)}

for direction, name, relations in (
    ('observer', 'CampMarkObs', (FRIEND, ENEMY)),
    ('owner', 'CampMarkOwn', (ENEMY, FRIEND)),
):
    key = 'engine_selectivevisibility_marker_' + direction
    MISSION[key] = lambda name=name: comparison_mission(name, MARKER_ARMS, 'Allied/Props/ChronoTargetMarker.xml', 'X83 ')
    CHECKS[key] = {'a': lambda m, relations=relations: relation_check(m, *relations, arms=MARKER_ARMS)}
    attached_name = 'CampAtchObs' if direction == 'observer' else 'CampAtchOwn'
    key = 'engine_selectivevisibility_attached_' + direction
    MISSION[key] = lambda name=attached_name: comparison_mission(
        name, ATTACHED_ARMS, 'Neutral/Props/MultiplayerBeacon.xml', 'X84 ')
    CHECKS[key] = {'a': lambda m, relations=relations: relation_check(m, *relations, arms=ATTACHED_ARMS)}
