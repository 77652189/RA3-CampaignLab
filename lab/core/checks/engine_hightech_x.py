"""High Technology. Predict the owner's upgrade on grant (a passive protocol),
no spread to an ally, and a working direct-upgrade control. Separate the
scripted cast from the grant to distinguish activation on cast from grant.
"""
from modkit import benchscript as s8
from modkit.model import status
from modkit.parts import Script, Test


POWER = 'SpecialPowerHighTechnology'
UPGRADE = 'Upgrade_AlliedHighTechnology'


def check(m, cast_first=False):
    t = Test()
    sides = m.facts['witness sides']
    caster, _, control = [m.player(side) for side in sides]
    t.scripts.append(Script('Test - setup', [], [('MAP_REVEAL_ALL_PERM', caster)] +
                            [('UNIT_CHANGE_OBJECT_STATUS', f'HighTech {side}', 'NO_ATTACK', 1) for side in sides]))
    s8.frames(t, 'Frame', 'Frame', [])
    for frame, action in (
        (90, ('GIVE_PLAYER_UPGRADE', control, UPGRADE)),
        (300 if cast_first else 180, ('PLAYER_GRANT_SPECIAL_POWER', POWER, caster)),
        (180 if cast_first else 300, ('PLAYER_FIRE_SPECIAL_POWER_AT_WAYPOINT', caster, POWER, m.mark('cast'))),
    ):
        t.scripts.append(Script(f'Test - frame {frame}', [('COUNTER', 'Frame', 2, frame)], [action]))
    t.scripts.append(Script('Test - observe cast', [('PLAYER_TRIGGERED_SPECIAL_POWER', caster, POWER)],
                            [('SET_FLAG', 'Cast seen', 1)]))
    s8.total(t, 'Living', 'Living', [(1 << i, ('NAMED_NOT_DESTROYED', f'HighTech {side}'))
                                    for i, side in enumerate(sides)])
    s8.total(t, 'Upgraded', 'Upgraded', [(1 << i, ('UNIT_HAS_OBJECT_STATUS', f'HighTech {side}',
                                                 status('WEAPON_UPGRADED_01'))) for i, side in enumerate(sides)])
    s8.total(t, 'Protocol', 'Protocol', [
        (1, ('SKIRMISH_SPECIAL_POWER_READY', caster, POWER)),
        (2, ('FLAG', 'Cast seen', 1)),
        (4, ('PLAYER_HAS_PLAYER_TECH', caster, 'PlayerTech_Allied_HighTechnology')),
    ])
    s8.watch(t, 26)
    return t


def cast_first(m):
    return check(m, cast_first=True)


CHECKS = {'engine_hightech_x': {'native': check, 'early': cast_first}}
