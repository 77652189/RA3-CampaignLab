"""Compare Orbital Refuse after the same pickup, with and without the SpellBook template store.

2026-12-04: packed SDK SpellBook, f319 shows a tank-shaped fragment; without the store, f320 shows no tank shape.
Both lift the tank, cast Orbital Refuse and reach 13% target health. The visible fragment's object ID and store
contents are gaps. HUD windows and the replay mismatch are in engine_templatestore.readings.toml.
"""
import re
from pathlib import Path

import labpaths
from checks import engine_storeddebris as debris


# Build: (mod name, keep the original StoreTemplateIDBehavior).
SCENES = {
    'engine_templatestore': ('CampStoreTpl', True),
    'engine_templatestore_off': ('CampNoStoreTpl', False),
}


def mission(scene):
    name, keep_store = SCENES[scene]
    m = debris.mission(name)
    xml = (Path(labpaths.SDK3) / 'SageXML/System/PlayerSpellBook.xml').read_text(encoding='utf-8-sig')
    if not keep_store:
        xml, removed = re.subn(
            r'<StoreTemplateIDBehavior\s+id="ModuleTag_MagneticSatelliteTemplateIDStore"\s*/>', '', xml
        )
        assert removed == 1, removed
    m.assets.append(('TemplateStoreSpellBook.xml', xml, 'GameObject:PlayerSpellBook'))
    m.replaces.append('GameObject:PlayerSpellBook')
    return m


def check(m):
    """Both builds script the same lift and drop and record the same counters and camera."""
    return debris.check(m, stocked=True)


MISSION = {scene: (lambda scene=scene: mission(scene)) for scene in SCENES}
CHECKS = {scene: {'a': check} for scene in SCENES}
