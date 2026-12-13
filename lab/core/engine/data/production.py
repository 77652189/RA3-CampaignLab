"""What a template builds and needs, from the game's data: the command sets and LogicCommands (retail GlobalData,
then a mission's own XML: _commands), a template's command set and build menu (command_set, menu, build_button,
built, upgrade_menu), the UpgradeTemplates (upgrade_type, upgrade_cost, upgrade_needs), its cost and build time
(production), energy, GameDependency (needs), TechUpgradeReceivers and the exit its units leave by (exit_of).
engine.data.units re-exports these names (its old home)."""
import os
import re

from engine.data.module_reads import LIFE_FPS
from engine.data.source import SAGEXML, _inherited, _reads, _text, campaign_text, parent, xml_chain
from engine.ports.templates import attr as _attr, blocks as _blocks, num as _num, secs as _secs


# ---- production: what a factory builds, for how much, how long (sim.Sim.offers / order_build; docs/engine/production.md)
COMMAND_SETS = os.path.join(SAGEXML, 'GlobalData', 'LogicCommandSet.xml')
COMMANDS = os.path.join(SAGEXML, 'GlobalData', 'LogicCommand.xml')
_retail_commands = None


def _read_commands(text, sets, cmds):
    for head, inner in _blocks(text, 'LogicCommandSet'):
        if _attr(head, 'id'):           # a set inheriting another (JapanBarracksCommandSet): the base's buttons first
            own = re.findall(r'<Cmd>\s*([^<\s]+)', re.sub(r'<!--.*?-->', '', inner, flags=re.S))
            sets[_attr(head, 'id')] = sets.get(_attr(head, 'inheritFrom', ''), []) + own
    for head, inner in _blocks(text, 'LogicCommand'):     # UNIT_BUILD: its <Object>; OBJECT_ / PLAYER_UPGRADE: its <Upgrade>
        m = re.search(r'<Object>\s*([^<\s]+)', inner) or re.search(r'<Upgrade>\s*([^<\s]+)', inner)
        if _attr(head, 'id'):
            cmds[_attr(head, 'id')] = (_attr(head, 'Type', ''), m.group(1) if m else None)


def _commands(own=None):
    """({command set: [command]}, {command: (Type, Object)}): the SDK's GlobalData, then the mission's own XML on top."""
    global _retail_commands
    if _retail_commands is None:
        sets, cmds = {}, {}
        for p in (COMMAND_SETS, COMMANDS):
            if os.path.exists(p):
                _read_commands(open(p, encoding='utf-8', errors='replace').read(), sets, cmds)
        _retail_commands = sets, cmds
    if not own:
        return _retail_commands
    sets, cmds = dict(_retail_commands[0]), dict(_retail_commands[1])
    for xml in own.values():
        _read_commands(xml or '', sets, cmds)
    return sets, cmds


class _ProductionTemplates:
    @staticmethod
    def key(query, template, own):
        # Even an ancestor can be overridden, and _xml uses exact keys and searches files in order.
        return (query, template, tuple(own.items())) if own else (query, template.lower())

    @staticmethod
    def buttons(structure, own, upgrades):
        selected = command_set(structure, upgrades, own)
        # For an already selected set, only the ordered LogicCommand(Set) sources matter.
        key = ('production_buttons', selected, tuple(own.values())) if own else ('production_buttons', selected)
        if key not in _reads:
            sets, cmds = _commands(own)
            units, orders, research, yard = [], [], [], []
            for button in sets.get(selected, ()):
                kind, target = cmds.get(button, ('', None))
                if kind == 'CONSTRUCTION_YARD_CONSTRUCT' and target:
                    yard.append(target)
                elif kind == 'UNIT_BUILD':
                    orders.append((button, target))
                    if target:
                        units.append(target)
                elif kind in ('OBJECT_UPGRADE', 'PLAYER_UPGRADE') and target:
                    research.append((target, kind.split('_')[0]))
                    orders.append((button, target))     # a press buys it as the click does (Sim.order_build)
            _reads[key] = tuple(units), tuple(orders), tuple(research), tuple(yard)
        return _reads[key]


def command_set(structure, upgrades=(), own=None):
    """The structure's CommandSet: its own, or the last CommandSetUpgrade's whose TriggeredBy it holds (AlliedConstruction
    Yard: ...Level2 once it holds Upgrade_AlliedTech2, its button then buys Tech3)."""
    key = _ProductionTemplates.key('production_command_set', structure, own)
    if key not in _reads:
        def read(xml):
            bare = re.sub(r'<CommandSetUpgrade\b.*?(/>|</CommandSetUpgrade>)', '', xml, flags=re.S)
            base = (re.findall(r'\bCommandSet="([^"]+)"', bare) or [None])[0]
            swaps = [(_attr(h, 'CommandSet'), frozenset(t.lower() for t in re.findall(r'<TriggeredBy>\s*([^<\s]+)', i)))
                     for h, i in _blocks(xml, 'CommandSetUpgrade')]
            return (base, tuple(swaps)) if base or swaps else None
        _reads[key] = _inherited(structure, own, read, None) or ('', ())
    base, swaps = _reads[key]
    held = {u.lower() for u in upgrades}
    for cs, trig in swaps:
        if cs and trig and trig <= held:
            base = cs
    return base or ''


def menu(factory, own=None, upgrades=(), yard=False):
    """The units a structure builds: its CommandSet's UNIT_BUILD commands' objects, in the sidebar's order (yard: the
    structures its CONSTRUCTION_YARD_CONSTRUCT commands queue, A444)."""
    return list(_ProductionTemplates.buttons(factory, own, upgrades)[3 if yard else 0])


def build_button(factory, template, own=None, upgrades=()):
    """The factory's UNIT_BUILD (or upgrade) command that builds / buys `template` (Command_ConstructAlliedEngineer),
    None when its CommandSet has none (the other way: built)."""
    orders = _ProductionTemplates.buttons(factory, own, upgrades)[1]
    return next((button for button, target in orders if target == template), None)


def built(factory, button, own=None, upgrades=()):
    """The template the factory's `button` builds (a UNIT_BUILD command of its CommandSet), else None."""
    orders = _ProductionTemplates.buttons(factory, own, upgrades)[1]
    return next((target for command, target in orders if command == button), None)


def upgrade_menu(structure, own=None, upgrades=()):
    """The upgrades a structure's buttons buy (OBJECT_UPGRADE: the structure's own; PLAYER_UPGRADE: the player's), as
    [(upgrade, 'OBJECT' | 'PLAYER')] in the sidebar's order."""
    return list(_ProductionTemplates.buttons(structure, own, upgrades)[2])


UPGRADES = os.path.join(SAGEXML, 'GlobalData', 'upgrade.xml')
_upgrades = None


def _upgrade_table():
    global _upgrades
    if _upgrades is None:
        _upgrades = {}
        text = open(UPGRADES, encoding='utf-8', errors='replace').read() if os.path.exists(UPGRADES) else ''
        for head, inner in _blocks(text, 'UpgradeTemplate'):
            if _attr(head, 'id'):
                _upgrades[_attr(head, 'id').lower()] = (
                    int(_num(_attr(head, 'BuildCost'), 0)), _secs(_attr(head, 'BuildTime')),
                    re.findall(r'<RequiredObject>\s*([^<\s]+)', inner), re.findall(r'<NeededUpgrade>\s*([^<\s]+)', inner),
                    (_attr(head, 'Type', '') or '').upper())
        for head, _ in _blocks(campaign_text(), 'UpgradeTemplate'):    # the campaign's edits (A600: Japan's
            cost, secs, *rest = _upgrades.get((_attr(head, 'id') or '').lower(), (0, 0.0, [], [], ''))  # tech 3 60 s)
            _upgrades[_attr(head, 'id').lower()] = (int(_num(_attr(head, 'BuildCost'), cost)),
                                                    _secs(_attr(head, 'BuildTime')) or secs, *rest)
    return _upgrades


def upgrade_type(upgrade, own=None):
    """'OBJECT', 'PLAYER' or ''; mission declarations precede retail upgrade.xml."""
    for xml in (own or {}).values():
        for head, _ in _blocks(re.sub(r'<!--.*?-->', '', xml or '', flags=re.S), 'UpgradeTemplate'):
            if (_attr(head, 'id') or '').lower() == upgrade.lower():
                return (_attr(head, 'Type', '') or '').upper()
    return _upgrade_table().get(upgrade.lower(), (0, 0.0, [], [], ''))[4]


def upgrade_cost(upgrade):
    """(cost, seconds) of an UpgradeTemplate in GlobalData/upgrade.xml (BuildCost, BuildTime; (0, 0.0) where none)."""
    return _upgrade_table().get(upgrade.lower(), (0, 0.0))[:2]


def upgrade_needs(upgrade):
    """(objects, upgrades) the upgrade's GameDependency asks for: Upgrade_AlliedTech2 an AlliedRefinery of the player's
    (bench 2026-11-07 engine_tech: the yard's button is grey without one), Tech3 Upgrade_AlliedTech2 (held by the yard
    that buys it: inference)."""
    return tuple(_upgrade_table().get(upgrade.lower(), (0, 0.0, [], [], ''))[2:4])


def _with_includes(xml):
    """The XML with the text of every DATA:Includes/... file it references (AlliedWarFactory's TechUpgradeReceiver)."""
    out = [xml]
    for href in re.findall(r'href="DATA:([^"]+)"', xml):
        p = os.path.join(SAGEXML, *href.replace('\\', '/').split('/'))
        if ('text', p) in _reads or os.path.exists(p):
            out.append(_text(p))
    return '\n'.join(out)


def tech_receivers(structure, own=None):
    """The structure's TechUpgradeReceiver modules: [(upgrades in lower case, radius, rectangular?, {source templates
    in lower case})] -- an Allied factory takes Upgrade_AlliedTech2 / 3 from a yard or outpost holding it within 600
    (RECTANGULAR; AlliedTechUpgradeReceiverLevel2/3.xml)."""
    key = _ProductionTemplates.key('production_tech_receivers', structure, own)
    if key not in _reads:
        def read(xml):
            return tuple(
                (frozenset(t.lower() for t in re.findall(r'<TriggeredBy>\s*([^<\s]+)', i)), _num(_attr(h, 'Radius'), 0.0),
                 (_attr(h, 'DistanceType', '') or '').upper() == 'RECTANGULAR',
                 frozenset(t.lower() for t in re.findall(r'<IncludeThing>\s*([^<\s]+)', i)))
                for h, i in _blocks(_with_includes(xml), 'TechUpgradeReceiver'))
        _reads[key] = _inherited(structure, own, read, ())
    return [(set(upgrades), radius, rect, set(sources)) for upgrades, radius, rect, sources in _reads[key]]


def production(template, own=None):
    """(cost, seconds): BuildCost Amount and BuildTime of the template's XML ((0, 0.0) where it writes none)."""
    key = _ProductionTemplates.key('production_cost_time', template, own)
    if key not in _reads:
        def read(xml):
            cost = re.search(r'<BuildCost\b[^>]*\bAmount="([\d.]+)"', xml)
            secs = re.search(r'\bBuildTime="([\d.]+)"', xml)
            seconds = float(secs.group(1)) if secs else 0.0
            # An authored zero cost still overrides the parent (E774 Crane refund).
            if cost or seconds:
                return int(float(cost.group(1))) if cost else 0, seconds
            return None
        edit, got = None, None      # an override (the same id inheriting itself) writing only the cost keeps
        for t, xml in xml_chain(template, own):     # its base's BuildTime (E374/E498, Japan's eggs)
            got = read(xml)
            if got and not got[1] and edit is None and (parent(xml, t) or '').lower() == t.lower():
                edit, got = got[0], None
            elif got:
                break
        _reads[key] = (got[0] if edit is None else edit, got[1]) if got else (edit or 0, 0.0)
    return _reads[key]


def energy(template, own=None):
    """EnergyProduction of the template (0 where it writes none): > 0 supplies the owner's power, < 0 is its demand."""
    key = _ProductionTemplates.key('production_energy', template, own)
    if key not in _reads:
        def read(xml):
            m = re.search(r'\bEnergyProduction="(-?[\d.]+)"', xml)
            return int(float(m.group(1))) if m else None
        _reads[key] = _inherited(template, own, read, None) or 0
    return _reads[key]


def needs(template, own=None):
    """(objects, upgrades) its GameDependency asks for: every RequiredObject the player must own, every NeededUpgrade
    the player must hold (all of them: inference, the sidebar's lit buttons not measured)."""
    key = _ProductionTemplates.key('production_needs', template, own)
    if key not in _reads:
        def read(xml):
            _, inner = next(_blocks(xml, 'GameDependency'), (None, ''))
            return (tuple(re.findall(r'<RequiredObject>\s*([^<\s]+)', inner)),
                    tuple(re.findall(r'<NeededUpgrade>\s*([^<\s]+)', inner)))
        _reads[key] = _inherited(template, own, read, ((), ()))
    objects, upgrades = _reads[key]
    return list(objects), list(upgrades)


def exit_of(factory, own=None):
    """(create, rally, door frames) of a factory: UnitCreatePoint and NaturalRallyPoint (x, y) in its own frame (rally
    None where it writes none), and ProductionUpdate's DoorOpeningTime in frames, rounded up (0.66 s -> 10: bench
    2026-11-05 engine_production, every unit appeared 10 frames after its build was full)."""
    key = _ProductionTemplates.key('production_exit', factory, own)
    if key not in _reads:
        def read(xml):
            if '<ProductionUpdate' not in xml:
                return None

            def point(tag):
                head, _ = next(_blocks(xml, tag), (None, ''))
                return None if head is None else (_num(_attr(head, 'x'), 0.0), _num(_attr(head, 'y'), 0.0))
            head, _ = next(_blocks(xml, 'ProductionUpdate'), ('', ''))
            door = _secs(_attr(head or '', 'DoorOpeningTime', '0s'))
            return point('UnitCreatePoint') or (0.0, 0.0), point('NaturalRallyPoint'), \
                int(-(-round(door * LIFE_FPS, 6) // 1))
        _reads[key] = _inherited(factory, own, read, None) or ((0.0, 0.0), None, 0)
    return _reads[key]
