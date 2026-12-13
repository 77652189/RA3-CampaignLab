"""Compare two rank-three magnetic beams at the m3 probe's tank positions.

In scene a (12-02), only the centred stock beam lifts at f83 and loses its tank at f107.
In scene b (12-04), the centred stock beam repeats f83/f107. The tank 45 units away survives.
The preliminary 45/60 probe also observed no lift or loss at either offset.
In scenes c/d (12-04), the 25/35-unit tanks also lift and are lost (control bits 3).
"""
from modkit import registry
from modkit.parts import Script, Test, Unit


STOCK = 'MagneticSatelliteEffectLvl3'
OFF = 'CNVXSuckOff'
# Control beam template, x offset from the protocol spot, expected control bits, tracing.
SCENES = {
    'a': (OFF, 150, 4, False),
    'b': (STOCK, 105, 4, False),
    'c': (STOCK, 125, 3, True),
    'd': (STOCK, 115, 3, True),
}
SPAWN = 75


def mission():
    m = registry.get().builds['engine_protofx']()
    m.name = 'CampSuckUp'
    m.units.append(Unit(OFF, f'''<AssetDeclaration xmlns="uri:ea.com:eala:asset"
                              xmlns:xai="uri:ea.com:eala:asset:instance">
      <Includes><Include type="instance" source="DATA:Soviet/Props/MagneticSatelliteEffect.xml"/></Includes>
      <GameObject id="{OFF}" inheritFrom="{STOCK}">
        <Behaviors>
          <SuckUpObjectsUpdate id="ModuleTag_MagneticSatelliteUpdate" xai:joinAction="Remove"/>
        </Behaviors>
      </GameObject>
    </AssetDeclaration>'''))
    m.spawns.update((STOCK, OFF))
    return m


def check(m, variant):
    control, offset, control_bits, m.ext = SCENES[variant]
    t = Test()
    frame, effects, off = 'X61 Frame', 'X61 Effects', 'X61 Off'
    t.counters += [(effects, '光束数'), ('X61 on lift', '升空帧'), ('X61 on gone', '离场帧'), (off, '对照位')]
    px, py = m.point('protocol spot')
    keep = {'yard', 'power', 'foe 0', 'foe 150'}
    setup = [('MAP_REVEAL_ALL_PERM', m.player('p1'))]
    setup += [('NAMED_DELETE', obj.name) for role, obj in m.cast.items() if role not in keep and obj.name]
    spawn = []
    for arm, role, template, dx in (('on', 'foe 0', STOCK, 0), ('off', 'foe 150', control, offset)):
        effect, lift, gone = (f'X61 {arm} {label}' for label in ('beam', 'lift', 'gone'))
        target = m.role(role).name
        setup.append(('UNIT_CHANGE_OBJECT_STATUS', target, 'NO_ATTACK', 1))
        t.waypoints[effect] = px + dx, py
        spawn.append(('CREATE_NAMED_ON_TEAM_AT_WAYPOINT', effect, template, m.team('p1'), effect))
        started = ('COUNTER', frame, 3, SPAWN)
        on_lift = ('SET_COUNTER_TO_COUNTER', lift, frame) if arm == 'on' else ('INCREMENT_COUNTER', 1, off)
        on_loss = ('SET_COUNTER_TO_COUNTER', gone, frame) if arm == 'on' else ('INCREMENT_COUNTER', 2, off)
        t.scripts += [
            Script('Test - seen ' + arm, [('NAMED_NOT_DESTROYED', effect)], [('INCREMENT_COUNTER', 1, effects)]),
            Script('Test - lift ' + arm,
                   [started, ('UNIT_HAS_MODELCONDITION', target, 'SUCKED_UP_HIGH')],
                   [on_lift]),
            Script('Test - loss ' + arm, [started, ('NAMED_DESTROYED', target)],
                   [on_loss]),
        ]
    t.scripts.append(Script('Test - control survives', [('COUNTER', frame, 3, 180),
                            ('NAMED_NOT_DESTROYED', m.role('foe 150').name)], [('INCREMENT_COUNTER', 4, off)]))
    t.scripts[:0] = [Script('Test - start', [], setup),
                     Script('Test - clock', [], [('INCREMENT_COUNTER', 1, frame)], once=False),
                     Script('Test - spawn', [('COUNTER', frame, 2, SPAWN)], spawn)]
    t.expect = [('光束数', 10, '==', 2), ('升空帧', 10, 'ever>', SPAWN),
                ('离场帧', 10, 'ever>', SPAWN), ('对照位', 13, '==', control_bits)]
    t.bench = [('bench_watch', dict(seconds=15, every=0.5, sheet=False, lines=len(t.counters)))]
    return t


MISSION = {'engine_suckup': mission}
CHECKS = {'engine_suckup': {v: (lambda m, v=v: check(m, v)) for v in SCENES}}
