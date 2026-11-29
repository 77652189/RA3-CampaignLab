"""Landmarks in our own colours: a retail scenery object's XML as it is, its model swapped for ours.

golden_gate(): A1's Golden Gate -- retail TH_rainbow_bridgeB01 (scenery only, not passable) in International Orange
(experimental/units/goldengate_kit.py writes CNGoldenGate). Placed like the retail one; same size and box.
"""
import os

import labpaths
from parts import Unit

RAINBOW = os.path.join(labpaths.SDK3, 'SageXML', 'Civilian', 'Tokyo_Harbor_TH', 'Buildings', 'TH_rainbow_bridgeB01.xml')


def golden_gate(id='CNV_GoldenGate', model='CNGoldenGate'):
    with open(RAINBOW, encoding='ascii') as f:
        xml = f.read()
    for old, new in (('ART:TH_rainbow_bridgeB01.w3x', f'ART:{model}.w3x'), ('id="TH_rainbow_bridgeB01"', f'id="{id}"'),
                     ('EditorName="TH_rainbow_bridgeB01"', f'EditorName="{id}"'), ('Name="TH_rainbow_bridgeB01"', f'Name="{model}"')):
        assert xml.count(old) == 1, old
        xml = xml.replace(old, new)
    return Unit(id, xml, what='金门大桥：原版东京港悬索桥（只当布景）换成国际橘，路面灰', params=dict(model=model))
