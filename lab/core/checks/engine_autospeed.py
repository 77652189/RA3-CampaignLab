"""X59: a civilian car should reach the gate later with infantry in its forward scan.

The SDK specifies a 150-unit range, a 90-degree arc and a target speed of zero.
Use open parallel lanes, a module-off car with the same infantry placement, and
a stock car with an empty lane. Count named survivors and latch first gate frames.

X117: remove the infantry ahead of the stock car at frame 90 without issuing
another move. If the module only holds its speed at zero, it should cross after
the release while both controls retain their original gate frames.
"""
from maps import probe_range
from modkit.parts import Mission, Script, Test, Unit


STOCK = 'CUAuto01'
OFF = 'CNVX59AutoOff'
ARMS = (
    ('pace', STOCK, '近组', 1),
    ('legs', OFF, '删组', 2),
    ('guard', STOCK, '空组', 4),
)
SCENES = {'a': None, 'b': 90}


def mission():
    off = Unit(OFF, f'''<AssetDeclaration xmlns="uri:ea.com:eala:asset"
                      xmlns:xai="uri:ea.com:eala:asset:instance">
      <Includes><Include type="instance" source="DATA:Civilian/Units/CivilianAuto01.xml"/></Includes>
      <GameObject id="{OFF}" inheritFrom="{STOCK}">
        <Behaviors>
          <SetLocomotorSpeedUpdate id="ModuleTag_SetLocomotorSpeed" xai:joinAction="Remove"/>
        </Behaviors>
      </GameObject>
    </AssetDeclaration>''')
    m = Mission(name='CampAutoSpeed', map=probe_range, units=[off])
    for lane, template, _, bit in ARMS:
        m.put(template, lane + ' start', angle=0.0, role=lane, name='X59 Car ' + lane)
        if bit != 4:
            m.put('AlliedEngineer', lane + ' start', 105, 36, side='s1',
                  role=lane + ' infantry', name='X59 Infantry ' + lane)
    return m


def check(m, scene):
    release = SCENES[scene]
    t = Test()
    t.counters = [('X59Alive', '存活位')]
    t.scripts += [
        Script('Test - reveal', [], [('MAP_REVEAL_ALL_PERM', m.player('p1'))]),
        Script('Test - tick', [], [('INCREMENT_COUNTER', 1, 'X59Frame'),
                                   ('SET_COUNTER', 'X59Alive', 0)], once=False),
    ]
    move = []
    for lane, _, label, bit in ARMS:
        x, y = m.site(lane + ' start')
        car = m.role(lane).name
        goal, gate, crossed = (f'X59 {lane} {tag}' for tag in ('goal', 'gate', 'crossed'))
        t.waypoints[goal] = (x + 380, y)
        t.areas[gate] = [(x + 220, y - 75), (x + 460, y - 75),
                         (x + 460, y + 75), (x + 220, y + 75)]
        t.counters.append((crossed, label))
        t.scripts += [
            Script(f'Test - {lane} crossed', [('NAMED_INSIDE_AREA', car, gate)],
                   [('SET_COUNTER_TO_COUNTER', crossed, 'X59Frame')]),
            Script(f'Test - {lane} alive', [('NAMED_NOT_DESTROYED', car)],
                   [('INCREMENT_COUNTER', bit, 'X59Alive')], once=False),
        ]
        if bit != 4:
            target = m.role(lane + ' infantry').name
            t.scripts.append(Script(f'Test - {lane} infantry alive', [('NAMED_NOT_DESTROYED', target)],
                                    [('INCREMENT_COUNTER', bit << 3, 'X59Alive')], once=False))
        move += m.order('move', [car], goal, crew='X59' + lane)
    t.scripts.append(Script('Test - move', [], move))
    if release is not None:
        t.scripts.append(Script('Test - clear the road', [('COUNTER', 'X59Frame', 2, release)],
                                [('NAMED_DELETE', m.role('pace infantry').name)]))
    t.bench = [('bench_camera', dict(x=675, y=1500, look=False)),
               ('bench_watch', dict(seconds=14, every=1, sheet=False, lines=4))]
    t.expect = [(label, 15, '==', observed)
                for label, observed in (('存活位', 31), ('近组', 0), ('删组', 53), ('空组', 53))]
    if release is not None:
        t.expect[:2] = [('存活位', 15, '==', 23), ('近组', 15, '>', release)]
    return t


MISSION = {'engine_autospeed': mission}
CHECKS = {'engine_autospeed': {scene: (lambda m, scene=scene: check(m, scene)) for scene in SCENES}}
