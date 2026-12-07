"""Object creation lists from the game's data: the ObjectCreationLists (retail, and a mission's own: _ocl_table,
_ocl), what one makes and when (ocl_round: its weapons' rounds; ocl_objects, ocl_wrecks: the objects and wrecks it
leaves), the OCL a special power fires (ocl_power), and the empty / Iron Curtain lists (empty_ocl, iron_curtain_ocl).
engine.data.units re-exports these names (its old home)."""
import os
import re
import xml.etree.ElementTree as ET

from engine.data.source import SAGEXML, _chain, _inherited, expand, retail_xml
from engine.data.weapons import _frames
from engine.ports.templates import attr as _attr, blocks as _blocks, num as _num, secs as _secs


_ocls = None


def _ocl_table():
    """ObjectCreationList id -> [(count, object template)] (every CreateObject of it), from the SageXML."""
    global _ocls
    if _ocls is None:
        _ocls = {}
        for root, _, files in os.walk(SAGEXML):
            for f in files:
                if not f.endswith('.xml'):
                    continue
                text = open(os.path.join(root, f), encoding='utf-8', errors='replace').read()
                if '<ObjectCreationList' not in text:
                    continue
                for head, body in _blocks(re.sub(r'<!--.*?-->', '', text, flags=re.S), 'ObjectCreationList'):
                    made, count = [], 1
                    for m in re.finditer(r'<CreateObject\b([^>]*)>([^<]*)', body):
                        if m.group(1).strip():                  # the outer element: its options and Count
                            count = int(_num(_attr(m.group(1), 'Count'), 1.0))
                        elif m.group(2).strip():                # the inner one: the template's name
                            made.append((count, m.group(2).strip()))
                    if _attr(head, 'id'):
                        _ocls[_attr(head, 'id')] = made
    return _ocls


def _game_object(template):
    """The <GameObject id=template> block of the retail file of that name ('' when none): a file can hold more than
    one (the Athena's effect and its veteran one)."""
    for head, body in _blocks(retail_xml(template), 'GameObject'):
        if _attr(head, 'id') == template:
            return body
    return ''


def ocl_round(ocl, weapons):
    """(damage, damage type) of one firing of a weapon whose WeaponOCLNugget makes `ocl`: each object it makes that
    lives LifetimeUpdate's MinLifetime and fires a FireWeaponUpdate weapon all that time (every frame for a weapon
    with no firing duration or shot delay; its own pre-attack is not waited for) and its FireWeaponWhenDead weapon once.
    Bench engine_oclone a 2026-11-10: FireDelay0.1s rounds to2frames; firing
    frames2..30 gives29x20, plus20 on death=600raw on a1000HP Hammer (40% left). An object with no FireWeaponUpdate (a drone with weapons of its own,
    the carrier's) gives 0: a unit the simulator would have to make (simcoverage lists it)."""
    from engine.data.units import LIFE_FPS  # noqa: I001  (still in the facade: moves out with its cluster)
    dmg, typ = 0.0, ''
    for count, template in _ocl_table().get(ocl, []):
        body = re.sub(r'<!--.*?-->', '', _game_object(template), flags=re.S)
        life = re.search(r'<LifetimeUpdate\b[^>]*MinLifetime="([^"]+)"', body)
        fire = [(_attr(h, 'WeaponName'), _secs(_attr(h, 'FireDelay', '0s')))
                for h, _ in _blocks(body, 'FireWeaponNugget')]
        dead = [_attr(h, 'DeathWeapon') for h, _ in _blocks(body, 'FireWeaponWhenDead')]
        if not (life and any(w in weapons for w, _ in fire)):
            continue
        each = 0.0
        for wid, delay in fire:
            if wid in weapons:
                w = weapons[wid]
                every = max(1, _frames(max(w['fire'], w['delay'], 1.0 / LIFE_FPS)))
                first = max(1, _frames(delay))
                end = _frames(_secs(life.group(1)))
                # GUESSED endpoint convention beyond the Athena case: final lifetime
                # frame is included, then death weapon; engine_oclone replays600 total.
                shots = max(0, 1 + (end - first) // every)
                each += shots * w['damage']
                typ = typ or w['type']
        for wid in dead:
            if wid in weapons:
                each += weapons[wid]['damage']
                typ = typ or weapons[wid]['type']
        dmg += count * each
    return dmg, typ


_ocl_text = None


def _ocl(name, own=None):
    """(head, body) of an ObjectCreationList: a mission unit's own first, else retail's ObjectCreationLists.xml."""
    global _ocl_text
    for text in (own or {}).values():
        for h, b in _blocks(text or '', 'ObjectCreationList'):
            if _attr(h, 'id') == name:
                return h, b
    if _ocl_text is None:
        p = os.path.join(SAGEXML, 'GlobalData', 'ObjectCreationLists.xml')
        _ocl_text = re.sub(r'<!--.*?-->', '', open(p, encoding='utf-8', errors='replace').read(), flags=re.S) \
            if os.path.exists(p) else ''
    return next(((h, b) for h, b in _blocks(_ocl_text, 'ObjectCreationList') if _attr(h, 'id') == name), None)


_wreck_memo = {}


def ocl_wrecks(name, own=None):
    """What an ObjectCreationList makes fall when its CreateObjectDie takes a death in the air (Physics P5,
    benches/body_death/state/checks.py#engine_crash_fall; the module: engine/modules/createobjectdie.py): (choose_one, [wreck]), None without
    the list. A wreck: dict(template, scale = the nugget's VelocityScale of the plane's velocity (INHERIT_VELOCITY
    nuggets only), gravity = its own Physics GravityMultiplier (default 1), falls = KillWhenRestingOnGround; its death weapons:
    simbody.Life.wreck_blasts, step B5c). The Apollo's: CHOOSE_ONE of AlliedFighterAircraft_Collapse
    (debris, no weapon) and AlliedFighterAircraft_Dying (x 0.5, falls, 150 EXPLOSIVE radius 20, allies 50 %)."""
    key = ('ocl', name, tuple((own or {}).values()))
    if key in _wreck_memo:
        return _wreck_memo[key]
    got = _ocl(name, own) if name else None
    if not got:
        _wreck_memo[key] = None
        return None
    head, body = got
    wrecks = []
    for ch, cb in re.findall(r'<CreateObject\b(\s[^>]*)>((?:\s*<CreateObject>[^<]*</CreateObject>)+)', body):
        objs = re.findall(r'<CreateObject>\s*([^<\s]+)\s*</CreateObject>', cb)
        if not objs or 'INHERIT_VELOCITY' not in (_attr(ch, 'Disposition') or ''):
            continue
        scale = _num(expand(_attr(ch, 'VelocityScale') or '1'), 1.0)
        for w in objs:
            def physics(xml):
                p = next(_blocks(re.sub(r'<!--.*?-->', '', xml or '', flags=re.S), 'Physics'), None)
                return p[0] if p else None
            ph = _chain(w, own, physics) or ''
            wrecks.append(dict(template=w, scale=scale, gravity=_num(_attr(ph, 'GravityMultiplier') or '1', 1.0),
                               falls=(_attr(ph, 'KillWhenRestingOnGround') or '').lower() == 'true',
                               live='REQUIRES_LIVE_PLAYER' in (_attr(ch, 'Options') or '').split()))
    _wreck_memo[key] = ('CHOOSE_ONE' in (_attr(head, 'Flags') or ''), wrecks)
    return _wreck_memo[key]


def ocl_objects(name, own=None):
    """[(template, health share, live)] an ObjectCreationList's <CreateObject> nuggets list, in order (each once a
    listing; Count, the disposition and the other nuggets not read): what a death of age or a structure's in a fight
    leaves (CreateObjectDie, Life.leave). The share is the middle of the nugget's MinHealth..MaxHealth (default 1; the
    game rolls it -- bench 11-22 aigarrbld: one Peacekeeper of ~0.55 off 0.3..0.75, INFERRED); live: its Options name
    REQUIRES_LIVE_PLAYER."""
    got, made, share, live = _ocl(name, own) if name else None, [], 1.0, False
    for head, inner in re.findall(r'<CreateObject\b([^>]*)>([^<]*)', got[1] if got else ''):
        if inner.strip():
            made.append((inner.strip(), share, live))
        else:                                               # the outer element: its health share and options
            share = (_num(_attr(head, 'MinHealth'), 1.0) + _num(_attr(head, 'MaxHealth'), 1.0)) / 2
            live = 'REQUIRES_LIVE_PLAYER' in (_attr(head, 'Options') or '').split()
    return made


def ocl_power(template, power, own=None):
    """The matching host OCLSpecialPower attributes, or None (nearest module group).

    Only Iron Curtain's retail payload and a locally declared empty OCL are
    replayed; callers must keep other OCL configurations as explicit gaps.
    """
    def read(xml):
        xml = re.sub(r'<!--.*?-->', '', xml or '', flags=re.S)
        heads = [head for head, _ in _blocks(xml, 'OCLSpecialPower')]
        return [{key: _attr(head, key) for key in
                 ('SpecialPowerTemplate', 'OCL', 'CreateLocation', 'CanAffectObjectFilter')}
                for head in heads] or None
    modules = _inherited(template, own, read, None) or []
    return next((module for module in modules if (module['SpecialPowerTemplate'] or '').lower() == power.lower()),
                None)


def empty_ocl(ocl, own=None):
    """E63: a resolved local OCL with no nuggets and default flags does nothing.

    A missing reference is not an empty list. Nonempty lists remain unmodeled;
    this does not infer behavior from their names or just their object count.
    Explicit NONE flags and equivalent local declarations are INFERRED from
    schema defaults; the bench uses one self-closing list with omitted flags.
    """
    for xml in (own or {}).values():
        xml = re.sub(r'<!--.*?-->', '', xml, flags=re.S)
        for head, inner in _blocks(xml, 'ObjectCreationList'):
            if _attr(head, 'id') == ocl:
                return (not inner.strip() and _attr(head, 'Flags', 'NONE') == 'NONE' and
                        set(re.findall(r'(\w+)\s*=', head)) <= {'id', 'Flags'})
    return False


def iron_curtain_ocl(ocl, own=None, *, zero_count=False):
    """E64: resolve the reference, accepting only the measured retail payload.

    engine_oclcopy replays the same CreateObject/IronCurtainEffect under a
    new local id. This dispatches the existing effect; it does not implement
    general OCL creation. Attribute order/whitespace equivalence is INFERRED.
    E65 zero_count resolves only that same payload with outer Count="0";
    callers dispatch the cast but no protection. Other counts/payloads stay gaps.
    A local declaration takes precedence over the familiar retail name.
    """
    def declarations(xml):
        xml = re.sub(r'<!--.*?-->', '', xml, flags=re.S)
        return list(_blocks(xml, 'ObjectCreationList'))

    def signature(head, inner, expected_zero=False):
        try:
            root = ET.fromstring(f'<ObjectCreationList {head}>{inner}</ObjectCreationList>')
        except ET.ParseError:
            return None
        root.attrib.pop('id', None)
        if expected_zero:
            children = list(root)
            if len(children) != 1 or children[0].tag != 'CreateObject':
                return None
            children[0].set('Count', '0')

        def tree(node):
            return (node.tag, tuple(sorted(node.attrib.items())),
                    (node.text or '').strip(), (node.tail or '').strip(),
                    tuple(tree(child) for child in node))
        return tree(root)

    with open(os.path.join(SAGEXML, 'GlobalData', 'ObjectCreationLists.xml'),
              encoding='utf-8-sig') as f:
        retail = declarations(f.read())
    expected = next((signature(head, inner, zero_count) for head, inner in retail
                     if _attr(head, 'id') == 'OCL_IronCurtain'), None)
    for xml in (own or {}).values():
        for head, inner in declarations(xml):
            if _attr(head, 'id') == ocl:
                return expected is not None and signature(head, inner) == expected
    return not zero_count and ocl == 'OCL_IronCurtain' and expected is not None
