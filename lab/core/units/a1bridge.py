"""A1's authored orange bridge uses a stock builder with its drawing disabled."""
from pathlib import Path
from xml.etree import ElementTree as ET

import labpaths
from modkit.parts import Unit

NS = 'uri:ea.com:eala:asset'
SPAN = 'CNV_A1HYSpan'
ART = 'CNV_A1HYToll'
MODEL = 'CNA1HYToll'
PARTS = {
    'HB_Bridge_02': SPAN, 'HB_Bridge_02_End': 'CNV_A1HYEnd',
    'HB_Bridge_02_End2': 'CNV_A1HYEndN', 'HB_Bridge_02_Center': 'CNV_A1HYCenter',
    'HB_Bridge_02_Center2': 'CNV_A1HYCenterB', 'HB_Bridge_02_GateHouse': 'CNV_A1HYHouse',
}


def bridge_units():
    ET.register_namespace('', NS)
    ET.register_namespace('xi', 'http://www.w3.org/2001/XInclude')
    source = Path(labpaths.SDK3) / 'SageXML/Civilian/Buildings/HB_Bridge_02.xml'
    q = f'{{{NS}}}'
    root = ET.parse(source).getroot()
    stock = {obj.get('id'): obj for obj in root.findall(q + 'GameObject')}
    for original, name in PARTS.items():
        obj = stock[original]
        obj.set('id', name)
        if 'EditorName' in obj.attrib:
            obj.set('EditorName', name)
        if original == 'HB_Bridge_02':
            builder = obj.find('.//' + q + 'BridgeBuilder')
            for field, template in builder.attrib.items():
                if template in PARTS:
                    builder.set(field, PARTS[template])
        else:
            draws = obj.find(q + 'Draws')
            draws.clear()
            draw = ET.SubElement(draws, q + 'ScriptedModelDraw', id='ModuleTag_Draw')
            ET.SubElement(draw, q + 'ModelConditionState', ParseCondStateType='PARSE_DEFAULT')
        doc = ET.Element(q + 'AssetDeclaration')
        bases = ET.SubElement(doc, q + 'Includes')  # the stock file's bases (BaseBridge ...), or the shell's map misses them
        bases.extend(i for i in root.find(q + 'Includes') if i.get('source', '').startswith('DATA:'))
        doc.append(obj)
        yield Unit(name, ET.tostring(doc, encoding='unicode'), what='A1 bridge mechanics')
    yield Unit(ART, f'''<AssetDeclaration xmlns="{NS}">
 <Includes>
  <Include type="instance" source="DATA:BaseObjects/BaseRockBig.xml"/>
  <Include type="all" source="ART:{MODEL}.w3x"/>
 </Includes>
 <GameObject id="{ART}" inheritFrom="BaseRockBig" EditorName="{ART}" EditorSorting="STRUCTURE">
  <Draws>
   <ScriptedModelDraw id="ModuleTag_Draw" OkToChangeModelColor="false">
    <ModelConditionState ParseCondStateType="PARSE_DEFAULT"><Model Name="{MODEL}"/></ModelConditionState>
   </ScriptedModelDraw>
  </Draws>
  <Geometry IsSmall="false">
   <Shape Type="BOX" MajorRadius="99" MinorRadius="226" Height="178">
    <Offset x="0" y="0" z="-64"/>
   </Shape>
  </Geometry>
 </GameObject>
</AssetDeclaration>''', what='A1 authored toll bridge scenery')
