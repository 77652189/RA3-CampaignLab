"""EngineerContain four routes, using ordinary scripted entry (not INSTANTLY).

Retail GenericEngineerContain admits the three engineers; RepairAlliesEngineerContain adds Relationship=ALLIES.
Four lanes (neutral / enemy / ally / refused), each a target and an engineer 180 south of it; the engineers are
sent in at mission second 10, so loading cannot swallow the baseline. s1 / s2 credits are held at zero (the first
run saw their computer players repair: plants +~1 %/s, turret +~1.6 %/s; refused tower 50->100).
Each row = target HP % + 1000 owner digit + 10000 if the engineer still lives. Owner digit 'p1': the player owns
the target (capture); 'kept': the target is no longer its own side's (e and f: neutral counts too).

Every scene is one row of SCENES; check() runs them all. Per lane: target, its side, engineer, start HP %, the
row expected at s30-s34. Exact entry / arrival timing is INFERRED in every scene; ReplaceWith / bridge repair
are outside this slice, and these checks do not register the whole module as benched.

Bench (PASS unless noted; first window = the baseline before entry):
  a 2026-11-10  s1-s11 all 10050; s12-s38 1050 / 1050 / 100 / 10050 -- captures keep HP, repair keeps the owner
  b 2026-11-10  s1-s11 10100 / 10100 / 10100 / 10050; s12-s37 10100 x3 / 100 -- full-health allies refuse, live
  c 2026-11-10  s1-s11 baseline; s12-s38 100 / 100 / 100 / 10100 -- three nations repair half-health allies
  d 2026-11-10  s1-s11 all 10050; s12-s37 all 1050 -- Soviet / Japan capture (their pistols held: NO_ATTACK)
  e 2026-11-11  s1-s11 baseline; s12 100 / 10050 / 100 / 10100; s13-s37 final (the Soviet one sample later)
  f 2026-11-11  s1-s37 exactly the four rows: full-health allied and half-health hostile defences refuse
"""
from maps import probe_range
from modkit.parts import NOT, Mission, Script, Test, counted

LANES = ('neutral', 'enemy', 'ally', 'refused')
PLANT, TOWER = 'AlliedPowerPlant', 'SovietBaseDefenseGround'
AE, SE, JE = 'AlliedEngineer', 'SovietEngineer', 'JapanEngineer'
# scene: ((target, side, engineer, start HP %, expected row) per lane, owner digit, NO_ATTACK on lane role + these
# suffixes besides the refused target)
SCENES = {
    'a': (((PLANT, 'neutral', AE, 50, 1050), (PLANT, 's1', AE, 50, 1050), (PLANT, 's2', AE, 50, 100),
           (TOWER, 's1', AE, 50, 10050)), 'p1', ()),
    'b': (((PLANT, 's2', AE, 100, 10100), (PLANT, 's2', SE, 100, 10100), (PLANT, 's2', JE, 100, 10100),
           (PLANT, 's2', AE, 50, 100)), 'p1', ()),
    'c': (((PLANT, 's2', AE, 50, 100), (PLANT, 's2', SE, 50, 100), (PLANT, 's2', JE, 50, 100),
           (PLANT, 's2', AE, 100, 10100)), 'p1', ()),
    'd': (((PLANT, 'neutral', SE, 50, 1050), (PLANT, 's1', SE, 50, 1050), (PLANT, 'neutral', JE, 50, 1050),
           (PLANT, 's1', JE, 50, 1050)), 'p1', (' man',)),
    'e': (((TOWER, 's2', AE, 50, 100), (TOWER, 's2', SE, 50, 100), (TOWER, 's2', JE, 50, 100),
           (TOWER, 's2', AE, 100, 10100)), 'kept', ('', ' man')),
    'f': (((TOWER, 's2', SE, 100, 10100), (TOWER, 's2', JE, 100, 10100), (TOWER, 's1', SE, 50, 10050),
           (TOWER, 's1', JE, 50, 10050)), 'kept', ('', ' man')),
}


def mission():
    m = Mission(name='CampEngineer', map=probe_range, units=[])
    for (role, lane), (target, side, *_) in zip(zip(LANES, ('base', 'high', 'order', 'removed')), SCENES['a'][0]):
        m.put(target, lane + ' gun', side=side, role=role, name='Engineer ' + role)
        m.put(AE, lane + ' gun', 0, -180, role=role + ' man', name='Man ' + role)
    return m


def check(m, v='a'):
    rows, owner, hold = SCENES[v]
    for role, (target, side, engineer, _, _) in zip(LANES, rows):
        r, man = m.role(role), m.role(role + ' man')
        r.template, r.side = m.find(r.name).template, m.find(r.name).side = target, side
        man.template = m.find(man.name).template = engineer
    t = Test()
    p, ally = m.player('p1'), m.player('s2')
    t.scripts = [Script('Test - start', [], [
        ('MAP_REVEAL_ALL_PERM', p),
        ('PLAYER_RELATES_PLAYER', p, ally, (2, 0.0, 'Friend')),
        ('PLAYER_RELATES_PLAYER', ally, p, (2, 0.0, 'Friend')),
        ('UNIT_CHANGE_OBJECT_STATUS', m.role('refused').name, 'NO_ATTACK', 1),
        ('SET_MILLISECOND_TIMER', 'Engineer enter', 10.0),
        *[('UNIT_SET_HEALTH', m.role(role).name, float(row[3])) for role, row in zip(LANES, rows)],
        *[('UNIT_CHANGE_OBJECT_STATUS', m.role(role + k).name, 'NO_ATTACK', 1) for role in LANES for k in hold]]),
        Script('Test - no repair budget', [], [
            ('PLAYER_SET_MONEY', m.player(side), 0) for side in ('s1', 's2')], once=False),
        Script('Test - enter', [('TIMER_EXPIRED', 'Engineer enter')], [
            ('NAMED_GARRISON_SPECIFIC_BUILDING', m.role(role + ' man').name, m.role(role).name)
            for role in LANES])]
    for role, row in zip(LANES, rows):
        c, target, man = 'Eng ' + role, m.role(role).name, m.role(role + ' man').name
        owned = (('NAMED_OWNED_BY_PLAYER', p, target) if owner == 'p1'
                 else ('NAMED_OWNED_BY_PLAYER', m.player(row[1]), target, NOT))
        counted(c, role, t, health=target)
        t.scripts += [
            Script('Test - owner ' + role, [owned], [('INCREMENT_COUNTER', 1000, c)], once=False),
            Script('Test - alive ' + role, [('NAMED_NOT_DESTROYED', man)],
                   [('INCREMENT_COUNTER', 10000, c)], once=False)]
    t.expect = [(role, 30, '==', row[4], 34) for role, row in zip(LANES, rows)]
    t.bench = [('bench_watch', dict(seconds=36, every=1, sheet=False, lines=4))]
    return t


MISSION = {'engine_engineer': mission}
CHECKS = {'engine_engineer': {v: (lambda m, v=v: check(m, v)) for v in SCENES}}
