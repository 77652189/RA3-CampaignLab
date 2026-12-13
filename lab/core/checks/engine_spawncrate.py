"""Predict a listed MP crate in the open lane, none with a blocker or without the module.

Three preplaced MP crates calibrate the same neutral template-in-area conditions.
The open lanes cover a neutral and a player-owned host. The bench did not
observe any new crate, so the spawn trigger and blocking filter remain gaps.
"""
from types import SimpleNamespace

from modkit import benchscript as s8
from checks.engine_objectbatch import clone, remove
from maps import island, probe_range
from modkit.parts import Mission, Script, Test, square


HOST = 'GenericCrateSpawner'
OFF = 'CNVXCrateSpawnerOff'
CRATES = ('MoneyCrateMP', 'VeterancyCrateMP', 'HealCrateMP')
LANES = ('switch', 'low', 'high')
BLOCKER = 'SovietAntiInfantryInfantry'
AREA_COUNT = 'PLAYER_HAS_COMPARISON_UNIT_TYPE_IN_TRIGGER_AREA'


def mission():
    off = clone(f'Neutral/Units/{HOST}.xml', HOST, OFF)
    remove(off, 'SpawnCrateUpdate')
    probe_map = SimpleNamespace(**vars(probe_range))
    probe_map.PLAYERS = {**probe_range.PLAYERS, **island.NEUTRAL}
    m = Mission(name='CampXCrateOwn', map=probe_map, units=[off])
    for lane, template in zip(LANES, (HOST, HOST, OFF)):
        m.put(template, lane + ' gun', side='neutral', name=lane + ' host')
    m.put(BLOCKER, 'low gun', side='neutral', name='crate blocker')
    m.put(HOST, 'base gun', side='p1', name='player host')
    for i, template in enumerate(CRATES):
        m.put(template, 'order gun', (i - 1) * 40, side='neutral', role=template, name=template)
    return m


def check(m):
    t = Test()
    t.scripts.append(Script('Test - reveal', [], [('MAP_REVEAL_ALL_PERM', m.player())]))
    neutral = m.player('neutral')
    for lane in (*LANES, 'order', 'base'):
        t.areas[lane] = square(*m.site(lane + ' gun'), 75)
    counts = {lane: [(2**(i + 3 * owner), (AREA_COUNT, player, 3, 1, template, lane))
                     for owner, player in enumerate((neutral, m.player()))
                     for i, template in enumerate(CRATES)] for lane in t.areas}
    # Witness bits 0–3: three hosts and the blocker; 4–6: preplaced crates; 7: player host.
    s8.total(t, 'CrateWitness', '旁证',
             [(weight, ('NAMED_NOT_DESTROYED', name)) for weight, name in
              zip((1, 2, 4, 8), [lane + ' host' for lane in LANES] + ['crate blocker'])]
             + [(16 * weight, cond) for weight, cond in counts['order'][:3]]
             + [(128, ('NAMED_NOT_DESTROYED', 'player host'))])
    for lane, label in zip(LANES, ('空地', '堵位', '删件')):
        # The open display packs the second lane's six bits above the first lane's.
        extra = [(64 * weight, cond) for weight, cond in counts['base']] if lane == 'switch' else []
        s8.total(t, 'Crate' + lane, label, counts[lane] + extra)
    t.expect = [('旁证', 0, '==', 255), ('空地', 0, 'ever>', 0),
                ('堵位', 0, '==', 0), ('删件', 0, '==', 0)]
    s8.watch(t, 35, 1)
    return t


MISSION = {'engine_spawncrate': mission}
CHECKS = {'engine_spawncrate': {'b': check}}
