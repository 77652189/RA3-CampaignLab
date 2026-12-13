"""Existing-unit controls for retail vehicle-factory infiltration."""
import re
from pathlib import Path

import labpaths
from maps import probe_range
from modkit.parts import Mission


def mission():
    m = Mission(name='CampInfVeh', map=probe_range, units=[])
    for role, lane, side in (('enemy', 'base', 's1'), ('ally', 'high', 's2')):
        m.put('AlliedWarFactory', lane + ' gun', side=side,
              role=role, name='Vehicle factory ' + role)
        m.put('AlliedInfiltrationInfantry', lane + ' gun', 0, -180,
              role=role + ' spy', name='Vehicle spy ' + role)
    for role, template, lane, side in (
            ('vehicle', 'AlliedAntiVehicleVehicleTech1', 'removed', 's1'),
            ('infantry', 'AlliedEngineer', 'switch', 's1'),
            ('third', 'AlliedAntiVehicleVehicleTech1', 'low', 's3')):
        m.put(template, lane + ' gun', side=side, role=role, name='Vehicle marker ' + role)
    return m


def observer_without_vision():
    m = mission()
    m.name = 'CampInfVehOff'
    source = Path(labpaths.SDK3) / 'SageXML/Neutral/Props/UnitVisionObserver.xml'
    xml, count = re.subn(r'<UnitVisionBehavior\b[^>]*/>', '',
                         source.read_text(encoding='utf-8-sig'))
    assert count == 1
    link = 'GameObject:UnitVisionObserver'
    m.assets.append((source.name, xml, link))
    m.replaces.append(link)
    return m


MISSION = {'engine_infveh': mission, 'engine_infvehoff': observer_without_vision}
