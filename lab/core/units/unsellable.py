"""不能卖: a structure the player cannot sell (A2's dam sections, work/mappage/a2/notes.md r9). Retail's own way: KindOf
+NOT_SELLABLE on a structure that keeps BaseStructure's sell module (Brighton Beach's BB_EuropeCoastalGun). The copy is
the retail file under `CNV_NoSell_<template>`. Bench: checks/blackcanyon.py `sell` (CANNOT_BE_SOLD set by script did
not stop SELL_OBJECT; the kind does). copy(template, kind, tag) adds another kind the same way (Husk's bench:
`CNV_Husk_OilDerrick`, KindOf +HUSK).

Published: copy, no_garrison (each a Unit).
"""
from pathlib import Path
import re

import labpaths
from modkit.parts import Unit
from units.icewall import sub1

SAGE = Path(labpaths.SDK3) / 'SageXML'


def copy(template, kind='NOT_SELLABLE', tag='NoSell'):
    for folder in ('*/Structures', 'Civilian/*/Buildings'):
        paths = sorted(SAGE.glob(f'{folder}/{template}.xml'))
        if paths:
            break
    else:
        raise ValueError(f'{template}: no retail structure or civilian building file under SageXML')
    id_ = f'CNV_{tag}_{template}'
    x = paths[0].read_text(encoding='utf-8-sig')
    x = sub1(x, f'id="{template}"', f'id="{id_}"')
    if kind is not None:
        x = sub1(x, 'KindOf="', f'KindOf="+{kind} ')
    return Unit(id_, x)


def no_garrison(template) -> Unit:
    unit = copy(template, kind=None, tag='NoGarrison')
    # A file may hold other retail objects (SA_OrganicDoughnutShoppe's tutorial twin): copying them would redefine them.
    x = re.sub(r'\s*<GameObject\b.*?</GameObject>', lambda g: g[0] if f'id="{unit.id}"' in g[0] else '', unit.xml,
               flags=re.S)
    if 'id="ModuleTag_Garrison"' in x:
        raise ValueError(f'{template}: declares ModuleTag_Garrison locally')
    if 'href="../' in x:
        raise ValueError(f'{template}: relative href cannot be copied')
    if 'xmlns:xai=' not in x.partition('<AssetDeclaration')[2].partition('>')[0]:
        x = sub1(x, '<AssetDeclaration', '<AssetDeclaration xmlns:xai="uri:ea.com:eala:asset:instance"')
    unit.xml = sub1(x, '<Behaviors>', '<Behaviors>\n\t\t\t'
                    '<ContestableGarrisonContain id="ModuleTag_Garrison" xai:joinAction="Remove"/>')
    return unit
