"""An Aircraft Carrier's drone sortie (A463; checks/engine_slaughter_e.readings.toml): attached to each drone its
carrier's OCL weapon makes (engine/combat/drone.py), it flies the drone straight at its target at its speed, fires its
warhead once from AttackRange (AlliedAttackDroneMissle: ClipSize 1, AutoReloadsClip NONE), then flies back
(OCL RETURN_TO_SOURCE; JetAIUpdate ReturnToBaseWhenVictimDead: also when the target is gone first). At the carrier a
SlaughterHordeContain whose filter names the drone takes it in (gone: the bench counts no AIRCRAFT of the retail
carrier after its target is deleted, the stripped copy keeps them up); without one, or with the carrier dead, it
stays there, still AIRCRAFT (bench engine_droneproducer_off: a dead carrier's drone stays up).
A drone with DieOnProducerDeathUpdate dies once its carrier is dead (bench: within 7 frames; here the next frame).
INFERRED: straight flight, no turn or climb; the warhead lands at once (no missile flight); the drone parks on the
carrier's spot. Not modelled: DieOnProducerDisabled, the parking slots, the drone shot at while home, a held drone
going out again (the carrier's next clip makes new ones)."""
import math
import re

from engine.kernel import factory, interfaces, module

FPS = 15
RANGE = 100.0           # AlliedAttackDroneMissle AttackRange
WARHEAD = 'AlliedAttackDroneMissileProjectileWarhead'


@factory.module('AttackDroneSortie')
class Sortie(module.Module, interfaces.Update):
    PHASE = 'seq'
    STATE = ('carrier', 'target', 'fired', 'home')
    carrier = target = None
    fired = home = False        # its one shot is spent; it is back on the carrier (not taken in)

    def launch(self, carrier, target):
        self.carrier, self.target = carrier, target
        self.world.wake(self, self.world.frame + 1)

    def update(self, frame):
        me, base, t = self.thing, self.carrier, self.target
        tied = bool(self.world.blocks_of(me.template, 'DieOnProducerDeathUpdate'))
        if not me.alive:
            return interfaces.SLEEP
        if tied and not base.alive:
            self.world.kill(me, '母舰没了')
            return interfaces.SLEEP
        if self.home:
            return 1 if tied else interfaces.SLEEP
        to = t if t.alive and not self.fired else base
        gap = math.hypot(to.x - me.x, to.y - me.y) - (RANGE + (to.radius or 0.0) if to is t else 0.0)
        step = (me.speed or 225.0) / FPS
        if gap > step:
            k = step / (gap + (RANGE + (to.radius or 0.0) if to is t else 0.0))
            me.x, me.y = me.x + (to.x - me.x) * k, me.y + (to.y - me.y) * k
            return 1
        if to is t:
            self.fired = True
            self.world.fire(me, WARHEAD, at=(t.x, t.y))
            return 1
        me.x, me.y = base.x, base.y
        if base.alive and any(re.search(r'<IncludeThing>\s*%s\s*</IncludeThing>' % re.escape(me.template), inner)
               for _, inner in self.world.blocks_of(base.template, 'SlaughterHordeContain')):
            self.world.remove(me, '收回航母')
            return interfaces.SLEEP
        self.home = True
        return 1 if tied else interfaces.SLEEP
