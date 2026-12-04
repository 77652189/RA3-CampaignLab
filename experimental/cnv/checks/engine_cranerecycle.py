"""Soviet Crane with and without SlaughterHordeContain.

A named enter order recycles each 1000-credit Hammer for 750 credits to the
tank owner at its own or a friendly retail crane. A Hammer damaged to 50%
before the order also returns 750. An Apocalypse returns 1500 at its own
crane or at a crane whose owner sees it as friendly, including when the tank
owner sees the crane as neutral or enemy. A hostile crane rejects a neutral
or hostile Apocalypse. A neutral Terror Drone returns 450 on a named order
to a friendly crane, which rejects a neutral Conscript on named entry and right-click.
A neutral Allied Guardian Tank returns 713 at a friendly Soviet Crane on
both named entry and right-click. Right-click also recycles the Guardian
when its owner sees the friendly Crane as an enemy.
A neutral empty Allied Riptide ACV returns 563 at a friendly Crane on named
entry and right-click.
A neutral Soviet Sickle or V4 returns 675 or 900 at a friendly Crane on named entry.
A neutral empty Soviet Bullfrog on land returns 675 there on named entry and right-click.
A Bullfrog starting in a shallow bay also returns 675 on named entry and right-click.
On right-click the module-off Bullfrog comes ashore and survives without a refund.
A loaded Bullfrog returns 675 on right-click from land or the shallow bay, and on
named entry from the bay, killing its passenger. In the bay the module-off control
keeps its passenger enclosed, reaching the dry approach area on right-click and
staying outside it on named entry.
A loaded wet-start Bullfrog also stays outside the dry approach area with its
passenger enclosed on named entry when both owners are Neutral.
A neutral Soviet ore collector returns 1050 there on named entry.
A neutral Allied Prospector returns 750 there on named entry.
A neutral Allied Mirage Tank returns 1200 there on named entry.
A neutral Imperial King Oni returns 1500 there on named entry.
A neutral Imperial Tsunami Tank on land returns 750 there on named entry.
From the water, a Tsunami also refunds 750 on right-click when its owner sees
the friendly Crane as an enemy. At the module-off Crane it fires from outside
the approach area and survives.
With friendship reversed, the normal Crane leaves the Tsunami in the water;
the module-off Crane's right-click lets the other Tsunami move ashore.
A neutral empty Allied IFV returns 675 there on named entry, 75% of its 900 campaign cost.
A neutral Imperial ore collector on land returns 1050 there on named entry.
A neutral Mecha Tengu on land returns 600 there on named entry and right-click.
An airborne Tengu approaches on right-click and stays alive without a refund.
A mobile Japan MCV on land returns 3750 on right-click at a friendly Crane.
It survives outside the approach area at the module-off control.
Refunds go to the vehicle owner. The module-off control
stays outside the approach area. Exact entry reach and timing are INFERRED.
2026-12-03 ud: f99–1417 State/Wallet/Ally Wallet 61/750/0 when the Crane owner sees the Tesla Tanks as enemies.
2026-12-03 ue: f97–1425 State/Wallet/Ally Wallet 61/750/0 with mutual hostility; both Tesla Tanks attack.
2026-12-04 uk: f92–225 State/Wallet/Ally Wallet 61/750/0 on named entry when the Crane owner sees the Tesla Tanks as enemies.
2026-12-04 uy: f608–830 State/Wallet 25/750 after the Tesla Tank dies en route to the Crane.
2026-12-04 vh: f98–225 Alive/Approach/Wallet 0/3/751 at 0.04% cash back.
2026-12-04 vi: f98–225 Alive/Approach/Wallet 0/3/1501 at 75.04% cash back.
2026-12-04 vr: Alive/Approach/Wallet 3/4/0, 2/5/750, then 0/7/1500 after right-clicking both Cranes.
2026-12-04 vs: the same three HUD readings when UNATTACKABLE is on the second Hammer.
2026-12-04 vw: Alive/Approach/Wallet 3/4/0, 3/12/0, then 2/13/750; only the ordinary Hammer takes the right-click order.
2026-12-04 vy: Alive/Approach/Wallet ends at 2/29/750; both Hammers are selected, and only the stock Crane recycles.
2026-12-04 wb: Alive/Approach/Wallet 3/0/0 before f60, 3/4/0 at f61–68, then 0/7/1500 from f99 after the second Crane becomes UNSELECTABLE during approach.
2026-12-04 wd: Both Hammers are selected and refund 750 each after clearing UNSELECTABLE on the second Hammer at f75. The live same-frame clear latch stays unset.
2026-12-04 we: With SlaughterHordeContain removed from the off Crane, both Hammers are selected after the same status clear, but only the on Hammer takes a recycle order and refunds 750.
2026-12-04 wf: With the f75 clear on the off Crane, both Hammers take right-click orders and refund 750 each. The same-frame clear latch stays unset.
2026-12-04 wg: With the same f75 clear, sampling at f76 latches bit 32. Both Hammers still refund 750 each.
2026-12-04 wh: The f76 check also latches without the off Crane's recycle module. Only the on Hammer refunds 750.
"""
from parts import Script, Test, Unit, counted, square, status


FRIEND = (2, 0.0, 'Friend')
NEUTRAL = (1, 0.0, 'Neutral')
ENEMY = (0, 0.0, 'Enemy')


# Status, protected roles, right-click lanes, off-lane module, status frame (0 = startup),
# optional clear frame and confirmation delay.
RECYCLE_STATUS_SCENES = {
    'an': ('UNDER_IRON_CURTAIN', ('tank off',), (), True, 0),
    'ao': ('UNDER_IRON_CURTAIN', ('crane off',), (), True, 0),
    'em': ('UNDER_IRON_CURTAIN', ('tank off',), ('off',), True, 0),
    'en': ('UNDER_IRON_CURTAIN', ('crane off',), ('off',), True, 0),
    'vp': ('UNATTACKABLE', ('tank off',), (), True, 0),
    'vq': ('UNATTACKABLE', ('crane off',), (), True, 0),
    'vr': ('UNATTACKABLE', ('crane off',), ('on', 'off'), True, 0),
    'vs': ('UNATTACKABLE', ('tank off',), ('on', 'off'), True, 0),
    'vt': ('UNSELECTABLE', ('tank off',), (), True, 0),
    'vw': ('UNSELECTABLE', ('tank off',), ('on', 'off'), True, 0),
    'vx': ('UNSELECTABLE', ('crane off',), ('on', 'off'), True, 0),
    'vy': ('UNSELECTABLE', ('crane off',), ('on', 'off'), False, 0),
    'vz': ('UNSELECTABLE', ('crane off',), (), True, 0),
    'wa': ('UNSELECTABLE', ('crane on', 'crane off'), (), False, 0),
    'wb': ('UNSELECTABLE', ('crane off',), (), True, 60),
    'wc': ('UNSELECTABLE', ('tank off',), (), True, 60),
    'wd': ('UNSELECTABLE', ('tank off',), ('on', 'off'), True, 0, 75),
    'we': ('UNSELECTABLE', ('tank off',), ('on', 'off'), False, 0, 75),
    'wf': ('UNSELECTABLE', ('crane off',), ('on', 'off'), True, 0, 75),
    'wg': ('UNSELECTABLE', ('crane off',), ('on', 'off'), True, 0, 75, 1),
    'wh': ('UNSELECTABLE', ('crane off',), ('on', 'off'), False, 0, 75, 1),
}


def check(m, allied=False, *, one_way=False, damaged=False, apocalypse=False,
          crane_relation=FRIEND, tank_relation=NEUTRAL, click=False, cross_cost=2000,
          cross_unit=None, scripted_lane=None, allied_lane='apoc'):
    t = Test()
    player, frame, alive, approach, wallet = m.player('p1'), 'Frame', 'Alive', 'Approach', 'Wallet'
    t.counters = [(key, key) for key in (frame, alive, approach, wallet)]
    orders = []
    frame_cap = 225 if not click else 2400 if apocalypse else 1800 if allied else 900
    t.scripts = [
        Script('Test - start', [], [('MAP_REVEAL_ALL_PERM', player), ('PLAYER_SET_MONEY', player, 0)]),
        Script('Test - frame', [('COUNTER', frame, 0, frame_cap)],
               [('INCREMENT_COUNTER', 1, frame)], once=False),
        Script('Test - reset alive', [], [('SET_COUNTER', alive, 0)], once=False),
        Script('Test - wallet', [], [('SET_PLAYER_MONEY_TO_COUNTER', player, wallet)], once=False),
    ]
    lanes = [('on', 1), ('off', 2)]
    if apocalypse:
        lanes.append(('apoc', 4))
    reverse_hammer = one_way and not apocalypse and not click
    alive_scale = 1
    if allied:
        other, other_wallet = m.player('s2'), 'Ally Wallet'
        # Four HUD lines fit. Reserve two digits for the four-lane Hammer check.
        alive_scale = 100 if reverse_hammer else 10
        t.counters = [(frame, frame), (alive, 'State'), (wallet, wallet), (other_wallet, other_wallet)]
        t.scripts[2].do = [('SET_COUNTER_TO_COUNTER', alive, approach)]
        t.scripts[0].do.extend([
            ('PLAYER_SET_MONEY', other, 0),
            ('PLAYER_RELATES_PLAYER', player, other, tank_relation if one_way else FRIEND),
            ('PLAYER_RELATES_PLAYER', other, player, crane_relation),
        ])
        t.scripts.append(Script('Test - ally wallet', [],
                                [('SET_PLAYER_MONEY_TO_COUNTER', other, other_wallet)], once=False))
        if apocalypse:
            crane = m.role(f'crane {allied_lane}')
            crane.side = m.find(crane.name).side = 's2'
            if cross_unit:
                tank = m.role('tank apoc')
                tank.template = m.find(tank.name).template = cross_unit
        elif not click:
            lanes.append(('ally', 4))
    if reverse_hammer:
        site = 'switch gun'
        m.put('SovietCrane', site, name='Crane reverse', role='crane reverse')
        m.put('SovietAntiVehicleVehicleTech1', site, 0, 200, side='s2',
              name='Tank reverse', role='tank reverse')
        m.waypoint('reverse', 'Crane pad reverse', site)
        lanes.append(('reverse', 8))
    for tag, bit in lanes:
        tank, crane = m.role(f'tank {tag}').name, m.role(f'crane {tag}').name
        if not click or tag == scripted_lane:
            orders.append(('NAMED_GARRISON_SPECIFIC_BUILDING', tank, crane))
        area = f'Crane approach {tag}'
        t.areas[area] = square(*m.point(tag), 145)
        ready = [('COUNTER', frame, 3, 225)] if click and allied and tag != scripted_lane else []
        t.scripts.extend([
            Script(f'Test - live tank {tag}', [('NAMED_NOT_DESTROYED', tank)],
                   [('INCREMENT_COUNTER', bit * alive_scale, alive)], once=False),
            Script(f'Test - approach {tag}', ready + [('NAMED_INSIDE_AREA', tank, area)],
                   [('INCREMENT_COUNTER', bit, approach)]),
        ])
    if orders:
        t.scripts.append(Script('Test - enter', [('COUNTER', frame, 2, 45)], orders))
    if damaged:
        tank = m.role('tank on').name
        health = 'Health'
        t.counters[2] = (health, health)
        t.scripts.extend([
            Script('Test - damage', [('COUNTER', frame, 2, 20)], [('NAMED_DAMAGE', tank, 275)]),
            Script('Test - health', [('NAMED_NOT_DESTROYED', tank)],
                   [('SET_UNIT_HEALTH_PERCENTAGE_TO_COUNTER', tank, health)], once=False),
        ])
    t.expect = [(frame, 0, 'ever==', 225)]
    if click and allied:
        t.expect = [(frame, 0, 'ever>=', 1300), (wallet, 0, 'ever==', 750),
                    (other_wallet, 0, '==', 0)]
        if crane_relation == FRIEND and cross_cost is not None:
            t.expect.append((wallet, 0, 'ever==', 750 + (cross_cost * 3 + 2) // 4))
        else:
            t.expect += [('State', 87, '==', 21), (wallet, 87, '==', 750)]
    elif reverse_hammer:
        t.expect += [('State', 0, 'ever==', 1005), (wallet, 0, 'ever==', 1500),
                     (other_wallet, 0, '==', 0)]
    elif allied and apocalypse:
        accepts_cross_unit = crane_relation == FRIEND and cross_cost is not None
        state, refund = (25, 750 + (cross_cost * 3 + 2) // 4) if accepts_cross_unit else (61, 750)
        t.expect += [('State', 15, '==', state), (wallet, 15, '==', refund),
                     (other_wallet, 15, '==', 0)]
    elif allied:
        t.expect += [('State', 0, 'ever==', 25), (wallet, 0, 'ever==', 1500),
                     (other_wallet, 0, '==', 0)]
    elif apocalypse:
        # The frame counter stops at 225 (15 logic seconds). Judge the final state.
        t.expect += [(alive, 15, '==', 2), (approach, 15, '==', 5), (wallet, 15, '==', 2250)]
    else:
        t.expect += [(alive, 0, 'ever==', 2), (wallet, 0, 'ever==', 750)]
    if damaged:
        t.expect += [(health, 0, 'ever==', 50)]
    t.bench = [('bench_watch', dict(seconds=37, every=.5, sheet=False, lines=4))]
    return t


def loaded_transports(m, *, click=False, vehicle='AlliedAntiInfantryVehicle', cost=750,
                      reverse_friendship=False, crane_relation=FRIEND, tank_relation=NEUTRAL):
    """Compare loaded transports at a friendly Crane and at the module-off control.

    State adds 100/200 for the test passenger alive/enclosed, and 400/800
    for the control passenger. KillPassengersOnDeath predicts 1570 before
    the orders and 1225 after recycling, with both refunds going to the vehicle owner.
    A neutral or hostile Crane owner predicts 1561 and only the same-owner Hammer refund.
    """
    control = m.role('tank off')
    control.template = m.find(control.name).template = vehicle
    if click:
        tags = ('on', 'apoc', 'off')
        x, y = parallel_lanes(m, zip(tags, (-320, 0, 320)))
        control_crane = m.role('crane off')
        control_crane.side = m.find(control_crane.name).side = 's2'
    if reverse_friendship:
        crane_relation, tank_relation = NEUTRAL, FRIEND
    if crane_relation != FRIEND or tank_relation == ENEMY:
        m.ext_logs = ('units0to2000' if click else 'units0to225',)
    t = check(m, allied=True, one_way=True, apocalypse=True, click=click, cross_unit=vehicle,
              cross_cost=cost, crane_relation=crane_relation, tank_relation=tank_relation)
    if click:
        t.scripts[0].do.extend(('UNIT_SET_STANCE', m.role(f'tank {tag}').name, 3) for tag in tags)
        click_lanes(m, t, x, y, tags)
    add_passengers(m, t, 70, 200)
    t.expect = [('Frame', 0, 'ever>=' if click else 'ever==', 225), ('State', 0, 'ever==', 1570),
                ('Wallet', 0, 'ever>=', 750), ('Ally Wallet', 15, '==', 0)]
    if crane_relation != FRIEND:
        settled = 120 if click else 15
        t.expect += [('State', settled, '==', 1561), ('Wallet', settled, '==', 750)]
    elif click:
        t.expect = [('State', 0, 'ever==', 1570), ('Wallet', 0, 'ever==', 750),
                    ('Wallet', 0, 'ever==', 750 + (cost * 3 + 2) // 4), ('State', 0, 'ever==', 1225),
                    ('Ally Wallet', 0, '==', 0)]
    return t


def loaded_sudden_transport(m, *, click=False):
    """Compare loaded Sudden Transports on dry ground and log their passengers."""
    m.ext_logs = ('units0to2000' if click else 'units0to225',)
    return loaded_transports(m, click=click, vehicle='JapanLightTransportVehicle', cost=500)


def transfer_crane_around_loaded_ifv_order(m, *, crane_relation=ENEMY, transfer_frame=59,
                                           restore_frame=None, reissue=False, stop=False):
    """Transfer the Crane around the f45 order, with optional stop at f83 and reissue at f84."""
    m.ext_logs = ('units0to225',)
    t = loaded_transports(m, vehicle='AlliedAntiAirVehicleTech1', cost=900,
                          crane_relation=crane_relation)
    crane = m.role('crane apoc')
    crane.side = m.find(crane.name).side = 'p1'
    other = m.player('s2')
    if restore_frame is not None:
        t.scripts.append(Script('Test - restore IFV destination', [('COUNTER', 'Frame', 2, restore_frame)],
                                [('NAMED_TRANSFER_OWNERSHIP_PLAYER', crane.name, m.player('p1'))]))
    t.scripts.extend([
        Script('Test - transfer IFV destination', [('COUNTER', 'Frame', 2, transfer_frame)],
               [('NAMED_TRANSFER_OWNERSHIP_PLAYER', crane.name, other)]),
        Script('Test - IFV destination transferred', [('NAMED_OWNED_BY_PLAYER', other, crane.name)],
               [('INCREMENT_COUNTER', 2000, 'Alive')], once=False),
    ])
    if crane_relation == FRIEND:
        t.expect += [('State', 15, '==', 3225), ('Wallet', 15, '==', 1425)]
    else:
        if transfer_frame < 45:
            # The first HUD sample is after the transfer, so it includes the ownership bit.
            t.expect[1] = ('State', 0, 'ever==', 3570)
        # E613: an accepted order still reaches the Crane after restoration, with no IFV refund.
        settled = 3561 if transfer_frame < 45 else 3565
        if restore_frame is not None:
            settled -= 2000
        t.expect[-2] = ('State', 15, '==', settled)
    tank = m.role('tank apoc').name
    if stop:
        t.scripts.append(Script('Test - stop IFV', [('COUNTER', 'Frame', 2, 83)],
                                [('NAMED_STOP', tank)]))
    if reissue:
        if stop:
            t.expect[-2:] = [('State', 15, '==', 1225), ('Wallet', 15, '==', 1425)]
        t.scripts.append(Script('Test - reissue IFV order', [('COUNTER', 'Frame', 2, 84)],
                                [('NAMED_GARRISON_SPECIFIC_BUILDING', tank, crane.name)]))
    return t


def redirect_loaded_ifv(m):
    """Replace the loaded IFV's entry order with a move away from the friendly Crane."""
    t = loaded_transports(m, vehicle='AlliedAntiAirVehicleTech1', cost=900)
    m.ext_logs = ('units0to225',)
    tank = m.role('tank apoc').name
    x, y = m.point('apoc')
    retreat = 'IFV retreat'
    t.waypoints[retreat] = (x, y + 300)
    t.areas[retreat] = square(*t.waypoints[retreat], 40)
    t.scripts.extend([
        Script('Test - redirect loaded IFV', [('COUNTER', 'Frame', 2, 56)],
               [('MOVE_NAMED_UNIT_TO', tank, retreat)]),
        Script('Test - IFV retreat reached', [('NAMED_INSIDE_AREA', tank, retreat)],
               [('INCREMENT_COUNTER', 8, 'Approach')]),
    ])
    t.expect += [('State', 15, '==', 1569), ('Wallet', 15, '==', 750)]
    return t


def add_passengers(m, t, dx, dy, sites=('order gun', 'high gun'), *,
                   lanes=(('apoc', 100), ('off', 400)), suffix=''):
    for (tag, weight), site in zip(lanes, sites):
        tank = m.role(f'tank {tag}').name
        crew = f'Passenger {tag}{suffix}'
        px, py = m.point(tag)
        sx, sy = m.site(site)
        m.put('AlliedAntiInfantryInfantry', site, px - sx + dx, py - sy + dy, name=crew)
        t.scripts.extend([
            Script(f'Test - load {tag}{suffix}', [('COUNTER', 'Frame', 2, 20)],
                   [('NAMED_GARRISON_SPECIFIC_BUILDING_INSTANTLY', crew, tank)]),
            Script(f'Test - passenger alive {tag}{suffix}', [('NAMED_NOT_DESTROYED', crew)],
                   [('INCREMENT_COUNTER', weight, 'Alive')], once=False),
            Script(f'Test - passenger enclosed {tag}{suffix}', [('UNIT_HAS_OBJECT_STATUS', crew, status('ENCLOSED'))],
                   [('INCREMENT_COUNTER', weight * 2, 'Alive')], once=False),
        ])


def evacuate_during_recycling(m, *, reissue=False, empty_press=False, move=False,
                             loaded_move=False, first_press=True, ifv=False, resume=False):
    """Evacuate after a named entry or plain move, with optional orders after unloading."""
    t = loaded_transports(m, vehicle='AlliedAntiAirVehicleTech1', cost=900) if ifv else loaded_transports(m)
    tank = m.role('tank apoc').name
    entry = ('NAMED_GARRISON_SPECIFIC_BUILDING', tank, m.role('crane apoc').name)
    button = 'Command_Evacuate' if ifv else 'Command_AlliedAntiInfantryVehicleEvacuate'
    evacuate = ('NAMED_USE_COMMANDBUTTON_ABILITY', tank, button)
    if first_press:
        t.scripts.append(Script('Test - evacuate approaching transport', [('COUNTER', 'Frame', 2, 50)],
                                [evacuate]))
    if move or loaded_move:
        x, y = m.point('apoc')
        destination = (x + 110, y)
        t.waypoints['Transport destination'] = destination
        approach = ('MOVE_NAMED_UNIT_TO', tank, 'Transport destination')
        if move and ifv:
            # For the empty IFV, bit 4 measures arrival at the move destination.
            t.areas['Crane approach apoc'] = square(*destination, 25)
    if loaded_move:
        orders = next(script.do for script in t.scripts if entry in script.do)
        orders[orders.index(entry)] = approach
    if move or reissue:
        t.scripts.append(Script('Test - reorder empty transport', [('COUNTER', 'Frame', 2, 110)],
                                [approach if move else entry]))
    if empty_press:
        t.scripts.append(Script('Test - evacuate empty transport', [('COUNTER', 'Frame', 2, 120)],
                                [evacuate]))
    state, wallet = (1325, 1425 if ifv else 1313) if reissue and not empty_press else (1361, 750)
    if (move and not empty_press) or (ifv and reissue and empty_press):
        state = 1365
    if resume:
        t.scripts.append(Script('Test - recycle after cancellation', [('COUNTER', 'Frame', 2, 160)],
                                [entry]))
        state, wallet = 1325, 1425
    if not first_press:
        state = 1565
    t.expect += [('State', 15, '==', state), ('Wallet', 15, '==', wallet)]
    return t


def matched_vehicles(m, vehicle, cost, *, click=False, shore=False,
                     crane_relation=FRIEND, tank_relation=NEUTRAL, airborne_tag=None,
                     scripted_lane=None):
    control = m.role('tank off')
    control.template = m.find(control.name).template = vehicle
    crane = m.role('crane off')
    crane.side = m.find(crane.name).side = 's2'
    tags = ('on', 'apoc', 'off')
    if click and not shore:
        x, y = parallel_lanes(m, zip(tags, (-320, 0, 320)))
    t = check(m, allied=True, one_way=True, apocalypse=True, cross_unit=vehicle, cross_cost=cost,
              click=click, scripted_lane='on' if shore else scripted_lane,
              crane_relation=crane_relation, tank_relation=tank_relation)
    if click and not shore:
        t.scripts[0].do.extend(('UNIT_SET_STANCE', m.role(f'tank {tag}').name, 3) for tag in tags)
        click_lanes(m, t, x, y, (tag for tag in tags if tag != scripted_lane),
                    airborne_tag=airborne_tag)
        t.expect += [('State', 0, 'ever==', 70), ('State', 0, 'ever==', 61), ('State', 125, '==', 25)]
    return t


def click_mcv(m, vehicle):
    """Compare an MCV's right-click at friendly Cranes with and without recycling."""
    m.ext = True
    return matched_vehicles(m, vehicle, 5000, click=True)


def recycle_surveyor(m):
    """Stock filter admits the undeployed VEHICLE; 75% of its 1200 cost is 900."""
    m.ext_logs = ('units0to225',)
    return matched_vehicles(m, 'SovietSurveyor', 1200)


def reject_twinblade(m, *, click=False, crane_relation=FRIEND, tank_relation=NEUTRAL):
    """Compare named entry or right-clicks by Twinblades at stock and module-off Cranes."""
    if click:
        m.ext_logs = ('units0to2000',)
        t = click_matched_vehicles(m, 'SovietAntiGroundAircraft', None,
                                   crane_relation=crane_relation, tank_relation=tank_relation)
        x, y = t.waypoints['Crane view']
        t.waypoints['Crane view'] = (x + 160, y)
        for action, args in t.bench:
            if action == 'bench_view':
                args['x'] = x + 160  # keep the eastern Twinblade clear of the minimap
            elif action == 'bench_box':
                # Twinblades hover below the generic airborne selection box.
                args.update(air=True, y0=args['y0'] - 65, y1=args['y1'] - 25)
        t.expect = [('Frame', 0, 'ever>=', 1300), ('State', 87, '==', 67),
                    ('Wallet', 87, '==', 750), ('Ally Wallet', 87, '==', 0)]
        return t
    m.ext_logs = ('units0to225',)
    return matched_vehicles(m, 'SovietAntiGroundAircraft', None)


def click_surveyor(m, *, crane_relation=FRIEND, tank_relation=NEUTRAL):
    """Select each undeployed Surveyor and right-click its Crane after the Hammer refund."""
    m.ext_logs = ('units0to2000',)
    return click_matched_vehicles(m, 'SovietSurveyor', 1200,
                                  crane_relation=crane_relation, tank_relation=tank_relation)


def sample_damaged_vehicle(m, t, damage, damage_frame=20, role='tank apoc', *, delete_target=False):
    """Sample stock-lane health at frame 44 and damage or delete the target."""
    target = m.role(role).name
    action = ('NAMED_DELETE', target) if delete_target else ('NAMED_DAMAGE', target, damage)
    t.counters[-1] = ('Order Health', 'Order Health')
    t.scripts.extend([
        Script('Test - delete target' if delete_target else 'Test - damage vehicle',
               [('COUNTER', 'Frame', 2, damage_frame)], [action]),
        Script('Test - sample vehicle health', [('COUNTER', 'Frame', 2, 44)],
               [('SET_UNIT_HEALTH_PERCENTAGE_TO_COUNTER', target, 'Order Health')]),
    ])


def armored_assault_destroyer(m, *, click=False):
    """Compare recycling of two land-start Destroyers with armor on and off."""
    m.ext = True
    t = matched_vehicles(m, 'AlliedAntiNavyShipTech1', 1800, click=click, scripted_lane='on')
    crane = m.role('crane off')
    crane.template = m.find(crane.name).template = 'SovietCrane'
    armored, control = (m.role(f'tank {tag}').name for tag in ('apoc', 'off'))
    armor = 'Armor now' if click else 'Armor at order'
    t.counters[-1] = (armor, armor)
    sample_when = [] if click else [('COUNTER', 'Frame', 2, 45)]
    if click:
        t.scripts.insert(-1, Script('Test - reset armor', [], [('SET_COUNTER', armor, 0)], once=False))
    t.scripts[-1:-1] = [
        Script('Test - toggle Destroyer armor', [('COUNTER', 'Frame', 2, 20)],
               [('NAMED_USE_COMMANDBUTTON_ABILITY', armored, 'Command_ToggleMagneticArmor')]),
        *[Script(f'Test - sample armor {bit}', sample_when + [
            ('UNIT_HAS_OBJECT_STATUS', tank, status('GENERIC_TOGGLE_STATE')),
        ], [('INCREMENT_COUNTER', bit, armor)], once=not click) for bit, tank in ((1, armored), (2, control))],
    ]
    if click:
        t.bench[0][1].update(seconds=12, until='c3==750')
        t.expect = [(armor, 0, 'ever==', 1), ('Wallet', 0, 'ever==', 750),
                    ('Wallet', 0, 'ever==', 2100), ('Wallet', 0, 'ever==', 3450),
                    ('State', 0, 'ever==', 7)]
        return t
    t.expect = [('Frame', 0, 'ever==', 225), (armor, 15, '==', 1),
                ('State', 15, '==', 7), ('Wallet', 15, '==', 3450)]
    t.bench[0][1]['seconds'] = 25
    return t


def click_matched_vehicles(m, vehicle, cost, *, crane_relation=FRIEND, tank_relation=NEUTRAL):
    """Right-click both matched lanes, keeping the Hammer's named control."""
    m.ext = True
    t = matched_vehicles(m, vehicle, cost, click=True, scripted_lane='on',
                         crane_relation=crane_relation, tank_relation=tank_relation)
    t.bench[0][1].update(seconds=12, until='c3==750')
    t.expect[0] = ('Frame', 0, 'ever>=', 225)
    if crane_relation == FRIEND:
        t.expect[-1] = ('State', 0, 'ever==', 25)
    else:
        t.expect = t.expect[:3] + [('State', 0, 'ever==', 70),
                                  ('State', 87, '==', 61), ('Wallet', 87, '==', 750)]
    return t


def click_empty_sudden_transport(m, *, ground=False):
    """Repeat the dry-ground clicks empty, optionally aiming off the control Crane."""
    m.ext = True
    m.ext_logs = ('units0to2000',)
    t = matched_vehicles(m, 'JapanLightTransportVehicle', 500, click=True)
    if ground:
        x, y = m.point('off')
        # An on-axis ground click falls under the HUD's selected-unit icon.
        t.bench[-2][1].update(x=x - 70, y=y + 120)
    return t


def unpacked_soviet_mcv(m, *, en_route=False, repack=False, reissue=True, pack_frame=110,
                       expected_form=None, unpack_at_rest=None):
    """Test recycling across unpacking, with an optional new order after repacking."""
    m.ext = True
    t = matched_vehicles(m, 'SovietMCV', None)
    m.spawns.add('SovietConstructionYard')
    tank = m.find(m.role('tank apoc').name)
    t.waypoints['MCV deployment'] = (tank.x, tank.y)
    has_yard = ('PLAYER_HAS_OBJECT_COMPARISON', m.player('p1'), 3, 1, 'SovietConstructionYard')
    unpack_when = [('COUNTER', 'Frame', 2, 10 if unpack_at_rest is None else unpack_at_rest)]
    unpack = [('NAMED_USE_COMMANDBUTTON_ABILITY_AT_WAYPOINT', tank.name,
               'Command_UnPackSovietMCV', 'MCV deployment')]
    if en_route:
        # The MCV starts 200 away. This area lies between spawn and the 145 approach square.
        area = 'MCV before Crane approach'
        x, y = m.point('apoc')
        t.areas[area] = square(x, y + 170, 20)
        unpack_when = [('NAMED_INSIDE_AREA', tank.name, area), ('COUNTER', 'Wallet', 2, 0)]
        unpack.append(('INCREMENT_COUNTER', 100, 'Approach'))
    t.scripts.extend([
        Script('Test - unpack MCV', unpack_when, unpack),
        Script('Test - read unpacked yard', [], [('SET_COUNTER', 'Yards', 0)], once=False),
        Script('Test - yard exists', [has_yard], [('SET_COUNTER', 'Yards', 1)], once=False),
    ])
    t.counters[-1] = ('Yards', 'Yards')
    t.expect[-1] = ('Yards', 15, '==', 1)
    entry = next(script for script in t.scripts if script.name == 'Test - enter')
    yard_order = entry.do[-1]
    if en_route:
        t.expect[1] = ('State', 15, '==', 161)
    else:
        entry.do.pop()
        if unpack_at_rest is None:
            t.scripts.append(Script('Test - enter with deployed yard',
                                    [('COUNTER', 'Frame', 2, 75), has_yard], [yard_order]))
    if repack:
        # The off lane already owns one MCV. Two means the test yard has packed.
        two_mcvs = ('PLAYER_HAS_OBJECT_COMPARISON', m.player('p1'), 3, 2, 'SovietMCV')
        t.scripts.extend([
            Script('Test - pack surviving yard', [('COUNTER', 'Frame', 2, pack_frame), has_yard],
                   [('NAMED_USE_COMMANDBUTTON_ABILITY', tank.name, 'Command_PackSovietMCV')]),
            Script('Test - read mobile form', [two_mcvs], [('SET_COUNTER', 'Yards', 2)], once=False),
        ])
        if reissue:
            t.scripts.append(Script('Test - enter with repacked MCV',
                                    [('COUNTER', 'Frame', 3, 154), two_mcvs], [yard_order]))
        t.counters[-1] = ('Yards', 'Form')
        t.scripts[1].when = [('COUNTER', 'Frame', 0, 300)]
        state, wallet, form = (25, 4500, 0) if reissue else (61, 750, 2)
        state += 100 if en_route else 0
        t.expect = [('Frame', 0, 'ever==', 300), ('State', 20, '==', state),
                    ('Wallet', 20, '==', wallet),
                    ('Form', 20, '==', form if expected_form is None else expected_form)]
    t.bench[0][1]['until'] = 'c1>=300' if repack else 'c1>=225'
    return t


def time_crane_approaches(m, *, vehicle='JapanAntiStructureVehicle', swap=False, move=True):
    """Latch both arrivals on the named-entry layout, with an ordinary move control."""
    t = matched_vehicles(m, vehicle, None)
    m.ext_logs = ('units0to240',)   # A496: per-frame unit / order / money lines (E495 asked for each vehicle's track)
    if swap:
        hammer, artillery = m.role('tank on'), m.role('tank apoc')
        m.find(hammer.name).template = hammer.template = vehicle
        m.find(artillery.name).template = artillery.template = 'SovietAntiVehicleVehicleTech1'
    if move:
        entry = next(script for script in t.scripts if script.name == 'Test - enter')
        entry.do.clear()
    t.counters = [('Frame', 'Frame'), ('Alive', 'State')]
    tags = ('apoc', 'on') if swap else ('on', 'apoc')
    tested_arrival = 'MCV arrival' if vehicle == 'JapanMCV' else 'Artillery arrival'
    for tag, counter in zip(tags, ('Hammer arrival', tested_arrival)):
        if move:
            target = f'Move near crane {tag}'
            x, y = m.point(tag)
            t.waypoints[target] = (x, y + 120)
            entry.do.append(('MOVE_NAMED_UNIT_TO', m.role(f'tank {tag}').name, target))
        approach = next(script for script in t.scripts if script.name == f'Test - approach {tag}')
        approach.do.append(('SET_COUNTER_TO_COUNTER', counter, 'Frame'))
        t.counters.append((counter, counter))
    t.expect = [('Frame', 0, 'ever==', 225), ('State', 15, '==', 75 if move else 25),
                ('Hammer arrival', 15, '>', 45), (tested_arrival, 15, '>', 45)]
    return t


def airborne_tengu(m, *, click=False):
    """Order two identical Tengus into friendly Cranes after one takes off."""
    t = matched_vehicles(m, 'JapanAntiInfantryVehicle', None, click=click, airborne_tag='apoc')
    crane = m.role('crane off')
    crane.template = m.find(crane.name).template = 'SovietCrane'
    tank = m.role('tank apoc').name
    t.scripts.extend([
        Script('Test - take off', [('COUNTER', 'Frame', 2, 10)],
               [('NAMED_USE_COMMANDBUTTON_ABILITY', tank, 'Command_JAIV_Transform')]),
        Script('Test - airborne', [('UNIT_HAS_OBJECT_STATUS', tank, status('AIRBORNE_TARGET'))],
               [('INCREMENT_COUNTER', 100, 'Alive')], once=False),
    ])
    end, state = (125, 147) if click else (15, 143)
    t.expect = [('State', end, '==', state), ('Wallet', end, '==', 1350),
                ('Ally Wallet', end, '==', 0)]
    if click:
        t.expect += [('State', 0, 'ever==', 170), ('State', 0, 'ever==', 161)]
    return t


def airborne_striker_vx(m, *, click=False, land=False):
    """Compare flying, never-transformed and landed VXs at friendly Cranes."""
    m.ext = True
    t = matched_vehicles(m, 'JapanAntiAirVehicleTech1', 1200 if click else None,
                         click=click, scripted_lane='on' if click else None, airborne_tag='apoc')
    tank = m.role('tank apoc').name
    button = 'Command_JAAVT1_Transform'
    airborne = ('UNIT_HAS_OBJECT_STATUS', tank, status('AIRBORNE_TARGET'))
    entry = next(script for script in t.scripts if script.name == 'Test - enter')
    actions = [('INCREMENT_COUNTER', 100, 'Approach')]
    if click:
        crane = m.role('crane off')
        crane.template = m.find(crane.name).template = 'SovietCrane'
    else:
        actions.append(entry.do.pop())
    t.scripts.extend([
        Script('Test - take off', [('COUNTER', 'Frame', 2, 10)],
               [('NAMED_USE_COMMANDBUTTON_ABILITY', tank, button)]),
        Script('Test - sample airborne VX', entry.when + [airborne], actions),
    ])
    if click:
        selection = next(args for action, args in t.bench if action == 'bench_box')
        if land:
            selection['air'] = False
            t.scripts.extend([
                Script('Test - land VX', [('COUNTER', 'Frame', 2, 120), airborne],
                       [('NAMED_USE_COMMANDBUTTON_ABILITY', tank, button),
                        ('SET_FLAG', 'VX landing ordered', 1)]),
                Script('Test - sample landed VX', [('FLAG', 'VX landing ordered', 1),
                       airborne + ('NOT',),
                       ('NAMED_NOT_DESTROYED', tank)], [('INCREMENT_COUNTER', 200, 'Approach')]),
            ])
            t.expect = [('State', 0, 'ever==', 361), ('Wallet', 0, 'ever==', 750),
                        ('Wallet', 0, 'ever==', 1650), ('Wallet', 85, '==', 2550),
                        ('Ally Wallet', 0, '==', 0)]
        else:
            # The transformed VX sits lower on screen than the airborne Tengu calibration.
            selection.update(x0=595, y0=80, x1=680, y1=155, world=False, air=False)
            t.expect = [('State', 0, 'ever==', 161), ('Wallet', 0, 'ever==', 750),
                        ('Wallet', 85, '==', 1650), ('Ally Wallet', 0, '==', 0)]
    else:
        t.expect[1] = ('State', 15, '==', 161)
    return t


def striker_vx_takes_off_during_recycling(m, *, reissue=False, move_first=False, stop_before_retry=False):
    """Compare named entry after landing, including a stop before retrying."""
    m.ext = True
    t = matched_vehicles(m, 'JapanAntiAirVehicleTech1', 1200)
    crane = m.role('crane off')
    crane.template = m.find(crane.name).template = 'SovietCrane'
    tank = m.role('tank apoc').name
    x, y = m.point('apoc')
    if move_first:
        waypoint = 'VX move toward Crane'
        t.waypoints[waypoint] = (x, y + 70)
        entry = next(script for script in t.scripts if script.name == 'Test - enter')
        entry.do[-1] = ('MOVE_NAMED_UNIT_TO', tank, waypoint)
    area = 'VX before Crane approach'
    t.areas[area] = square(x, y + 170, 20)
    airborne = ('UNIT_HAS_OBJECT_STATUS', tank, status('AIRBORNE_TARGET'))
    transform = ('NAMED_USE_COMMANDBUTTON_ABILITY', tank, 'Command_JAAVT1_Transform')
    t.scripts.extend([
        Script('Test - take off en route', [('COUNTER', 'Frame', 3, 45),
               ('NAMED_INSIDE_AREA', tank, area)], [transform, ('INCREMENT_COUNTER', 100, 'Approach')]),
        Script('Test - sample flight en route', [airborne], [('INCREMENT_COUNTER', 200, 'Approach')]),
        Script('Test - land after flight', [('COUNTER', 'Frame', 3, 135), airborne],
               [transform, ('SET_FLAG', 'VX landing ordered', 1)]),
        Script('Test - sample landing', [('FLAG', 'VX landing ordered', 1), airborne + ('NOT',),
               ('NAMED_NOT_DESTROYED', tank)], [('INCREMENT_COUNTER', 400, 'Approach')]),
    ])
    t.expect = [('State', 0, 'ever==', 347), ('State', 15, '==', 747),
                ('Wallet', 15, '==', 1650), ('Ally Wallet', 15, '==', 0)]
    t.bench[0][1].update(seconds=32, until='c1>=225')
    if reissue:
        inner = 'VX retry inner square'
        t.areas[inner] = square(x, y, 85)
        on_ground = [airborne + ('NOT',), ('NAMED_NOT_DESTROYED', tank)]
        if stop_before_retry:
            t.scripts.append(Script('Test - stop the landed VX', [
                ('FLAG', 'VX landing ordered', 1), ('COUNTER', 'Frame', 3, 155), *on_ground,
            ], [('NAMED_STOP', tank), ('INCREMENT_COUNTER', 40000, 'Approach')]))
        retry_ready = [('COUNTER', 'Frame', 3, 180), ('COUNTER', 'Approach', 3, 700), *on_ground]
        retry_ordered = 'VX retry ordered'
        # Keep the four HUD counters. The high digits of State latch the inner-square observations.
        t.scripts.extend([
            Script('Test - sample inner square before retry', [
                *retry_ready, ('FLAG', retry_ordered, 0), ('NAMED_INSIDE_AREA', tank, inner),
            ], [('INCREMENT_COUNTER', 10000, 'Approach')]),
            Script('Test - reissue after landing', retry_ready,
                   [('NAMED_GARRISON_SPECIFIC_BUILDING', tank, m.role('crane apoc').name),
                    ('SET_FLAG', retry_ordered, 1), ('INCREMENT_COUNTER', 800, 'Approach')]),
            Script('Test - sample inner square after retry', [
                ('FLAG', retry_ordered, 1), ('NAMED_INSIDE_AREA', tank, inner), *on_ground,
            ], [('INCREMENT_COUNTER', 20000, 'Approach')]),
        ])
        end_state, end_wallet = (31507, 2550) if move_first or stop_before_retry else (31547, 1650)
        if stop_before_retry:
            end_state += 40000
        t.expect[1:3] = [('State', 0, 'ever==', 747), ('State', 15, '==', end_state),
                         ('Wallet', 15, '==', end_wallet)]
        t.bench[0][1].update(seconds=42, until='')
    return t


def tsunami_from_water(m, *, click=False, crane_relation=FRIEND, tank_relation=NEUTRAL,
                       vehicle='JapanAntiVehicleVehicleTech1', cost=1000):
    """Hold the land order fixed and compare entry orders from two wet starts."""
    if crane_relation != FRIEND:
        crane = m.role('crane on')
        crane.side = m.find(crane.name).side = 'p1'
    t = matched_vehicles(m, vehicle, cost, click=click, shore=True,
                         crane_relation=crane_relation, tank_relation=tank_relation)
    for tag, weight in (('apoc', 100), ('off', 200)):
        tank = m.role(f'tank {tag}').name
        placement = m.find(tank)
        area = f'Wet start {tag}'
        t.areas[area] = square(placement.x, placement.y, 30)
        t.scripts.append(Script(f'Test - wet start {tag}',
                                [('COUNTER', 'Frame', 0, 44), ('NAMED_INSIDE_AREA', tank, area)],
                                [('INCREMENT_COUNTER', weight, 'Approach')]))
    if click:
        x, y = m.point('apoc')
        # The hull sits above the underwater terrain projection.
        click_lanes(m, t, x - 200, y - 100, ('apoc', 'off'), box_radius=90)
        if crane_relation == FRIEND:
            t.expect += [('State', 0, 'ever==', 370), ('State', 0, 'ever==', 361),
                         ('State', 0, 'ever==', 325)]
        elif tank_relation == ENEMY:
            t.expect = [('Frame', 0, 'ever>=', 1300), ('Wallet', 0, 'ever==', 750),
                        ('Wallet', 87, '==', 750), ('Ally Wallet', 87, '==', 0)]
        else:
            # The module-off click can move ashore; the normal Crane refuses entry.
            t.expect = [('Frame', 0, 'ever>=', 1300), ('State', 0, 'ever==', 370),
                        ('State', 0, 'ever==', 361), ('State', 87, '==', 363), ('Wallet', 87, '==', 750),
                        ('Ally Wallet', 87, '==', 0)]
    else:
        t.expect = [('State', 0, 'ever==', 370), ('State', 15, '==', 325),
                    ('Wallet', 15, '==', 750 + (cost * 3 + 2) // 4), ('Ally Wallet', 15, '==', 0)]
    return t


def tsunami_moves_ashore(m):
    """Keep the steep-bank scene and send the wet Tsunami to dry ground beside the Crane."""
    t = tsunami_from_water(m)
    move_to_dry_approach(m, t)
    return t


def move_to_dry_approach(m, t):
    x, y = m.point('apoc')
    t.waypoints['Dry approach'] = (x + 110, y)
    entry = next(script for script in t.scripts if script.name == 'Test - enter')
    tank = m.role('tank apoc').name
    entry.do = [('MOVE_NAMED_UNIT_TO', tank, 'Dry approach') if action[1] == tank else action
                for action in entry.do]
    t.expect = [('State', 0, 'ever==', 370), ('State', 15, '==', 365),
                ('Wallet', 15, '==', 750), ('Ally Wallet', 15, '==', 0)]


def time_wet_destroyer_approach(m, *, move):
    """Latch first entry into the same dry approach square for move and recycle orders."""
    t = tsunami_from_water(m, vehicle='AlliedAntiNavyShipTech1', cost=1800)
    if move:
        move_to_dry_approach(m, t)
    approach = next(script for script in t.scripts if script.name == 'Test - approach apoc')
    approach.do.append(('SET_COUNTER_TO_COUNTER', 'Dry arrival', 'Frame'))
    t.counters[3] = ('Dry arrival', 'Dry arrival')
    t.expect = [row for row in t.expect if row[0] != 'Ally Wallet']
    t.expect.append(('Dry arrival', 15, '>', 45))
    return t


def loaded_transports_from_water(m, *, click=False, crane_relation=FRIEND, tank_relation=NEUTRAL,
                                 vehicle='SovietAntiAirShip', cost=900):
    """Load each wet-start transport from a passenger placed on dry ground."""
    t = tsunami_from_water(m, click=click, crane_relation=crane_relation,
                          tank_relation=tank_relation, vehicle=vehicle, cost=cost)
    add_passengers(m, t, 170, 90, sites=('start', 'start'))
    if crane_relation in (NEUTRAL, ENEMY):
        end, state = (87, 1863) if click else (15, 1861)
        if click and tank_relation == ENEMY:
            state = 1861  # The Riptides should fire without entering the dry areas.
        t.expect = [('State', 0, 'ever==', 1870), ('State', end, '==', state),
                    ('Wallet', end, '==', 750), ('Ally Wallet', end, '==', 0)]
        return t
    t.expect = [entry for entry in t.expect if entry[0] != 'State']
    t.expect += [('State', 0, 'ever==', state) for state in (1870, 1861)]
    if click and tank_relation == ENEMY:
        # Leave the outcome open; the reading records the observed entry and refund.
        t.expect = [entry for entry in t.expect if entry != ('Wallet', 87, '==', 750)]
        return t
    t.expect.append(('State', 0, 'ever==', 1527) if click else ('State', 15, '==', 1525))
    return t


def loaded_sudden_transport_from_water(m, *, click=False):
    """Use the Bullfrog's wet-start lanes with stock Sudden Transports."""
    m.name = 'CampRecyclBay'  # Leave room for the two-character check suffix.
    m.ext_logs = ('units0to1400' if click else 'units0to225',)
    return loaded_transports_from_water(m, click=click, vehicle='JapanLightTransportVehicle', cost=500)


def wet_riptide_with_two_passengers(m, *, spare_passengers=False, kill_control=False):
    """Compare the stock two-passenger recycle, a transport flag edit, and a scripted kill."""
    m.name = 'CampRecyclBay'
    t = loaded_transports_from_water(m, vehicle='AlliedAntiInfantryVehicle', cost=750)
    add_passengers(m, t, 194, 90, sites=('start',), lanes=(('apoc', 1000),), suffix=' second')
    if spare_passengers:
        import re

        from engine.data.units import retail_xml

        stock, variant = 'AlliedAntiInfantryVehicle', 'CNVRiptideSparePassengers'
        xml, removed = re.subn(r'<GameObject\b[^>]*\bid="AlliedAntiInfantryVehicle_Ground".*?</GameObject>',
                               '', retail_xml(stock), flags=re.S)
        assert removed == 1
        assert xml.count('KillPassengersOnDeath="true"') == 1
        xml = xml.replace(f'id="{stock}"', f'id="{variant}"', 1)
        m.units.append(Unit(variant, xml.replace('KillPassengersOnDeath="true"',
                                                 'KillPassengersOnDeath="false"')))
        tank = m.role('tank apoc')
        tank.template = m.find(tank.name).template = variant
    end_state = 1525
    refund = 1313
    if kill_control:
        entry = next(script for script in t.scripts if script.name == 'Test - enter')
        name = m.role('tank apoc').name
        entry.do = [('NAMED_KILL', name) if action[1] == name else action for action in entry.do]
        end_state, refund = 1521, 750
    t.expect = [('State', 0, 'ever==', 4870), ('State', 15, '==', end_state),
                ('Wallet', 15, '==', refund), ('Ally Wallet', 15, '==', 0)]
    return t


def loaded_riptide_ashore(m, *, action='kill', evacuation_damage_frame=None):
    """Compare lethal actions and ordinary evacuation at the same dry-land gate."""
    t = wet_riptide_with_two_passengers(m, spare_passengers=True)
    if action != 'kill':
        m.ext_logs = ('units0to225',)
    move_to_dry_approach(m, t)
    tank = m.role('tank apoc').name
    area = 'Dry unload area'
    orders = {'kill': ('NAMED_KILL', tank), 'damage': ('NAMED_DAMAGE', tank, 5000),
              'evacuate': ('NAMED_USE_COMMANDBUTTON_ABILITY', tank,
                           'Command_AlliedAntiInfantryVehicleEvacuate')}
    passengers = ('Passenger apoc', 'Passenger apoc second')
    t.areas[area] = square(*t.waypoints['Dry approach'], 25)
    t.scripts.append(Script(f'Test - {action} loaded Riptide ashore', [
        ('NAMED_INSIDE_AREA', tank, area),
        ('COUNTER', 'Frame', 3, 105),
        *(('UNIT_HAS_OBJECT_STATUS', crew, status('ENCLOSED'))
          for crew in passengers),
    ], [orders[action]]))
    end_state = {'kill': 2625, 'damage': 1525, 'evacuate': 2665}[action]
    if evacuation_damage_frame is not None:
        # The control reaches the unload destinations by f153.
        t.scripts.append(Script('Test - damage Riptide with passengers outside', [
            ('COUNTER', 'Frame', 3, evacuation_damage_frame), ('NAMED_INSIDE_AREA', tank, area),
            *(condition for crew in passengers for condition in (
                ('NAMED_NOT_DESTROYED', crew), ('UNIT_HAS_OBJECT_STATUS', crew, status('ENCLOSED'), 'NOT'))),
        ], [orders['damage']]))
        end_state = 2625
    t.expect = [('State', 0, 'ever==', 4870), ('State', 15, '==', end_state),
                ('Wallet', 15, '==', 750), ('Ally Wallet', 15, '==', 0)]
    return t


def loaded_riptide_with_crane_relations(m, *, click=False, crane_relation=NEUTRAL, tank_relation=NEUTRAL):
    """Vary both owners' relations in the loaded wet-start Riptide test."""
    m.name = 'CampRecyclBay'  # Leave room for the two-character check suffix.
    return loaded_transports_from_water(m, click=click, crane_relation=crane_relation,
                                        tank_relation=tank_relation,
                                        vehicle='AlliedAntiInfantryVehicle', cost=750)


def loaded_riptide_at_enemy_crane(m, *, click=False):
    """The wet-start Riptide sees an enemy Crane that sees it as friendly."""
    if not click:
        m.ext_logs = ('units0to120',)
    return loaded_riptide_with_crane_relations(m, click=click, crane_relation=FRIEND, tank_relation=ENEMY)


def loaded_riptide_starts_ashore(m, *, x):
    """Start on either side of the wet approach's last position, with the same heading."""
    t = loaded_riptide_at_enemy_crane(m)
    tank = m.find(m.role('tank apoc').name)
    tank.x, tank.y = x, 2508
    t.scripts.append(Script('Test - latch Riptide refund', [('COUNTER', 'Wallet', 2, 563)],
                            [('SET_COUNTER_TO_COUNTER', 'Riptide refund', 'Frame')]))
    # A dry start never latches the intact lane's 100-point wet-start marker.
    t.expect = [('State', 15, '==', 1425), ('Wallet', 15, '==', 1313),
                ('Ally Wallet', 15, '==', 0)]
    return t


def loaded_riptide_moves_ashore(m):
    """Replace only the module-off Riptide's entry order with a move into its dry area."""
    t = loaded_transports_from_water(m, vehicle='AlliedAntiInfantryVehicle', cost=750)
    x, y = m.point('off')
    t.waypoints['Dry approach'] = (x + 110, y)
    tank = m.role('tank off').name
    entry = next(script for script in t.scripts if script.name == 'Test - enter')
    entry.do = [('MOVE_NAMED_UNIT_TO', tank, 'Dry approach') if action[1] == tank else action
                for action in entry.do]
    t.expect[t.expect.index(('State', 15, '==', 1525))] = ('State', 15, '==', 1527)
    return t


def loaded_bullfrogs_share_crane(m, *, close_arrival=False, click=False,
                                 crane_relation=FRIEND, tank_relation=FRIEND, single=False):
    """Use one Crane as the shared destination in a two-Bullfrog scene."""
    target = m.role('crane apoc').name
    x, y = m.point('apoc')
    second = m.find(m.role('tank off').name)
    if close_arrival:
        second.x, second.y = x - 65, y - 400
    else:
        # Give the second hull a longer approach to resolve both wallet increments.
        second.x, second.y = x - 580, y + 130
    t = loaded_transports_from_water(m, crane_relation=crane_relation, tank_relation=tank_relation)
    entry = next(script for script in t.scripts if script.name == 'Test - enter')
    t.areas['Crane approach off'] = t.areas['Crane approach apoc']
    if click:
        entry.do = [order for order in entry.do if order[1] == m.role('tank on').name]
        t.scripts[1].when = [('COUNTER', 'Frame', 0, 2400)]
        # Both starts fit in this view; the single-lane view clips the second hull.
        box = dict(x0=240, y0=90, x1=1020, y1=665, world=False)
        if single:
            box = dict(x0=365, y0=130, x1=445, y1=225, world=False)
        click_lanes(m, t, x - 200, y - 300, ('apoc',), box=box)
        t.bench[0][1]['seconds'] = 7
        t.bench[-1][1]['every'] = .25
        t.expect = [('State', 0, 'ever==', 1861), ('State', 0, 'ever==', 307),
                    ('Wallet', 0, 'ever==', 2100), ('Ally Wallet', 0, '==', 0)]
        if crane_relation == ENEMY:
            t.expect = [('State', 0, 'ever==', 1861), ('State', 0, 'ever==', 1865 if single else 1867),
                        ('Wallet', 22, '==', 750), ('Ally Wallet', 22, '==', 0)]
        return t
    entry.do = [(action, unit, target if unit == second.name else crane)
                for action, unit, crane in entry.do]
    t.expect = [('State', 0, 'ever==', 1870), ('State', 15, '==', 307),
                ('Wallet', 15, '==', 2100), ('Ally Wallet', 15, '==', 0)]
    return t


def ifv_purchase(m):
    """Measure one factory order's net debit with no income or recycling orders."""
    player, vehicle = m.player('p1'), 'AlliedAntiAirVehicleTech1'
    m.put('AlliedWarFactory', 'switch gun', name='IFV factory')
    m.put('AlliedPowerPlant', 'switch gun', 0, -240)
    m.spawns.add(vehicle)
    t = Test()
    t.counters = [('Frame', 'Frame'), ('Wallet', 'Wallet'), ('Order', 'Order')]
    t.scripts = [
        Script('Test - start', [], [('PLAYER_SET_MONEY', player, 2000)]),
        Script('Test - frame', [], [('INCREMENT_COUNTER', 1, 'Frame')], once=False),
        Script('Test - wallet', [], [('SET_PLAYER_MONEY_TO_COUNTER', player, 'Wallet')], once=False),
        Script('Test - buy IFV', [('COUNTER', 'Frame', 3, 60)],
               [('SET_COUNTER', 'Order', 1),
                ('NAMED_USE_COMMANDBUTTON_ABILITY', 'IFV factory', 'Command_Construct' + vehicle)]),
    ]
    counted('IFVs', 'IFVs', t, template=vehicle, player=player)
    t.expect = [('Wallet', 0, 'ever==', 2000), ('Wallet', 28, '==', 1100),
                ('Order', 28, '==', 1), ('IFVs', 28, '==', 1)]
    t.bench = [('bench_watch', dict(seconds=35, every=.5, sheet=False, lines=4))]
    return t


def parallel_lanes(m, lanes=(('on', -160), ('off', 160))):
    x, y = m.site('switch gun')
    for tag, offset in lanes:
        crane = m.find(m.role(f'crane {tag}').name)
        tank = m.find(m.role(f'tank {tag}').name)
        crane.x = tank.x = x + offset
        crane.y, tank.y = y, y + 200
        m.waypoints[m.mark(tag)] = (crane.x, crane.y)
    return x, y


def edit_crane_control(m, template, *edits, reposition=True):
    from engine.data.units import retail_xml

    if reposition:
        parallel_lanes(m)
    xml = retail_xml('SovietCrane')
    xml = xml.replace('id="SovietCrane"', f'id="{template}"', 1)
    for source, replacement in edits:
        assert xml.count(source) == 1
        xml = xml.replace(source, replacement)
    m.units.append(Unit(template, xml))
    crane = m.role('crane off')
    crane.template = m.find(crane.name).template = template


def edited_refund(m, *, percent=0, click=False, vehicle=None, cost=1000,
                  exclude=False, include=False, extra_exclusion=None, wallet=None, observe_units=False):
    """Compare the stock Crane with an edited refund rate and optional entry exclusion."""
    if percent is None:
        template, rate = 'CNVCraneDefaultRefund', ''
        m.ext_logs = ('units',) if click else ('units0to225',)
    else:
        template = f'CNVCraneRefund{percent}'.replace('.', 'p') if percent else 'CNVCraneZeroRefund'
        rate = f'CashBackPercent="{percent}%"'
    close = '</CanAlwaysEnterObjectFilter>'
    inclusion = f'<IncludeThing>{vehicle}</IncludeThing>' if include else ''
    exclusion = f'<ExcludeThing>{vehicle}</ExcludeThing>' if exclude else ''
    if extra_exclusion:
        exclusion += f'<ExcludeThing>{extra_exclusion}</ExcludeThing>'
    filter_edits = ((close, inclusion + exclusion + close),) if inclusion or exclusion else ()
    edit_crane_control(m, template, ('CashBackPercent="75%"', rate), *filter_edits)
    if wallet is None:
        wallet = 750 + int((cost * (percent or 0) + 50) // 100)
    if observe_units:
        m.ext_logs = ('units',) if click else ('units0to225',)
    if click:
        m.ext = True
        t = clicked(m, cross_vehicle=vehicle)
        t.expect += [('Frame', 0, 'ever==', 900), ('Alive', 0, 'ever==', 0),
                     ('Approach', 0, 'ever==', 3), ('Wallet', 0, '<=', wallet)]
        if percent:
            t.expect.append(('Wallet', 0, 'ever==', wallet))
        return t
    if vehicle:
        tank = m.role('tank off')
        tank.template = m.find(tank.name).template = vehicle
    rejected = exclude and not include
    if rejected:
        wallet = 750
    t = check(m)
    t.expect = [('Frame', 0, 'ever==', 225), ('Alive', 15, '==', int(rejected)),
                ('Approach', 15, '==', 1 if rejected else 3), ('Wallet', 15, '==', wallet)]
    return t


def infantry_inclusion(m, *, click=False, conscript=False, include=True, exclude=False, allied=False, one_way=False,
                       crane_relation=FRIEND, tank_relation=NEUTRAL):
    """Compare identical infantry at stock and cloned Cranes, with a Hammer control."""
    infantry, crane = (('SovietAntiInfantryInfantry', 'CNVCraneIncludeConscript') if conscript
                       else ('AlliedAntiInfantryInfantry', 'CNVCraneIncludePeacekeeper'))
    close = '</CanAlwaysEnterObjectFilter>'
    entries = f'<IncludeThing>{infantry}</IncludeThing>' if include else ''
    if exclude:
        entries = f'<ExcludeThing>{infantry}</ExcludeThing>' + entries
    edit_crane_control(m, crane, (close, entries + close), reposition=False)
    for tag in ('on', 'off'):
        tank = m.role(f'tank {tag}')
        tank.template = m.find(tank.name).template = infantry
    site = 'switch gun'
    m.put('SovietCrane', site, name='Crane control', role='crane apoc')
    m.put('SovietAntiVehicleVehicleTech1', site, name='Hammer control', role='tank apoc')
    m.waypoint('apoc', 'Crane pad control', site)
    x, y = parallel_lanes(m, (('on', -320), ('off', 0), ('apoc', 320)))
    m.ext_logs = ('units',) if click else ('units0to225',)
    t = check(m, allied=allied, one_way=one_way, apocalypse=True, click=click, allied_lane='off',
              crane_relation=crane_relation, tank_relation=tank_relation)
    if click:
        click_lanes(m, t, x, y, ('on', 'off', 'apoc'))
        t.expect = [('State' if allied else 'Alive', 0, 'ever==', 70 if allied else 7),
                    ('Wallet', 0, 'ever>=', 750)]
        return t
    state = ('State', 0, 'ever==', 70) if allied else ('Alive', 0, 'ever==', 7)
    t.expect = [('Frame', 0, 'ever==', 225), state, ('Wallet', 15, '>=', 750)]
    return t


def negative_refund_rate(m, *, click=False, empty_wallet=False):
    """Compare the stock Crane with a -25% Crane at a controlled starting balance."""
    end_frame = 900 if click else 225
    m.ext_logs = ('units',) if click else ('units0to225',)
    edit_crane_control(m, 'CNVCraneNegRefund', ('CashBackPercent="75%"', 'CashBackPercent="-25%"'))
    t = clicked(m) if click else check(m)
    if empty_wallet:
        entry = t.scripts[-1]
        stock_order = entry.do.pop(0)
        t.scripts.append(Script('Test - enter stock Crane', [('COUNTER', 'Frame', 2, 120)], [stock_order]))
    else:
        t.scripts[0].do[1] = ('PLAYER_SET_MONEY', m.player('p1'), 1000)
    sample = 0 if click else 15
    compare = 'ever==' if click else '=='
    t.expect = [('Frame', 0, 'ever==', end_frame), ('Alive', sample, compare, 0),
                ('Approach', sample, compare, 3), ('Wallet', sample, compare, 750 if empty_wallet else 1750)]
    return t


def authored_vehicle_refund(m, *, click=False, v4=False, clone=False, exclude=False, include=False,
                            exclude_parent=False, stock_click_vehicle=False, percent=75,
                            hammer_cost=1200):
    """Check authored cost and V4 filter lists at a cloned Crane."""
    m.ext_logs = ('units' if click else 'units0to225',)
    parent, template, cost, refund = (
        ('SovietAntiStructureVehicle', 'CNVRefundV4', 1400, 1950) if v4 else
        ('SovietAntiVehicleVehicleTech1', 'CNVRefundHammer', hammer_cost, 750 + (hammer_cost * 3 + 2) // 4))
    m.units.append(Unit(template, f'''<AssetDeclaration xmlns="uri:ea.com:eala:asset"
                      xmlns:xai="uri:ea.com:eala:asset:instance">
        <Includes><Include type="instance" source="DATA:Soviet/Units/{parent}.xml"/></Includes>
        <GameObject id="{template}" inheritFrom="{parent}" EditorName="{template}">
            <ObjectResourceInfo xai:joinAction="Replace">
                <BuildCost Account="0" Amount="{cost}"/>
            </ObjectResourceInfo>
        </GameObject>
    </AssetDeclaration>'''))
    crane = m.role('crane off')
    crane.template = m.find(crane.name).template = 'SovietCrane'
    if exclude:
        close = '</CanAlwaysEnterObjectFilter>'
        crane_template = 'CNVCraneCloneV4' if clone else 'CNVCraneExcludeV4'
        excluded = parent if exclude_parent else template
        included = (parent if stock_click_vehicle else template) if include is True else include
        entries = f'<ExcludeThing>{excluded}</ExcludeThing>'
        if included:
            entries += f'<IncludeThing>{included}</IncludeThing>'
        edit_crane_control(m, crane_template, (close, entries + close), reposition=False)
    elif clone:
        rate_edits = () if percent == 75 else (('CashBackPercent="75%"', f'CashBackPercent="{percent}%"'),)
        edit_crane_control(m, 'CNVCraneCloneV4', *rate_edits, reposition=False)
    tank = m.role('tank on')
    tank.template = m.find(tank.name).template = template if not click and (exclude or clone) else parent
    if click:
        t = clicked(m, cross_vehicle=parent if stock_click_vehicle else template)
        t.expect[1] = ('Wallet', 0, 'ever==', 900 if v4 else 750)
        if exclude:
            t.scripts.append(Script('Test - selected at edited Crane',
                                    [('NAMED_SELECTED', m.role('tank off').name)],
                                    [('INCREMENT_COUNTER', 4, 'Approach')]))
            t.expect += [('Frame', 0, 'ever==', 900), ('Approach', 0, 'ever==', 5)]
            if (stock_click_vehicle and included != parent) or (not include and not exclude_parent):
                t.expect += [('Alive', 0, '>=', 2), ('Approach', 0, '<=', 5), ('Wallet', 0, '<=', 900)]
                return t
        if stock_click_vehicle:
            refund = 1800
        elif percent != 75:
            refund += cost * percent // 100 - cost * 3 // 4
        t.expect += [('Alive', 0, 'ever==', 0), ('Approach', 0, 'ever==', 7 if exclude else 3),
                     ('Wallet', 0, 'ever==', refund), ('Wallet', 0, '<=', refund)]
        return t
    tank = m.role('tank off')
    tank.template = m.find(tank.name).template = template
    t = check(m)
    if clone or include or exclude_parent:
        refund = cost * 3 // 4 + cost * percent // 100
    exact_exclusion = exclude and not (include or exclude_parent)
    alive, approach, wallet = (2, 1, cost * 3 // 4) if exact_exclusion else (0, 3, refund)
    t.expect[1:] = [('Alive', 15, '==', alive), ('Approach', 15, '==', approach), ('Wallet', 15, '==', wallet)]
    return t


def named_stock_v4_exclusion(m, *, included=None):
    """Compare named stock V4 recycling with an exclusion and optional inclusion."""
    m.ext_logs = ('units0to225',)
    template = 'SovietAntiStructureVehicle'
    close = '</CanAlwaysEnterObjectFilter>'
    entries = f'<ExcludeThing>{template}</ExcludeThing>'
    if included:
        entries += f'<IncludeThing>{included}</IncludeThing>'
    edit_crane_control(m, 'CNVCraneExcludeV4', (close, entries + close), reposition=False)
    for lane in ('on', 'off'):
        tank = m.role(f'tank {lane}')
        tank.template = m.find(tank.name).template = template
    t = check(m)
    alive, approach, wallet = (0, 3, 1800) if included == template else (2, 1, 900)
    t.expect[1:] = [('Alive', 15, '==', alive), ('Approach', 15, '==', approach), ('Wallet', 15, '==', wallet)]
    return t


def promote_second_hammer(m, t):
    tank = m.role('tank off').name
    t.counters[2] = ('Heroic', 'Heroic')
    t.scripts.extend([
        Script('Test - promote Hammer', [('COUNTER', 'Frame', 2, 30)],
               [('UNIT_GIVE_EXPERIENCE_POINTS', tank, 9000)]),
        Script('Test - confirm Heroic', [('UNIT_HAS_UPGRADE', tank, 'Upgrade_Veterancy_HEROIC')],
               [('SET_COUNTER', 'Heroic', 1)]),
    ])


def heroic_hammer_refund(m):
    """Reclaim two stock Hammers in sequence, with only the second promoted."""
    m.ext_logs = ('units0to225',)
    crane = m.role('crane off')
    crane.template = m.find(crane.name).template = 'SovietCrane'
    t = check(m)
    second_order = t.scripts[-1].do.pop()
    promote_second_hammer(m, t)
    t.scripts.append(Script('Test - enter Heroic Hammer', [('COUNTER', 'Frame', 2, 120)], [second_order]))
    t.expect += [('Heroic', 15, '==', 1), ('Alive', 15, '==', 0), ('Wallet', 15, '==', 1500)]
    return t


def clicked_heroic_hammer_refund(m):
    """Right-click two stock Cranes in sequence, with only the second Hammer promoted."""
    m.ext_logs = ('units',)
    crane = m.role('crane off')
    crane.template = m.find(crane.name).template = 'SovietCrane'
    t = clicked(m)
    promote_second_hammer(m, t)
    t.bench[0][1].update(seconds=4)
    t.expect += [('Heroic', 0, 'ever==', 1), ('Alive', 0, 'ever==', 0),
                 ('Wallet', 0, 'ever==', 1500), ('Wallet', 0, '<=', 1500)]
    return t


def time_named_above_full_refund(m):
    """Latch both wallet thresholds in the E674 named-entry layout and log each vehicle."""
    m.ext_logs = ('units0to225',)
    t = edited_refund(m, percent=125, vehicle='AlliedAntiVehicleVehicleTech1', cost=950)
    t.counters = [(key, key) for key in ('Frame', 'Alive', 'First refund', 'Full refund')]
    t.expect = t.expect[:2]
    for label, amount in (('First refund', 1188), ('Full refund', 1938)):
        t.scripts.append(Script(f'Test - latch {label}', [('COUNTER', 'Wallet', 2, amount)],
                                [('SET_COUNTER_TO_COUNTER', label, 'Frame')]))
        t.expect.append((label, 15, '>', 45))
    return t


def click_sudden_transport_refund(m, *, passengers=0, percent=25, exclude=False, include=False):
    """Right-click each Crane with its own vehicle, optionally loading the Transport."""
    t = edited_refund(m, percent=percent, click=True, vehicle='JapanLightTransportVehicle', cost=500,
                      exclude=exclude, include=include)
    m.ext_logs = ('units0to2000',)
    loaded_alive = 3
    if passengers:
        add_passengers(m, t, 70, 200, lanes=(('off', 100),))
        t.expect.remove(('Alive', 0, 'ever==', 2))
        if passengers == 2:
            add_passengers(m, t, 90, 200, lanes=(('off', 400),), suffix=' second')
        loaded_alive = 1503 if passengers == 2 else 303
        t.expect += [('Alive', 0, 'ever==', loaded_alive), ('Alive', 0, 'ever==', loaded_alive - 1)]
    if exclude:
        t.scripts.append(Script('Test - selected at edited Crane', [('NAMED_SELECTED', m.role('tank off').name)],
                                [('INCREMENT_COUNTER', 4, 'Approach')]))
    if exclude and not include:
        t.expect = [('Frame', 0, 'ever==', 900), ('Alive', 0, 'ever==', loaded_alive),
                    ('Alive', 0, 'ever==', loaded_alive - 1), ('Alive', 0, '>=', loaded_alive - 1),
                    ('Approach', 0, 'ever==', 5), ('Approach', 0, '<=', 5),
                    ('Wallet', 0, 'ever==', 750), ('Wallet', 0, '<=', 750)]
    elif exclude:
        # Both lanes approach (3), with the transport selection latched (4).
        t.expect.remove(('Approach', 0, 'ever==', 3))
        t.expect.append(('Approach', 0, 'ever==', 3 | 4))
    return t


def loaded_sudden_transport_refund(m, *, percent=25, damaged=False, two_passengers=False,
                                   exclude=False, include=False, exclude_passengers=False):
    """Send a loaded Transport to an edited Crane on the dry named-entry layout."""
    m.ext_logs = ('units0to225',)
    t = edited_refund(m, percent=percent, vehicle='JapanLightTransportVehicle', cost=500,
                      exclude=exclude, include=include,
                      extra_exclusion='AlliedAntiInfantryInfantry' if exclude_passengers else None)
    add_passengers(m, t, 70, 200, lanes=(('off', 100),))
    if two_passengers:
        add_passengers(m, t, 90, 200, lanes=(('off', 400),), suffix=' second')
    loaded_alive = 1503 if two_passengers else 303
    t.expect.append(('Alive', 0, 'ever==', loaded_alive))
    rejected = exclude and not include
    if rejected:
        t.expect.remove(('Alive', 15, '==', 1))
        t.expect.append(('Alive', 15, '==', loaded_alive - 1))
    elif percent:
        t.expect.append(('Wallet', 0, 'ever==', (500 * percent + 50) // 100))
    if damaged:
        tank = m.role('tank off').name
        t.counters[2] = ('Health', 'Health')
        t.scripts.extend([
            Script('Test - damage Transport', [('COUNTER', 'Frame', 2, 30)],
                   [('NAMED_DAMAGE', tank, 200)]),
            Script('Test - sample Transport health', [('COUNTER', 'Frame', 2, 44)],
                   [('SET_UNIT_HEALTH_PERCENTAGE_TO_COUNTER', tank, 'Health')]),
        ])
        t.expect.remove(('Approach', 15, '==', 1 if rejected else 3))
        t.expect += [('Health', 15, '>', 0), ('Health', 15, '<', 100)]
    return t


def stopped_sudden_transport_refund(m):
    """Isolate a stop one update after named entry, without ordering passengers out."""
    t = loaded_sudden_transport_refund(m, percent=100, damaged=True, two_passengers=True)
    tank = m.role('tank off').name
    t.scripts.append(Script('Test - stop Transport after entry order',
                            [('COUNTER', 'Frame', 2, 46)], [('NAMED_STOP', tank)]))
    t.expect.remove(('Alive', 15, '==', 0))
    t.expect.remove(('Wallet', 15, '==', 1250))
    t.expect.remove(('Wallet', 0, 'ever==', 500))
    t.expect += [('Alive', 15, '==', 1502), ('Wallet', 15, '==', 750)]
    return t


def unloaded_sudden_transport_refund(m, *, order=None):
    """Vary when the named entry and evacuation orders are issued."""
    t = loaded_sudden_transport_refund(m, percent=100, damaged=True, two_passengers=True)
    tank = m.role('tank off').name
    entry = ('NAMED_GARRISON_SPECIFIC_BUILDING', tank, m.role('crane off').name)
    orders = next(script.do for script in t.scripts if entry in script.do)
    unload = ('NAMED_USE_COMMANDBUTTON_ABILITY', tank, 'Command_DisguisedEvacuate')
    if order == 'delayed_unload':
        t.scripts.append(Script('Test - evacuate Transport after entry order',
                                [('COUNTER', 'Frame', 2, 46)], [unload]))
    elif order:
        orders.insert(orders.index(entry) + (order == 'entry_first'), unload)
    else:
        orders.remove(entry)
        orders.append(unload)
        # Alive = two vehicles (3) and both disembarked passengers (100 + 400).
        t.scripts.append(Script('Test - recycle empty Transport',
                                [('COUNTER', 'Frame', 3, 46), ('COUNTER', 'Alive', 2, 503)], [entry]))
    t.expect.remove(('Alive', 15, '==', 0))
    # The live HUD watch can start after evacuation; unit logs witness boarding.
    t.expect.remove(('Alive', 0, 'ever==', 1503))
    t.expect.remove(('Wallet', 0, 'ever==', 500))
    if order in ('entry_first', 'delayed_unload'):
        t.expect.remove(('Wallet', 15, '==', 1250))
        t.expect += [('Alive', 0, 'ever==', 503), ('Alive', 15, '==', 502), ('Wallet', 15, '==', 750)]
    else:
        t.expect += [('Alive', 0, 'ever==', 501), ('Alive', 15, '==', 500)]
    return t


def excluded_loaded_transport(m, *, click=False, include=False, ifv=False):
    """Test an excluded carrier, optionally with a matching explicit inclusion."""
    transport, refund = ('AlliedAntiAirVehicleTech1', 675) if ifv else ('JapanLightTransportVehicle', 375)
    close = '</CanAlwaysEnterObjectFilter>'
    inclusion = f'<IncludeThing>{transport}</IncludeThing>' if include else ''
    edit_crane_control(m, 'CNVCraneExcludeTransport',
                       (close, inclusion + f'<ExcludeThing>{transport}</ExcludeThing>' + close))
    tank = m.role('tank off')
    tank.template = m.find(tank.name).template = transport
    m.ext = True
    m.ext_logs = ('units0to2000' if click else 'units0to225',)
    t = clicked(m) if click else check(m)
    add_passengers(m, t, 70, 200, lanes=(('off', 100),))
    if click:
        t.scripts.append(Script('Test - selected at edited Crane',
                                [('NAMED_SELECTED', tank.name)],
                                [('INCREMENT_COUNTER', 4, 'Approach')]))
        alive, approach, wallet = (0, 7, 750 + refund) if include else (302, 5, 750)
        t.expect = [('Alive', 0, 'ever==', 303), ('Alive', 0, 'ever==', 302),
                    ('Alive', 0, '>=', alive), ('Approach', 0, 'ever==', 5),
                    ('Approach', 0, '<=', approach),
                    ('Wallet', 0, 'ever==', wallet), ('Wallet', 0, '<=', wallet)]
        if include:
            t.expect += [('Alive', 0, 'ever==', alive), ('Approach', 0, 'ever==', approach)]
        return t
    alive, approach, wallet = (0, 3, 750 + refund) if include else (302, 1, 750)
    t.expect = [('Alive', 0, 'ever==', 303), ('Alive', 15, '==', alive),
                ('Approach', 15, '==', approach), ('Wallet', 15, '==', wallet)]
    return t


def excluded_hammer(m, *, sickles=False, click=False, include=False):
    """Compare Hammer exclusion alone with both lists, or test unaffected Sickles."""
    close = '</CanAlwaysEnterObjectFilter>'
    hammer = 'SovietAntiVehicleVehicleTech1'
    inclusion = f'<IncludeThing>{hammer}</IncludeThing>' if include else ''
    edit_crane_control(m, 'CNVCraneExcludeHammer',
                       (close, inclusion + f'<ExcludeThing>{hammer}</ExcludeThing>' + close))
    if sickles:
        for tag in ('on', 'off'):
            tank = m.role(f'tank {tag}')
            tank.template = m.find(tank.name).template = 'SovietAntiInfantryVehicle'
    m.ext = True
    if click:
        t = clicked(m)
        t.scripts.append(Script('Test - selected at edited Crane',
                                [('NAMED_SELECTED', m.role('tank off').name)],
                                [('INCREMENT_COUNTER', 4, 'Approach')]))
        alive, approach, wallet = (0, 7, 1350) if sickles else (2, 5, 750)
        if include:
            alive, approach, wallet = 0, 7, 1500
        t.expect = [('Frame', 0, 'ever==', 900), ('Alive', 0, 'ever==', alive),
                    ('Alive', 0, '>=', alive), ('Approach', 0, 'ever==', approach),
                    ('Approach', 0, '<=', approach), ('Wallet', 0, 'ever==', wallet),
                    ('Wallet', 0, '<=', wallet)]
        return t
    t = check(m)
    alive, approach, wallet = (0, 3, 1350) if sickles else (2, 1, 750)
    if include:
        alive, approach, wallet = 0, 3, 1500
    t.expect = [('Frame', 0, 'ever==', 225), ('Alive', 15, '==', alive),
                ('Approach', 15, '==', approach), ('Wallet', 15, '==', wallet)]
    return t


def scout_inclusion(m, *, hammers=False, click=False, exclude=False):
    """Compare the stock Terror Drone inclusion with omission or explicit exclusion."""
    scout = 'SovietScoutVehicle'
    if exclude:
        close = '</CanAlwaysEnterObjectFilter>'
        edit_crane_control(m, 'CNVCraneExcludeScout', (close, f'<ExcludeThing>{scout}</ExcludeThing>' + close))
    else:
        edit_crane_control(m, 'CNVCraneNoScout', (f'<IncludeThing>{scout}</IncludeThing>', ''))
    if not hammers:
        for tag in ('on', 'off'):
            tank = m.role(f'tank {tag}')
            tank.template = m.find(tank.name).template = scout
    m.ext = True
    if click:
        t = clicked(m)
        alive, approach, wallet = (0, 3, 900) if exclude else (2, 1, 450)
        t.expect = [('Frame', 0, 'ever==', 900), ('Alive', 0, 'ever==', alive),
                    ('Alive', 0, '>=', alive), ('Approach', 0, 'ever==', approach),
                    ('Approach', 0, '<=', approach), ('Wallet', 0, 'ever==', wallet),
                    ('Wallet', 0, '<=', wallet)]
        return t
    t = check(m)
    alive, approach, wallet = (0, 3, 1500) if hammers else (2, 1, 450)
    if exclude:
        alive, approach, wallet = (0, 3, 900)
    t.expect = [('Frame', 0, 'ever==', 225), ('Alive', 15, '==', alive),
                ('Approach', 15, '==', approach), ('Wallet', 15, '==', wallet)]
    return t


def recycle_status_scene(m, state, protected_roles, click_tags, keep_module, status_frame, clear_frame=0,
                         confirm_delay=0):
    """Compare recycling with a status set on Hammers or Cranes."""
    x, y = parallel_lanes(m)
    crane = m.role('crane off')
    if keep_module:
        crane.template = m.find(crane.name).template = 'SovietCrane'
    t = check(m, click=bool(click_tags), scripted_lane=None if 'on' in click_tags else 'on')
    protected = [m.role(role).name for role in protected_roles]
    apply_status = [('UNIT_CHANGE_OBJECT_STATUS', name, state, 1) for name in protected]
    if status_frame:
        t.scripts.insert(-1, Script('Test - apply recycle status', [('COUNTER', 'Frame', 2, status_frame)],
                                    apply_status))
    else:
        t.scripts[0].do.extend(apply_status)
    t.scripts.insert(-1, Script('Test - latch recycle status' if status_frame else 'Test - protected before order',
        [('COUNTER', 'Frame', 2, status_frame or 45)] + [('UNIT_HAS_OBJECT_STATUS', name, state) for name in protected],
        [('INCREMENT_COUNTER', 4, 'Approach')]))
    if clear_frame:
        t.scripts.insert(-1, Script('Test - clear recycle status', [('COUNTER', 'Frame', 2, clear_frame)],
            [('UNIT_CHANGE_OBJECT_STATUS', name, state, 0) for name in protected]))
        t.scripts.insert(-1, Script('Test - latch cleared recycle status',
            [('COUNTER', 'Approach', 2, 4), ('COUNTER', 'Frame', 2, clear_frame + confirm_delay)]
            + [('UNIT_HAS_OBJECT_STATUS', name, state, 'NOT') for name in protected],
            [('INCREMENT_COUNTER', 32, 'Approach')]))
    # Approach bits 1 and 2 are the arrivals, bit 4 confirms the status, and bit 32 confirms its removal.
    alive, approach, wallet = (0, 7, 1500) if keep_module else (2, 5, 750)
    t.expect = [('Frame', 0, 'ever==', 225), ('Alive', 15, '==', alive),
                ('Approach', 15, '==', approach), ('Wallet', 15, '==', wallet)]
    if state in ('UNATTACKABLE', 'UNSELECTABLE'):
        m.ext_logs = ('units0to225',)
    if click_tags:
        m.ext_logs = ('units',)
        watch_selection = state == 'UNSELECTABLE'
        click_lanes(m, t, x, y, click_tags, selection_watch=watch_selection)
        if 'on' in click_tags:
            t.bench[0][1].update(seconds=12, until='c3==4')
        else:
            t.bench[0][1].update(seconds=12, until='c4==750')
        t.expect = [('Approach', 0, 'ever==', 5), ('Approach', 0, 'ever==', 7),
                    ('Alive', 0, 'ever==', 0), ('Wallet', 0, 'ever==', 1500)]
        if watch_selection:
            protect_crane = 'crane off' in protected_roles
            # Bits 8 and 16 latch selection of the on and off lane Hammers.
            for tag, bit in (('on', 8), ('off', 16)):
                t.scripts.append(Script(f'Test - selected tank {tag}',
                                        [('NAMED_SELECTED', m.role(f'tank {tag}').name)],
                                        [('INCREMENT_COUNTER', bit, 'Approach')]))
            t.bench[0][1].update(seconds=4, until='c3==4')
            t.expect = [('Approach', 0, 'ever==', 4), ('Approach', 0, 'ever==', 12),
                        ('Approach', 0, 'ever==', 13), ('Alive', 0, 'ever==', 2),
                        ('Wallet', 0, 'ever==', 750)]
            if protect_crane:
                t.expect.append(('Approach', 0, 'ever==', 29))
            if protect_crane and keep_module:
                t.expect.extend([('Approach', 0, 'ever==', 31),
                                 ('Alive', 0, 'ever==', 0), ('Wallet', 0, 'ever==', 1500)])
            else:
                t.expect.extend([('Approach', 0, '<=', 29 if protect_crane else 13), ('Alive', 0, '>=', 2),
                                 ('Wallet', 0, '<=', 750)])
            if clear_frame:
                t.bench[0][1].update(seconds=12, until='c3==36')
                # The delayed confirmation sets bit 32 before either selection.
                confirmed = 32 if confirm_delay else 0
                t.expect = [('Approach', 0, 'ever==', 4)]
                t.expect.extend(('Approach', 0, 'ever==', value + confirmed) for value in (12, 13, 29))
                if confirm_delay:
                    t.expect.append(('Approach', 0, 'ever==', 36))
                if keep_module:
                    t.expect.extend([('Approach', 0, 'ever==', 31 + confirmed), ('Alive', 0, 'ever==', 0),
                                     ('Wallet', 0, 'ever==', 1500)])
                else:
                    t.expect.extend([('Alive', 0, '>=', 2), ('Wallet', 0, '<=', 750)])
    return t


def damaged_crane_recycle(m, *, click=False):
    """Compare an intact Crane with a damaged Crane entered by script or right-click."""
    x, y = parallel_lanes(m)
    crane = m.role('crane off')
    crane.template = m.find(crane.name).template = 'SovietCrane'
    t = check(m, click=click, scripted_lane='on')
    order = t.scripts[-1]
    t.scripts.insert(-1, Script('Test - damage Crane', [('COUNTER', 'Frame', 2, 20)], [
        ('NAMED_DAMAGE', crane.name, 1350),
    ]))
    t.scripts.insert(-1, Script('Test - read Crane health at order', order.when, [
        ('SET_UNIT_HEALTH_PERCENTAGE_TO_COUNTER', crane.name, 'Crane Health'),
    ]))
    t.scripts.insert(-1, Script('Test - confirm damaged Crane at order',
        order.when + [('COUNTER', 'Crane Health', 2, 10)],
        [('INCREMENT_COUNTER', 4, 'Approach')]))
    t.expect = [('Frame', 0, 'ever==', 225), ('Alive', 15, '==', 0),
                ('Approach', 15, '==', 7), ('Wallet', 15, '==', 1500)]
    if click:
        m.ext = True
        click_lanes(m, t, x, y, ('off',))
        t.bench[0][1].update(seconds=12, until='c4==750')
        t.expect = [('Approach', 0, 'ever==', 5), ('Approach', 0, 'ever==', 7),
                    ('Alive', 0, 'ever==', 0), ('Wallet', 0, 'ever==', 1500)]
    return t


def low_power_recycle(m, *, during_approach=False, click=False):
    """Cut the only supply before a named order or right-click, or on approach."""
    x, y = parallel_lanes(m)
    crane = m.role('crane off')
    crane.template = m.find(crane.name).template = 'SovietCrane'
    m.put('SovietPowerPlant', 'power 1', name='Crane supply')
    t = check(m, click=click, scripted_lane='on')
    player = m.player('p1')
    first_order, *late_orders = t.scripts.pop().do
    t.scripts.append(Script('Test - powered order',
        [('COUNTER', 'Frame', 2, 45), ('PLAYER_HAS_POWER', player)],
        [first_order, ('INCREMENT_COUNTER', 4, 'Approach')]))
    cut = [('COUNTER', 'Frame', 2, 110)]
    second_order = [('COUNTER', 'Frame', 2, 135)]
    low_power = [('PLAYER_HAS_NO_POWER', player)]
    observe = [('INCREMENT_COUNTER', 8, 'Approach')]
    if during_approach:
        tank = m.role('tank off').name
        t.scripts.append(Script('Test - second powered order', second_order + [('PLAYER_HAS_POWER', player)],
                                [*late_orders, ('INCREMENT_COUNTER', 16, 'Approach')]))
        # Bits 1 and 2 are arrivals, 4 and 16 are powered orders, 8 observes low power.
        cut = [('COUNTER', 'Approach', 2, 23), ('NAMED_NOT_DESTROYED', tank)]
        low_power = cut + low_power
    else:
        low_power = second_order + low_power
        observe[:0] = late_orders
    t.scripts.extend([
        Script('Test - cut power', cut, [('NAMED_DELETE', 'Crane supply')]),
        Script('Test - observe low power', low_power, observe),
    ])
    t.expect = [('Frame', 0, 'ever==', 225), ('Alive', 15, '==', 0),
                ('Approach', 15, '==', 31 if during_approach else 15), ('Wallet', 15, '==', 1500)]
    if click:
        m.ext = True
        click_lanes(m, t, x, y, ('off',))
        t.bench[0][1].update(seconds=12, until='c3==13')
        # The player input runs after the low-power watch, without a fixed frame.
        t.expect = [('Approach', 0, 'ever==', 13), ('Approach', 0, 'ever==', 15),
                    ('Alive', 0, 'ever==', 0), ('Wallet', 0, 'ever==', 1500)]
    return t


def concurrent_hammer_recycle(m, *, second_order_delay=0, allied_lane=None, crane_side=None,
                              foreign_relation=FRIEND):
    """Send two Hammers from symmetric starts to the same retail Crane."""
    m.ext = True
    parallel_lanes(m)
    x, y = m.point('on')
    for tag, offset in (('on', -60), ('off', 60)):
        tank = m.find(m.role(f'tank {tag}').name)
        tank.x, tank.y = x + offset, y + 55
    if crane_side:
        crane = m.role('crane on')
        crane.side = m.find(crane.name).side = crane_side
    t = check(m)
    entry = t.scripts[-1]
    entry.do[1] = ('NAMED_GARRISON_SPECIFIC_BUILDING', m.role('tank off').name, m.role('crane on').name)
    if second_order_delay:
        t.scripts.append(Script('Test - enter second Hammer',
                                [('COUNTER', 'Frame', 2, 45 + second_order_delay)],
                                [entry.do.pop(1)]))
    if allied_lane:
        player, ally = m.player('p1'), m.player('s2')
        tank = m.role(f'tank {allied_lane}')
        tank.side = m.find(tank.name).side = 's2'
        t.scripts[0].do.extend([
            ('PLAYER_SET_MONEY', ally, 0),
            ('PLAYER_RELATES_PLAYER', player, ally, FRIEND if crane_side else foreign_relation),
            ('PLAYER_RELATES_PLAYER', ally, player, foreign_relation if crane_side else FRIEND),
        ])
        t.scripts.append(Script('Test - ally wallet', [],
                                [('SET_PLAYER_MONEY_TO_COUNTER', ally, 'Ally Wallet')], once=False))
        t.counters = [(key, key) for key in ('Frame', 'Alive', 'Wallet', 'Ally Wallet')]
        accepts_foreign = foreign_relation == FRIEND
        remaining = 0 if accepts_foreign else 1 if (allied_lane == 'on') != bool(crane_side) else 2
        t.expect = [('Frame', 0, 'ever==', 225), ('Alive', 15, '==', remaining),
                    ('Wallet', 15, '==', 750 if accepts_foreign or not crane_side else 0),
                    ('Ally Wallet', 15, '==', 750 if accepts_foreign or crane_side else 0)]
        return t
    t.counters = [(key, key) for key in ('Frame', 'Alive', 'First refund', 'Full refund')]
    for label, op, amount in (('First refund', 3, 1), ('Full refund', 2, 1500)):
        t.scripts.append(Script(f'Test - latch {label}', [('COUNTER', 'Wallet', op, amount)],
                                [('SET_COUNTER_TO_COUNTER', label, 'Frame')]))
    t.expect = [('Frame', 0, 'ever==', 225), ('Alive', 15, '==', 0),
                ('First refund', 15, '>', 45), ('Full refund', 15, '>', 45)]
    return t


def emp_hammer_recycle(m, *, during_approach=False, start_inside=False, inner_latch_radius=None):
    """Disable one Hammer before the order or on approach, then release it without reissue."""
    _, y = parallel_lanes(m)
    if start_inside:
        for tag in ('on', 'off'):
            m.find(m.role(f'tank {tag}').name).y = y + 85
    crane = m.role('crane off')
    crane.template = m.find(crane.name).template = 'SovietCrane'
    t = check(m)
    tank = m.role('tank off').name
    if start_inside:
        for tag in ('on', 'off'):
            t.areas[f'Crane approach {tag}'] = square(*m.point(tag), 100)
        m.ext = True
    if during_approach:
        t.areas['Destination inner area'] = square(*m.point('off'), inner_latch_radius or 100)
        t.scripts.extend([
            Script('Test - disable Hammer on approach', [
                ('COUNTER', 'Approach', 2, 3), ('NAMED_NOT_DESTROYED', tank),
            ], [('NAMED_SET_DISABLED', tank, 'EMP', 1), ('INCREMENT_COUNTER', 8, 'Approach')]),
            Script('Test - inner arrival', [('NAMED_INSIDE_AREA', tank, 'Destination inner area')],
                   [('INCREMENT_COUNTER', 16, 'Approach')]),
        ])
    else:
        t.scripts.insert(-1, Script('Test - disable Hammer', [('COUNTER', 'Frame', 2, 20)], [
            ('NAMED_SET_DISABLED', tank, 'EMP', 1),
        ]))
    t.scripts.append(Script('Test - release Hammer', [('COUNTER', 'Frame', 2, 135)], [
        ('NAMED_SET_DISABLED', tank, 'EMP', 0), ('INCREMENT_COUNTER', 4, 'Approach'),
    ]))
    final_approach = 31 if during_approach else 7
    t.expect = [('Frame', 0, 'ever==', 225), ('Wallet', 0, 'ever==', 750),
                ('Alive', 15, '==', 0), ('Approach', 15, '==', final_approach), ('Wallet', 15, '==', 1500)]
    if during_approach:
        t.expect += [('Approach', 0, 'ever==', 11), ('Approach', 0, 'ever==', 15)]
    if start_inside:
        t.counters = [(key, key) for key in ('Frame', 'Approach', 'First refund', 'Second refund')]
        for refund, amount in (('First refund', 750), ('Second refund', 1500)):
            t.scripts.append(Script(f'Test - latch {refund}', [('COUNTER', 'Wallet', 2, amount)],
                                    [('SET_COUNTER_TO_COUNTER', refund, 'Frame')]))
        t.expect = [('Frame', 0, 'ever==', 225), ('Approach', 0, 'ever==', 3),
                    ('Approach', 15, '==', 7)]
    if inner_latch_radius is not None:
        m.ext = True
        t.counters = [(key, key) for key in ('Frame', 'Approach', 'Inner arrival', 'Second refund')]
        t.scripts.extend([
            Script('Test - latch inner arrival', [('COUNTER', 'Approach', 2, 31)],
                   [('SET_COUNTER_TO_COUNTER', 'Inner arrival', 'Frame')]),
            Script('Test - latch second refund', [('COUNTER', 'Wallet', 2, 1500)],
                   [('SET_COUNTER_TO_COUNTER', 'Second refund', 'Frame')]),
        ])
        t.expect = [('Frame', 0, 'ever==', 225), ('Approach', 15, '==', 31),
                    ('Inner arrival', 15, '>', 135), ('Second refund', 15, '>', 135)]
    return t


def click_emp_hammer(m, *, during_approach=False, hold_emp=False, stop_at=None, disable_crane=False,
                     click_after_clear=False, click_again=False):
    """Right-click the Crane during or after EMP, or once in each window."""
    x, y = parallel_lanes(m)
    crane = m.role('crane off')
    crane.template = m.find(crane.name).template = 'SovietCrane'
    tank = m.role('tank off').name
    disabled = crane.name if disable_crane else tank
    m.ext = True
    t = check(m, click=True, scripted_lane='on')
    t.scripts[1].when = [('COUNTER', 'Frame', 0, 2400 if click_after_clear or click_again else 1200)]
    disable_when = [('COUNTER', 'Frame', 2, 20)]
    if during_approach:
        disable_when = [('NAMED_INSIDE_AREA', tank, 'Crane approach off'), ('NAMED_NOT_DESTROYED', tank)]
        t.areas['Destination inner area'] = square(*m.point('off'), 100)
        t.scripts.append(Script('Test - inner arrival', [
            ('NAMED_INSIDE_AREA', tank, 'Destination inner area'),
        ], [('INCREMENT_COUNTER', 32, 'Approach')]))
    t.scripts.extend([
        Script('Test - apply EMP', disable_when, [
            ('NAMED_SET_DISABLED', disabled, 'EMP', 1), ('INCREMENT_COUNTER', 4, 'Approach'),
        ]),
        Script('Test - select Hammer before clear', [
            ('COUNTER', 'Frame', 0, 825), ('NAMED_SELECTED', tank),
        ], [('INCREMENT_COUNTER', 8, 'Approach')]),
        Script('Test - clear EMP', [('COUNTER', 'Frame', 2, 1200 if hold_emp else 825)], [
            ('NAMED_SET_DISABLED', disabled, 'EMP', 0), ('INCREMENT_COUNTER', 16, 'Approach'),
        ]),
    ])
    if stop_at is not None:
        t.scripts.append(Script('Test - stop Hammer', [('COUNTER', 'Frame', 2, stop_at)], [
            ('NAMED_STOP', tank), ('INCREMENT_COUNTER', 64, 'Approach'),
        ]))
    click_lanes(m, t, x, y, ('off',))
    # Approach bits: control/test arrival 1/2, EMP set 4, selected 8, clear 16, inner arrival 32, stop 64.
    t.bench[0][1].update(seconds=8, until='c3==1' if during_approach else 'c3==5')
    t.bench[-1][1].update(seconds=20)
    if click_again:
        # The runner skips later conditional watches after the first condition is met.
        t.bench[0][1].pop('until')
        _, click, watch = t.bench[-3:]
        t.bench[-1:] = [(watch[0], dict(watch[1], seconds=60, until='c3>=29')), click, watch]
        t.expect = [('Approach', 0, 'ever==', 13), ('Approach', 0, 'ever==', 29),
                    ('Approach', 0, 'ever==', 31), ('Alive', 0, 'ever==', 0),
                    ('Wallet', 0, 'ever==', 1500)]
        return t
    if click_after_clear:
        t.bench[0][1].update(seconds=60, until='c3==21')
        # The wait and input tools advance game time; check the refund event instead of a fixed start time.
        t.expect = [('Approach', 0, 'ever==', 21), ('Approach', 0, 'ever==', 23),
                    ('Alive', 0, 'ever==', 0), ('Wallet', 0, 'ever==', 1500)]
        return t
    if disable_crane:
        t.expect = [('Approach', 0, 'ever==', 5), ('Approach', 0, 'ever==', 13),
                    ('Frame', 0, 'ever>=', 1000), ('Approach', 60, '==', 29),
                    ('Alive', 60, '==', 2), ('Wallet', 60, '==', 750)]
        return t
    if during_approach:
        final_approach = 15 if hold_emp else 63
        if stop_at is not None:
            final_approach += 64
        t.expect = [('Approach', 0, 'ever==', 15), ('Approach', 60, '==', final_approach),
                    ('Frame', 0, 'ever>=', 1000), ('Alive', 60, '==', 2 if hold_emp else 0),
                    ('Wallet', 60, '==', 750 if hold_emp else 1500)]
        return t
    t.expect = [('Approach', 0, 'ever==', 5), ('Approach', 0, 'ever==', 13),
                ('Approach', 0, 'ever==', 29), ('Approach', 60, '==', 31),
                ('Frame', 0, 'ever>=', 1000), ('Alive', 60, '==', 0), ('Wallet', 60, '==', 1500)]
    return t


def crane_turns_neutral(m):
    """Withdraw the Crane's friendship once the ordered Apocalypse reaches its approach area."""
    t = check(m, allied=True, one_way=True, apocalypse=True)
    tank = m.role('tank apoc').name
    t.scripts.append(Script('Test - withdraw friendship', [
        ('NAMED_NOT_DESTROYED', tank), ('NAMED_INSIDE_AREA', tank, 'Crane approach apoc'),
    ], [
        ('PLAYER_RELATES_PLAYER', m.player('s2'), m.player('p1'), NEUTRAL),
        ('INCREMENT_COUNTER', 8, 'Approach'),
    ]))
    # State contains living bits 2 + 4 and latched approach/switch bits 1 + 4 + 8.
    t.expect = [('Frame', 0, 'ever==', 225), ('State', 15, '==', 73),
                ('Wallet', 15, '==', 750), ('Ally Wallet', 15, '==', 0)]
    return t


def crane_interrupted(m, *, new_owner_relation=None, emp=False, release=False, reissue_at=None,
                      stop=False, destroy=False, early_release=False, emp_before_order=False,
                      start_inside=False, click=False):
    """Change the destination during approach, or disable it before the first recycle order."""
    x, y = parallel_lanes(m)
    if start_inside:
        for tag in ('on', 'off'):
            m.find(m.role(f'tank {tag}').name).y = y + 85
    role = m.role('crane off')
    role.template = m.find(role.name).template = 'SovietCrane'
    t = check(m, click=click, scripted_lane='on')
    tank = m.role('tank off').name
    t.areas['Destination inner area'] = square(*m.point('off'), 100)
    approaching = [('COUNTER', 'Approach', 2, 3),
                   ('NAMED_NOT_DESTROYED', tank) if click else ('COUNTER', 'Alive', 2, 3)]
    interrupt_when = [('COUNTER', 'Frame', 2, 20)] if emp_before_order else approaching
    change = ('NAMED_KILL' if destroy else 'NAMED_DELETE', role.name)
    changed = ('NAMED_DESTROYED', role.name)
    if stop:
        change = ('NAMED_STOP', tank)
        changed = ('COUNTER', 'Interrupted', 2, 1)
    if emp:
        change = ('NAMED_SET_DISABLED', role.name, 'EMP', 1)
        changed = ('COUNTER', 'Interrupted', 2, 1)
    if new_owner_relation is not None:
        player, other = m.player('p1'), m.player('s2')
        t.scripts[0].do.extend([
            ('PLAYER_RELATES_PLAYER', player, other, NEUTRAL),
            ('PLAYER_RELATES_PLAYER', other, player, new_owner_relation),
        ])
        change = ('NAMED_TRANSFER_OWNERSHIP_PLAYER', role.name, other)
        changed = ('NAMED_OWNED_BY_PLAYER', other, role.name)
    t.scripts.extend([
        Script('Test - change destination', interrupt_when,
               [change, ('SET_COUNTER', 'Interrupted', 1)] if emp or stop else [change]),
        Script('Test - destination changed', [changed], [('INCREMENT_COUNTER', 4, 'Approach')]),
        Script('Test - tank advances after change',
               [changed, ('NAMED_INSIDE_AREA', tank, 'Destination inner area')],
               [('INCREMENT_COUNTER', 8, 'Approach')]),
    ])
    release_at = 135
    if release:
        release_when = [('COUNTER', 'Frame', 2, release_at)]
        if early_release:
            outside_inner = ('COUNTER', 'Approach', 2, 7)
            t.scripts.append(Script('Test - time EMP before inner arrival', [outside_inner],
                                    [('INCREMENT_COUNTER', 1, 'EMP ticks')], once=False))
            release_when = [outside_inner, ('COUNTER', 'EMP ticks', 2, 4)]
        t.scripts.append(Script('Test - clear EMP', release_when, [
            ('NAMED_SET_DISABLED', role.name, 'EMP', 0), ('INCREMENT_COUNTER', 16, 'Approach'),
        ]))
    alive, refund = (0, 1500) if new_owner_relation == FRIEND else (2, 750)
    approach = 21 if emp_before_order else 7 if stop else 31 if release else 15
    if start_inside:
        approach |= 10  # Both approach areas already contain the test Hammer.
    if reissue_at is not None:
        t.scripts.append(Script('Test - reissue recycle', [('COUNTER', 'Frame', 2, reissue_at)], [
            ('NAMED_GARRISON_SPECIFIC_BUILDING', tank, role.name), ('INCREMENT_COUNTER', 32, 'Approach'),
        ]))
        approach += 32
        if release and reissue_at > release_at:
            alive, refund = 0, 1500
            if emp_before_order:
                approach |= 10  # The reissued order reaches both approach areas.
    t.expect = [('Frame', 0, 'ever==', 225), ('Alive', 15, '==', alive),
                ('Approach', 15, '==', approach), ('Wallet', 15, '==', refund)]
    if click:
        m.ext = True
        click_lanes(m, t, x, y, ('off',))
        t.bench[-1][1].update(seconds=12)
        if stop:
            alive, approach, refund = 0, 15, 1500
        t.expect = [('Approach', 0, 'ever==', approach),
                    ('Alive', 0, 'ever==', alive), ('Wallet', 0, 'ever==', refund)]
    return t


def transfer_approaching_hammer(m, *, crane_relation=FRIEND, tank_relation=NEUTRAL,
                                befriend_after_refusal=False, reissue=False, reverse_friendship=False,
                                befriend_before_arrival=False, reissue_delay=0, click=False):
    """Transfer the test Hammer during a scripted or right-click recycle approach."""
    x, y = parallel_lanes(m)
    crane = m.role('crane off')
    crane.template = m.find(crane.name).template = 'SovietCrane'
    t = check(m, click=click, scripted_lane='on')
    player, other = m.player('p1'), m.player('s2')
    tank = m.role('tank off').name
    owned = ('NAMED_OWNED_BY_PLAYER', other, tank)
    t.counters[0] = ('New Wallet', 'New Wallet')
    t.scripts[0].do.extend([
        ('PLAYER_SET_MONEY', other, 0),
        ('PLAYER_RELATES_PLAYER', player, other, crane_relation),
        ('PLAYER_RELATES_PLAYER', other, player, tank_relation),
    ])
    t.areas['Destination inner area'] = square(*m.point('off'), 100)
    approaching = [('COUNTER', 'Approach', 2, 3),
                   ('NAMED_NOT_DESTROYED', tank) if click else ('COUNTER', 'Alive', 2, 3)]
    t.scripts.extend([
        Script('Test - new wallet', [], [('SET_PLAYER_MONEY_TO_COUNTER', other, 'New Wallet')], once=False),
        Script('Test - transfer Hammer', approaching,
               [('NAMED_TRANSFER_OWNERSHIP_PLAYER', tank, other)]),
        Script('Test - Hammer transferred', [owned], [('INCREMENT_COUNTER', 4, 'Approach')]),
        Script('Test - Hammer advances after transfer',
               [owned, ('NAMED_INSIDE_AREA', tank, 'Destination inner area')],
               [('INCREMENT_COUNTER', 8, 'Approach')]),
    ])
    approach = 15
    if befriend_before_arrival:
        still_approaching = ('COUNTER', 'Approach', 2, 7)
        t.scripts.extend([
            Script('Test - time neutral approach', [still_approaching],
                   [('INCREMENT_COUNTER', 1, 'Neutral approach')], once=False),
            Script('Test - befriend before arrival',
                   [still_approaching, ('COUNTER', 'Neutral approach', 2, 3), ('COUNTER', 'Alive', 2, 3)],
                   [('PLAYER_RELATES_PLAYER', player, other, FRIEND), ('INCREMENT_COUNTER', 16, 'Approach')]),
        ])
        approach += 16
    if befriend_after_refusal:
        # Leave time for the neutral approach to settle before granting friendship.
        sender, receiver = (other, player) if reverse_friendship else (player, other)
        t.scripts.append(Script('Test - befriend after approach', [
            ('COUNTER', 'Frame', 3, 135), ('COUNTER', 'Approach', 2, 15),
            ('COUNTER', 'Alive', 2, 2), ('COUNTER', 'Wallet', 2, 750),
            ('COUNTER', 'New Wallet', 2, 0),
        ], [('PLAYER_RELATES_PLAYER', sender, receiver, FRIEND), ('INCREMENT_COUNTER', 16, 'Approach')]))
        approach += 16
    if reissue:
        # 23 latches friendship (16) before entry into the inner area (8).
        ready = ([('COUNTER', 'Approach', 2, 23)] if befriend_before_arrival else
                 [('COUNTER', 'Frame', 3, 150), ('COUNTER', 'Approach', 2, 31)])
        if reissue_delay:
            t.scripts.append(Script('Test - time friendly approach', ready,
                                    [('INCREMENT_COUNTER', 1, 'Friendly approach')], once=False))
            # Counting starts on the same update that restores friendship.
            ready = [*ready, ('COUNTER', 'Friendly approach', 2, reissue_delay + 1)]
        t.scripts.append(Script('Test - reissue after friendship', [
            *ready,
            ('NAMED_NOT_DESTROYED', tank), ('COUNTER', 'New Wallet', 2, 0),
        ], [('NAMED_GARRISON_SPECIFIC_BUILDING', tank, crane.name), ('INCREMENT_COUNTER', 32, 'Approach')]))
        approach += 32
    # E448: before inner arrival a fresh order still leaves the transferred Hammer alive.
    recycled = crane_relation == FRIEND or (reissue and befriend_after_refusal and not reverse_friendship)
    alive, new_wallet = (0, 750) if recycled else (2, 0)
    t.expect = [('Alive', 15, '==', alive), ('Approach', 15, '==', approach),
                ('Wallet', 15, '==', 750), ('New Wallet', 15, '==', new_wallet)]
    if click:
        m.ext = True
        click_lanes(m, t, x, y, ('off',))
        t.bench[-1][1].update(seconds=12)
        t.expect = [(counter, 0, 'ever==', expected) for counter, _, _, expected in t.expect]
    return t


def redirected(m, *, click=False, recycle=False):
    """Redirect one Hammer after it reaches its retail Crane's approach area.

    Run the live click variant with RA3_BENCH_SPEED=1.1 to leave time for the second click.
    """
    x, y = parallel_lanes(m)
    role = m.role('crane off')
    role.template = m.find(role.name).template = 'SovietCrane'
    t = check(m, click=click)
    tank = m.role('tank off').name
    if recycle:
        t.areas['Alternate Crane approach'] = t.areas['Crane approach on']
        t.scripts.extend([
            Script('Test - redirect to other crane',
                   [('COUNTER', 'Approach', 2, 3), ('COUNTER', 'Alive', 2, 3)],
                   [('NAMED_GARRISON_SPECIFIC_BUILDING', tank, m.role('crane on').name)]),
            Script('Test - alternate crane reached', [('NAMED_INSIDE_AREA', tank, 'Alternate Crane approach')],
                   [('INCREMENT_COUNTER', 4, 'Approach')]),
        ])
        t.expect = [('Alive', 15, '==', 0), ('Approach', 15, '==', 7), ('Wallet', 15, '==', 1500)]
        return t
    retreat = 'Crane retreat'
    px, py = m.point('off')
    t.waypoints[retreat] = (px, py + 300)
    t.areas[retreat] = square(*t.waypoints[retreat], 40)
    if click:
        m.ext = True
        t.waypoints['Crane view'] = (x, y + 100)
        t.scripts[0].do.append(('MOVE_CAMERA_TO', 'Crane view', 0.5, 0.0, 1.0, 1.0))
        t.scripts.append(Script('Test - enter control', [('COUNTER', 'Frame', 2, 45)],
                                [('NAMED_GARRISON_SPECIFIC_BUILDING', m.role('tank on').name,
                                  m.role('crane on').name)]))
        watch = dict(every=.2, sheet=False, lines=4)
        # The pause menu round-trip can outlast the approach window.
        t.bench = [('bench_start', dict(hold=False)),
                   ('bench_view', dict(x=x, y=y + 100)),
                   ('bench_box', dict(x0=px - 38, y0=py + 162, x1=px + 38, y1=py + 238)),
                   ('bench_click', dict(x=px, y=py, right=True)),
                   ('bench_watch', dict(watch, seconds=4, until='c3==2|c3==3')),
                   ('bench_click', dict(x=px, y=py + 300, right=True)),
                   ('bench_watch', dict(watch, seconds=16, every=.5))]
    else:
        t.scripts.append(
            Script('Test - redirect', [('COUNTER', 'Approach', 2, 3), ('COUNTER', 'Alive', 2, 3)],
                   [('MOVE_NAMED_UNIT_TO', tank, retreat)]))
    t.scripts.append(Script('Test - retreat arrived', [('NAMED_INSIDE_AREA', tank, retreat)],
                            [('INCREMENT_COUNTER', 4, 'Approach')]))
    t.expect = [('Alive', 15, '==', 2), ('Approach', 15, '==', 7), ('Wallet', 15, '==', 750)]
    return t


def clicked(m, *, allied=False, one_way=False,
            crane_relation=FRIEND, tank_relation=NEUTRAL, cross_vehicle=None, cross_cost=1000,
            tags=('on', 'off'), crane_template='SovietCrane'):
    """Right-click each requested Crane with its lane's vehicle selected."""
    x, y = parallel_lanes(m)
    if allied:
        role = m.role('crane off')
        crane = m.find(role.name)
        role.template = crane.template = crane_template
        role.side = crane.side = 's2'
    if cross_vehicle:
        role = m.role('tank off')
        role.template = m.find(role.name).template = cross_vehicle
    t = check(m, allied=allied, one_way=one_way, click=True,
              crane_relation=crane_relation, tank_relation=tank_relation, cross_cost=cross_cost)
    click_lanes(m, t, x, y, tags)
    if allied:
        # The far tank moved before selection in the first run. Reset it after alliances settle.
        t.waypoints['Ally lane start'] = (x + 160, y + 200)
        t.scripts[0].do.extend(('UNIT_SET_STANCE', m.role(f'tank {tag}').name, 3)
                               for tag in ('on', 'off'))
        t.scripts.append(Script('Test - stage ally lane', [('COUNTER', 'Frame', 2, 45)],
                                [('MOVE_NAMED_UNIT_TO', m.role('tank off').name, 'Ally lane start')]))
    if not allied:
        t.expect = [('Alive', 0, 'ever==', 2), ('Wallet', 0, 'ever==', 750)]
    return t


def clicked_v4(m, *, crane_relation=FRIEND, tank_relation=NEUTRAL, module_off=False, exclude_v4=False,
               include_v4=False, named_at=None, tags=('on', 'off'), percent=None):
    """Probe one-way Crane relations with optional exact V4 filters and refund rate."""
    m.ext_logs = ('units',)
    t = clicked(m, allied=True, one_way=True,
                crane_relation=crane_relation, tank_relation=tank_relation,
                cross_vehicle='SovietAntiStructureVehicle', cross_cost=1200, tags=tags,
                crane_template='CNVCraneNoRecycle' if module_off else 'SovietCrane')
    if module_off:
        t.expect[-1] = ('Wallet', 87, '==', 750)
    if include_v4 or exclude_v4 or percent is not None:
        edits = []
        template = 'CNVCraneExcludeV4' if exclude_v4 else 'CNVCraneIncludeV4'
        close = '</CanAlwaysEnterObjectFilter>'
        v4 = 'SovietAntiStructureVehicle'
        inclusion = f'<IncludeThing>{v4}</IncludeThing>' if include_v4 else ''
        exclusion = f'<ExcludeThing>{v4}</ExcludeThing>' if exclude_v4 else ''
        if inclusion or exclusion:
            edits.append((close, inclusion + exclusion + close))
        if percent is not None:
            template = f'CNVCraneRefund{percent}' + ('ExcludeV4' if exclude_v4 else '')
            edits.append(('CashBackPercent="75%"', f'CashBackPercent="{percent}%"'))
        edit_crane_control(m, template, *edits, reposition=False)
    if exclude_v4 and not include_v4:
        t.expect[-1:] = [('State', 87, '==', 21), ('Wallet', 87, '==', 750)]
    elif percent is not None:
        if percent:
            t.expect[-1] = ('Wallet', 0, 'ever==', 750 + 1200 * percent // 100)
        else:
            t.expect[-1:] = [('State', 0, 'ever==', 3), ('Wallet', 0, '<=', 750)]
    if named_at is not None:
        t.scripts.append(Script('Test - named V4 entry', [('COUNTER', 'Frame', 2, named_at)],
                                [('NAMED_GARRISON_SPECIFIC_BUILDING',
                                  m.role('tank off').name, m.role('crane off').name)]))
        if 'off' not in tags:
            t.bench[-1][1].update(seconds=46)
    return t


def v4_crane_turns_neutral(m, *, restore_friendship=False, reissue=False, tank_relation=ENEMY):
    """Withdraw the foreign Crane's friendship as the named V4 reaches its approach area."""
    t = clicked_v4(m, tank_relation=tank_relation, named_at=1220, tags=('on',))
    tank = m.role('tank off').name
    t.scripts.append(Script('Test - withdraw friendship', [
        ('NAMED_NOT_DESTROYED', tank), ('NAMED_INSIDE_AREA', tank, 'Crane approach off'),
    ], [
        ('PLAYER_RELATES_PLAYER', m.player('s2'), m.player('p1'), NEUTRAL),
        ('INCREMENT_COUNTER', 4, 'Approach'),
    ]))
    if restore_friendship:
        t.scripts.append(Script('Test - restore friendship', [
            ('COUNTER', 'Frame', 2, 1254), ('COUNTER', 'Approach', 3, 3),
        ], [
            ('PLAYER_RELATES_PLAYER', m.player('s2'), m.player('p1'), FRIEND),
            ('INCREMENT_COUNTER', 8, 'Approach'),
        ]))
        t.expect[-1:] = [('State', 0, 'ever==', 35)]
    else:
        # State 27 combines the live V4, both approach bits, and the switch bit.
        t.expect[-1:] = [('State', 87, '==', 27), ('Wallet', 87, '==', 750)]
    if reissue:
        t.scripts.append(Script('Test - reissue named V4 entry', [
            ('COUNTER', 'Frame', 3, 1309), ('COUNTER', 'Approach', 2, 15),
        ], [
            ('NAMED_GARRISON_SPECIFIC_BUILDING', tank, m.role('crane off').name),
            ('INCREMENT_COUNTER', 16, 'Approach'),
        ]))
        t.expect[0] = ('Frame', 0, 'ever>=', 1400)
        t.expect[-1:] = [('State', 0, 'ever==', 31), ('Wallet', 0, 'ever==', 1650)]
    return t


def v4_crane_right_click_after_withdrawal(m, *, restore_friendship, tank_relation=ENEMY):
    """Right-click the Crane after the V4 stops, with or without restored friendship."""
    t = v4_crane_turns_neutral(m, restore_friendship=restore_friendship, tank_relation=tank_relation)
    x, y = m.point('off')
    watch, settings = t.bench[-1]
    t.bench[-1:] = [
        (watch, dict(settings, seconds=90, until='c1>=1311')),
        # The V4 stopped 61 units east of the Crane in the named-order control.
        ('bench_box', dict(x0=x + 23, y0=y - 38, x1=x + 99, y1=y + 38)),
        ('bench_click', dict(x=x, y=y, right=True)),
        (watch, dict(settings, seconds=8)),
    ]
    t.expect[0] = ('Frame', 0, 'ever>=', 1401)
    if restore_friendship:
        t.expect += [('State', 0, 'ever==', 15), ('Wallet', 0, 'ever==', 1650)]
    else:
        t.expect[-2:] = [('State', 0, 'ever==', 27), ('Wallet', 87, '==', 750)]
    return t


def allied_power_recycle(m, *, cut_sides=(), protected_roles=(), named_at=None, cut_at=110,
                         crane_template='SovietCrane'):
    """Observe power around an allied Crane's recycling order, with optional Iron Curtain."""
    m.put('SovietPowerPlant', 'power 1', name='Player supply')
    m.put('SovietPowerPlant', 'power 2', side='s2', name='Ally supply')
    t = clicked(m, allied=True, tags=('off',), crane_template=crane_template)
    if cut_sides:
        supplies = {'p1': 'Player supply', 's2': 'Ally supply'}
        t.scripts.append(Script('Test - cut supply', [('COUNTER', 'Frame', 2, cut_at)],
                                [('NAMED_DELETE', supplies[side]) for side in cut_sides]))
    sample = ('COUNTER', 'Frame', 2, 135)
    for tag, side, bit in (('player', 'p1', 4), ('ally', 's2', 8)):
        condition = 'PLAYER_HAS_NO_POWER' if side in cut_sides and cut_at < 135 else 'PLAYER_HAS_POWER'
        t.scripts.append(Script(f'Test - observe {tag} power', [sample, (condition, m.player(side))],
                                [('INCREMENT_COUNTER', bit, 'Approach')]))
    for script in t.scripts:
        if script.name.startswith('Test - approach '):
            script.when[0] = sample  # check for drift into either approach area after staging, before the click
    # State adds 10 times the survival mask to the pre-click power and approach bits.
    if protected_roles or named_at is not None or cut_at > 135:
        m.ext_logs = ('units',)
    protection = 0
    for index, protected_role in enumerate(protected_roles):
        bit = 16 << index
        protection += bit
        protected = m.role(protected_role).name
        status = 'UNDER_IRON_CURTAIN'
        t.scripts[0].do.append(('UNIT_CHANGE_OBJECT_STATUS', protected, status, 1))
        t.scripts.append(Script(f'Test - observe Iron Curtain on {protected_role}',
                                [sample, ('UNIT_HAS_OBJECT_STATUS', protected, status)],
                                [('INCREMENT_COUNTER', bit, 'Approach')]))
    if named_at is None:
        t.bench[0][1].update(seconds=16, until=f'c2=={42 + protection}')
        t.bench[-1][1].update(seconds=12)
    else:
        t.scripts.append(Script('Test - named allied entry', [
            ('COUNTER', 'Frame', 2, named_at), ('COUNTER', 'Approach', 2, 12 + protection),
        ], [('NAMED_GARRISON_SPECIFIC_BUILDING', m.role('tank off').name, m.role('crane off').name)]))
        watch, settings = t.bench[0]
        t.bench[:] = [(watch, dict(settings, seconds=49))]
    t.expect = [('State', 0, 'ever==', 42 + protection), ('State', 0, 'ever==', 22 + protection),
                ('Wallet', 0, 'ever==', 750), ('Ally Wallet', 0, '==', 0)]
    if crane_template == 'CNVCraneNoRecycle':
        t.expect = [('Frame', 0, 'ever>=', 700), ('State', 0, 'ever==', 42),
                    ('State', 47, '==', 42), ('Wallet', 0, '==', 0), ('Ally Wallet', 0, '==', 0)]
    if cut_at > 135:
        power_loss = 0
        for tag, side, bit in (('ally', 's2', 32), ('player', 'p1', 64)):
            if side in cut_sides:
                t.scripts.append(Script(f'Test - observe {tag} power after cut',
                                        [('COUNTER', 'Frame', 3, cut_at), ('PLAYER_HAS_NO_POWER', m.player(side))],
                                        [('INCREMENT_COUNTER', bit, 'Approach')]))
                power_loss += bit
        t.expect[1:2] = [('State', 0, 'ever==', 42 + power_loss + protection),
                         ('State', 0, 'ever==', 22 + power_loss + protection),
                         ('Frame', 0, 'ever>=', 740)]
    return t


def click_lanes(m, t, x, y, tags, *, box_radius=38, airborne_tag=None, box=None, selection_watch=False):
    t.waypoints['Crane view'] = (x, y + 100)
    t.scripts[0].do.append(('MOVE_CAMERA_TO', 'Crane view', 0.5, 0.0, 1.0, 1.0))
    watch = dict(every=.5, sheet=False, lines=4)
    t.bench = [('bench_watch', dict(watch, seconds=2)),
               ('bench_view', dict(x=x, y=y + 100, look=True))]
    for tag in tags:
        px, py = m.point(tag)
        tank = m.find(m.role(f'tank {tag}').name)
        selection = box or dict(x0=tank.x - box_radius, y0=tank.y - box_radius,
                                x1=tank.x + box_radius, y1=tank.y + box_radius, air=tag == airborne_tag)
        t.bench.append(('bench_box', selection))
        if selection_watch:
            t.bench.append(('bench_watch', dict(watch, seconds=1)))
        t.bench.extend([
            ('bench_click', dict(x=px, y=py, right=True)),
            ('bench_watch', dict(watch, seconds=6)),
        ])


# Fractional refund scenes: edited percentage, final wallet across both lanes, and right-click input.
FRACTIONAL_REFUND_SCENES = {
    'vh': (0.04, 751, False), 'vi': (75.04, 1501, False),
    'vj': (75.04, 1501, True), 'vk': (0.04, 751, True),
    'vl': (0.001, 751, True), 'vm': (0.001, 751, False),
    'vn': (0.0001, 751, False), 'vo': (0.0001, 751, True),
}

# Matched Crane scenes: vehicle, cost, click, relations, damage, health, order frame, change frame, target, delete.
SCENES = {
    'av': ('AlliedAntiStructureVehicle', 1400),
    'aw': ('JapanAntiStructureVehicle', 1800),
    'az': ('SovietMCV', 5000),
    'ba': ('AlliedMCV', 5000),
    'bb': ('JapanMCV', 5000),
    'tz': ('SovietAntiVehicleVehicleTech2', 2200),
    'ua': ('SovietAntiVehicleVehicleTech2', 2200, True),
    'ub': ('SovietAntiVehicleVehicleTech2', 2200, True, NEUTRAL, FRIEND),
    'uc': ('SovietAntiVehicleVehicleTech2', 2200, True, FRIEND, ENEMY),
    'ud': ('SovietAntiVehicleVehicleTech2', 2200, True, ENEMY, FRIEND),
    'ue': ('SovietAntiVehicleVehicleTech2', 2200, True, ENEMY, ENEMY),
    'uf': ('SovietAntiVehicleVehicleTech2', 2200, True, ENEMY, NEUTRAL),
    'ug': ('SovietAntiVehicleVehicleTech2', 2200, True, NEUTRAL, NEUTRAL),
    'uh': ('SovietAntiVehicleVehicleTech2', 2200, True, NEUTRAL, ENEMY),
    'ui': ('SovietAntiVehicleVehicleTech2', 2200, True, FRIEND, FRIEND),
    'uj': ('SovietAntiVehicleVehicleTech2', 2200, False, FRIEND, NEUTRAL, 275),
    'uk': ('SovietAntiVehicleVehicleTech2', 2200, False, ENEMY, FRIEND),
    'ul': ('SovietAntiVehicleVehicleTech2', 2200, False, FRIEND, ENEMY),
    'um': ('SovietAntiVehicleVehicleTech2', 2200, False, ENEMY, ENEMY),
    'un': ('SovietAntiVehicleVehicleTech2', 2200, False, NEUTRAL, ENEMY),
    'uo': ('SovietAntiVehicleVehicleTech2', 2200, False, NEUTRAL, FRIEND),
    'up': ('SovietAntiVehicleVehicleTech2', 2200, False, NEUTRAL, NEUTRAL),
    'uq': ('SovietAntiVehicleVehicleTech2', 2200, False, FRIEND, FRIEND),
    'ur': ('SovietAntiVehicleVehicleTech2', 2200, False, ENEMY, NEUTRAL),
    'us': ('SovietAntiVehicleVehicleTech2', 2200, True, FRIEND, NEUTRAL, 275),
    'ut': ('SovietAntiVehicleVehicleTech2', 2200, True, FRIEND, NEUTRAL, 550, 26),
    'uu': ('SovietAntiVehicleVehicleTech2', 2200, True, FRIEND, NEUTRAL, 725, 3),
    'uv': ('SovietAntiVehicleVehicleTech2', 2200, True, FRIEND, NEUTRAL, 725, 3, 563),
    'uw': ('SovietAntiVehicleVehicleTech2', 2200, True, FRIEND, NEUTRAL, 749, 1, 563),
    'ux': ('SovietAntiVehicleVehicleTech2', 2200, True, FRIEND, NEUTRAL, 750, 0, 563),
    'uy': ('SovietAntiVehicleVehicleTech2', 2200, True, FRIEND, NEUTRAL, 750, 100, 563, 590),
    'uz': ('SovietAntiVehicleVehicleTech2', 2200, True, FRIEND, NEUTRAL, 750, 100, 563, 620),
    'va': ('SovietAntiVehicleVehicleTech2', 2200, True, FRIEND, NEUTRAL, 750, 100, 563, 608),
    'vb': ('SovietAntiVehicleVehicleTech2', 2200, True, FRIEND, NEUTRAL, 750, 100, 563, 607),
    'vc': ('SovietAntiVehicleVehicleTech2', 2200, True, FRIEND, NEUTRAL, 550, 100, 563, 590),
    'vd': ('SovietAntiVehicleVehicleTech2', 2200, True, FRIEND, NEUTRAL, 550, 26, 563),
    've': ('SovietAntiVehicleVehicleTech2', 2200, True, FRIEND, NEUTRAL, 1350, 10, 563, 20, 'crane apoc'),
    'vf': ('SovietAntiVehicleVehicleTech2', 2200, True, FRIEND, NEUTRAL, 1500, 100, 563, 590, 'crane apoc'),
    'vg': ('SovietAntiVehicleVehicleTech2', 2200, True, FRIEND, NEUTRAL, 0, 100, 563, 590, 'crane apoc', True),
    'bq': ('AlliedAntiNavyShipTech1', 1800, False, FRIEND, NEUTRAL, 275),
}


def matched_vehicle_scene(m, vehicle, cost, right_click=False,
                          crane_relation=FRIEND, tank_relation=NEUTRAL, damage=0, health=63, named_frame=None,
                          damage_frame=20, damage_role='tank apoc', delete_target=False):
    if right_click:
        m.ext_logs = ('units0to2000',)
        t = click_matched_vehicles(m, vehicle, cost, crane_relation=crane_relation, tank_relation=tank_relation)
        if damage or delete_target:
            sample_damaged_vehicle(m, t, damage, damage_frame, damage_role, delete_target=delete_target)
            t.expect[2] = ('Order Health', 0, 'ever==', health)
        if named_frame is not None:
            tank, crane = (m.role(f'{role} apoc').name for role in ('tank', 'crane'))
            t.scripts.append(Script('Test - named entry on stock lane', [('COUNTER', 'Frame', 2, named_frame)],
                                    [('NAMED_GARRISON_SPECIFIC_BUILDING', tank, crane)]))
            # The stock lane uses a script; keep the player inputs for the control lane.
            del t.bench[2:5]
            if health == 0:
                t.expect[0] = ('Frame', 0, 'ever>=', named_frame)
                t.expect[3:] = [('State', 0, 'ever==', 30),
                                ('State', 42, '==', 21), ('Wallet', 42, '==', 750)]
            elif damage_frame > named_frame:
                t.expect[0] = ('Frame', 0, 'ever>=', damage_frame)
                del t.expect[3:]
        return t
    if damage:
        m.ext_logs = ('units0to225',)
        t = matched_vehicles(m, vehicle, cost)
        sample_damaged_vehicle(m, t, damage)
        t.expect[-1] = ('Order Health', 15, '<', 100)
        t.bench[0][1]['seconds'] = 25
        return t
    if (crane_relation, tank_relation) != (FRIEND, NEUTRAL):
        m.ext_logs = ('units0to225',)
    return matched_vehicles(m, vehicle, cost, crane_relation=crane_relation, tank_relation=tank_relation)


CHECKS = {'engine_cranerecycle': {'a': check, 'b': lambda m: check(m, damaged=True), 'c': clicked,
                                 'd': lambda m: clicked(m, allied=True),
                                 'e': lambda m: clicked(m, allied=True, one_way=True),
                                 'f': lambda m: clicked(m, allied=True, one_way=True,
                                                        crane_relation=NEUTRAL, tank_relation=FRIEND),
                                 'g': lambda m: clicked(m, allied=True, one_way=True,
                                                        cross_vehicle='SovietAntiVehicleVehicleTech3', cross_cost=2000),
                                 'h': lambda m: clicked(m, allied=True, one_way=True,
                                                        cross_vehicle='SovietScoutVehicle', cross_cost=600),
                                 'i': lambda m: clicked(m, allied=True, one_way=True,
                                                        cross_vehicle='AlliedAntiVehicleVehicleTech1', cross_cost=950),
                                 'j': lambda m: clicked(m, allied=True, one_way=True, tank_relation=ENEMY,
                                                        cross_vehicle='AlliedAntiVehicleVehicleTech1', cross_cost=950),
                                 'k': lambda m: clicked(m, allied=True, one_way=True,
                                                        cross_vehicle='SovietAntiInfantryInfantry', cross_cost=None),
                                 'l': redirected, 'm': lambda m: redirected(m, click=True),
                                 'n': lambda m: clicked(m, allied=True, one_way=True,
                                                        cross_vehicle='AlliedAntiInfantryVehicle', cross_cost=750),
                                 'o': lambda m: redirected(m, recycle=True), 'p': crane_interrupted,
                                 'q': lambda m: crane_interrupted(m, new_owner_relation=NEUTRAL),
                                 'r': lambda m: crane_interrupted(m, new_owner_relation=FRIEND),
                                 's': lambda m: crane_interrupted(m, emp=True),
                                 't': lambda m: crane_interrupted(m, emp=True, release=True),
                                 'u': lambda m: crane_interrupted(m, emp=True, release=True, reissue_at=150),
                                 'v': lambda m: crane_interrupted(m, emp=True, release=True, reissue_at=120),
                                 'w': lambda m: crane_interrupted(m, stop=True),
                                 'x': lambda m: crane_interrupted(m, destroy=True),
                                 'y': transfer_approaching_hammer,
                                 'z': lambda m: transfer_approaching_hammer(m, crane_relation=NEUTRAL),
                                 'aa': lambda m: transfer_approaching_hammer(m, crane_relation=NEUTRAL,
                                                                            tank_relation=FRIEND),
                                 'ab': lambda m: transfer_approaching_hammer(m, tank_relation=ENEMY),
                                 'ac': lambda m: transfer_approaching_hammer(m, crane_relation=NEUTRAL,
                                                                            befriend_after_refusal=True),
                                 'ad': lambda m: transfer_approaching_hammer(m, crane_relation=NEUTRAL,
                                                                            befriend_after_refusal=True, reissue=True),
                                 'ae': lambda m: transfer_approaching_hammer(m, crane_relation=NEUTRAL,
                                                                            befriend_after_refusal=True, reissue=True,
                                                                            reverse_friendship=True),
                                 'af': lambda m: transfer_approaching_hammer(m, crane_relation=NEUTRAL,
                                                                            befriend_before_arrival=True),
                                 'ag': lambda m: transfer_approaching_hammer(m, crane_relation=NEUTRAL,
                                                                            befriend_before_arrival=True, reissue=True),
                                 'ah': lambda m: transfer_approaching_hammer(m, crane_relation=NEUTRAL,
                                                                            befriend_before_arrival=True, reissue=True,
                                                                            reissue_delay=3),
                                 'ai': lambda m: crane_interrupted(m, emp=True, release=True, early_release=True),
                                 'aj': lambda m: crane_interrupted(m, emp=True, release=True, emp_before_order=True),
                                 'ak': lambda m: crane_interrupted(m, emp=True, release=True,
                                                                   emp_before_order=True, reissue_at=150),
                                 'al': lambda m: crane_interrupted(m, emp=True, release=True,
                                                                   emp_before_order=True, start_inside=True),
                                 'am': lambda m: crane_interrupted(m, emp=True, release=True,
                                                                   emp_before_order=True, start_inside=True,
                                                                   reissue_at=150),
                                 'ap': damaged_crane_recycle,
                                 'aq': emp_hammer_recycle,
                                 'ar': lambda m: emp_hammer_recycle(m, during_approach=True),
                                 'as': low_power_recycle,
                                 'at': lambda m: low_power_recycle(m, during_approach=True),
                                 'au': lambda m: low_power_recycle(m, click=True),
                                 'av': allied_power_recycle,
                                 'aw': lambda m: allied_power_recycle(m, cut_sides=('s2',)),
                                 'ax': lambda m: allied_power_recycle(m, cut_sides=('p1',)),
                                 'ay': lambda m: allied_power_recycle(m, cut_sides=('p1', 's2')),
                                 'az': click_emp_hammer,
                                 'ba': lambda m: click_emp_hammer(m, during_approach=True),
                                  'bb': lambda m: click_emp_hammer(m, during_approach=True, hold_emp=True),
                                  'bc': lambda m: click_emp_hammer(m, during_approach=True, stop_at=700),
                                  'bd': lambda m: click_emp_hammer(m, during_approach=True, stop_at=825),
                                  'be': lambda m: click_emp_hammer(m, disable_crane=True),
                                 'bf': lambda m: click_emp_hammer(m, disable_crane=True, click_after_clear=True),
                                 'bg': lambda m: click_emp_hammer(m, disable_crane=True, click_again=True),
                                 'bh': lambda m: crane_interrupted(m, stop=True, click=True),
                                 'bi': lambda m: damaged_crane_recycle(m, click=True),
                                 'bj': lambda m: crane_interrupted(m, destroy=True, click=True),
                                 'bk': lambda m: crane_interrupted(m, click=True),
                                 'bl': lambda m: crane_interrupted(m, new_owner_relation=NEUTRAL, click=True),
                                 'bm': lambda m: crane_interrupted(m, new_owner_relation=FRIEND, click=True),
                                 'bn': lambda m: crane_interrupted(m, new_owner_relation=ENEMY, click=True),
                                 'bo': lambda m: transfer_approaching_hammer(m, click=True),
                                 'bp': lambda m: transfer_approaching_hammer(m, crane_relation=NEUTRAL, click=True),
                                 'bq': lambda m: transfer_approaching_hammer(m, tank_relation=ENEMY, click=True),
                                 'br': lambda m: transfer_approaching_hammer(m, crane_relation=ENEMY,
                                                                            tank_relation=FRIEND, click=True),
                                 'bs': lambda m: emp_hammer_recycle(m, start_inside=True),
                                 'bt': lambda m: emp_hammer_recycle(m, during_approach=True, inner_latch_radius=100),
                                 'bu': lambda m: emp_hammer_recycle(m, during_approach=True, inner_latch_radius=85),
                                 'bv': concurrent_hammer_recycle,
                                 'bw': lambda m: concurrent_hammer_recycle(m, second_order_delay=3),
                                 'bx': lambda m: concurrent_hammer_recycle(m, allied_lane='off'),
                                 'by': lambda m: concurrent_hammer_recycle(m, allied_lane='on'),
                                 'bz': lambda m: concurrent_hammer_recycle(m, allied_lane='off', crane_side='s2'),
                                 'ca': lambda m: concurrent_hammer_recycle(m, allied_lane='off',
                                                                           foreign_relation=NEUTRAL),
                                 'cc': edited_refund,
                                 'cd': excluded_hammer,
                                 'ce': lambda m: excluded_hammer(m, sickles=True),
                                 'cf': scout_inclusion,
                                 'cg': lambda m: scout_inclusion(m, hammers=True),
                                 'ch': lambda m: scout_inclusion(m, click=True),
                                 'ci': lambda m: excluded_hammer(m, click=True),
                                 'cj': lambda m: excluded_hammer(m, sickles=True, click=True),
                                 'ck': lambda m: edited_refund(m, click=True),
                                 'cl': lambda m: edited_refund(m, percent=50),
                                 'cm': lambda m: edited_refund(m, percent=50, click=True),
                                 'cn': lambda m: edited_refund(m, percent=100),
                                 'co': lambda m: edited_refund(m, percent=100, click=True),
                                 'cp': lambda m: edited_refund(m, percent=25),
                                 'cq': lambda m: edited_refund(m, percent=25, click=True),
                                 'cr': lambda m: edited_refund(m, percent=25, click=True,
                                                               vehicle='AlliedAntiVehicleVehicleTech1', cost=950),
                                 'cs': lambda m: edited_refund(m, percent=25,
                                                               vehicle='AlliedAntiVehicleVehicleTech1', cost=950),
                                 'cx': lambda m: edited_refund(m, percent=25,
                                                               vehicle='JapanLightTransportVehicle', cost=500),
                                 'cy': click_sudden_transport_refund,
                                 'cz': loaded_sudden_transport_refund,
                                 'da': lambda m: click_sudden_transport_refund(m, passengers=1),
                                 'db': excluded_loaded_transport,
                                 'dc': lambda m: excluded_loaded_transport(m, click=True),
                                 'dd': lambda m: excluded_loaded_transport(m, click=True, include=True),
                                 'de': lambda m: excluded_loaded_transport(m, include=True),
                                 'df': lambda m: excluded_loaded_transport(m, include=True, ifv=True),
                                 'dg': lambda m: excluded_loaded_transport(m, click=True, include=True, ifv=True),
                                 'dh': lambda m: excluded_loaded_transport(m, click=True, ifv=True),
                                 'di': lambda m: excluded_loaded_transport(m, ifv=True),
                                 'dj': lambda m: loaded_sudden_transport_refund(m, percent=0),
                                 'dk': lambda m: loaded_sudden_transport_refund(m, percent=100),
                                 'dl': lambda m: loaded_sudden_transport_refund(m, percent=100, damaged=True),
                                 'dm': lambda m: loaded_sudden_transport_refund(m, percent=100, two_passengers=True),
                                 'dn': lambda m: loaded_sudden_transport_refund(m, percent=0, two_passengers=True),
                                 'do': lambda m: click_sudden_transport_refund(m, passengers=2),
                                 'dp': lambda m: click_sudden_transport_refund(m, passengers=2, percent=0),
                                 'dq': lambda m: click_sudden_transport_refund(m, passengers=2, percent=0, exclude=True),
                                 'dr': lambda m: loaded_sudden_transport_refund(
                                     m, percent=0, two_passengers=True, exclude=True),
                                 'ds': lambda m: loaded_sudden_transport_refund(m, damaged=True),
                                 'dt': lambda m: loaded_sudden_transport_refund(m, damaged=True, two_passengers=True),
                                 'du': lambda m: loaded_sudden_transport_refund(
                                     m, damaged=True, two_passengers=True, exclude=True),
                                 'dv': lambda m: loaded_sudden_transport_refund(
                                     m, percent=100, damaged=True, two_passengers=True),
                                 'dw': unloaded_sudden_transport_refund,
                                 'dx': lambda m: unloaded_sudden_transport_refund(m, order='unload_first'),
                                 'dy': lambda m: unloaded_sudden_transport_refund(m, order='entry_first'),
                                 'dz': lambda m: unloaded_sudden_transport_refund(m, order='delayed_unload'),
                                 'ea': stopped_sudden_transport_refund,
                                 'eb': lambda m: edited_refund(m, percent=125),
                                 'gw': lambda m: edited_refund(m, percent=80),
                                 'ec': lambda m: edited_refund(m, percent=125, click=True),
                                 'ed': lambda m: edited_refund(m, percent=125, click=True,
                                                               vehicle='AlliedAntiVehicleVehicleTech1', cost=950),
                                  'ee': lambda m: edited_refund(m, percent=125,
                                                                vehicle='AlliedAntiVehicleVehicleTech1', cost=950),
                                  'ef': time_named_above_full_refund,
                                  'eg': lambda m: edited_refund(m, percent=63,
                                                                vehicle='AlliedAntiVehicleVehicleTech1', cost=950),
                                  'eh': lambda m: edited_refund(m, percent=62.5,
                                                                vehicle='AlliedAntiVehicleVehicleTech1', cost=950),
                                  'ei': lambda m: edited_refund(m, percent=62.5, click=True,
                                                                vehicle='AlliedAntiVehicleVehicleTech1', cost=950),
                                  'ej': lambda m: edited_refund(m, percent=62.58,
                                                                vehicle='AlliedAntiVehicleVehicleTech1', cost=950),
                                  'ek': heroic_hammer_refund,
                                  'el': clicked_heroic_hammer_refund,
                                  'eo': lambda m: allied_power_recycle(m, protected_roles=('crane off',)),
                                  'ep': lambda m: allied_power_recycle(m, protected_roles=('tank off',)),
                                  'eq': lambda m: allied_power_recycle(m, protected_roles=('tank off', 'crane off')),
                                  'er': clicked_v4,
                                  'gz': lambda m: clicked_v4(m, percent=80),
                                  'fz': lambda m: clicked_v4(m, exclude_v4=True),
                                  'gj': lambda m: clicked_v4(m, tank_relation=ENEMY, exclude_v4=True),
                                  'gk': lambda m: clicked_v4(m, tank_relation=ENEMY, exclude_v4=True, include_v4=True),
                                  'ga': lambda m: clicked_v4(m, exclude_v4=True, include_v4=True),
                                  'gb': lambda m: clicked_v4(m, crane_relation=NEUTRAL, tank_relation=FRIEND,
                                                             exclude_v4=True, include_v4=True),
                                  'es': lambda m: clicked_v4(m, crane_relation=NEUTRAL, tank_relation=FRIEND),
                                  'et': lambda m: clicked_v4(m, tank_relation=ENEMY),
                                  'eu': lambda m: clicked_v4(m, tank_relation=ENEMY, module_off=True),
                                  'ev': lambda m: clicked_v4(m, module_off=True),
                                  'ew': lambda m: clicked_v4(m, crane_relation=NEUTRAL, tank_relation=FRIEND,
                                                             named_at=1220),
                                  'gc': lambda m: clicked_v4(m, crane_relation=NEUTRAL, tank_relation=FRIEND,
                                                             exclude_v4=True, include_v4=True, named_at=1220),
                                  'ex': lambda m: clicked_v4(m, named_at=1220, tags=('on',)),
                                  'ha': lambda m: clicked_v4(m, percent=80, named_at=1220, tags=('on',)),
                                  'hb': lambda m: clicked_v4(m, percent=0, named_at=1220, tags=('on',)),
                                  'hc': lambda m: clicked_v4(m, percent=0),
                                  'hd': lambda m: clicked_v4(m, percent=0, exclude_v4=True),
                                  'he': lambda m: clicked_v4(m, percent=0, exclude_v4=True, include_v4=True),
                                  'hf': lambda m: allied_power_recycle(m, cut_sides=('s2',),
                                                                       protected_roles=('crane off',)),
                                  'hg': lambda m: allied_power_recycle(m, cut_sides=('s2',),
                                                                       protected_roles=('crane off',), named_at=606),
                                  'hh': lambda m: allied_power_recycle(m, cut_sides=('s2',),
                                                                       protected_roles=('crane off',), named_at=606,
                                                                       cut_at=615),
                                  'hi': lambda m: allied_power_recycle(m, cut_sides=('s2',), named_at=606, cut_at=615),
                                  'hj': lambda m: allied_power_recycle(m, cut_sides=('s2',), named_at=606),
                                  'hk': lambda m: allied_power_recycle(m, cut_sides=('p1', 's2'), named_at=606),
                                  'hl': lambda m: allied_power_recycle(m, cut_sides=('p1', 's2'), named_at=606,
                                                                       crane_template='CNVCraneNoRecycle'),
                                  'hm': lambda m: allied_power_recycle(m, cut_sides=('p1', 's2'), named_at=606,
                                                                       cut_at=615),
                                  'hn': lambda m: authored_vehicle_refund(m, hammer_cost=0),
                                  'ho': lambda m: authored_vehicle_refund(m, hammer_cost=2),
                                  'hp': negative_refund_rate,
                                  'hq': lambda m: negative_refund_rate(m, click=True),
                                  'hr': lambda m: negative_refund_rate(m, empty_wallet=True),
                                  'hs': lambda m: edited_refund(m, percent=None),
                                  'ht': lambda m: edited_refund(m, percent=None, click=True),
                                  'hu': lambda m: click_sudden_transport_refund(m, passengers=1, percent=None),
                                  'hv': lambda m: loaded_sudden_transport_refund(m, percent=None),
                                  'hw': lambda m: loaded_sudden_transport_refund(m, percent=None, exclude=True),
                                  'hx': lambda m: loaded_sudden_transport_refund(m, percent=None,
                                                                                exclude=True, include=True),
                                  'hy': lambda m: loaded_sudden_transport_refund(m, percent=None, two_passengers=True,
                                                                                exclude=True, include=True),
                                  'hz': lambda m: loaded_sudden_transport_refund(m, percent=None, two_passengers=True,
                                                                                exclude=True),
                                  'ia': lambda m: click_sudden_transport_refund(m, passengers=2, percent=None,
                                                                               exclude=True),
                                  'ib': lambda m: click_sudden_transport_refund(m, passengers=2, percent=None,
                                                                               exclude=True, include=True),
                                  'ic': lambda m: click_sudden_transport_refund(m, passengers=2, percent=25,
                                                                               exclude=True, include=True),
                                  'id': lambda m: click_sudden_transport_refund(m, passengers=2, percent=25,
                                                                               exclude=True),
                                  'ie': lambda m: loaded_sudden_transport_refund(
                                      m, percent=25, damaged=True, two_passengers=True, exclude=True, include=True),
                                  'if': lambda m: loaded_sudden_transport_refund(
                                      m, percent=0, damaged=True, two_passengers=True, exclude=True, include=True),
                                  'ig': lambda m: loaded_sudden_transport_refund(
                                      m, damaged=True, two_passengers=True, exclude_passengers=True),
                                  'ih': infantry_inclusion,
                                  'ii': lambda m: infantry_inclusion(m, click=True),
                                  'ij': lambda m: infantry_inclusion(m, click=True, conscript=True),
                                  'ik': lambda m: infantry_inclusion(m, conscript=True),
                                  'il': lambda m: infantry_inclusion(m, conscript=True, allied=True),
                                  'im': lambda m: infantry_inclusion(m, click=True, conscript=True, allied=True),
                                  'in': lambda m: infantry_inclusion(m, conscript=True, allied=True, one_way=True),
                                  'io': lambda m: infantry_inclusion(m, click=True, conscript=True, allied=True,
                                                                    one_way=True),
                                  'ip': lambda m: infantry_inclusion(m, click=True, conscript=True, allied=True,
                                                                    one_way=True, crane_relation=NEUTRAL,
                                                                    tank_relation=FRIEND),
                                  'iq': lambda m: infantry_inclusion(m, conscript=True, allied=True, one_way=True,
                                                                    crane_relation=NEUTRAL, tank_relation=FRIEND),
                                  'ir': lambda m: infantry_inclusion(m, conscript=True, exclude=True),
                                  'is': lambda m: infantry_inclusion(m, click=True, conscript=True, exclude=True),
                                  'it': lambda m: infantry_inclusion(m, conscript=True, exclude=True, allied=True),
                                  'iu': lambda m: infantry_inclusion(m, click=True, conscript=True, exclude=True,
                                                                    allied=True),
                                  'iv': lambda m: infantry_inclusion(m, conscript=True, exclude=True, allied=True,
                                                                    one_way=True),
                                  'iw': lambda m: infantry_inclusion(m, click=True, conscript=True, exclude=True,
                                                                    allied=True, one_way=True),
                                  'ix': lambda m: infantry_inclusion(m, click=True, conscript=True, exclude=True,
                                                                    allied=True, one_way=True, crane_relation=NEUTRAL,
                                                                    tank_relation=FRIEND),
                                  'iy': lambda m: infantry_inclusion(m, conscript=True, exclude=True, allied=True,
                                                                    one_way=True, crane_relation=NEUTRAL,
                                                                    tank_relation=FRIEND),
                                  'iz': lambda m: infantry_inclusion(m, conscript=True, exclude=True, allied=True,
                                                                    one_way=True, tank_relation=ENEMY),
                                  'ja': lambda m: infantry_inclusion(m, conscript=True, allied=True,
                                                                    one_way=True, tank_relation=ENEMY),
                                  'jb': lambda m: infantry_inclusion(m, click=True, conscript=True, allied=True,
                                                                    one_way=True, tank_relation=ENEMY),
                                  'jc': lambda m: infantry_inclusion(m, click=True, conscript=True, exclude=True,
                                                                    allied=True, one_way=True, tank_relation=ENEMY),
                                   'jd': lambda m: infantry_inclusion(m, click=True, conscript=True, exclude=True,
                                                                     allied=True, one_way=True, crane_relation=ENEMY,
                                                                     tank_relation=FRIEND),
                                   'je': lambda m: infantry_inclusion(m, conscript=True, exclude=True, allied=True,
                                                                     one_way=True, crane_relation=ENEMY,
                                                                     tank_relation=FRIEND),
                                   'jf': lambda m: infantry_inclusion(m, conscript=True, allied=True,
                                                                     one_way=True, crane_relation=ENEMY,
                                                                     tank_relation=FRIEND),
                                   'jg': lambda m: infantry_inclusion(m, click=True, conscript=True, allied=True,
                                                                     one_way=True, crane_relation=ENEMY,
                                                                     tank_relation=FRIEND),
                                   'jh': lambda m: infantry_inclusion(m, click=True, conscript=True, allied=True,
                                                                     one_way=True, crane_relation=ENEMY,
                                                                     tank_relation=ENEMY),
                                   'ji': lambda m: infantry_inclusion(m, click=True, conscript=True, exclude=True,
                                                                     allied=True, one_way=True, crane_relation=ENEMY,
                                                                     tank_relation=ENEMY),
                                   'jj': lambda m: infantry_inclusion(m, conscript=True, exclude=True, allied=True,
                                                                     one_way=True, crane_relation=ENEMY,
                                                                     tank_relation=ENEMY),
                                   'jk': lambda m: infantry_inclusion(m, conscript=True, allied=True,
                                                                     one_way=True, crane_relation=ENEMY,
                                                                     tank_relation=ENEMY),
                                   'jl': lambda m: infantry_inclusion(m, conscript=True, include=False, allied=True,
                                                                     one_way=True, crane_relation=ENEMY,
                                                                     tank_relation=ENEMY),
                                  'gd': lambda m: clicked_v4(m, exclude_v4=True, include_v4=True,
                                                             named_at=1220, tags=('on',)),
                                  'ge': lambda m: clicked_v4(m, exclude_v4=True, named_at=1220, tags=('on',)),
                                  'gl': lambda m: clicked_v4(m, tank_relation=ENEMY, exclude_v4=True,
                                                             named_at=1220, tags=('on',)),
                                  'gm': lambda m: clicked_v4(m, tank_relation=ENEMY, exclude_v4=True, include_v4=True,
                                                             named_at=1220, tags=('on',)),
                                  'gn': lambda m: clicked_v4(m, tank_relation=ENEMY, include_v4=True,
                                                             named_at=1220, tags=('on',)),
                                  'go': lambda m: clicked_v4(m, crane_relation=ENEMY, tank_relation=ENEMY,
                                                             include_v4=True, named_at=1220, tags=('on',)),
                                  'gp': lambda m: clicked_v4(m, crane_relation=NEUTRAL, tank_relation=ENEMY,
                                                             include_v4=True, named_at=1220, tags=('on',)),
                                  'gq': lambda m: clicked_v4(m, crane_relation=NEUTRAL, tank_relation=NEUTRAL,
                                                             include_v4=True, named_at=1220, tags=('on',)),
                                  'gv': lambda m: clicked_v4(m, crane_relation=ENEMY, tank_relation=NEUTRAL,
                                                             include_v4=True, named_at=1220, tags=('on',)),
                                  'gf': lambda m: clicked_v4(m, crane_relation=NEUTRAL, tank_relation=FRIEND,
                                                             include_v4=True, named_at=1220),
                                  'gg': lambda m: clicked_v4(m, include_v4=True, named_at=1220, tags=('on',)),
                                  'gh': lambda m: clicked_v4(m, include_v4=True),
                                  'gi': lambda m: clicked_v4(m, tank_relation=ENEMY, include_v4=True),
                                  'gr': lambda m: clicked_v4(m, crane_relation=NEUTRAL, include_v4=True),
                                  'gs': lambda m: clicked_v4(m, crane_relation=NEUTRAL, tank_relation=ENEMY,
                                                             include_v4=True),
                                  'gt': lambda m: clicked_v4(m, crane_relation=ENEMY, tank_relation=ENEMY,
                                                             include_v4=True),
                                  'gu': lambda m: clicked_v4(m, crane_relation=ENEMY, include_v4=True),
                                  'ey': lambda m: clicked_v4(m, tank_relation=ENEMY, named_at=1220, tags=('on',)),
                                  'ez': lambda m: clicked_v4(m, tank_relation=ENEMY, module_off=True,
                                                             named_at=1220, tags=('on',)),
                                   'fa': v4_crane_turns_neutral,
                                   'fb': lambda m: v4_crane_turns_neutral(m, restore_friendship=True),
                                   'fc': lambda m: v4_crane_turns_neutral(m, restore_friendship=True, reissue=True),
                                   'fd': lambda m: v4_crane_right_click_after_withdrawal(m, restore_friendship=True),
                                   'fe': lambda m: v4_crane_right_click_after_withdrawal(m, restore_friendship=False),
                                   'ff': lambda m: v4_crane_right_click_after_withdrawal(
                                       m, restore_friendship=False, tank_relation=NEUTRAL),
                                   'fg': lambda m: v4_crane_right_click_after_withdrawal(
                                       m, restore_friendship=True, tank_relation=NEUTRAL),
                                 'fh': authored_vehicle_refund,
                                 'fi': lambda m: authored_vehicle_refund(m, click=True),
                                 'fj': lambda m: authored_vehicle_refund(m, v4=True),
                                 'fk': lambda m: authored_vehicle_refund(m, click=True, v4=True),
                                 'fl': lambda m: authored_vehicle_refund(m, v4=True, exclude=True),
                                 'fm': lambda m: authored_vehicle_refund(m, v4=True, clone=True),
                                 'gx': lambda m: authored_vehicle_refund(m, v4=True, clone=True, percent=80),
                                 'fn': lambda m: authored_vehicle_refund(m, click=True, v4=True, clone=True),
                                 'gy': lambda m: authored_vehicle_refund(m, click=True, v4=True, clone=True,
                                                                         percent=80),
                                 'fo': lambda m: authored_vehicle_refund(m, click=True, v4=True, clone=True,
                                                                         exclude=True),
                                 'fp': lambda m: authored_vehicle_refund(m, v4=True, exclude=True, include=True),
                                 'fq': lambda m: authored_vehicle_refund(m, click=True, v4=True, clone=True,
                                                                         exclude=True, include=True),
                                 'fr': lambda m: authored_vehicle_refund(m, click=True, v4=True, clone=True,
                                                                         exclude=True, exclude_parent=True),
                                 'fs': lambda m: authored_vehicle_refund(m, v4=True, exclude=True, exclude_parent=True),
                                 'ft': named_stock_v4_exclusion,
                                 'fv': lambda m: named_stock_v4_exclusion(m, included='SovietAntiStructureVehicle'),
                                 'fx': lambda m: named_stock_v4_exclusion(m, included='SovietAntiVehicleVehicleTech1'),
                                 'fu': lambda m: authored_vehicle_refund(m, click=True, v4=True, clone=True,
                                                                         exclude=True, exclude_parent=True,
                                                                         stock_click_vehicle=True),
                                 'fw': lambda m: authored_vehicle_refund(m, click=True, v4=True, clone=True,
                                                                         exclude=True, include=True, exclude_parent=True,
                                                                         stock_click_vehicle=True),
                                 'fy': lambda m: authored_vehicle_refund(m, click=True, v4=True, clone=True,
                                                                         exclude=True, exclude_parent=True, stock_click_vehicle=True,
                                                                         include='SovietAntiVehicleVehicleTech1'),
                                 'ct': lambda m: scout_inclusion(m, exclude=True),
                                 'cu': lambda m: scout_inclusion(m, click=True, exclude=True),
                                 'cv': lambda m: excluded_hammer(m, include=True),
                                 'cw': lambda m: excluded_hammer(m, click=True, include=True),
                                 **{v: (lambda m, percent=percent, wallet=wallet, click=click:
                                        edited_refund(m, percent=percent, wallet=wallet, click=click,
                                                      observe_units=True))
                                    for v, (percent, wallet, click) in FRACTIONAL_REFUND_SCENES.items()},
                                 **{v: (lambda m, v=v: recycle_status_scene(m, *RECYCLE_STATUS_SCENES[v]))
                                    for v in RECYCLE_STATUS_SCENES}},
          'engine_cranerecycleapoc': {
              **{v: (lambda m, v=v: matched_vehicle_scene(m, *SCENES[v])) for v in SCENES},
              'a': lambda m: check(m, apocalypse=True),
              'b': lambda m: check(m, allied=True, apocalypse=True),
              'c': lambda m: check(m, allied=True, one_way=True, apocalypse=True),
              'd': lambda m: check(m, allied=True, one_way=True, apocalypse=True, crane_relation=ENEMY),
              'e': lambda m: check(m, allied=True, one_way=True, apocalypse=True, tank_relation=ENEMY),
              'f': lambda m: check(m, allied=True, one_way=True, apocalypse=True,
                                   crane_relation=ENEMY, tank_relation=ENEMY),
              'g': lambda m: check(m, allied=True, one_way=True, apocalypse=True,
                                   cross_unit='SovietScoutVehicle', cross_cost=600),
              'h': lambda m: check(m, allied=True, one_way=True, apocalypse=True,
                                   cross_unit='SovietAntiInfantryInfantry', cross_cost=None),
              'i': lambda m: check(m, allied=True, one_way=True, apocalypse=True,
                                   cross_unit='AlliedAntiVehicleVehicleTech1', cross_cost=950),
              'j': lambda m: check(m, allied=True, one_way=True, apocalypse=True,
                                   cross_unit='AlliedAntiInfantryVehicle', cross_cost=750),
              'k': loaded_transports,
              'l': lambda m: loaded_transports(m, click=True),
              'm': crane_turns_neutral,
              'n': lambda m: matched_vehicles(m, 'SovietAntiInfantryVehicle', 900),
              'o': lambda m: matched_vehicles(m, 'SovietAntiStructureVehicle', 1200),
              'p': lambda m: matched_vehicles(m, 'SovietAntiAirShip', 900),
              'q': lambda m: matched_vehicles(m, 'SovietMiner', 1400),
              'r': lambda m: matched_vehicles(m, 'AlliedMiner', 1000),
              's': lambda m: matched_vehicles(m, 'AlliedAntiVehicleVehicleTech3', 1600),
              't': lambda m: matched_vehicles(m, 'JapanAntiVehicleVehicleTech3', 2000),
              'u': lambda m: matched_vehicles(m, 'JapanAntiVehicleVehicleTech1', 1000),
              'v': lambda m: matched_vehicles(m, 'AlliedAntiAirVehicleTech1', 900),
              'w': ifv_purchase,
              'x': lambda m: matched_vehicles(m, 'JapanMiner', 1400),
              'y': lambda m: matched_vehicles(m, 'JapanAntiInfantryVehicle', 800),
              'z': lambda m: matched_vehicles(m, 'JapanAntiInfantryVehicle', 800, click=True),
              'aa': airborne_tengu,
              'ab': lambda m: matched_vehicles(m, 'SovietAntiAirShip', 900, click=True),
              'ac': lambda m: loaded_transports(m, click=True, vehicle='SovietAntiAirShip', cost=900),
              'ad': lambda m: airborne_tengu(m, click=True),
              'ae': lambda m: loaded_transports(m, vehicle='AlliedAntiAirVehicleTech1', cost=900),
               'af': lambda m: loaded_transports(m, click=True, vehicle='AlliedAntiAirVehicleTech1', cost=900),
              'ag': evacuate_during_recycling,
              'ah': lambda m: evacuate_during_recycling(m, reissue=True),
              'ai': lambda m: evacuate_during_recycling(m, reissue=True, empty_press=True),
              'aj': lambda m: evacuate_during_recycling(m, move=True, empty_press=True),
              'ak': lambda m: evacuate_during_recycling(m, move=True),
              'al': lambda m: evacuate_during_recycling(m, loaded_move=True),
              'am': lambda m: evacuate_during_recycling(m, loaded_move=True, first_press=False),
              'an': lambda m: evacuate_during_recycling(m, loaded_move=True, ifv=True),
              'ao': lambda m: evacuate_during_recycling(m, loaded_move=True, first_press=False, ifv=True),
              'ap': lambda m: evacuate_during_recycling(m, ifv=True),
              'aq': lambda m: evacuate_during_recycling(m, ifv=True, reissue=True),
              'ar': lambda m: evacuate_during_recycling(m, ifv=True, reissue=True, empty_press=True),
              'as': lambda m: evacuate_during_recycling(m, ifv=True, move=True),
              'at': lambda m: evacuate_during_recycling(m, ifv=True, move=True, empty_press=True),
              'au': lambda m: evacuate_during_recycling(m, ifv=True, reissue=True, empty_press=True, resume=True),
              'ax': time_crane_approaches,
              'ay': lambda m: time_crane_approaches(m, swap=True),
              'bc': lambda m: click_mcv(m, 'JapanMCV'),
              'bd': lambda m: click_mcv(m, 'AlliedMCV'),
              'be': lambda m: click_mcv(m, 'SovietMCV'),
              'bf': unpacked_soviet_mcv,
              'bg': lambda m: unpacked_soviet_mcv(m, en_route=True),
              'bh': lambda m: unpacked_soviet_mcv(m, repack=True),
              'bi': lambda m: unpacked_soviet_mcv(m, repack=True, reissue=False),
              'bj': lambda m: unpacked_soviet_mcv(m, en_route=True, repack=True, reissue=False,
                                                 expected_form=1),
              'bk': lambda m: unpacked_soviet_mcv(m, en_route=True, repack=True, reissue=False,
                                                 pack_frame=230),
              'bl': lambda m: unpacked_soviet_mcv(m, repack=True, reissue=False, unpack_at_rest=68,
                                                 expected_form=1),
              'bm': lambda m: time_crane_approaches(m, vehicle='JapanMCV'),
              'bn': lambda m: time_crane_approaches(m, vehicle='JapanMCV', move=False),
              'bo': lambda m: matched_vehicles(m, 'AlliedAntiNavyShipTech1', 1800),
              'bp': lambda m: click_matched_vehicles(m, 'AlliedAntiNavyShipTech1', 1800),
              'br': armored_assault_destroyer,
              'bs': lambda m: armored_assault_destroyer(m, click=True),
              'bt': lambda m: click_matched_vehicles(m, 'SovietAntiNavyShipTech1', 1000),
              'bu': lambda m: matched_vehicles(m, 'JapanAntiAirVehicleTech1', 1200),
              'bv': airborne_striker_vx,
              'bw': lambda m: airborne_striker_vx(m, click=True),
              'bx': lambda m: airborne_striker_vx(m, click=True, land=True),
              'by': striker_vx_takes_off_during_recycling,
              'bz': lambda m: striker_vx_takes_off_during_recycling(m, reissue=True),
              'ca': lambda m: striker_vx_takes_off_during_recycling(m, reissue=True, move_first=True),
              'cb': lambda m: striker_vx_takes_off_during_recycling(m, reissue=True, stop_before_retry=True),
              'cc': lambda m: loaded_transports(m, vehicle='SovietAntiAirShip', cost=900),
              'cd': lambda m: matched_vehicles(m, 'JapanLightTransportVehicle', 500),
              'ce': loaded_sudden_transport,
              'cf': lambda m: loaded_sudden_transport(m, click=True),
              'cg': click_empty_sudden_transport,
              'ch': lambda m: click_empty_sudden_transport(m, ground=True),
              'ci': lambda m: loaded_transports(m, vehicle='AlliedAntiAirVehicleTech1', cost=900,
                                               reverse_friendship=True),
              'cj': lambda m: loaded_transports(m, click=True, vehicle='AlliedAntiAirVehicleTech1',
                                               cost=900, reverse_friendship=True),
              'ck': lambda m: loaded_transports(m, click=True, vehicle='AlliedAntiAirVehicleTech1',
                                               cost=900, tank_relation=ENEMY),
              'cl': lambda m: loaded_transports(m, vehicle='AlliedAntiAirVehicleTech1', cost=900,
                                               tank_relation=ENEMY),
              'cm': lambda m: loaded_transports(m, vehicle='AlliedAntiAirVehicleTech1', cost=900,
                                               crane_relation=ENEMY, tank_relation=ENEMY),
               'cn': lambda m: loaded_transports(m, click=True, vehicle='AlliedAntiAirVehicleTech1',
                                                cost=900, crane_relation=ENEMY, tank_relation=ENEMY),
              'co': lambda m: loaded_transports(m, click=True, vehicle='AlliedAntiAirVehicleTech1',
                                               cost=900, crane_relation=NEUTRAL, tank_relation=ENEMY),
              'cp': lambda m: loaded_transports(m, vehicle='AlliedAntiAirVehicleTech1', cost=900,
                                               crane_relation=NEUTRAL, tank_relation=ENEMY),
              'cq': lambda m: loaded_transports(m, vehicle='AlliedAntiAirVehicleTech1', cost=900,
                                               crane_relation=ENEMY, tank_relation=NEUTRAL),
              'cr': lambda m: loaded_transports(m, vehicle='AlliedAntiAirVehicleTech1', cost=900,
                                                crane_relation=ENEMY, tank_relation=FRIEND),
              'cs': lambda m: loaded_transports(m, click=True, vehicle='AlliedAntiAirVehicleTech1',
                                               cost=900, crane_relation=ENEMY, tank_relation=FRIEND),
              'ct': lambda m: loaded_transports(m, click=True, vehicle='AlliedAntiAirVehicleTech1',
                                               cost=900, crane_relation=ENEMY, tank_relation=NEUTRAL),
              'cu': transfer_crane_around_loaded_ifv_order,
              'cv': lambda m: transfer_crane_around_loaded_ifv_order(m, crane_relation=FRIEND),
              'cw': lambda m: transfer_crane_around_loaded_ifv_order(m, crane_relation=NEUTRAL),
              'cx': lambda m: transfer_crane_around_loaded_ifv_order(m, crane_relation=NEUTRAL,
                                                                   transfer_frame=44),
              'cy': lambda m: transfer_crane_around_loaded_ifv_order(m, crane_relation=NEUTRAL,
                                                                   transfer_frame=44, restore_frame=75),
              'cz': lambda m: transfer_crane_around_loaded_ifv_order(m, crane_relation=NEUTRAL,
                                                                 restore_frame=63),
              'da': lambda m: transfer_crane_around_loaded_ifv_order(m, crane_relation=NEUTRAL,
                                                                 restore_frame=63, reissue=True),
              'db': lambda m: transfer_crane_around_loaded_ifv_order(m, crane_relation=NEUTRAL,
                                                                   restore_frame=63, reissue=True, stop=True),
              'dc': lambda m: transfer_crane_around_loaded_ifv_order(m, crane_relation=NEUTRAL,
                                                                   restore_frame=63, stop=True),
              'dd': redirect_loaded_ifv,
              'de': recycle_surveyor,
              'df': click_surveyor,
              'dg': lambda m: click_surveyor(m, crane_relation=NEUTRAL, tank_relation=FRIEND),
              'dh': lambda m: click_surveyor(m, tank_relation=FRIEND),
              'di': lambda m: click_surveyor(m, crane_relation=NEUTRAL),
              'dj': lambda m: click_surveyor(m, crane_relation=ENEMY, tank_relation=ENEMY),
              'dk': lambda m: click_surveyor(m, crane_relation=ENEMY),
              'dl': lambda m: click_surveyor(m, crane_relation=NEUTRAL, tank_relation=ENEMY),
              'dm': lambda m: click_surveyor(m, tank_relation=ENEMY),
              'dn': lambda m: click_surveyor(m, crane_relation=ENEMY, tank_relation=FRIEND),
              'do': reject_twinblade,
              'dp': lambda m: reject_twinblade(m, click=True),
              'dq': lambda m: reject_twinblade(m, click=True, tank_relation=FRIEND),
              'dr': lambda m: reject_twinblade(m, click=True, crane_relation=NEUTRAL,
                                               tank_relation=FRIEND),
              'ds': lambda m: reject_twinblade(m, click=True, crane_relation=NEUTRAL),
          },
          'engine_cranerecycleally': {
              'a': lambda m: check(m, allied=True),
              'c': lambda m: check(m, allied=True, one_way=True),
          },
          'engine_cranerecycleshore': {'a': tsunami_from_water, 'b': tsunami_moves_ashore},
          'engine_cranerecyclebay': {'a': tsunami_from_water,
                                     'b': lambda m: tsunami_from_water(m, click=True),
                                     'c': lambda m: tsunami_from_water(m, click=True, tank_relation=ENEMY),
                                     'd': lambda m: tsunami_from_water(m, click=True,
                                                                      crane_relation=NEUTRAL, tank_relation=FRIEND),
                                     'e': lambda m: tsunami_from_water(m, click=True,
                                                                      crane_relation=ENEMY, tank_relation=FRIEND),
                                     'f': lambda m: tsunami_from_water(m, click=True, tank_relation=FRIEND),
                                     'g': lambda m: tsunami_from_water(m, click=True, crane_relation=NEUTRAL),
                                     'h': lambda m: tsunami_from_water(m, click=True,
                                                                      crane_relation=ENEMY, tank_relation=ENEMY),
                                     'i': lambda m: tsunami_from_water(m, vehicle='SovietAntiAirShip', cost=900),
                                     'j': lambda m: tsunami_from_water(m, click=True,
                                                                      vehicle='SovietAntiAirShip', cost=900),
                                     'k': lambda m: loaded_transports_from_water(m, click=True),
                                     'l': loaded_transports_from_water,
                                     'm': lambda m: loaded_transports_from_water(m, crane_relation=NEUTRAL),
                                     'n': lambda m: loaded_transports_from_water(
                                         m, crane_relation=NEUTRAL, tank_relation=FRIEND),
                                     'o': lambda m: loaded_transports_from_water(
                                         m, click=True, crane_relation=NEUTRAL, tank_relation=FRIEND),
                                     'p': lambda m: loaded_transports_from_water(
                                         m, click=True, crane_relation=NEUTRAL),
                                     'q': lambda m: loaded_transports_from_water(
                                         m, click=True, tank_relation=ENEMY),
                                     'r': lambda m: loaded_transports_from_water(
                                         m, click=True, crane_relation=ENEMY, tank_relation=FRIEND),
                                     's': lambda m: loaded_transports_from_water(
                                         m, click=True, crane_relation=ENEMY, tank_relation=ENEMY),
                                     't': lambda m: loaded_transports_from_water(
                                         m, click=True, tank_relation=FRIEND),
                                     'u': lambda m: loaded_transports_from_water(m, tank_relation=ENEMY),
                                      'v': loaded_bullfrogs_share_crane,
                                      'w': lambda m: loaded_bullfrogs_share_crane(m, close_arrival=True),
                                      'x': lambda m: loaded_bullfrogs_share_crane(m, close_arrival=True, click=True),
                                      'y': lambda m: loaded_bullfrogs_share_crane(
                                          m, close_arrival=True, click=True, tank_relation=ENEMY),
                                      'z': lambda m: loaded_bullfrogs_share_crane(
                                          m, close_arrival=True, click=True, crane_relation=ENEMY),
                                      '1': lambda m: loaded_bullfrogs_share_crane(
                                          m, close_arrival=True, click=True, crane_relation=ENEMY, single=True),
                                      '2': lambda m: tsunami_from_water(
                                          m, vehicle='AlliedAntiNavyShipTech1', cost=1800),
                                      '3': lambda m: time_wet_destroyer_approach(m, move=True),
                                      '4': lambda m: time_wet_destroyer_approach(m, move=False),
                                      '5': lambda m: tsunami_from_water(
                                          m, vehicle='SovietAntiNavyShipTech1', cost=1000),
                                      '6': lambda m: tsunami_from_water(
                                          m, click=True, vehicle='SovietAntiNavyShipTech1', cost=1000),
                                      '7': lambda m: loaded_transports_from_water(
                                          m, click=True, vehicle='AlliedAntiInfantryVehicle', cost=750),
                                      '8': lambda m: loaded_transports_from_water(
                                          m, vehicle='AlliedAntiInfantryVehicle', cost=750),
                                      '9': loaded_riptide_moves_ashore,
                                      '0': lambda m: loaded_transports_from_water(
                                          m, click=True, crane_relation=NEUTRAL,
                                          vehicle='AlliedAntiInfantryVehicle', cost=750),
                                      'aa': loaded_riptide_with_crane_relations,
                                      'ab': lambda m: loaded_riptide_with_crane_relations(
                                          m, tank_relation=FRIEND),
                                      'ac': lambda m: loaded_riptide_with_crane_relations(
                                          m, click=True, tank_relation=FRIEND),
                                      'ad': lambda m: loaded_riptide_at_enemy_crane(m, click=True),
                                      'ae': loaded_riptide_at_enemy_crane,
                                      'af': lambda m: loaded_riptide_with_crane_relations(
                                          m, click=True, crane_relation=ENEMY, tank_relation=FRIEND),
                                      'ag': lambda m: loaded_riptide_with_crane_relations(
                                          m, crane_relation=ENEMY, tank_relation=FRIEND),
                                      'ah': lambda m: loaded_riptide_with_crane_relations(
                                          m, click=True, crane_relation=FRIEND, tank_relation=FRIEND),
                                      'ai': lambda m: loaded_riptide_with_crane_relations(
                                          m, crane_relation=FRIEND, tank_relation=FRIEND),
                                      'aj': lambda m: loaded_riptide_with_crane_relations(
                                          m, crane_relation=ENEMY, tank_relation=ENEMY),
                                      'ak': lambda m: loaded_riptide_with_crane_relations(
                                          m, click=True, crane_relation=ENEMY, tank_relation=ENEMY),
                                      'al': lambda m: loaded_riptide_with_crane_relations(
                                          m, click=True, tank_relation=ENEMY),
                                      'am': lambda m: loaded_riptide_with_crane_relations(
                                          m, tank_relation=ENEMY),
                                      'an': lambda m: loaded_riptide_with_crane_relations(
                                          m, crane_relation=ENEMY),
                                      'ao': lambda m: loaded_riptide_with_crane_relations(
                                          m, click=True, crane_relation=ENEMY),
                                      'ap': wet_riptide_with_two_passengers,
                                      'aq': lambda m: wet_riptide_with_two_passengers(m, spare_passengers=True),
                                      'ar': lambda m: wet_riptide_with_two_passengers(
                                          m, spare_passengers=True, kill_control=True),
                                      'as': loaded_riptide_ashore,
                                      'at': lambda m: loaded_riptide_ashore(m, action='damage'),
                                      'au': lambda m: loaded_riptide_ashore(m, action='evacuate'),
                                      'av': lambda m: loaded_riptide_ashore(
                                          m, action='evacuate', evacuation_damage_frame=160),
                                      'aw': lambda m: loaded_riptide_ashore(
                                          m, action='evacuate', evacuation_damage_frame=145),
                                      'ax': lambda m: loaded_riptide_starts_ashore(m, x=1200),
                                      'ay': lambda m: loaded_riptide_starts_ashore(m, x=1160),
                                      'az': loaded_sudden_transport_from_water,
                                      'ba': lambda m: loaded_sudden_transport_from_water(m, click=True)}}
