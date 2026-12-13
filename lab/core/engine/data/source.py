"""Where a template's XML is and what it inherits: the SageXML index and files, a mission's own GameObjects over them,
the inheritFrom chain (xml_chain), and the <Define>s a value names. The bottom of engine.data: everything else there
reads templates through this; engine.data.units re-exports these names (its old home). It is also the engine's one
way to the two modules it uses from outside lab/core (tests/guards/test_architecture.py G-engine): labpaths
(the paths) and terrain_rules (the map layer's units and rules), loaded by file -- nothing added to sys.path -- and
kept under their own names in sys.modules, so an importer that reaches them by name gets the same module."""
import importlib.util
import json
import os
import re
import sys

HERE = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))      # lab/core
EXPERIMENTAL = os.path.dirname(HERE)


def _outside(name, folder):
    if name not in sys.modules:
        spec = importlib.util.spec_from_file_location(name, os.path.join(EXPERIMENTAL, folder, name + '.py'))
        sys.modules[name] = module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    return sys.modules[name]


labpaths = _outside('labpaths', 'campaign')
terrain_rules = _outside('terrain_rules', 'mapio')

INDEX = os.path.join(labpaths.WORK, 'sagexml_gameobjects.json')


SAGEXML = os.path.join(labpaths.SDK3, 'SageXML')


GLOBAL_DEFINES = os.path.join(SAGEXML, 'GlobalData', 'GlobalDefines.xml')


DEFINE = re.compile(r'<Define\s+name="([^"]+)"\s+value="([^"]+)"')


_globals = None


def number(text, name):
    """Attribute `name`'s number in an XML text, None when absent: a value written '=$NAME' is the define's (the
    file's own <Define>s, then GlobalData/GlobalDefines.xml: most retail units see with ShroudClearingRange
    '=$STANDARD_SHROUD_CLEAR', 500), '=50000' the number."""
    global _globals
    m = re.search(r'(?<![A-Za-z])' + name + r'="(=?\$?[A-Za-z_0-9.]+)"', text)
    if not m:
        return None
    v = m.group(1)
    if v.startswith('=$'):
        if _globals is None:
            _globals = dict(DEFINE.findall(open(GLOBAL_DEFINES, encoding='utf-8', errors='replace').read())) \
                if os.path.exists(GLOBAL_DEFINES) else {}
        name = v[2:]
        v = {**_globals, **dict(DEFINE.findall(text))}.get(name)
        v = defines().get(name, '') if v is None else v     # a block cut from its file: the file's defines
    try:
        return float(v.lstrip('='))
    except ValueError:
        return None


_all_defines = None


def defines():
    """Every <Define> in SageXML (197 names, none defined twice -- 11-10): an egg's KindOf '=$EGG_KINDOFS' is
    defined in BaseEgg.xml, which the egg's file includes; GameObject blocks cut out of their file lose that."""
    global _all_defines
    if _all_defines is None:
        _all_defines = {}
        for root, _, files in os.walk(SAGEXML):
            for f in files:
                if f.endswith('.xml'):
                    text = open(os.path.join(root, f), encoding='utf-8', errors='replace').read()
                    _all_defines.update(DEFINE.findall(text))
    return _all_defines


def expand(value, depth=0, extra=None):
    """A SageXML attribute value with its defines spelled out: "=$EGG_KINDOFS+' SCORE'" -> the define's text, then
    ' SCORE'; a value not starting with '=' as it is."""
    if not value.startswith('=') or depth > 5:
        return value
    out = []
    for name, lit in re.findall(r"\$([A-Za-z_0-9]+)|'([^']*)'", value[1:]):
        got = (extra or {}).get(name)
        out.append(expand(defines().get(name, '') if got is None else got, depth + 1, extra) if name else lit)
    return ''.join(out)


def edit_kinds(base, value, extra=None):
    """KindOf over the inherited set: '+X -Y' edits it (A04_ExplodingTengu: -VEHICLE +INFANTRY); a plain list
    (BaseStructure's, an egg's =$EGG_KINDOFS) replaces it."""
    toks = expand(value, extra=extra).split()
    if not any(t[0] in '+-' for t in toks):
        return set(toks)
    out = set(base)
    for t in toks:
        (out.discard if t[0] == '-' else out.add)(t.lstrip('+-'))
    return out


def _chain(template, own, first):
    """Walk the template's XML up its inheritFrom chain (xml_chain) calling first(xml) on each; the first non-None
    answer, else None."""
    for _, xml in xml_chain(template, own):
        got = first(xml)
        if got is not None:
            return got
    return None


def xml_chain(template, own=None, steps=5):
    """(template, xml) of the template and of what it inherits from (inheritFrom), up to `steps` texts: the one walk
    up the chain the readers share. A campaign override (CampaignOverrides.xml: the same id inheriting itself, the
    file the index names) is followed by the file of the template's own name, not ended there: the Hammer and seven
    more armed units keep their WeaponSetUpdate only in that file (B round 229: weapon_sets and declared_weapons
    stopped at the override and read no weapons). _xml may raise OSError / ValueError."""
    xml = _xml(template, own)
    for _ in range(steps):
        yield template, xml
        up = parent(xml, template)
        if not up:
            return
        xml = retail_xml(template) if up.lower() == template.lower() else _xml(up, own)
        template = up


_retail_files = None


def retail_xml(template):
    """The SageXML text of a retail template (the file of its own name), '' when there is none."""
    global _retail_files
    if _retail_files is None:
        _retail_files = {}
        for root, _, files in os.walk(SAGEXML):
            for f in files:
                if f.endswith('.xml'):
                    _retail_files.setdefault(f[:-4].lower(), os.path.join(root, f))
    p = _retail_files.get(template.lower())
    return _text(p) if p else ''


_index = None


_reads = {}         # T9 (11-18), per process -- the SDK does not change while one runs:
                    #   ('text', path) a SageXML file's text; ('sdk', name) _xml's answer from the SDK;
                    #   ('objects', text) {id.lower(): first GameObject} of a mission file, keyed by its text,
                    #   not the dict; ('only', text, name) that file without its other GameObjects;
                    #   ('production_*', name[, own files]) inherited production data and command-set buttons;
                    #   ('module_*', ...) parsed sources, schema fields and effective module blocks


def _text(path):
    """The SageXML file's text, read once a process (the per-frame build queries read the same files: profile_1118)."""
    if ('text', path) not in _reads:
        _reads['text', path] = open(path, encoding='utf-8', errors='replace').read()
    return _reads['text', path]


def _sdk_source(name):
    """Indexed SageXML source path, or None for an unindexed template."""
    global _index
    if _index is None:
        _index = {k.lower(): v for k, v in json.load(open(INDEX, encoding='utf-8')).items()} \
            if os.path.exists(INDEX) else {}
    f = (_index.get(name) or {}).get('file', '')
    path = os.path.join(SAGEXML, *f[5:].split('/')) if f.startswith('DATA:') else ''
    return path if path and os.path.isfile(path) else None


def _xml(template, own=None):
    """The template's own XML: a mission's, else its GameObject in the file the SageXML index names (a file may hold
    several, AlliedAntiInfantryVehicle.xml the Riptide's two), else the file of its own name. A mission file may also
    hold another GameObject (engine_dynamics: a copy of BaseVehicle the unit inherits): the unit's text leaves the
    others out (its includes, weapons and the rest kept), and a template defined only inside a mission file is that
    GameObject (the first of its id, files in order). Kept per process (T9): the SDK's answer by name, a mission's by
    its file's text, not by the dict (two missions overriding one template each get their own)."""
    name = template.lower()
    if (own or {}).get(template):
        text = own[template]
        if ('only', text, name) not in _reads:
            def keep(m):
                head = re.match(r'<GameObject\b[^>]*>', m.group(0)).group(0)
                return m.group(0) if re.search(rf'\bid="{re.escape(template)}"', head, re.I) else ''
            _reads['only', text, name] = re.sub(r'<GameObject\b.*?</GameObject>', keep, text, flags=re.S) \
                if text.count('<GameObject') > 1 else text
        return _reads['only', text, name]
    for text in (own or {}).values():
        text = text or ''
        if ('objects', text) not in _reads:        # {id.lower(): the file's first GameObject of that id}
            found = {}
            for m in re.finditer(r'<GameObject\b.*?</GameObject>', text, re.S):
                for i in re.findall(r'\bid="([^"]*)"', re.match(r'<GameObject\b[^>]*>', m.group(0)).group(0), re.I):
                    found.setdefault(i.lower(), m.group(0))
            # Readers can build the same index concurrently. Publish only the complete index.
            _reads['objects', text] = found
        if name in _reads['objects', text]:
            return _reads['objects', text][name]
    if ('sdk', name) not in _reads and name in _campaign_overrides():
        _reads['sdk', name] = _campaign_overrides()[name]
    if ('sdk', name) not in _reads:               # the SageXML index's file, else the file of its own name
        path = _sdk_source(name)
        objects = re.finditer(r'<GameObject\b.*?</GameObject>', _text(path), re.S) if path else ()
        got = next((m.group(0) for m in objects
                    if re.search(rf'\bid="{re.escape(template)}"', m.group(0)[:2000], re.I)), None)
        _reads['sdk', name] = retail_xml(template) if got is None else got
    return _reads['sdk', name]


def campaign_text():
    """Includes/CampaignOverrides/CampaignOverrides.xml's text ('' without it): what the campaign maps' layers put over
    the retail data (b48343d9). The readers of one GlobalData file (special powers, upgrades, armour) read it after."""
    path = os.path.join(SAGEXML, 'Includes', 'CampaignOverrides', 'CampaignOverrides.xml')
    return _text(path) if os.path.isfile(path) else ''


def _campaign_overrides():
    """{id lower case: block} of the campaign overrides' GameObjects (Includes/CampaignOverrides: the same id
    inheriting itself), read before the file the index names: the index names the unit's own file for ten of them
    (the advanced reactor's EnergyProduction 500, the tesla trooper's cost 300, ...: construction 31 / 33 read 350)."""
    if 'overrides' not in _reads:
        found = {}
        for m in re.finditer(r'<GameObject\b(?:[^>]*/>|.*?</GameObject>)', campaign_text(), re.S):
            head = re.match(r'<GameObject\b[^>]*>', m.group(0)).group(0)
            i, up = re.search(r'\bid="([^"]+)"', head), re.search(r'\binheritFrom="([^"]+)"', head)
            if i and up and i.group(1).lower() == up.group(1).lower():
                found.setdefault(i.group(1).lower(), m.group(0))
        _reads['overrides'] = found
    return _reads['overrides']


def parent(xml, template=None):
    """The inheritFrom of the template's GameObject in `xml`, else of the first GameObject, else the first inheritFrom
    in its head (a file without one); None. A mission unit's file opens with its includes and defines, so the tag can
    sit far past the first 2000 characters (CNV_IceEngineer: the chain to BaseInfantry was lost there)."""
    heads = re.findall(r'<GameObject\b[^>]*>', xml or '')
    if template:
        mine = [h for h in heads if re.search(rf'\bid="{re.escape(template)}"', h, re.I)]
        heads = mine or heads
    m = re.search(r'\binheritFrom="([^"]+)"', heads[0] if heads else (xml or '')[:2000])
    return m.group(1) if m else None


def _inherited(template, own, read, empty):
    """read(xml) of the template, else of what it inherits from (xml_chain: a campaign override first, then the file
    of the template's own name); empty when none answers."""
    for _, xml in xml_chain(template, own):
        got = read(xml)
        if got != empty:
            return got
    return empty


_equivalent = {}


def equivalent_to(template, own=None):
    """The template's <EquivalentTo> (up its inheritFrom chain), lower case, else None. The engine's ownership count
    of a name counts these too: the opening's Riptide is AlliedAntiInfantryVehicle_Ground (EquivalentTo AlliedAnti-
    InfantryVehicle) and SET_PLAYER_OWNERSHIP_OF_TYPE_COUNTER counted it under both names (bench 2026-11-06
    engine_aiopen b; 2026-11-13 aiskuc / aiskuc7 / aiskucn: each opening Riptide +2 to a sum listing both). Whether
    the base name's own units count under the _Ground name was not seen (INFERRED: no)."""
    key = (template.lower(), bool((own or {}).get(template)))
    if key not in _equivalent:
        def read(xml):
            m = re.search(r'<EquivalentTo>\s*([^<\s]+)', xml or '')
            return m.group(1).lower() if m else None
        _equivalent[key] = _inherited(template, own, read, None)
    return _equivalent[key]
