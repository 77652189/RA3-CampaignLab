"""Compare stock and module-off beacons for the human and another player.

Predict four live objects, with only the hostile stock beacon hidden from
the human after the map is revealed. Discovery is sampled separately
because its latch may disagree with the current drawable visibility.
"""
import re
from pathlib import Path

import labpaths
from maps import probe_range
from parts import Mission, Script, Test, Unit


STOCK = 'MultiplayerBeacon'
CONTROL = 'CNVX58BeaconOff'
FRIEND = (2, 0.0, 'Friend')
ENEMY = (0, 0.0, 'Enemy')
ARMS = (
    ('own stock', STOCK, 'p1', -100, -90, 1),
    ('own off', CONTROL, 'p1', 100, -90, 2),
    ('enemy stock', STOCK, 's1', -100, 90, 4),
    ('enemy off', CONTROL, 's1', 100, 90, 8),
)


def mission(swapped=False, name=None):
    source = Path(labpaths.SDK3) / 'SageXML/Neutral/Props/MultiplayerBeacon.xml'
    beacon, end, _ = source.read_text(encoding='ascii').partition('</GameObject>')
    xml = (beacon + end + '\n</AssetDeclaration>').replace(f'id="{STOCK}"', f'id="{CONTROL}"', 1)
    xml, removed = re.subn(r'\s*<SelectiveVisibilityBehavior\b[^>]*/>', '', xml)
    assert removed == 1
    name = name or ('CampBeaconSwap' if swapped else 'CampBeaconView')
    m = Mission(name=name, map=probe_range, units=[Unit(CONTROL, xml)])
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


def check(m):
    t, player = Test(), m.player('p1')
    t.counters = [('X58Alive', '存活位'), ('X58Seen', '发现位')]
    t.scripts = [
        Script('Test - reveal', [], [('MAP_REVEAL_ALL_PERM', player)]),
        Script('Test - clear', [], [('SET_COUNTER', 'X58Alive', 0), ('SET_COUNTER', 'X58Seen', 0)],
               once=False),
    ]
    for role, _, _, _, _, bit in ARMS:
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


def relation_check(m, observer_to_owner, owner_to_observer):
    """Keep the observer and framing fixed while explicitly setting both directions."""
    t = check(m)
    player, other = m.player('p1'), m.player('s1')
    t.scripts[0].do[:0] = [
        ('PLAYER_RELATES_PLAYER', player, other, observer_to_owner),
        ('PLAYER_RELATES_PLAYER', other, player, owner_to_observer),
    ]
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
