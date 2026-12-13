"""X20: three two-tank teams with passive enemy targets.

Prediction: during sleep the ordered teams leave targets untouched, while the
untreated team fires. The woken team resumes firing and the sleeping team
stays quiet. Each counter is a persistent two-bit mask for the first observed
damage to each target. The last counter records the sleep and wake phases.
"""
from modkit.parts import Script, Test, status
from modkit import benchscript as s8

ROWS = {'Sleep': (3900, '休眠'), 'Wake': (4350, '唤醒'), 'Control': (4800, '对照')}
LANES = (650, 1450)
TANK = s8.TANK


def _name(row, i, part):
    return f'CNV Sleep {row} {i} {part}'


def mission(name='CampSleep'):
    m = s8.border_mission(name)
    for row, (y, _) in ROWS.items():
        team = m.crew(row)
        for i, x in enumerate(LANES):
            s8.put(m, TANK, x, y, angle=0.0, name=_name(row, i, 'Tank'),
                   role=f'{row} tank {i}', props={'originalOwner': team})
            s8.put(m, TANK, x + 120, y, angle=3.141593, name=_name(row, i, 'Target'),
                   role=f'{row} target {i}', side='s1')
    return m


def attack(m, named=False):
    t = Test()
    action = 'NAMED_SET_SLEEP_STATUS' if named else 'TEAM_SET_SLEEP_STATUS'
    subject = {row: _name(row, 0, 'Tank') if named else m.teams[row] for row in ('Sleep', 'Wake')}
    quiet = [('UNIT_CHANGE_OBJECT_STATUS', _name(row, i, 'Target'), status('NO_ATTACK'), 1)
             for row in ROWS for i in range(len(LANES))]
    quiet += [(action, name, 1) for name in subject.values()]
    t.scripts.append(Script('Test - apply sleep', [], quiet + [('SET_COUNTER', 'CNV_SleepPhase', 1)]))
    s8.at(t, 'wake', 10.0, [(action, subject['Wake'], 0),
                             ('SET_COUNTER', 'CNV_SleepPhase', 2)])
    for row, (_, caption) in ROWS.items():
        counter = f'CNV_Sleep{row}'
        t.counters.append((counter, caption))
        for i in range(len(LANES)):
            target = _name(row, i, 'Target')
            t.scripts.append(Script(f'Test - {row} target {i}', [('UNIT_HEALTH', target, 0, 100)],
                                    [('INCREMENT_COUNTER', 1 << i, counter)]))
    t.counters.append(('CNV_SleepPhase', '阶段'))
    s8.watch(t, 24.0)
    return t


def named(m):
    """Only the first Guardian in each ordered team should sleep. Only one is woken after ten seconds."""
    return attack(m, named=True)


MISSION = {'engine_team_sleep': mission}
CHECKS = {'engine_team_sleep': {'attack': attack, 'named': named}}
