"""Compare Mirage scatter across node configurations and target placements.

The laser lifetime and removal scenes keep the scatter damage configuration
identical. The dispatch scene removes the regular node's weapon scatter module.
The distance scenes fire two stock shots, then swap the lanes to check placement.

2026-11-29 a: Both secondary targets reach 93%; both sampled node counts stay zero.
2026-11-29 b: Both secondary targets reach 93%; both sampled node counts stay zero.
2026-12-04 c: Both secondary targets reach 93%; secondary beam visible in both lanes at f80.
2026-12-04 d: Both secondary targets reach 93%; only the retail secondary beam is visible at f81.
2026-12-04 e: Both primary targets reach 47%; retail and dispatch-off secondary targets reach 93% and 100%.
2026-12-04 f: Both primary targets reach 47%; the 75- and 160-unit secondary targets reach 93% and 100%.
2026-12-04 g: Swapping the lanes gives the same 47/93/47/100 health readings.
2026-12-04 h: At equal offsets the enemy secondary reaches 93% and the shooter's own secondary stays at 100%.
2026-12-04 i: At equal offsets the enemy secondary reaches 93% and the mutual ally stays at 100%.
2026-12-04 j: Both primary targets reach 47% and the enemy and neutral secondary targets reach 93%.
2026-12-04 k/l: The one-way Friend secondary stays at 100% when set by the shooter and reaches 93% in reverse.
2026-12-04 m: Both primary targets reach 47%; the stock and vehicle-excluded secondary targets reach 93% and 100%.
2026-12-04 n: Both primary targets reach 47%; stock amount 5 hits three secondaries and amount 1 hits one.
2026-12-04 o: Both primaries and the stock secondaries are hit at f79; a 0.5s delay moves all three edited secondary hits to f86.
2026-12-04 p: Both primaries are hit at f79; the full-health replacement appears by s5.47 and takes 25 damage at f86.
"""
import re
from pathlib import Path

import labpaths
from maps import probe_range
from modkit.parts import Mission, Script, Test, Unit, counted, kindof, square


MIRAGE = 'AlliedAntiVehicleVehicleTech3'
CANNON = MIRAGE + 'PrismCannon'
BASE = MIRAGE + 'CannonNodeBase'
NODE = MIRAGE + 'CannonNodeRegular'
END = MIRAGE + 'CannonNodeEnd'
OCL = 'OCL_' + NODE
TARGET = 'JapanAntiVehicleVehicleTech1'

# Counter label, clone name, remove laser, edit endpoint, scatter edit,
# second lane's splash and x offsets, splash owner, outgoing/incoming relations, and whether its splash takes damage.
# Optional last value: earliest time to replace the center secondary in the second lane.
SCENES = {
    'a': ('long', 'CNV_LongScatter', False, False, None, 75, 155, 's1', None, True),
    'b': ('off', 'CNV_ModScatter', True, False, None, 75, 155, 's1', None, True),
    'c': ('end long', 'CNV_LongScatterEnd', False, True, None, 75, 155, 's1', None, True),
    'd': ('end off', 'CNV_ModScatterEnd', True, True, None, 75, 155, 's1', None, True),
    'e': ('dispatch off', 'CNV_NoScatterDispatch', False, False, 'remove', 75, 155, 's1', None, False),
    'f': ('far', None, False, False, None, 160, 155, 's1', None, False),
    'g': ('far', None, False, False, None, 160, -155, 's1', None, False),
    'h': ('same owner', None, False, False, None, 75, 155, 'p1', None, False),
    'i': ('ally', None, False, False, None, 75, 155, 's2', ('Friend', 'Friend'), False),
    'j': ('neutral', None, False, False, None, 75, 155, 's2', ('Neutral', 'Neutral'), True),
    'k': ('outgoing friend', None, False, False, None, 75, 155, 's2', ('Friend', 'Neutral'), False),
    'l': ('incoming friend', None, False, False, None, 75, 155, 's2', ('Neutral', 'Friend'), True),
    'm': ('vehicle excluded', 'CNV_ScatterNoVehicle', False, False, 'exclude vehicles', 75, 155, 's1', None, False),
    'n': ('amount one', 'CNV_ScatterOne', False, False, 1, 75, 155, 's1', None, True),
    'o': ('half-second delay', 'CNV_ScatterDelay', False, False, 'delay', 75, 155, 's1', None, True),
    'p': ('swap', 'CNV_ScatterDelay', False, False, 'delay', 75, 155, 's1', None, True, 5.4),
}


def asset(source, tag, key):
    return re.search(rf'<{tag}\s+id="{key}".*?</{tag}>', source, re.S).group()


def clone(custom, remove, endpoint, scatter_edit):
    sage = Path(labpaths.SDK3) / 'SageXML'
    xml = (sage / 'Allied/Units' / (MIRAGE + '.xml')).read_text(encoding='utf-8')
    xml = xml.replace(f'"{MIRAGE}"', f'"{custom}"').replace(f'"{CANNON}"', f'"{custom}Weapon"')
    source = (sage / 'Allied/Props' / (MIRAGE + 'CannonNode.xml')).read_text(encoding='utf-8')
    base, node = (asset(source, 'GameObject', key) for key in (BASE, NODE))
    base = base.replace(BASE, custom + 'Base')
    original_base = base
    if scatter_edit == 'remove':
        node, edits = re.subn(r'\s*<WeaponScatterEffectUpdate\b.*?</WeaponScatterEffectUpdate>', '', node, flags=re.S)
        assert edits == 1
    elif scatter_edit == 'exclude vehicles':
        assert node.count('Exclude="AIRCRAFT"') == 1
        node = node.replace('Exclude="AIRCRAFT"', 'Exclude="AIRCRAFT VEHICLE"')
    elif scatter_edit == 'delay':
        stock = 'ScatterAmount="5" ScatterDelay="0.0s"'
        assert node.count(stock) == 1
        node = node.replace(stock, 'ScatterAmount="5" ScatterDelay="0.5s"')
    elif isinstance(scatter_edit, int):
        assert node.count('ScatterAmount="5"') == 1
        node = node.replace('ScatterAmount="5"', f'ScatterAmount="{scatter_edit}"')
    elif remove:
        base, edits = re.subn(r'\s*<LaserScatterUpdate\b[^>]*/>', '', base)
        assert edits == 1
    else:
        assert base.count('LaserLifetime="0.5s"') == 1
        base = base.replace('LaserLifetime="0.5s"', 'LaserLifetime="3s"')
    node = node.replace(NODE, custom + 'Node')
    extra, links = (), []
    weapons = (sage / 'GlobalData/Weapon.xml').read_text(encoding='utf-8')
    ocls = (sage / 'GlobalData/ObjectCreationLists.xml').read_text(encoding='utf-8')
    if endpoint:
        scatter = MIRAGE + 'CannonNode'
        end_ocl = 'OCL_' + END
        end = asset(source, 'GameObject', END).replace(END, custom + 'End').replace(BASE, custom + 'Base')
        scatter_weapon = (asset(weapons, 'WeaponTemplate', scatter)
                          .replace(end_ocl, custom + 'EndOCL').replace(scatter, custom + 'Scatter'))
        end_spawn = (asset(ocls, 'ObjectCreationList', end_ocl)
                     .replace(end_ocl, custom + 'EndOCL').replace(END, custom + 'End'))
        node = (node.replace(BASE, custom + 'SourceBase')
                .replace(f'WeaponTemplate="{scatter}"', f'WeaponTemplate="{custom}Scatter"'))
        extra = (original_base.replace(custom + 'Base', custom + 'SourceBase'), end, scatter_weapon, end_spawn)
        links = [f'GameObject:{custom}End', f'WeaponTemplate:{custom}Scatter',
                 f'ObjectCreationList:{custom}EndOCL']
    else:
        node = node.replace(BASE, custom + 'Base')
    weapon = asset(weapons, 'WeaponTemplate', CANNON)
    weapon = weapon.replace(CANNON, custom + 'Weapon').replace(OCL, custom + 'OCL')
    ocl = asset(ocls, 'ObjectCreationList', OCL)
    ocl = ocl.replace(OCL, custom + 'OCL').replace(NODE, custom + 'Node')
    xml = xml.replace('</AssetDeclaration>', '\n'.join((base, node, weapon, ocl, *extra, '</AssetDeclaration>')))
    return Unit(custom, xml, link=[f'WeaponTemplate:{custom}Weapon', f'ObjectCreationList:{custom}OCL',
                                   f'GameObject:{custom}Node', *links])


def mission():
    return Mission(name='CampLaserScat', map=probe_range, units=[], facts={})


def check(m, scene):
    m.ext = True
    (variant, custom, remove, endpoint, scatter_edit, offset, variant_dx, splash_owner,
     relation, splash_hit, *swap_at) = SCENES[scene]
    if custom is not None:
        m.units.append(clone(custom, remove, endpoint, scatter_edit))
    count_secondary_hits = isinstance(scatter_edit, int) or scatter_edit == 'delay'
    measure_primary = scatter_edit is not None or custom is None
    t = Test()
    p1 = m.player('p1')
    x, y = m.site('base gun')
    t.waypoints['Scatter view'] = x, y + 85
    setup = [('MAP_REVEAL_ALL_PERM', p1), ('MOVE_CAMERA_TO', 'Scatter view', 0.5, 0.0, 1.0, 1.0),
             ('SET_MILLISECOND_TIMER', 'Scatter fire', 5.0), ('SET_MILLISECOND_TIMER', 'Scatter cease', 6.5)]
    if swap_at:
        setup.append(('SET_MILLISECOND_TIMER', 'Scatter swap', swap_at[0]))
    if relation is not None:
        other = m.player(splash_owner)
        values = {'Neutral': 1, 'Friend': 2}
        for source, target, stance in zip((p1, other), (other, p1), relation):
            setup.append(('PLAYER_RELATES_PLAYER', source, target, (values[stance], 0.0, stance)))
    fire, cease = [], []
    # The swap scene uses the same delayed clone in both lanes.
    for lane, dx, attacker, gap, splash_side in (
            ('retail', -variant_dx, custom if swap_at else MIRAGE, 75, 's1'),
            (variant, variant_dx, custom or MIRAGE, offset, splash_owner)):
        node = NODE if attacker == MIRAGE else attacker + 'Node'
        end = END if attacker == MIRAGE else attacker + 'End'
        gun, aim, splash = (f'UNIT - Scatter {lane} {role}' for role in ('gun', 'aim', 'splash'))
        for key, name, dy, side in ((attacker, gun, 0, 'p1'), (TARGET, aim, 90, 's1'),
                                    (TARGET, splash, 90 + gap, splash_side)):
            m.put(key, 'base gun', dx, dy, side=side, role=name, name=name)
            setup.append(('UNIT_CHANGE_OBJECT_STATUS', name, 'NO_ATTACK', 1))
        fire += [('UNIT_CHANGE_OBJECT_STATUS', gun, 'NO_ATTACK', 0), ('NAMED_ATTACK_NAMED', gun, aim)]
        cease.append(('UNIT_CHANGE_OBJECT_STATUS', gun, 'NO_ATTACK', 1))
        counter = 'Scatter ' + lane
        m.spawns.add(end if endpoint else node)
        if measure_primary:
            counted(counter + ' primary', lane + ' primary HP', t, health=aim)
        else:
            t.areas[counter] = square(x + dx, y + 125, 95)
            if endpoint:
                counted(counter, lane + ' endpoints', t, template=end, area=counter, player=p1, most=2)
            else:
                counted(counter, lane + ' nodes', t, kind=kindof('INERT'), area=counter, player=p1, most=8)
        if not count_secondary_hits:
            counted(counter + ' HP', lane + ' splash HP', t, health=splash)
        else:
            # All three offsets are 75 from the primary and behind its line of fire.
            secondaries = [splash]
            for label, side_dx in (('west', -60), ('east', 60)):
                name = f'{splash} {label}'
                m.put(TARGET, 'base gun', dx + side_dx, 135, side=splash_side, role=name, name=name)
                setup.append(('UNIT_CHANGE_OBJECT_STATUS', name, 'NO_ATTACK', 1))
                secondaries.append(name)
            if swap_at and lane == variant:
                replacement = splash + ' replacement'
                t.waypoints[replacement] = x + dx, y + 90 + gap
                # 1: original present; 200 + HP: replacement present and original gone.
                t.counters.append(('Scatter swap target', 'swap target'))
                t.scripts += [
                    Script('Test - original present', [('NAMED_NOT_DESTROYED', splash)],
                           [('SET_COUNTER', 'Scatter swap target', 1)]),
                    Script('Test - replace untouched secondary', [('TIMER_EXPIRED', 'Scatter swap'),
                           ('UNIT_HEALTH', aim, 0, 100), ('NAMED_NOT_DESTROYED', splash),
                           *(('UNIT_HEALTH', name, 2, 100) for name in secondaries)], [
                           ('NAMED_DELETE', splash),
                           ('CREATE_NAMED_ON_TEAM_AT_WAYPOINT', replacement, TARGET, m.team(splash_side), replacement),
                           ('UNIT_CHANGE_OBJECT_STATUS', replacement, 'NO_ATTACK', 1)]),
                    Script('Test - replacement present', [('NAMED_DESTROYED', splash),
                           ('NAMED_NOT_DESTROYED', replacement)], [
                           ('SET_UNIT_HEALTH_PERCENTAGE_TO_COUNTER', replacement, 'Scatter swap target'),
                           ('INCREMENT_COUNTER', 200, 'Scatter swap target')], once=False),
                ]
                continue
            hits = counter + ' hits'
            t.counters.append((hits, lane + ' splash hits'))
            setup.append(('SET_COUNTER', hits, 0))
            t.scripts.extend(Script(f'Test - hurt {name}', [('UNIT_HEALTH', name, 0, 100)],
                                    [('INCREMENT_COUNTER', 1, hits)]) for name in secondaries)
    t.scripts[:0] = [Script('Test - scatter setup', [], setup),
                    Script('Test - scatter fire', [('TIMER_EXPIRED', 'Scatter fire')], fire),
                    Script('Test - scatter cease', [('TIMER_EXPIRED', 'Scatter cease')], cease)]
    if measure_primary:
        t.expect = [(lane + ' primary HP', 0, 'ever<=', 99, 11) for lane in ('retail', variant)]
    if not count_secondary_hits:
        op, hp = ('ever<=', 99) if splash_hit else ('==', 100)
        t.expect += [('retail splash HP', 0, 'ever<=', 99, 11), (variant + ' splash HP', 0, op, hp, 11)]
    if swap_at:
        t.expect.append(('swap target', 0, 'ever>=', 200, 11))
    t.bench = [('bench_watch', dict(seconds=11, every=.15 if swap_at else .25, sheet=False, lines=len(t.counters)))]
    return t


MISSION = {'engine_laserscatter': mission}
CHECKS = {'engine_laserscatter': {v: (lambda m, v=v: check(m, v)) for v in SCENES}}
