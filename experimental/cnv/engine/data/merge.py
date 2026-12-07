"""A template's effective module tree: the source GameObjects (a mission's own, the SDK's, retail) parsed with
ElementTree, XIncludes and defines resolved, and merged up inheritFrom by the SDK's rules (xml_merge.md):
module_blocks gives a tag's blocks in effective module order. engine.data.units re-exports these names (its old
home)."""
import os
import re
import xml.etree.ElementTree as ET

import engine.data.source as simsource
from engine.data.source import SAGEXML, _reads, _sdk_source, _text, expand, labpaths, retail_xml


BODY = frozenset({'ActiveBody', 'ImmortalBody', 'PropBody', 'ManagerBody', 'ManagedActiveBody',
                  'ManagedImmortalBody', 'HighlanderBody'})


class _ModuleTemplates:
    """Read source GameObjects and merge the parts that supply module data."""

    ASSET = 'uri:ea.com:eala:asset'
    XI = 'http://www.w3.org/2001/XInclude'
    XAI = 'uri:ea.com:eala:asset:instance'
    JOIN = f'{{{XAI}}}joinAction'
    POSITION = f'{{{XAI}}}insertPosition'
    XSD = '{http://www.w3.org/2001/XMLSchema}'
    GROUPS = frozenset({'Behaviors', 'Body', 'AI', 'Draws', 'ClientUpdates', 'ClientBehaviors'})
    # The attribute a repeated element is matched by in a container of this type, 'id' elsewhere (xml_merge.md b).
    # Review l P2 (W2b, INFERRED: xml_merge.md measured the lower-case id only): a WeaponSetUpdate's slots by their
    # ID (each slot kind its own schema element, so by (tag, ID)); a child's slot of a new ID is still added after
    # the parent's. A slot's <Weapon> lines have no key (one slot holds several lines of one Ordering, each under its
    # own status: 295 templates, w2b_draft): a child's lines are added after the parent's in the merged slot.
    KEYS = {'WeaponSetUpdateModuleData': 'ID'}

    @classmethod
    def _document(cls, text):
        # Unit XML also accepts bare GameObject fragments with the standard prefixes.
        text = re.sub(r'^\s*\ufeff?\s*<\?xml\s[^?]*\?>', '', text, count=1)
        return ET.fromstring(f'<Source xmlns:xi="{cls.XI}" xmlns:xai="{cls.XAI}">{text}</Source>')

    @classmethod
    def _includes(cls, node, path, active):
        for i, child in reversed(list(enumerate(node))):
            if child.tag != f'{{{cls.XI}}}include':
                cls._includes(child, path, active)
                continue
            href = child.get('href', '').replace('\\', '/')
            source = os.path.normpath(os.path.join(SAGEXML, href[5:]) if href.startswith('DATA:')
                                      else os.path.join(os.path.dirname(path) if path else SAGEXML, href))
            if source in active:
                raise ValueError(f'circular XML include: {source}')
            fragment = cls._document(_text(source))
            cls._includes(fragment, source, active | {source})
            node.remove(child)
            node[i:i] = list(fragment)

    @classmethod
    def _objects(cls, text, path=None):
        key = ('module_objects', text, path)
        if key not in _reads:
            root = cls._document(text)
            cls._includes(root, path, {path} if path else set())
            for node in root.iter():
                node.tag = node.tag.removeprefix(f'{{{cls.ASSET}}}')
            objects = {}
            for asset in (root, *root.findall('AssetDeclaration')):
                local = {d.attrib['name']: d.attrib['value']
                         for d in asset.findall('Defines/Define') if 'name' in d.attrib and 'value' in d.attrib}
                for obj in asset.findall('GameObject'):
                    for node in obj.iter():
                        for attr, value in node.attrib.items():
                            if value.startswith('=') and ('$' in value or "'" in value):
                                node.set(attr, expand(value, extra=local))
                        if node.text and node.text.strip().startswith('=$'):
                            node.text = expand(node.text.strip(), extra=local)
                    name = obj.get('id', '').lower()
                    if name in objects:
                        raise ValueError(f'duplicate GameObject: {name}')
                    objects[name] = obj
            _reads[key] = objects
        return _reads[key]

    @classmethod
    def _lookup(cls, name, own, source=None, original=False):
        if source is not None and name in source:
            return source
        if not original:
            for xml in own:
                objects = cls._objects(xml)
                if name in objects:
                    return objects
        path = None if original else _sdk_source(name)
        if path:
            objects = cls._objects(_text(path), path)
            if name in objects:
                return objects
        text = retail_xml(name)
        return cls._objects(text, simsource._retail_files.get(name)) if text else {}

    @classmethod
    def _types(cls):
        key = ('module_schema_types', labpaths.SDK3)
        if key not in _reads:
            schema = os.path.join(labpaths.SDK3, 'Schemas', 'xsd', 'CnC3Types.xsd')
            types, seen, pending = {}, set(), [schema]
            while pending:
                path = pending.pop()
                if path in seen:
                    continue
                seen.add(path)
                root = ET.parse(path).getroot()
                for node in root:
                    if node.tag == cls.XSD + 'include':
                        pending.append(os.path.normpath(os.path.join(os.path.dirname(path), node.attrib['schemaLocation'])))
                    elif node.tag == cls.XSD + 'complexType':
                        types[node.attrib['name']] = node
            _reads[key] = types
        return _reads[key]

    @classmethod
    def _fields(cls, type_name):
        """Nested element types, order and cardinality from the SDK's XML schema."""
        key = ('module_schema_fields', type_name)
        if key not in _reads:
            slots = []

            def fields(node):
                for part in node:
                    kind = part.tag.removeprefix(cls.XSD)
                    if kind == 'element':
                        slots.append(([part], part.get('maxOccurs', '1') != '1'))
                    elif kind == 'choice':
                        slots.append((part.findall(cls.XSD + 'element'), part.get('maxOccurs', '1') != '1'))
                    elif kind == 'extension':
                        base = cls._types().get(part.get('base'))
                        if base is not None:
                            fields(base)
                        fields(part)
                    elif kind in ('sequence', 'all', 'complexContent'):
                        fields(part)

            node = cls._types().get(type_name)
            if node is not None:
                fields(node)
            _reads[key] = {part.attrib['name']: (part.get('type'), slot, many)
                           for slot, (choices, many) in enumerate(slots) for part in choices}
        return _reads[key]

    @classmethod
    def _join(cls, parent, child, match, *, inherit, position):
        """Overlay the next child in its container. Replace takes the insertion path after removing its match."""
        action = child.get(cls.JOIN)
        if action is not None and not inherit:
            raise ValueError(f'{action} on {child.tag} without inheritFrom')
        if action == 'Remove':
            if match is None:
                raise ValueError(f'Remove has no matching {child.tag} ({child.get("id", "")})')
            parent.remove(match)
            return
        if match is not None and (action == 'Replace' or match.tag != child.tag):
            parent.remove(match)
            match = None
        if match is None:
            match = ET.Element(child.tag)
            parent.insert(position, match)
        match.attrib.update((key, value) for key, value in child.attrib.items() if key not in (cls.JOIN, cls.POSITION))
        if child.text and child.text.strip():
            match.text = child.text
        return match

    @classmethod
    def _merge(cls, parent, child, type_name, inherit):
        layout = cls._fields(type_name)
        default = (None, len(layout), False)
        for node in child:
            if child.tag == 'GameObject' and node.tag not in cls.GROUPS and node.tag != 'CrusherInfo':
                continue
            nested, slot, many = layout.get(node.tag, default)
            match, position = None, len(parent)
            if inherit:
                attr = cls.KEYS.get(type_name, 'id')
                key = node.get(attr)
                top = node.get(cls.POSITION) == 'Top'
                match_index = None
                for i, old in enumerate(parent):
                    old_slot = layout.get(old.tag, default)[1]
                    same = old_slot == slot and (node.tag in layout or old.tag == node.tag)
                    if same and (not many or key is not None and old.get(attr) == key):
                        match, match_index = old, i
                    if old_slot > slot or (same and top):
                        position = min(position, i)
                if match_index is not None and match_index < position and (
                        node.get(cls.JOIN) == 'Replace' or match.tag != node.tag):
                    position -= 1
            merged = cls._join(parent, node, match, inherit=inherit, position=position)
            if merged is not None:
                cls._merge(merged, node, nested, inherit)
        if child.tag == 'Body' and not len(parent):
            raise ValueError('Body has no module')

    @classmethod
    def _effective(cls, name, own, source=None, trail=frozenset(), original=False):
        objects = cls._lookup(name, own, source, original)
        obj = objects.get(name)
        if obj is None:
            return ET.Element('GameObject')
        ident = (name, id(obj))
        if ident in trail:
            raise ValueError(f'circular template inheritance: {name}')
        up = obj.get('inheritFrom', '').lower()
        if up == name:
            merged = cls._effective(name, (), trail=trail | {ident}, original=True)
        elif up:
            merged = cls._effective(up, own, objects, trail | {ident})
        else:
            merged = ET.Element('GameObject')
        cls._merge(merged, obj, 'GameObject', bool(up))
        return merged

    @staticmethod
    def _blocks(obj):
        blocks = {}
        for group in obj:
            for node in group if group.tag in _ModuleTemplates.GROUPS else (group,):
                xml = ET.tostring(node, encoding='unicode', short_empty_elements=False)
                head, _, rest = xml.partition('>')
                inner = rest.rsplit('</', 1)[0]
                blocks.setdefault(node.tag, []).append((head[len(node.tag) + 1:], inner))
        return blocks

    @classmethod
    def blocks(cls, template, tag, own):
        name = template.lower()
        direct = (own or {}).get(template)
        if tag == 'LifetimeUpdate':
            # The simulator arms scripted lifetimes only on mission-owned templates that declare one.
            obj = cls._objects(direct).get(name) if direct else None
            return cls._blocks(obj).get(tag, []) if obj is not None else []
        files = dict.fromkeys((direct, *(own or {}).values()))
        sources = tuple(xml for xml in files if xml)
        key = ('module_blocks', name, sources)
        if key not in _reads:
            _reads[key] = cls._blocks(cls._effective(name, sources))
        return list(_reads[key].get(tag, ())) if tag else list(_reads[key])


def module_blocks(template, tag, own=None):
    """[(attribute text, inner XML)] for this tag in the merged GameObject, in effective module order (tag None: the
    module tags, in the order they first come)."""
    return _ModuleTemplates.blocks(template, tag, own)
