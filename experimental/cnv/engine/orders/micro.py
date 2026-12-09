"""C's bounded unit-power execution bridge for the MaximumDelay probe.

Only the retail warrior's zero-unpack, self-only Bonzai is supported here.
The existing modifier engine selects the sword and applies/ends its status
and speed. ArmorSetType, suppression immunity, garrison contest and bark
immunity remain explicit gaps; this does not establish full Bonzai combat.
Other commands retain their explicit unmodeled execution path.
L5 orders (ADR 0029): reaches the world only through simworld.WORLD_API; the modifiers' re-set (`modify`, L2) is
handed in by the caller (the command port's `power` via 'micro', B3: the AI's charge goes through it).
"""
import engine.objects.power as simpower
import engine.data.units as simunits
import engine.ports.templates as tport

COMMAND = 'Command_JapanAntiInfantryInfantryBonzai'


def recipe(world, body, command):
    if command != COMMAND:
        return None
    xml = world.xml_of(body.template)
    power = simunits.command_power(command, world.own)
    heads = [h for h, _ in tport.blocks(xml, 'SpecialPower')
             if tport.attr(h, 'SpecialPowerTemplate') == power]
    updates = [h for h, _ in tport.blocks(xml, 'SpecialAbilityUpdate')
               if tport.attr(h, 'SpecialPowerTemplate') == power]
    if len(heads) != 1 or len(updates) != 1:
        return None
    if tport.attr(heads[0], 'AttributeModifierAffectsSelf') != 'true':
        return None
    if tport.secs(tport.attr(updates[0], 'UnpackTime')) != 0:
        return None
    mid = tport.attr(heads[0], 'AttributeModifier')
    modifier = simunits.modifier(xml, mid)
    rules = simunits.power_rules(body.template, power, world.own)
    if not modifier or modifier['frames'] is None or not rules:
        return None
    return xml, mid, modifier['frames'], rules['reload']


def ready(world, body, command):
    """Honor the supported unit's reload before offering it to the micro manager."""
    return command != COMMAND or body.ready_at.get(command, 0) <= world.frame_now()


def fire(world, body, command, modify, heed_reload=True):
    """heed_reload False: a script's press -- charges in the reload and starts it anew (bench engine_aimicro d: three
    presses 0 / 225 / 465 frames apart, three 150-frame charges; the restart INFERRED, as the script casts)."""
    got = recipe(world, body, command)
    if got is None or not body.alive or (heed_reload and not ready(world, body, command)):
        return False
    xml, mid, duration, reload = got
    now = world.frame_now()
    body.auras_on[mid] = (now + duration, xml)
    simpower.start_reload(world, body, command, now + reload)     # keyed by the command, as it always was
    modify(body)
    world.gap('升级', mid, '冲锋仅接状态、速度、武器选择；ArmorSetType护甲切换未模拟')
    world.change()
    world.note('AI', f'{body.name} 执行 {command}')
    return True
