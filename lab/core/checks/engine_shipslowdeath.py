"""X60: compare Kirov crash cleanup with and without the wreck's ShipSlowDeath.

Prediction: both wrecks appear after the scripted kill and trigger the same
ground damage. The stock wreck may remain longer after impact (SDK delay 10 s).
The first run used the retail Kirov for the stock lane, but the ownership
counter missed both wrecks. Instrument matching copies to read their updates.
"""
import re
from pathlib import Path

import labpaths
from maps import probe_air
from modkit.parts import Mission, Script, Test, Unit, counted


KIROV = 'SovietBomberAircraft'
WRECK = KIROV + '_Dying'
CONTROL = 'CNVX60Kirov'
STOCK = 'CNVX60Stock'
OCL = 'SUBomberAircraft_Dying_OCL'
LANES = (('stock', STOCK, 0), ('off', CONTROL, 500))


def _plane(template, strip):
    sage = Path(labpaths.SDK3) / 'SageXML'
    lists = (sage / 'GlobalData/ObjectCreationLists.xml').read_text(encoding='utf-8')
    ocl, = re.findall(rf'<ObjectCreationList\s+id="{OCL}">.*?</ObjectCreationList>', lists, re.S)
    ocl = ocl.replace(OCL, template + 'OCL').replace(f'>{WRECK}<', f'>{template}Wreck<')
    remove = '<ShipSlowDeath id="ModuleTag_Rotate" xai:joinAction="Remove"/>' if strip else ''
    xml = f'''<AssetDeclaration xmlns="uri:ea.com:eala:asset"
                             xmlns:xai="uri:ea.com:eala:asset:instance">
      <Includes>
        <Include type="instance" source="DATA:Soviet/Units/{KIROV}.xml"/>
        <Include type="instance" source="DATA:Soviet/Props/{WRECK}.xml"/>
      </Includes>
      {ocl}
      <GameObject id="{template}Wreck" inheritFrom="{WRECK}">
        <Behaviors>
          {remove}
          <DeletionUpdate id="ModuleTag_CNVProbe" MinFrames="1" MaxFrames="570"/>
        </Behaviors>
      </GameObject>
      <GameObject id="{template}" inheritFrom="{KIROV}">
        <Behaviors>
          <CreateObjectDie id="ModuleTag_CreateObjectDie" CreationList="{template}OCL"/>
        </Behaviors>
      </GameObject>
    </AssetDeclaration>'''
    return Unit(template, xml, link=[f'GameObject:{template}Wreck', f'ObjectCreationList:{template}OCL'])


def mission():
    m = Mission(name='CampShipDeath', map=probe_air, ext=True,
                units=[_plane(template, template == CONTROL) for _, template, _ in LANES])
    m.ext_logs = ('units0to570',)
    for lane, kirov, dy in LANES:
        m.put(kirov, 'air flat S', 700, dy, role=lane, name='X60 Kirov ' + lane)
        m.put('SovietAntiVehicleVehicleTech3', 'air flat S', 725, dy,
              role=lane + ' target', name='X60 Tank ' + lane)
    return m


def check(m):
    t = Test()
    t.scripts += [
        Script('Test - start', [], [('MAP_REVEAL_ALL_PERM', m.player('p1')),
                                     ('SET_MILLISECOND_TIMER', 'X60 Kill', 5)]),
        Script('Test - tick', [], [('INCREMENT_COUNTER', 1, 'X60Frame')], once=False),
    ]
    kill = []
    for lane, _, _ in LANES:
        kill.append(('NAMED_KILL', m.role(lane).name))
        hp, hit = f'X60{lane}HP', f'X60{lane}Hit'
        target = m.role(lane + ' target').name
        counted(hp, lane + ' 血量', t, health=target)
        t.counters.append((hit, lane + ' 命中'))
        t.scripts += [
            Script('Test - hit ' + lane, [('UNIT_HEALTH', target, 0, 100)],
                   [('SET_COUNTER_TO_COUNTER', hit, 'X60Frame')]),
        ]
    t.scripts.append(Script('Test - kill', [('TIMER_EXPIRED', 'X60 Kill')], kill))
    t.bench = [('bench_camera', dict(x=2400, y=1750, look=False)),
               ('bench_watch', dict(seconds=33, every=2, sheet=False, lines=4))]
    t.expect = [(lane + ' 命中', 17, '==', 157) for lane, _, _ in LANES]
    return t


MISSION = {'engine_shipslowdeath': mission}
CHECKS = {'engine_shipslowdeath': {'a': check}}
