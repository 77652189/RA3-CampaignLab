"""WeaponOCLNugget of an Aircraft Carrier (A463): each shot makes its OCL's drones (simunits._resolve `drones`), its
owner's, 25 behind it (the OCL's Offset x -25 in local space, INFERRED as the facing's), each told to attack the
volley's target (ISSUE_ATTACK_AFTER_CREATION: engine/modules/drone.py flies it); the volley does nothing else."""
import math

from engine.combat.registry import nugget
from engine.kernel import interfaces


@nugget('Drone', 'launch')
class Drone:
    def payload(self, weapon):
        return weapon.get('drones') or None

    def apply(self, context, drones):
        by = context.by
        kernel = by.find(interfaces.Body).world     # the carrier's world (no Sim surface)
        for _ in range(context.n):
            for template in drones:
                d = kernel.make(by, template, by.x - 25 * math.cos(by.angle), by.y - 25 * math.sin(by.angle))
                d.engine_status.add('NO_ATTACK')        # its one shot is the sortie's, not the fight's
                d.status.add('NO_ATTACK')
                kernel.attach(d, 'AttackDroneSortie').launch(by, context.target)
        return True
