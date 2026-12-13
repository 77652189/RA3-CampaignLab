"""How a unit moves and sees, from the game's data: speed, surfaces (its Locomotor's), vision and shroud
clearing, radius and KindOf, each field from the nearest template up the inheritFrom chain that writes it (resolve,
stats); every retail unit's row cached in work/sim_units_v7.json (units, table, _cached); turning and flying height
(turning, locomotor_of, fly_height). engine.data.units re-exports these names (its old home)."""
import json
import os
import re

from engine.data.armor import ARMOR
from engine.data.source import (DEFINE, INDEX, SAGEXML, _chain, _xml, edit_kinds, labpaths, number, parent,
                                retail_xml)
from engine.ports.templates import attr as _attr


CACHE = os.path.join(labpaths.WORK, 'sim_units_v9.json')     # v9: every campaign override (A600); v2: defines resolved (2026-10-29); v3: + ShroudClearingHeight;
                                                            # v4: + radius (R8); v5: radius read through 'Type= "BOX"'
                                                            # v6: inherited fields resolved up inheritFrom (eggs, 11-10)
                                                            # v7: DEEP_WATER is water (round 252); v8: + swim
CLEAR_HEIGHT = 50.0             # ShroudClearingHeight when a unit does not write one (docs/engine/vision.md: retail units
                                # nearly all leave it out)
LOCOMOTORS = os.path.join(SAGEXML, 'GlobalData', 'Locomotor.xml')


# a kind's guess when the data has nothing (world units per second; vision): retail infantry 40-60, vehicles 60-120
DEFAULTS = {'INFANTRY': (50.0, 200.0), 'VEHICLE': (90.0, 250.0), 'AIRCRAFT': (150.0, 300.0), 'SHIP': (70.0, 250.0),
            'STRUCTURE': (0.0, 250.0), '': (0.0, 100.0)}


_surf_memo = None


def _surfaces():
    """Locomotor template id -> its engine.modules.locomotor.Locomotor (Surfaces, turning)."""
    from engine.modules import locomotor
    global _surf_memo
    if _surf_memo is None:
        _surf_memo = locomotor.library(open(LOCOMOTORS, encoding='utf-8', errors='replace').read()
                                       if os.path.exists(LOCOMOTORS) else '')
    return _surf_memo


def _own_fields(text, surfaces):
    """What one GameObject block writes itself (None: left to what it inherits): speed and its locomotor's surfaces
    (the NORMAL LocomotorSet), vision, shroud, clear height, radius."""
    from engine.modules import locomotor
    normal = locomotor.speed_of(locomotor.sets(text), 'NORMAL')
    loco = surfaces.get(normal.locomotor) if normal else None
    return dict(speed=normal and normal.speed, surf=normal and (loco.surfaces if loco else []), vision=number(text, 'VisionRange'), shroud=number(text, 'ShroudClearingRange'),
                clear_height=number(text, 'ShroudClearingHeight'), radius=radius(text))


def _head(xml, template):
    """The <GameObject ...> tag of `template` in xml (case blind), else the first; '' when none."""
    heads = re.findall(r'<GameObject\b[^>]*>', xml or '')
    mine = [h for h in heads if re.search(rf'\bid="{re.escape(template)}"', h, re.I)]
    return (mine or heads or [''])[0]


def _block_of(text, template):
    """The <GameObject id=template> block of a file's text (case blind), '' when none."""
    for m in re.finditer(r'<GameObject\b.*?</GameObject>', text or '', re.S):
        if re.search(rf'\bid="{re.escape(template)}"', _head(m.group(0), template), re.I):
            return m.group(0)
    return ''


_resolved = {}


def resolve(template, own=None, surfaces=None, xml=None, depth=0):
    """{sorting, kinds, speed, surface, vision, shroud, clear_height, radius} of a template, each from the nearest
    template up its inheritFrom chain that writes it (KindOf edited down the chain, edit_kinds): a Nanocore egg
    writes its LocomotorSet and KindOf define but not EditorSorting (BaseEgg's UNIT). own: {id: xml} of a mission's
    units, read over the retail templates they inherit from. A campaign override (the same id inheriting itself)
    reads over the block of its own name's file."""
    surfaces = surfaces if surfaces is not None else _surfaces()
    key = template.lower()
    mine = xml is not None or bool((own or {}).get(template))
    if not mine and key in _resolved:
        return _resolved[key]
    if xml is None:
        xml = _xml(template, own)
    head = _head(xml, template)
    up = parent(xml, template) if depth < 10 else None
    if not up:
        base = dict(sorting=None, kinds=set(), speed=None, surf=None, vision=None, shroud=None, clear_height=None,
                    radius=None)
    elif up.lower() == key:
        text = retail_xml(up)
        base = resolve(up, None, surfaces, _block_of(text, up) or text, depth + 1)
    else:
        base = resolve(up, own, surfaces, None, depth + 1)
    out = dict(base)
    sort, kind = _attr(head, 'EditorSorting'), _attr(head, 'KindOf')
    if sort:
        out['sorting'] = sort
    if kind is not None:
        out['kinds'] = edit_kinds(base['kinds'], kind, dict(DEFINE.findall(xml)))
    for k, v in _own_fields(xml or '', surfaces).items():
        if v is not None:
            out[k] = v
    if not mine:
        _resolved[key] = out
    return out


def read_xml(template, own=None, surfaces=None):
    """One unit's table entry: speed (the NORMAL LocomotorSet), surface, vision, kinds -- resolve()d up its chain;
    a building (sorted STRUCTURE) counts STRUCTURE among its kinds."""
    from engine.modules import locomotor
    r = resolve(template, own, surfaces)
    kinds = set(r['kinds']) | ({'STRUCTURE'} if r['sorting'] == 'STRUCTURE' else set())
    return dict(speed=r['speed'], surface=locomotor.surface_of(r['surf'] or [], kinds), vision=r['vision'],
                swim=swim_speeds(template, own),
                shroud=r['shroud'], kinds=sorted(kinds), clear_height=r['clear_height'], radius=r['radius'])


def radius(text):
    """R8: the bounding circle radius of a unit's Geometry (its first Shape): a BOX's corner, sqrt(major^2 + minor^2);
    a CYLINDER's or SPHERE's MajorRadius (Generals GeometryInfo::calcBoundingStuff). The weapon reach is measured
    between these circles (sim.Sim.in_range). None when the XML has no Shape."""
    g = re.search(r'<Geometry\b.*?</Geometry>', text, re.S)
    m = re.search(r'<Shape\b(.*?)/?>', g.group(0) if g else '', re.S)
    if not m:
        return None
    a = m.group(1)
    # retail writes some with spaces round '=' (OreNode: Type= "BOX", MajorRadius = "33.3968")
    kind = re.search(r'\bType\s*=\s*"([^"]+)"', a)
    major, minor = (re.search(rf'\b{n}\s*=\s*"([\d.]+)"', a) for n in ('MajorRadius', 'MinorRadius'))
    major = float(major.group(1)) if major else 0.0
    if kind and kind.group(1).upper() == 'BOX':
        minor = float(minor.group(1)) if minor else 0.0
        return (major * major + minor * minor) ** 0.5
    return major


def units():
    """(template lower case, its index entry with EditorSorting resolved up the chain, its XML file) for every unit
    and building: the index's file, or -- where the index points at a campaign override (Includes/CampaignOverrides:
    an edit, not the unit) -- the SageXML file of the template's own name. A template that does not write its
    EditorSorting takes its base's (the Nanocore eggs: BaseEgg's UNIT). The index and the SDK missing is an error,
    not no units: the tables built from this are cached, and an empty one hid it (line A, 11-13)."""
    require_data()
    idx = json.load(open(INDEX, encoding='utf-8'))
    by_name = {}
    for root, _, files in os.walk(SAGEXML):
        for f in files:
            if f.endswith('.xml'):
                by_name.setdefault(f[:-4].lower(), os.path.join(root, f))
    surfaces = _surfaces()
    for t, e in idx.items():
        f = e.get('file', '')
        path = os.path.join(SAGEXML, *f[5:].split('/')) if f.startswith('DATA:') else ''
        if 'CampaignOverrides' in f:
            path = by_name.get(t, '')
        sort = e.get('EditorSorting') if 'CampaignOverrides' not in f else None
        e = dict(e, EditorSorting=sort or resolve(t, surfaces=surfaces)['sorting'] or '')
        if e['EditorSorting'] in ('UNIT', 'STRUCTURE') and path and os.path.exists(path):
            yield t, e, path


class MissingData(FileNotFoundError):
    """The retail data the simulator's tables are built from is not where labpaths says (a worktree without work\\,
    a clean clone): say so instead of building, and caching, empty tables."""


def require_data(paths=None):
    paths = paths or (INDEX, SAGEXML, LOCOMOTORS, ARMOR)
    missing = [p for p in paths if not os.path.exists(p)]
    if missing:
        raise MissingData(f'simulator data missing: {", ".join(missing)} (labpaths.WORK = {labpaths.WORK}, '
                          f'SDK3 = {labpaths.SDK3}); set CNV_WORK / CNV_SDK to the main checkout\'s')


def _cached(path, build, empty):
    """The cache at `path`, else build() written there. A cache that is `empty` (an earlier run without the data
    wrote it) is not trusted: it is built again, which raises MissingData if the data is still missing; and an empty
    build is never written."""
    if os.path.exists(path):
        got = json.load(open(path, encoding='utf-8'))
        if not empty(got):
            return got
    got = build()
    if empty(got):
        raise MissingData(f'simulator data gave an empty table for {path} (labpaths.WORK = {labpaths.WORK})')
    os.makedirs(os.path.dirname(path), exist_ok=True)
    json.dump(got, open(path, 'w', encoding='utf-8'), indent=0)
    return got


def _build():
    surfaces = _surfaces()
    return {t: read_xml(t, surfaces=surfaces) for t, _, _ in units()}


_table = None


def table():
    global _table
    if _table is None:
        _table = _cached(CACHE, _build, lambda t: not t)
    return _table


# ---- combat: health, armour, weapons (sim.py's fight model; docs/engine: none of it settled on the bench yet)
def fly_height(template, own=None):
    """The PreferredHeight of its NORMAL LocomotorSet's locomotor (retail Locomotor.xml), 0.0 without one: the
    Apollo's / MiG's 175 (bench 11-11 engine_crash_fall: both killed 174.94 over the ground)."""
    def read(xml):
        for m in re.finditer(r'<LocomotorSet\b(.*?)/?>', xml or '', re.S):
            cond = re.search(r'\bCondition="([^"]+)"', m.group(1))
            lo = re.search(r'\bLocomotor="([^"]+)"', m.group(1))
            if lo and (not cond or cond.group(1) == 'NORMAL'):
                return lo.group(1)
        return None
    loco = _chain(template, own, read)
    if not loco or not os.path.exists(LOCOMOTORS):
        return 0.0
    text = open(LOCOMOTORS, encoding='utf-8', errors='replace').read()
    m = re.search(r'<LocomotorTemplate\b[^>]*\bid="' + re.escape(loco) + r'"[^>]*>', text, re.S)
    h = m and re.search(r'\bPreferredHeight="([\d.]+)"', m.group(0))
    return float(h.group(1)) if h else 0.0


def kind_of(kinds):
    for k in ('STRUCTURE', 'AIRCRAFT', 'SHIP', 'INFANTRY', 'VEHICLE'):
        if k in kinds:
            return k
    return ''


def locomotor_of(template, own, condition):
    """(Speed, its Locomotor's Surfaces) of the template's LocomotorSet for that Condition (NORMAL, SUPERSONIC ...), up
    its chain; (None, []) when it has none (a toggle's state switches it: the Tengu's jet 200 against 100 on the
    ground; the Sea-Wing's SUPERSONIC on AIR, engine_acts_wing)."""
    from engine.modules import locomotor
    try:
        found = _chain(template, own, lambda xml: locomotor.speed_of(locomotor.sets(xml), condition))
    except (OSError, ValueError):
        found = None
    loco = _surfaces().get(found.locomotor) if found else None
    return (found.speed if found else None), (loco.surfaces if loco else [])


def swim_speeds(template, own=None):
    """(land, water) Speeds of an amphibian's NORMAL LocomotorSets when one is water-only and another is not, else
    None: the assault destroyer's SHIPLAND 50 / SHIPWATER 75 (stats reads the first set; the units table keeps this
    as 'swim'). The game moves it by the set whose Surfaces hold the cell under it (bench 12-10 skirmish, Goat
    Island: the assault destroyer 75 on water, 50 on land)."""
    from engine.modules import locomotor
    surf = _surfaces()

    def read(xml):
        found = [s for s in locomotor.sets(xml) if s.condition == 'NORMAL' and s.speed is not None]
        wet = [s for s in found if s.locomotor in surf and set(surf[s.locomotor].surfaces) <= {'WATER', 'DEEP_WATER'}]
        dry = [s for s in found if s not in wet]
        return ([dry[0].speed, wet[0].speed] if wet and dry else []) if found else None     # []: sets, not both kinds
        # (a list: the units table's JSON cache gives one back)
    try:
        got = _chain(template, own, read) or None
    except (OSError, ValueError):
        got = None
    return got


_turning_memo = {}


def turning(template, own=None):
    """The engine.modules.locomotor.Locomotor the template's NORMAL LocomotorSet names, up its chain: how fast it
    turns (360 / TurnTimeSeconds) and its TurnThresholdHS. Bench airev1t (B round 195, A round 227,
    tests/test_turn_rate.py): Hammers (1.25 s), Guardians (1.0 s) and Apocalypses (3 s) turn 19 / 24 / 8 deg a frame
    in place from the order frame on, drive on the frame that starts within ~9 deg of their way, and turn to the
    form-up facing the frame after they arrive; a 51 deg turn (under the threshold) in place too. Infantry
    (TestReactiveLocomotorHUMAN, 0.5 s, no threshold) not benched. None when the template has no locomotor (a
    building)."""
    from engine.modules import locomotor
    key = (template, (own or {}).get(template))
    if key not in _turning_memo:
        try:
            normal = _chain(template, own, lambda xml: next((s for s in locomotor.sets(xml) if s.condition ==
                                                             'NORMAL' and s.locomotor), None))   # by name, not speed
        except (OSError, ValueError):
            normal = None
        _turning_memo[key] = _surfaces().get(normal.locomotor) if normal else None
    return _turning_memo[key]


_radii = {}


def _retail_radius(template):
    """radius() of a retail template the unit table leaves out (props, ore nodes), None without XML or Shape."""
    if template not in _radii:
        try:
            _radii[template] = radius(retail_xml(template) or '')
        except (OSError, ValueError):
            _radii[template] = None
    return _radii[template]


def stats(template, own=None):
    """{speed, surface, vision, shroud, kinds, radius, guessed} for a template; own: {id: xml text} of the mission's units."""
    if own and template in own:
        e = read_xml(template, own)
    else:
        e = dict(table().get(template.lower()) or {})
        if not e:                       # outside the unit table (not sorted UNIT / STRUCTURE: S02_ExplodingMig, a
            try:                        # prop vehicle): its own chain, so its KindOf (NOT_AUTOACQUIRABLE) is read
                e = read_xml(template) if _xml(template) else {}
            except (OSError, ValueError):
                e = {}
    guessed = []
    kinds = set(e.get('kinds') or [])
    speed, vision = DEFAULTS[kind_of(kinds)]
    if e.get('speed') is None:
        if 'STRUCTURE' not in kinds:            # a building does not move: nothing guessed
            guessed.append('speed')
        e['speed'] = speed
    if e.get('vision') is None:
        guessed.append('vision')
        e['vision'] = vision
    e.setdefault('surface', 'ground')
    e.setdefault('shroud', None)
    if e.get('clear_height') is None:
        e['clear_height'] = CLEAR_HEIGHT
    if e.get('radius') is None and not (own and template in own):
        e['radius'] = _retail_radius(template)      # outside the table (an ore node): its retail Geometry
    if e.get('radius') is None:
        e['radius'] = 0.0               # no Shape: a point (centre to centre)
    e['kinds'] = sorted(kinds)
    e['guessed'] = guessed if e.get('kinds') or own else ['all']
    return e
