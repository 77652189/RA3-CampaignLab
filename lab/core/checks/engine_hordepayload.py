"""Can a custom HordeContain create its configured initial payload in RA3 1.12?

The SDK's squad example describes an InitialPayload. Predict two conscripts
around the host with that module, zero around the otherwise identical host,
and one in the lane with a preplaced conscript to verify the type counter.

The preplaced hosts crash during map entry. Runtime creation separates the
two hosts by six seconds; the bench recorded only through s13.07, with no
members counted at either host. See work/re/x/x142_hordepayload.md.
"""
from maps import probe_range
from modkit.parts import Mission, Script, Test, Unit, counted, square


MEMBER = 'SovietAntiInfantryInfantry'
HOSTS = {'payload': 'CNVXHordeOn', 'control': 'CNVXHordeOff'}
LANES = {'payload': 'base gun', 'control': 'high gun', 'single': 'order gun'}


def host(tag, payload):
    contain = f'''<HordeContain id="Payload" Formation="MAIN" ContainMax="2">
        <PassengerFilter Rule="NONE" Include="INFANTRY"/>
        <InitialPayload Name="{MEMBER}" Count="2"/>
        <RankInfo RankID="1" UnitType="{MEMBER}"><Position Y="-20"/><Position Y="20"/></RankInfo>
      </HordeContain>''' if payload else ''
    return Unit(tag, f'''<AssetDeclaration xmlns="uri:ea.com:eala:asset">
      <Includes><Include type="instance" source="DATA:BaseObjects/BaseSquad.xml"/></Includes>
      <GameObject id="{tag}" inheritFrom="BaseSquad" Side="Soviet"
                  KindOf="SELECTABLE IMMOBILE INFANTRY HORDE" FormationWidth="2" FormationDepth="1">
        <Behaviors>{contain}</Behaviors>
        <AI><HordeAIUpdate id="SquadAI" AutoAcquireEnemiesWhenIdle="NO"/></AI>
      </GameObject>
    </AssetDeclaration>''')


def mission():
    m = Mission(name='CampHordePay', map=probe_range,
                units=[host(tag, role == 'payload') for role, tag in HOSTS.items()])
    m.spawns.update(HOSTS.values())
    m.put(MEMBER, LANES['single'], side='p1', name='X142 single', role='single')
    m.ext = True
    return m


def check(m):
    t = Test()
    t.scripts.append(Script('Test - timers', [],
                            [('SET_MILLISECOND_TIMER', role, second) for role, second in
                             (('payload', 7.0), ('control', 13.0))]))
    for role, place in LANES.items():
        t.areas[role] = square(*m.site(place), 70)
        counted('X142 ' + role, role, t, template=MEMBER, area=role, most=5)
    t.counters.append(('X142 hosts', 'hosts'))
    for role, tag in HOSTS.items():
        t.waypoints[role] = m.site(LANES[role])
        name = 'X142 ' + role
        t.scripts += [Script('Test - create ' + role, [('TIMER_EXPIRED', role)],
                             [('CREATE_NAMED_ON_TEAM_AT_WAYPOINT', name, tag, m.team('p1'), role)]),
                      Script('Test - seen ' + role, [('NAMED_NOT_DESTROYED', name)],
                             [('INCREMENT_COUNTER', 1, 'X142 hosts')])]
    t.expect = [(role, 17, '==', value, 20) for role, value in
                (('payload', 2), ('control', 0), ('single', 1), ('hosts', 2))]
    t.bench = [('bench_watch', dict(seconds=23, every=0.5, sheet=False, lines=4))]
    return t


MISSION = {'engine_hordepayload': mission}
CHECKS = {'engine_hordepayload': {'a': check}}
