"""E192: retail civilian AnimalAIUpdate near/far threat and deletion control.

BaseCivilian declares FleeRadius=300, blind radius=75, wander radius=30,
normal/panic speeds=17/75. Retain these values and the complete female host.
Replace the inherited AI container identically, except remove AnimalAIUpdate
in Off. No movement order, damage or synthetic panic status is injected.
Near/Off have a stationary enemy 100 east; Far has one 700 east. All live
on isolated pads. Prediction: by f240 Near has left its 100-half-side start
square, Off/Far have not; all six units survive. Four HUD lines freeze
frame / ever-left bits (Near=1,Off=2,Far=4) / live bits / initial-area bits.
Random wander, threat qualification and exact flee time are unmeasured;
the predicted distinction is not evidence until the named bench runs.
MEASURED first a: f240=240/0/7/7, no lane left; original prediction stays.
engine_animalfire_e:a adds actual gunfire at adjacent power plants from f45,
with ext observation enabled. Live bits add 8/16/32 only after each plant
has lost health AND reports the conscript as damage source. Predict gate63.
This tests a firing-threat prerequisite, not damage to the civilians.
MEASURED firing a: f240=240/0/7/7 too; the legal-hit prerequisite FAILED.
Two runs do not establish flee behavior or absence of an effect. No model
rule added. Firing acceptance/aim readiness and flee trigger remain gaps;
same input paused, hypothesis table and observations: work/re/e/e192_animal.md.
"""
import re
from pathlib import Path

import labpaths
from maps import probe_range
from modkit.model import Mission, Script, Test, Unit, square


def mission(firing=False):
    m = Mission(name='CampAnimalE', map=probe_range, units=[])
    m.ext = firing
    root = Path(labpaths.SDK3) / 'SageXML'
    source = (root / 'Civilian/Units/CivilianFemale01.xml').read_text(encoding='utf-8-sig')
    base = (root / 'BaseObjects/BaseCivilian.xml').read_text(encoding='utf-8-sig')
    animal = re.search(r'<AnimalAIUpdate\b[^>]*/>', base).group()
    for tag, site, distance in [('Near', 'base gun', 100), ('Off', 'order gun', 100),
                                ('Far', 'removed gun', 700)]:
        ident = 'CNVE192' + tag
        xml = source.replace('id="CivilianFemale1"', f'id="{ident}"', 1)
        ai = '<AI xmlns:xai="uri:ea.com:eala:asset:instance" xai:joinAction="Replace">'
        ai += (animal if tag != 'Off' else '') + '</AI>'
        xml = xml.replace('</GameObject>', ai + '</GameObject>')
        m.units.append(Unit(ident, xml))
        m.put(ident, site, role=tag, name='E192 ' + tag)
        m.put('SovietAntiInfantryInfantry', site, distance, 0, side='s1',
              role=tag + ' enemy', name='E192 ' + tag + ' enemy')
        m.waypoint(tag, 'E192 start ' + tag, site)
        if firing:
            m.put('AlliedPowerPlant', site, distance, 140, role=tag + ' target',
                  name='E192 ' + tag + ' target')
    return m


def check(m, firing=False):
    t = Test()
    t.counters = [('E192Frame', 'frame'), ('E192Left', 'left'),
                  ('E192Live', 'live'), ('E192Start', 'start')]
    t.scripts = [Script('Test - clock', [('COUNTER', 'E192Frame', 0, 240)],
        [('INCREMENT_COUNTER', 1, 'E192Frame')], once=False),
        Script('Test - reveal', [], [('MAP_REVEAL_ALL_PERM', m.player('p1'))])]
    for tag, bit in [('Near', 1), ('Off', 2), ('Far', 4)]:
        name, enemy = m.role(tag).name, m.role(tag + ' enemy').name
        area = 'E192 start ' + tag
        t.areas[area] = square(*m.point(tag), 100)
        t.scripts += [
            Script('Test - quiet ' + tag, [], [
                ('UNIT_CHANGE_OBJECT_STATUS', enemy, 'NO_ATTACK', 1),
                ('UNIT_CHANGE_OBJECT_STATUS', enemy, 'IMMOBILE', 1)]),
            Script('Test - left ' + tag, [('COUNTER', 'E192Frame', 0, 241),
                ('NAMED_NOT_DESTROYED', name), ('NAMED_INSIDE_AREA', name, area, 'NOT')],
                [('INCREMENT_COUNTER', bit, 'E192Left')]),
            Script('Test - live ' + tag, [('COUNTER', 'E192Frame', 2, 240),
                ('NAMED_NOT_DESTROYED', name), ('NAMED_NOT_DESTROYED', enemy)],
                [('INCREMENT_COUNTER', bit, 'E192Live')]),
            Script('Test - start ' + tag, [('COUNTER', 'E192Frame', 2, 240),
                ('NAMED_INSIDE_AREA', name, area)], [('INCREMENT_COUNTER', bit, 'E192Start')])]
        if firing:
            target = m.role(tag + ' target').name
            t.scripts += [
                Script('Test - fire ' + tag, [('COUNTER', 'E192Frame', 2, 45)], [
                    ('UNIT_CHANGE_OBJECT_STATUS', enemy, 'NO_ATTACK', 0),
                    ('NAMED_ATTACK_NAMED', enemy, target)]),
                Script('Test - legal hit ' + tag, [('NAMED_NOT_DESTROYED', target),
                    ('UNIT_HEALTH', target, 0, 100),
                    ('NAMED_ATTACKED_BY_OBJECTTYPE', target, 'SovietAntiInfantryInfantry')],
                    [('INCREMENT_COUNTER', 8 * bit, 'E192Live')])]
    t.expect = [('frame', 0, 'ever==', 240), ('left', 0, 'ever==', 1),
                ('live', 0, 'ever==', 63 if firing else 7), ('start', 0, 'ever==', 6)]
    t.bench = [('bench_watch', dict(seconds=100, every=1, sheet=False, lines=4, until='c1>=240'))]
    return t


def check_wander(m):
    """A587: the module's wander (WanderUpdateTimer 1 s, WanderPercentage 25, 15-50 away) left no trace in a's 100
    square. A half-side 8 square instead: bits Near 1 / Off 2 / Far 4 once one is out of it, frames Near / Far stand
    in it. Predicted: Near and Far out within 240 (no wander in 16 tries of 25 % is 1 %), Off never: wleft 5."""
    t = Test()
    t.counters = [('A587Frame', 'frame'), ('A587Left', 'wleft'), ('A587In1', 'nearin'), ('A587In4', 'farin')]
    t.scripts = [Script('Test - clock', [('COUNTER', 'A587Frame', 0, 240)],
        [('INCREMENT_COUNTER', 1, 'A587Frame')], once=False)]
    for tag, bit in [('Near', 1), ('Off', 2), ('Far', 4)]:
        name, enemy, area = m.role(tag).name, m.role(tag + ' enemy').name, 'A587 home ' + tag
        t.areas[area] = square(*m.point(tag), 8)
        t.scripts += [
            Script('Test - quiet ' + tag, [], [('UNIT_CHANGE_OBJECT_STATUS', enemy, 'NO_ATTACK', 1),
                                               ('UNIT_CHANGE_OBJECT_STATUS', enemy, 'IMMOBILE', 1)]),
            Script('Test - out ' + tag, [('COUNTER', 'A587Frame', 0, 241), ('NAMED_INSIDE_AREA', name, area, 'NOT')],
                   [('INCREMENT_COUNTER', bit, 'A587Left')])]
        if tag != 'Off':    # counters by bit: 'A587NearIn' would read as a step of arm Near alone (contract.arm_drift)
            t.scripts.append(Script('Test - in ' + tag, [('COUNTER', 'A587Frame', 0, 240),
                ('NAMED_INSIDE_AREA', name, area)], [('INCREMENT_COUNTER', 1, f'A587In{bit}')], once=False))
    t.expect = [('frame', 0, 'ever==', 240), ('wleft', 0, 'ever==', 5)]
    t.bench = [('bench_watch', dict(seconds=100, every=1, sheet=False, lines=4, until='c1>=240'))]
    return t


# A546 (2026-12-04): what E192 left -- the civilian was p1's (retail civilians are
# PlyrCivilian's) and nothing touched it. Lanes (tag, pad, owner, how), bit 1, 2, 4 ..
# by order; the enemy is a conscript 100 east (300 east for walk). quiet: NO_ATTACK and
# IMMOBILE; shot: from f45 ordered to attack the civilian (MaxHealth 1000); dmg: f45
# NAMED_DAMAGE 50 of its 200; walk: from f45 walks onto the civilian, NO_ATTACK.
# Off: no AnimalAIUpdate. MEASURED civ:a 240/0/0/15: BaseCivilian is UNATTACKABLE (and
# AK47 hurts ENEMIES only), so no conscript ever hurts one; ownership alone does not flee.
# MEASURED dmg:a 240/0/19/31 (predicted left 3): script damage, its owner either way, and
# an enemy walking onto it scare none. Untested: damage from a weapon with a source object.
LANES = {'engine_animalciv_e': [('Civ', 'base gun', 'civ', 'quiet'), ('Hit', 'order gun', 'p1', 'shot'),
                                ('CivHit', 'removed gun', 'civ', 'shot'), ('Off', 'switch gun', 'p1', 'shot')],
         'engine_animaldmg_e': [('Dmg', 'base gun', 'p1', 'dmg'), ('CivDmg', 'order gun', 'civ', 'dmg'),
                                ('Walk', 'removed gun', 'p1', 'walk'), ('CivWalk', 'high gun', 'civ', 'walk'),
                                ('Off', 'switch gun', 'p1', 'dmg')]}
EXPECT = {'engine_animalciv_e': (0, 0, 15), 'engine_animaldmg_e': (0, 19, 31)}


def mission_civ(build):
    m = Mission(name='CampAnimal' + build[13].upper(), map=probe_range, units=[])
    root = Path(labpaths.SDK3) / 'SageXML'
    source = (root / 'Civilian/Units/CivilianFemale01.xml').read_text(encoding='utf-8-sig')
    animal = re.search(r'<AnimalAIUpdate\b[^>]*/>',
                       (root / 'BaseObjects/BaseCivilian.xml').read_text(encoding='utf-8-sig')).group()
    ns = 'xmlns:xai="uri:ea.com:eala:asset:instance" xai:joinAction="Replace"'
    for tag, site, side, how in LANES[build]:
        ident = 'CNVA546' + tag
        body = f'<Body {ns}><ActiveBody id="DefaultBody" MaxHealth="1000.0" /></Body>' if how == 'shot' else ''
        ai = f'<AI {ns}>' + (animal if tag != 'Off' else '') + '</AI>'
        xml = source.replace('id="CivilianFemale1"', f'id="{ident}"', 1)
        m.units.append(Unit(ident, xml.replace('</GameObject>', ai + body + '</GameObject>')))
        m.put(ident, site, side=side, role=tag, name='A546 ' + tag)
        m.put('SovietAntiInfantryInfantry', site, 300 if how == 'walk' else 100, 0, side='s1',
              role=tag + ' enemy', name='A546 ' + tag + ' enemy')
        m.waypoint(tag, 'A546 start ' + tag, site)
    return m


def check_civ(m, build):
    t = Test()
    t.counters = [('A546Frame', 'frame'), ('A546Left', 'left'), ('A546Hurt', 'hurt'),
                  ('A546Live', 'live')]
    t.scripts = [Script('Test - clock', [('COUNTER', 'A546Frame', 0, 240)],
        [('INCREMENT_COUNTER', 1, 'A546Frame')], once=False),
        Script('Test - reveal', [], [('MAP_REVEAL_ALL_PERM', m.player('p1'))])]
    for k, (tag, _, _, how) in enumerate(LANES[build]):
        bit, name, enemy = 1 << k, m.role(tag).name, m.role(tag + ' enemy').name
        area = 'A546 start ' + tag
        t.areas[area] = square(*m.point(tag), 100)
        go = {'shot': [('UNIT_CHANGE_OBJECT_STATUS', enemy, 'NO_ATTACK', 0), ('NAMED_ATTACK_NAMED', enemy, name)],
              'dmg': [('NAMED_DAMAGE', name, 50)], 'walk': [('MOVE_NAMED_UNIT_TO', enemy, area)]}.get(how)
        t.scripts += [
            Script('Test - quiet ' + tag, [], [('UNIT_CHANGE_OBJECT_STATUS', enemy, 'NO_ATTACK', 1)]
                   + ([('UNIT_CHANGE_OBJECT_STATUS', enemy, 'IMMOBILE', 1)] if how in ('quiet', 'dmg') else [])),
            Script('Test - left ' + tag, [('COUNTER', 'A546Frame', 0, 241),
                ('NAMED_NOT_DESTROYED', name), ('NAMED_INSIDE_AREA', name, area, 'NOT')],
                [('INCREMENT_COUNTER', bit, 'A546Left')]),
            Script('Test - hurt ' + tag, [('COUNTER', 'A546Frame', 0, 241),
                ('UNIT_HEALTH', name, 0, 100)], [('INCREMENT_COUNTER', bit, 'A546Hurt')]),
            Script('Test - live ' + tag, [('COUNTER', 'A546Frame', 2, 240),
                ('NAMED_NOT_DESTROYED', name)], [('INCREMENT_COUNTER', bit, 'A546Live')])]
        if go:
            t.scripts.append(Script('Test - go ' + tag, [('COUNTER', 'A546Frame', 2, 45)], go))
    left, hurt, live = EXPECT[build]
    t.expect = [('frame', 0, 'ever==', 240), ('left', 0, 'ever==', left), ('hurt', 0, 'ever==', hurt),
                ('live', 0, 'ever==', live)]
    t.bench = [('bench_watch', dict(seconds=100, every=1, sheet=False, lines=4, until='c1>=240'))]
    return t


MISSION = {'engine_animal_e': mission, 'engine_animalfire_e': lambda: mission(firing=True),
           **{b: (lambda b=b: mission_civ(b)) for b in LANES}}
CHECKS = {'engine_animal_e': {'a': check, 'w': check_wander},
          'engine_animalfire_e': {'a': lambda m: check(m, firing=True)},
          **{b: {'a': lambda m, b=b: check_civ(m, b)} for b in LANES}}
CONTROL_ARMS = {'engine_animal_e': ('Near', 'Off'), 'engine_animalfire_e': ('Near', 'Off'),
                'engine_animalciv_e': ('Hit', 'Off'), 'engine_animaldmg_e': ('Dmg', 'Off')}
