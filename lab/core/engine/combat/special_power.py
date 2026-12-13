"""SpecialPowerNugget (step N3b): a direct hit fires a power of the caster on itself -- the bench-read cases: a
self ARMOR modifier for its Duration, or the disguise's DISGUISED bit; every other power a gap."""
import math

from engine.combat.registry import nugget


@nugget('SpecialPower', 'effect')
class SpecialPower:
    """Each power effect ({power, required_upgrade, forbidden_upgrade, include, exclude}) whose upgrade gate the
    caster passes (Context.host.upgrade_gate, engine_spng / engine_spngp: an OBJECT gate reads its own upgrades, a PLAYER gate its owner's; any
    other type a gap) and whose kinds filter the target passes: the caster's module of that power
    (host.self_power, the host's cache: None -- no module, the engine does nothing). Only a zero-recharge power from a
    direct single shot within its reach; a noop power does nothing; a disguise sets DISGUISED on the caster (the
    target's kinds and template its filter); else the power's modifier, when it has a Duration, no status and only
    ARMOR, goes on the caster until then (else a gap)."""

    def payload(self, weapon):
        return weapon.get('special_powers') or None

    def apply(self, context, effects):
        t, by, host = context.target, context.by, context.host
        for effect in effects:
            gate, passed = host.upgrade_gate(by, effect.get('required_upgrade', ''),
                                             effect.get('forbidden_upgrade', ''))
            if gate not in (None, 'OBJECT', 'PLAYER'):
                context.gap('SpecialPowerNugget', '升级门槛未知类型待核')
                continue
            if not passed or ((effect['include'] and not set(effect['include']) & t.kinds)
                              or set(effect['exclude']) & t.kinds or set(effect.get('status_exclude', ())) & t.status
                                  or effect.get('things') and t.template.lower() in effect['things']):
                continue
            power = host.self_power(by.template, effect['power'], context.weapon.get('weapon_key'))
            if power is None:      # no matching module on caster: engine_spn order
                continue
            shell = context.weapon.get('projectile') and not context.weapon.get('self_shell')   # the drone: A441
            if not power or shell or context.n != 1 or (
                    power['reach'] and math.hypot(t.x - by.x, t.y - by.y) > power['reach']):
                context.gap('SpecialPowerNugget', '仅直接单发、零冷却自身修正已对拍；其他技能处理器/弹体/范围待核')
                continue
            if power.get('noop'):   # A442 engine_spnscr d: the scrambler's no-op power is still seen cast, one per hit
                host.cast_seen(by, effect['power'])
                continue
            if power.get('idle'):       # A441 engine_burst a: the drone drops its attack where it landed
                by.aiupdate.command('idle')
                continue
            if power.get('curve'):      # A375: the OCL's bombing run
                host.call_run(by, effect['power'], t, power['curve'], power['window'])
                context.gap('OCLSpecialPower', '轰炸：延迟、投弹、MASTER 监视器、轰炸机实体已接通；飞行、拦截时点、炸弹其他弹头未建')
                continue
            if power.get('disguise'):
                if not set(power['include']) & t.kinds or t.template.lower() in power['exclude_templates']:
                    continue
                host.disguise(by, t.owner)
                context.gap('SpecialDisguiseUpdate', '命中、展开、被动索敌、出舱取消已对拍；外观/点名攻击/探测未测')
                continue
            modifier, xml = host.modifier(by.template, power['modifier'])
            if (modifier and modifier['frames'] is not None and not modifier['status']
                    and set(modifier['types']) <= {'ARMOR'}):
                host.wear(by, power['modifier'], modifier['frames'], xml)
            else:
                context.gap('SpecialPowerNugget', '仅有Duration的自身ARMOR修正已对拍')
