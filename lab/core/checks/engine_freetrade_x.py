"""Free Trade: three independent ore lines, one grant, then one scripted cast.

Predict a 250-credit baseline and a 25% / 5% bonus for the owner / ally
once the protocol takes effect. The enemy's own wallet is the control.
Grant and cast are separated to distinguish a passive effect from a cast.
"""
from modkit import benchscript as s8
from modkit.parts import Script, Test


POWER = 'SpecialPowerAlliedFreeTrade'
LABELS = ('施方协议及资金', '盟友资金', '对照资金')
GRANT, CAST = 660, 1200


def check(m):
    t = Test()
    lanes = m.facts['ore lanes']
    players = [m.player(side) for side in lanes]
    caster = players[0]
    t.scripts.append(Script('Test - setup', [], [('MAP_REVEAL_ALL_PERM', caster)] +
                            [('PLAYER_SET_MONEY', player, 0) for player in players]))
    s8.frames(t, 'Frame', '帧数', [])
    for frame, action in [
        (GRANT, ('PLAYER_GRANT_SPECIAL_POWER', POWER, caster)),
        (CAST, ('PLAYER_FIRE_SPECIAL_POWER_AT_WAYPOINT', caster, POWER, m.mark('cast'))),
    ]:
        t.scripts.append(Script(f'Test - at {frame}', [('COUNTER', 'Frame', 2, frame)], [action]))
    t.scripts.append(Script('Test - observe cast', [('PLAYER_TRIGGERED_SPECIAL_POWER', caster, POWER)],
                            [('SET_FLAG', 'Cast seen', 1)]))
    for side, player, label in zip(lanes, players, LABELS):
        counter = f'{side} wallet'
        t.counters.append((counter, label))
        t.scripts.append(Script(f'Test - {counter}', [],
                                [('SET_PLAYER_MONEY_TO_COUNTER', player, counter)], once=False))
    # Four HUD lines fit. Use the high digit of the caster's wallet for protocol bits.
    for bit, condition in [
        (1, ('SKIRMISH_SPECIAL_POWER_READY', caster, POWER)),
        (2, ('FLAG', 'Cast seen', 1)),
        (4, ('PLAYER_HAS_PLAYER_TECH', caster, 'PlayerTech_ProductionBonus_Allies')),
    ]:
        t.scripts.append(Script(f'Test - protocol {bit}', [condition],
                                [('INCREMENT_COUNTER', bit * 10000, f'{lanes[0]} wallet')], once=False))
    s8.watch(t, 110, every=1)
    return t


CHECKS = {'engine_freetrade_x': {'native': check}}
