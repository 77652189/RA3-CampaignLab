"""X26: read team button readiness before loading, while loaded, and after unloading.

The three source calls use Command_DisguisedEvacuate on Sudden Transport teams.
Predict that a loaded transport answers ready, an empty one does not, and a
team with a loaded and an empty transport passes the partial test. The cargo
status and named survival counters verify the inputs independently.
"""
from modkit import benchscript as s8
from maps import probe_border
from modkit.parts import Mission, Script, Test

BUTTON = 'Command_DisguisedEvacuate'
BOX = 'JapanLightTransportVehicle'
MAN = 'SovietAntiInfantryInfantry'
LANES = (('Loaded', 0), ('Empty', 300), ('Mixed', 600))


def mission(side='p1'):
    m = Mission(name='CampPartReady', map=probe_border, units=[], facts={})
    if side == 's1':
        m.sides[side] = {'playerFaction': 'PlayerTemplate:Japan',
                         'aiPersonality': 'AIPersonalityDefinition:HuntPersonality'}
        m.ext = True
    for role, dx in LANES:
        team = m.crew(role, side)
        m.put(BOX, 'stop row', dx, 0, name='X26 ' + role, role=role, side=side,
              props={'originalOwner': team})
        if role != 'Empty':
            crew = m.crew(role + 'Crew', side)
            m.put(MAN, 'stop row', dx, -105, name='X26 ' + role + ' crew',
                  role=role + 'Crew', side=side, props={'originalOwner': crew})
    m.put(BOX, 'stop row', 750, 0, name='X26 Mixed Empty', role='MixedEmpty', side=side,
          props={'originalOwner': m.teams['Mixed']})
    m.crew('Absent', side)
    return m


def check(m, side='p1', other='s1'):
    t = Test()
    t.scripts.append(Script('Test - reveal and clock', [],
        [('MAP_REVEAL_ALL_PERM', m.player('p1'))]))
    t.counters.append(('X26Frame', '帧'))
    t.scripts.append(Script('Test - clock', [], [('INCREMENT_COUNTER', 1, 'X26Frame')], once=False))
    loaded = ('Loaded', 'Mixed')
    s8.at(t, 'load', 3, [('TEAM_GARRISON_SPECIFIC_BUILDING_INSTANTLY', m.teams[role + 'Crew'],
                        m.role(role).name) for role in loaded])
    s8.at(t, 'unload', 8, [('NAMED_USE_COMMANDBUTTON_ABILITY', m.role(role).name, BUTTON)
                         for role in loaded])
    s8.total(t, 'X26Cargo', '载', [(1 << i, ('UNIT_HAS_OBJECT_STATUS',
        m.role(role + 'Crew').name, 'ENCLOSED')) for i, role in enumerate(loaded)])
    queries = [(side, 'Loaded'), (side, 'Empty'), (side, 'Mixed'), (other, 'Loaded'), (side, 'Absent')]
    s8.total(t, 'X26Ready', '备', [(1 << i, ('SKIRMISH_COMMAND_BUTTON_READY_PARTIAL',
        m.player(owner), m.teams[role], BUTTON)) for i, (owner, role) in enumerate(queries)])
    live = [(1 << i, ('NAMED_NOT_DESTROYED', m.role(role).name))
            for i, role in enumerate(('Loaded', 'Empty', 'Mixed', 'MixedEmpty', 'LoadedCrew', 'MixedCrew'))]
    if side == 's1':
        live += [(1 << i, ('TEAM_COMPARE_NUM_MEMBERS', m.teams[role], 2, count))
                 for i, (role, count) in enumerate((('Loaded', 1), ('Empty', 1), ('Mixed', 2)), 6)]
    s8.total(t, 'X26Alive', '活', live)
    t.expect = [('帧', 0, 'ever>=', 165), ('活', 0, 'ever==', sum(weight for weight, _ in live)),
                ('载', 0, 'ever==', 3), ('备', 0, 'ever==', 5)]
    s8.watch(t, 17, every=0.5)
    return t


MISSION = {'engine_partial_ready': mission, 'engine_partial_ai': lambda: mission('s1')}
CHECKS = {'engine_partial_ready': {'a': check},
          'engine_partial_ai': {'b': lambda m: check(m, 's1', 'p1')}}
