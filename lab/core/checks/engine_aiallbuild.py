"""Construction counters shared with the script benches."""
from modkit.parts import Script, Test, counted
from modkit import benchscript as s8


def a(m):
    t = Test()
    m.spawns.update(('AlliedAntiInfantryInfantry', 'AlliedAntiVehicleInfantry'))
    t.scripts.append(Script('Test AllB reveal', [], [('MAP_REVEAL_ALL_PERM', m.player('p1'))]))
    counted('CNV_AllB_PK', '维和', t, template='AlliedAntiInfantryInfantry', player=m.player('s1'))
    counted('CNV_AllB_Jav', '标枪', t, template='AlliedAntiVehicleInfantry', player=m.player('s1'))
    counted('CNV_AllB_Tanks', '次敌坦克', t, template='SovietAntiVehicleVehicleTech1', player=m.player('s5'))
    s8.frames(t, 'CNV_AllB_Frame', '逻辑帧', [])
    s8.watch(t, 150., 2.)
    return t
