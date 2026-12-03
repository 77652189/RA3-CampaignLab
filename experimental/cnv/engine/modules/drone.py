"""An Aircraft Carrier's drone sortie (A463; checks/engine_slaughter_e.readings.toml): attached to each drone its
carrier's OCL weapon makes (engine/combat/drone.py), it flies the drone straight at its target at its speed, fires its
warhead once from AttackRange (AlliedAttackDroneMissle: ClipSize 1, AutoReloadsClip NONE), then flies back
(OCL RETURN_TO_SOURCE; JetAIUpdate ReturnToBaseWhenVictimDead: also when the target is gone first). At the carrier a
SlaughterHordeContain whose filter names the drone takes it in (gone: the bench counts no AIRCRAFT of the retail
carrier after its target is deleted, the stripped copy keeps them up); without one, or with the carrier dead, it
stays there, still AIRCRAFT (bench engine_droneproducer_off: a dead carrier's drone stays up).
A drone with DieOnProducerDeathUpdate dies once its carrier is dead (bench: within 7 frames; here the next frame).
A498 ra3ext unit log (w3 / y3): a new drone climbs in place for CLIMB frames before it moves; its missile lands
FLIGHT frames after the shot; home is the deck point DECK in front of the carrier's centre, where it descends and is
taken in LAND frames after it arrives (the stripped copy hovers there); it steps, then fires the same frame once in
RANGE of the target's centre. INFERRED from these two runs: the same numbers for other carriers, targets and ranges,
straight flight (the bench turns home in an 11-frame arc) and the landing flags following the deck wait (y3 reads
both LANDING and LANDING_IN_PROGRESS through removal). AIRBORNE_TARGET turns on two frames into the climb and
clears five frames after LANDING first reads (y3; INFERRED for other sorties). Not modelled:
DieOnProducerDisabled, the parking slots, the drone shot at while home, a held drone going out again."""
import math
import re

from engine.kernel import factory, interfaces, module

FPS = 15
RANGE = 100.0 + 15.0# AlliedAttackDroneMissle AttackRange, from the target's centre: the bench fires 105 / 109
                        # off and holds at 120 / 124 (A500 w3, INFERRED for other targets)
WARHEAD = 'AlliedAttackDroneMissileProjectileWarhead'
CLIMB, FLIGHT, DECK, LAND = 8, 9, 28.7, 9
TAKEOFF_TARGET_DELAY, LANDING_TARGET_CLEAR_DELAY = 2, 5


@factory.module('AttackDroneSortie')
class Sortie(module.Module, interfaces.Update, interfaces.ReadyMonitor, interfaces.AirborneStatus):
    PHASE = 'seq'
    STATE = ('carrier', 'target', 'fired', 'home', 'wait', 'shot')
    carrier = target = shot = None
    fired = home = False        # its one shot is spent; it is back on the carrier (not taken in)
    wait = 0                    # frames left of the climb (out) or of the landing (home)

    def launch(self, carrier, target):
        self.carrier, self.target, self.wait = carrier, target, CLIMB
        self.world.wake(self, self.world.frame + 1)

    def shows(self, condition, frame):
        return condition == 'LANDING' and 'LANDING_IN_PROGRESS' in self.thing.status

    def _can_dock(self):
        base = self.carrier
        return base.alive and any(
            re.search(r'<IncludeThing>\s*%s\s*</IncludeThing>' % re.escape(self.thing.template), inner)
            for _, inner in self.world.blocks_of(base.template, 'SlaughterHordeContain'))

    def update(self, frame):
        me, base, t = self.thing, self.carrier, self.target
        tied = bool(self.world.blocks_of(me.template, 'DieOnProducerDeathUpdate'))
        if not me.alive:
            return interfaces.SLEEP
        if tied and not base.alive:
            self.world.kill(me, '母舰没了')
            return interfaces.SLEEP
        if self.shot and frame >= self.shot[0]:
            self.world.fire(me, WARHEAD, at=self.shot[1])
            self.shot = None
        if self.wait:
            self.wait -= 1
            if not self.home and self.wait == CLIMB - TAKEOFF_TARGET_DELAY:
                me.engine_status.add(module.AIRBORNE)
                me.status.add(module.AIRBORNE)
            if self.home and self.wait == LAND - 1 - LANDING_TARGET_CLEAR_DELAY and self._can_dock():
                me.engine_status.discard(module.AIRBORNE)
                me.status.discard(module.AIRBORNE)
            return 1
        if self.home:
            me.status.discard('LANDING_IN_PROGRESS')
            if self._can_dock():
                self.world.remove(me, '收回航母')
                return interfaces.SLEEP
            if module.AIRBORNE not in me.engine_status:  # INFERRED: the carrier was lost during descent
                me.engine_status.add(module.AIRBORNE)
                me.status.add(module.AIRBORNE)
            return 1 if tied or self.shot else interfaces.SLEEP
        out = t.alive and not self.fired
        to = (t.x, t.y) if out else (base.x + DECK * math.cos(base.angle), base.y + DECK * math.sin(base.angle))
        reach = RANGE if out else 0.0
        gap = math.hypot(to[0] - me.x, to[1] - me.y) - reach
        step = (me.speed or 225.0) / FPS
        if gap > 0:                 # a full step, then a shot the same frame once in reach (bench: 105 off)
            d = gap + reach
            s = step if out else min(step, d)
            me.x, me.y = me.x + (to[0] - me.x) / d * s, me.y + (to[1] - me.y) / d * s
            gap = math.hypot(to[0] - me.x, to[1] - me.y) - reach
        if out and gap <= 0:
            self.fired, self.shot = True, (frame + FLIGHT, (t.x, t.y))
            return 1
        if out or gap > 0:
            return 1
        self.home, self.wait = True, LAND - 1
        me.status.add('LANDING_IN_PROGRESS')
        return 1
