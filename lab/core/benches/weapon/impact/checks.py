"""Weapon impact checks and inline scenes."""
from functools import cache
from types import SimpleNamespace


@cache
def engine_attach():
    """AttachNugget4: PREDICT1000001099/1001111099/1000001099/1000001099.

    At6s each finite gun marks a1000HP passive Hammer for10UNRES (99%).
    base has AttachUpdate but no nugget; high dispatches ModuleTag_Attach;
    order forbids the target's NO_ATTACK status; removed filters INFANTRY.
    The module has Range600/CloseEnoughRange1, ONE_ATTACH_PER_PARENT,
    STICK_TO_PARENT and TELEPORT. It sets parent VEHICLE_ATTACHED and child
    ENCLOSED/UNATTACKABLE; native ATTACHED is queried separately. GUESSED:
    dispatch binds the caster to the victim; no autonomous attach before fire.
    At9s the parent moves150 north. A14s area check verifies the child follows,
    not just that two bits were set. No exact walking frame or geometry claim.
    Packed=1e9*childAlive+1e7*attachedBeforeFire+1e6*attachedAfterFire+
    1e5*parentStatusAfterFire+1e4*childAtMovedParent+1000*parentAlive+parentHP%.
    The5s/8s/14s snapshots close after one script frame. Dead HP is cleared.
    No parent death, damage leech, repair, detach, upgrades or projectile tested.
    Empty single clips load1s; order6s; NO_ATTACK closes each window after4/15s.
    First fixture incorrectly referenced a missing AttachModuleId in order:
    capture stopped at4s, access violation recorded near firing, no hit data.
    Correct that invalid control to a real module plus ForbiddenTargetObjectStatus;
    do not treat missing samples as an attachment-rule failure.
    MEASURED2026-11-10: corrected fixture PASS1000001099/1001111099/
    1000001099/1000001099 (work/logs/c_attach_retry_bench.log). The preceding
    corrected build could not start DirectX; unchanged --no-build retry passed.
    Only direct zero-radius, teleport/stick/status subset is replayed. Complex
    retail module handlers remain gaps; this is not whole-item bench promotion.
    """
    import os
    import re
    import xml.etree.ElementTree as ET
    import labpaths
    from maps import probe_range
    from modkit.model import status
    from modkit.parts import Mission, Script, Test, square
    from benches.weapon.target_effects.checks import engine_weaponfx
    gun = engine_weaponfx()["shared"].gun
    from benches.weapon.firing.checks import engine_missile
    target = engine_missile()["shared"].target

    CASES=('base','high','order','removed')


    def _module_contract(unit):
        """This probe owns its modules in one XML; reject missing Poid providers before BAB/game."""
        nodes=list(ET.fromstring(unit.xml).iter())
        modules={e.attrib['id'] for e in nodes if e.tag.rsplit('}',1)[-1]=='AttachUpdate' and 'id' in e.attrib}
        refs={e.attrib.get('AttachModuleId','') for e in nodes if e.tag.rsplit('}',1)[-1]=='AttachNugget'}
        missing=refs-modules
        if missing:
            raise ValueError(f'{unit.id}: unpublished AttachModuleId {sorted(missing)}')


    def mission(detach=False, lanes=CASES):
        m=Mission(name='CampAttachD' if detach else 'CampAttach',map=probe_range,units=[],facts={})
        for lane in lanes:
            kind='INFANTRY' if lane=='removed' and not detach else 'VEHICLE'
            forbidden=' ForbiddenTargetObjectStatus="NO_ATTACK"' if lane=='order' and not detach else ''
            nugget=(f'<AttachNugget AttachModuleId="ModuleTag_Attach"{forbidden}><SpecialObjectFilter '
                    f'Rule="ANY" Include="{kind}"/></AttachNugget>'
                    if (lane!='removed' if detach else lane!='base') else '')
            u=gun('CNV_Attach'+lane.title(),10,nugget)
            u.xml=u.xml.replace('DamageType="EXPLOSIVE"','DamageType="UNRESISTABLE"')
            flags=' MOVE_ORDER_FORCES_DETACH' if detach and lane!='base' else ''
            child_status='NON_AUTOACQUIRABLE NO_COLLISIONS' if detach else 'ENCLOSED UNATTACKABLE'
            u.xml=u.xml.replace('<Behaviors>','<Behaviors>'+
                '<AttachUpdate id="ModuleTag_Attach" Range="600" CloseEnoughRange="1" '
                f'ParentStatus="VEHICLE_ATTACHED" AttachedObjectStatus="{child_status}" '
                f'Flags="ONE_ATTACH_PER_PARENT STICK_TO_PARENT TELEPORT{flags}"/>',1)
            _module_contract(u)
            v=target('CNV_AttachVictim'+lane.title(),health=1000)
            m.units.extend((u,v))
            m.put(u.id,lane+' gun',0,600 if detach and lane=='removed' else 0,
                  side='p1',angle=1.5708,name='Attach '+lane+' child')
            m.put(v.id,lane+' gun',0,450,side='s1',angle=4.7124,name='Attach '+lane+' parent')
            m.waypoint(lane+' goal','Attach goal '+lane,lane+' gun',0,600)
            if detach:
                m.waypoint(lane+' child goal','Attach child goal '+lane,lane+' gun',200,600)
        return m


    def check(m):
        t=Test();start=[('MAP_REVEAL_ALL_PERM',m.player('p1'))]
        for timer,at in (('Before',5.),('Fire',6.),('Stop',6+4/15),('After',8.),('Move',9.),('Follow',14.)):
            start.append(('SET_MILLISECOND_TIMER','Attach '+timer,at))
        fire=[];stop=[];move=[]
        for lane in CASES:
            child,parent='Attach '+lane+' child','Attach '+lane+' parent';c='CNV_Attach_'+lane
            start.extend(('UNIT_CHANGE_OBJECT_STATUS',v,'NO_ATTACK',1) for v in (child,parent))
            fire.extend((('UNIT_CHANGE_OBJECT_STATUS',child,'NO_ATTACK',0),('NAMED_ATTACK_NAMED',child,parent)))
            stop.append(('UNIT_CHANGE_OBJECT_STATUS',child,'NO_ATTACK',1))
            move.append(('MOVE_NAMED_UNIT_TO',parent,m.mark(lane+' goal')))
            x,y=m.point(lane+' goal');area='Attach area '+lane;t.areas[area]=square(x,y,60)
            t.counters.append((c,lane+' packed'))
            t.scripts.extend((Script('Test - hp '+lane,[],[('SET_COUNTER',c,0),
                ('SET_UNIT_HEALTH_PERCENTAGE_TO_COUNTER',parent,c),('COUNTER_MATH_COUNTER',c,0,c+'State')],once=False),
                Script('Test - parent alive '+lane,[('NAMED_NOT_DESTROYED',parent)],[('INCREMENT_COUNTER',1000,c)],once=False),
                Script('Test - child alive '+lane,[('NAMED_NOT_DESTROYED',child)],[('INCREMENT_COUNTER',1000000000,c)],once=False)))
            snapshots=(('Before',10000000,('UNIT_HAS_OBJECT_STATUS',child,status('ATTACHED'))),
                       ('After',1000000,('UNIT_HAS_OBJECT_STATUS',child,status('ATTACHED'))),
                       ('After',100000,('UNIT_HAS_OBJECT_STATUS',parent,status('VEHICLE_ATTACHED'))),
                       ('Follow',10000,('NAMED_INSIDE_AREA',child,area)))
            for i,(phase,weight,cond) in enumerate(snapshots):
                t.scripts.append(Script(f'Test - sample {lane}{i}',[('TIMER_EXPIRED','Attach '+phase),
                    ('FLAG','Attach sampled '+phase,0),cond],[('INCREMENT_COUNTER',weight,c+'State')]))
        for phase in ('Before','After','Follow'):
            t.scripts.append(Script('Test - close '+phase,[('TIMER_EXPIRED','Attach '+phase)],
                                   [('SET_FLAG','Attach sampled '+phase,1)]))
        t.scripts.insert(0,Script('Test - start',[],start))
        t.scripts.extend((Script('Test - fire',[('TIMER_EXPIRED','Attach Fire')],fire),
                          Script('Test - stop',[('TIMER_EXPIRED','Attach Stop')],stop),
                          Script('Test - move',[('TIMER_EXPIRED','Attach Move')],move)))
        t.expect=[(label,18,'==',v,20) for (_,label),v in zip(t.counters,(1000001099,1001111099,1000001099,1000001099))]
        t.bench=[('bench_watch',dict(seconds=20.,every=.5,sheet=False,lines=4))]
        return t


    def mission_detach():
        return mission(detach=True)


    def check_detach(m):
        """Retail JapanScoutInfantry's MOVE_ORDER_FORCES_DETACH, isolated from other handlers.

        Second-run PREDICT: 1133111099/1133100199/1133111099/1100000199.
        base: attached, no flag, child move; high: attached, flag, child move;
        order: attached, flag, parent move only; removed: flag, no nugget, child move.
        All parents move at9s; all but order children receive a plain move at16s.
        Bits at8s prove attachment;14s proves following;24s tests release and arrival.
        Packed=1e9*childAlive+1e8*parentAlive+2e7*everAttached+2e6*everParentStatus+
        1e7*attached8+1e6*parentStatus8+
        1e5*follow14+1e4*attached24+1e3*parentStatus24+100*childGoal24+parentHP%.
        Only the flag's direct, simple-module contract; no retail beam/projectile,
        geometry, alignment, leech, death or attack-move semantics claimed.

        MEASURED 2026-11-10 (two-run stop; no model rule inferred):
        First fixture, ENCLOSED UNATTACKABLE: 1111111099/1100000199/
        1100000099/1100000099 (c_attach_detach_bench.log). Flagged lanes had
        already cleared both statuses at8s, BEFORE the16s child move order.
        Second fixture substitutes retail NON_AUTOACQUIRABLE NO_COLLISIONS and
        latches ever-attached/ever-parent bits: 1133111099/1122000199/
        1122000099/1100000200 (c_attach_detach_native_status_bench.log).
        Both flagged lanes DID attach, then cleared before8s; neither followed
        the9s parent move. An explicit child move at16s cannot explain that.
        The removed control starts at y600 to shorten its walk: it faces away
        from the y450 target and shows no hit (HP100), then reaches its own
        goal. Orientation/command timing was not isolated; HP100 is not a rule.
        expect below preserves OBSERVATIONS for diagnosis, not the rejected
        prediction or whole-item evidence. Direct attack task/automatic move,
        NO_ATTACK interruption, and retail projectile dispatch remain unseparated.
        """
        t=Test();start=[('MAP_REVEAL_ALL_PERM',m.player('p1'))]
        for phase,at in (('Fire',6.),('Stop',6+4/15),('After',8.),('Move',9.),
                         ('Follow',14.),('ChildMove',16.),('Late',24.)):
            start.append(('SET_MILLISECOND_TIMER','Detach '+phase,at))
        fire=[];stop=[];move=[];child_move=[]
        for lane in CASES:
            child,parent='Attach '+lane+' child','Attach '+lane+' parent';c='CNV_Detach_'+lane
            start.extend(('UNIT_CHANGE_OBJECT_STATUS',v,'NO_ATTACK',1) for v in (child,parent))
            fire.extend((('UNIT_CHANGE_OBJECT_STATUS',child,'NO_ATTACK',0),('NAMED_ATTACK_NAMED',child,parent)))
            stop.append(('UNIT_CHANGE_OBJECT_STATUS',child,'NO_ATTACK',1))
            move.append(('MOVE_NAMED_UNIT_TO',parent,m.mark(lane+' goal')))
            if lane!='order':
                child_move.append(('MOVE_NAMED_UNIT_TO',child,m.mark(lane+' child goal')))
            parent_area,child_area='Detach parent '+lane,'Detach child '+lane
            t.areas[parent_area]=square(*m.point(lane+' goal'),60)
            t.areas[child_area]=square(*m.point(lane+' child goal'),60)
            t.counters.append((c,lane+' detach'))
            t.scripts.extend((Script('Test - detach hp '+lane,[],[('SET_COUNTER',c,0),
                ('SET_UNIT_HEALTH_PERCENTAGE_TO_COUNTER',parent,c),('COUNTER_MATH_COUNTER',c,0,c+'State')],once=False),
                Script('Test - detach parent alive '+lane,[('NAMED_NOT_DESTROYED',parent)],
                       [('INCREMENT_COUNTER',100000000,c)],once=False),
                Script('Test - detach child alive '+lane,[('NAMED_NOT_DESTROYED',child)],
                       [('INCREMENT_COUNTER',1000000000,c)],once=False)))
            t.scripts.extend((
                Script('Test - detach ever child '+lane,[('UNIT_HAS_OBJECT_STATUS',child,status('ATTACHED'))],
                       [('INCREMENT_COUNTER',20000000,c+'State')]),
                Script('Test - detach ever parent '+lane,[('UNIT_HAS_OBJECT_STATUS',parent,status('VEHICLE_ATTACHED'))],
                       [('INCREMENT_COUNTER',2000000,c+'State')])))
            snapshots=(('After',10000000,('UNIT_HAS_OBJECT_STATUS',child,status('ATTACHED'))),
                       ('After',1000000,('UNIT_HAS_OBJECT_STATUS',parent,status('VEHICLE_ATTACHED'))),
                       ('Follow',100000,('NAMED_INSIDE_AREA',child,parent_area)),
                       ('Late',10000,('UNIT_HAS_OBJECT_STATUS',child,status('ATTACHED'))),
                       ('Late',1000,('UNIT_HAS_OBJECT_STATUS',parent,status('VEHICLE_ATTACHED'))),
                       ('Late',100,('NAMED_INSIDE_AREA',child,child_area)))
            for i,(phase,weight,cond) in enumerate(snapshots):
                t.scripts.append(Script(f'Test - detach sample {lane}{i}',[('TIMER_EXPIRED','Detach '+phase),
                    ('FLAG','Detach sampled '+phase,0),cond],[('INCREMENT_COUNTER',weight,c+'State')]))
        for phase in ('After','Follow','Late'):
            t.scripts.append(Script('Test - detach close '+phase,[('TIMER_EXPIRED','Detach '+phase)],
                                   [('SET_FLAG','Detach sampled '+phase,1)]))
        t.scripts.insert(0,Script('Test - detach start',[],start))
        for phase,actions in (('Fire',fire),('Stop',stop),('Move',move),('ChildMove',child_move)):
            t.scripts.append(Script('Test - detach '+phase,[('TIMER_EXPIRED','Detach '+phase)],actions))
        t.expect=[(label,26,'==',v,28) for (_,label),v in zip(t.counters,
                  (1133111099,1122000199,1122000099,1100000200))]
        t.bench=[('bench_watch',dict(seconds=28.,every=.5,sheet=False,lines=4))]
        return t


    def mission_parent_death():
        """Simple/native module x live/killed parent; direct dispatch, not retail projectile.

        base/high use the established simple module; order/removed use the complete
        JapanScoutInfantry AttachUpdate unchanged. All children use its two status
        bits. Parent kill at10s follows the8s attachment snapshot; late sample14s.
        PREDICT simple live1023, simple kill992 (survive, clear all bits).
        Native lanes may detach before8s: then death semantics remain a gap.
        Before bits: ATTACHED512,parent256,NON_AUTOACQUIRABLE128,NO_COLLISIONS64.
        Late bits: childAlive32,parentAlive16,ATTACHED8,parent4,NON2,COLL1.
        No death HP read or delete involved. First run's combined child-bit query
        was low; independent bits distinguish missing flags from an AND-query gap.
        MEASURED2026-11-11: 958/928/48/32 (c_attach_parent_split_bench.log).
        Simple NON_AUTOACQUIRABLE reads high; NO_COLLISIONS reads low at both
        samples: the module never gives it (engine_attach_nocoll n). Native
        lanes have no8s link, so their death boundary remains unmeasured. See
        work/re/c/c_attach_parent_report.md; full replay is a strict xfail.
        """
        m=mission();m.name='CampAttachP'
        path=os.path.join(labpaths.SDK3,'SageXML','Japan','Units','JapanScoutInfantry.xml')
        with open(path,encoding='utf-8') as f:
            native=re.findall(r'<AttachUpdate\b.*?</AttachUpdate>',f.read(),re.S)
        assert len(native)==1, 'native AttachUpdate provider changed'
        for lane in CASES:
            u=next(u for u in m.units if u.id=='CNV_Attach'+lane.title())
            # All four lanes dispatch a valid nugget to a vehicle; no old filters.
            u.xml=re.sub(r'<AttachNugget\b.*?</AttachNugget>','',u.xml,flags=re.S)
            u.xml=u.xml.replace('</Nuggets>','<AttachNugget AttachModuleId="ModuleTag_Attach">'
                                '<SpecialObjectFilter Rule="ANY" Include="VEHICLE"/></AttachNugget></Nuggets>')
            u.xml=u.xml.replace('AttachedObjectStatus="ENCLOSED UNATTACKABLE"',
                                'AttachedObjectStatus="NON_AUTOACQUIRABLE NO_COLLISIONS"')
            if lane in ('order','removed'):
                u.xml,n=re.subn(r'<AttachUpdate\b[^>]*/>',lambda _:native[0],u.xml)
                assert n==1, 'simple AttachUpdate provider changed'
            _module_contract(u)
        return m


    def check_parent_death(m):
        t=Test();start=[('MAP_REVEAL_ALL_PERM',m.player('p1'))]
        for phase,at in (('Fire',6.),('Stop',6+4/15),('Before',8.),('Kill',10.),('Late',14.)):
            start.append(('SET_MILLISECOND_TIMER','ParentDeath '+phase,at))
        fire=[];stop=[]
        for lane in CASES:
            child,parent='Attach '+lane+' child','Attach '+lane+' parent'
            c='CNV_ParentDeath_'+lane;t.counters.append((c,lane+' parent death'))
            start.extend(('UNIT_CHANGE_OBJECT_STATUS',v,'NO_ATTACK',1) for v in (child,parent))
            fire.extend((('UNIT_CHANGE_OBJECT_STATUS',child,'NO_ATTACK',0),('NAMED_ATTACK_NAMED',child,parent)))
            stop.append(('UNIT_CHANGE_OBJECT_STATUS',child,'NO_ATTACK',1))
            for phase,prefix in (('Before',64),('Late',1)):
                samples=((8,[('UNIT_HAS_OBJECT_STATUS',child,status('ATTACHED'))]),
                         (4,[('UNIT_HAS_OBJECT_STATUS',parent,status('VEHICLE_ATTACHED'))]),
                         (2,[('UNIT_HAS_OBJECT_STATUS',child,status('NON_AUTOACQUIRABLE'))]),
                         (1,[('UNIT_HAS_OBJECT_STATUS',child,status('NO_COLLISIONS'))]))
                if phase=='Late':
                    samples+=((32,[('NAMED_NOT_DESTROYED',child)]),(16,[('NAMED_NOT_DESTROYED',parent)]))
                for weight,conditions in samples:
                    t.scripts.append(Script(f'Test - parent death {lane} {phase}{weight}',
                        [('TIMER_EXPIRED','ParentDeath '+phase),('FLAG','ParentDeath sampled '+phase,0)]+conditions,
                        [('INCREMENT_COUNTER',prefix*weight,c)]))
        for phase in ('Before','Late'):
            t.scripts.append(Script('Test - parent death close '+phase,[('TIMER_EXPIRED','ParentDeath '+phase)],
                                   [('SET_FLAG','ParentDeath sampled '+phase,1)]))
        t.scripts.insert(0,Script('Test - start',[],start))
        for phase,actions in (('Fire',fire),('Stop',stop),('Kill',[
                ('NAMED_KILL','Attach '+lane+' parent') for lane in ('high','removed')])):
            t.scripts.append(Script('Test - parent death '+phase,[('TIMER_EXPIRED','ParentDeath '+phase)],actions))
        t.expect=[(label,16,'==',value,18) for (_,label),value in zip(t.counters,(958,928,48,32))]
        t.bench=[('bench_watch',dict(seconds=18.,every=.5,sheet=False,lines=4))]
        return t


    def mission_child_death():
        """Established simple ENCLOSED/UNATTACKABLE module, live versus script-killed child."""
        m=mission(lanes=('base','high'));m.name='CampAttachC'
        u=next(u for u in m.units if u.id=='CNV_AttachBase')
        u.xml=u.xml.replace('</Nuggets>','<AttachNugget AttachModuleId="ModuleTag_Attach">'
                            '<SpecialObjectFilter Rule="ANY" Include="VEHICLE"/></AttachNugget></Nuggets>')
        _module_contract(u)
        return m


    def check_child_death(m, *, delete=False):
        """PREDICT127/124: confirm links at8s, kill high child10s, read live parents14s.

        Before: child ATTACHED64, parent VEHICLE_ATTACHED32, child ENCLOSED16,
        child UNATTACKABLE8. Late: parentAlive4, childAlive2, parent status1.
        Dead-child status is deliberately not queried. No direct-delete, lethal
        damage, original-module or exact cleanup-frame claim.
        MEASURED2026-11-11: 120/120 before;127/124 late, one run PASS.
        The killed child's living parent clears VEHICLE_ATTACHED. Evidence:
        work/re/c/c_attach_child_report.md; no whole-item bench promotion.
        """
        t=Test();start=[('MAP_REVEAL_ALL_PERM',m.player('p1'))];fire=[];stop=[]
        for phase,at in (('Fire',6.),('Stop',6+4/15),('Before',8.),('Kill',10.),('Late',14.)):
            start.append(('SET_MILLISECOND_TIMER','ChildDeath '+phase,at))
        for lane in ('base','high'):
            child,parent='Attach '+lane+' child','Attach '+lane+' parent'
            c='CNV_ChildDeath_'+lane;t.counters.append((c,lane+' child death'))
            start.extend(('UNIT_CHANGE_OBJECT_STATUS',v,'NO_ATTACK',1) for v in (child,parent))
            fire.extend((('UNIT_CHANGE_OBJECT_STATUS',child,'NO_ATTACK',0),('NAMED_ATTACK_NAMED',child,parent)))
            stop.append(('UNIT_CHANGE_OBJECT_STATUS',child,'NO_ATTACK',1))
            for phase,samples in (
                    ('Before',((64,('UNIT_HAS_OBJECT_STATUS',child,status('ATTACHED'))),
                               (32,('UNIT_HAS_OBJECT_STATUS',parent,status('VEHICLE_ATTACHED'))),
                               (16,('UNIT_HAS_OBJECT_STATUS',child,status('ENCLOSED'))),
                               (8,('UNIT_HAS_OBJECT_STATUS',child,status('UNATTACKABLE'))))),
                    ('Late',((4,('NAMED_NOT_DESTROYED',parent)),(2,('NAMED_NOT_DESTROYED',child)),
                             (1,('UNIT_HAS_OBJECT_STATUS',parent,status('VEHICLE_ATTACHED')))))):
                for weight,cond in samples:
                    t.scripts.append(Script(f'Test - child death {lane} {phase}{weight}',
                        [('TIMER_EXPIRED','ChildDeath '+phase),('FLAG','ChildDeath sampled '+phase,0),cond],
                        [('INCREMENT_COUNTER',weight,c)]))
        for phase in ('Before','Late'):
            t.scripts.append(Script('Test - child death close '+phase,[('TIMER_EXPIRED','ChildDeath '+phase)],
                                   [('SET_FLAG','ChildDeath sampled '+phase,1)]))
        t.scripts.insert(0,Script('Test - start',[],start))
        removal='NAMED_DELETE' if delete else 'NAMED_KILL'
        for phase,actions in (('Fire',fire),('Stop',stop),('Kill',[(removal,'Attach high child')])):
            t.scripts.append(Script('Test - child death '+phase,[('TIMER_EXPIRED','ChildDeath '+phase)],actions))
        t.expect=[(label,16,'==',value,18) for (_,label),value in zip(t.counters,(127,124))]
        t.bench=[('bench_watch',dict(seconds=18.,every=.5,sheet=False,lines=2))]
        return t


    def mission_child_delete():
        """Same established simple module; delete the linked child, keep its parent alive."""
        m=mission_child_death();m.name='CampAttachDel'
        return m


    def check_child_delete(m):
        """PREDICT127/124: links8s, NAMED_DELETE high child10s, live-parent status14s.

        Before120/120 independently proves ATTACHED/VEHICLE_ATTACHED/ENCLOSED/
        UNATTACKABLE. Late parentAlive4 + childAlive2 + parentStatus1 distinguishes
        removal from loss of the parent. No status read from the deleted child;
        parent deletion, retail modules and exact cleanup timing remain gaps.
        MEASURED2026-11-11: before120/120, late127/124, one run PASS;
        see work/re/c/c_attach_delete_report.md. No whole-item bench promotion.
        """
        t=check_child_death(m,delete=True)
        t.counters=[(name,label.replace('death','delete')) for name,label in t.counters]
        t.expect=[(label.replace('death','delete'),*rest) for label,*rest in t.expect]
        return t


    def mission_parent_delete():
        """Established simple module: live control versus directly deleted parent."""
        m=mission_child_death();m.name='CampAttachPD'
        return m


    def check_parent_delete(m):
        """PREDICT3871/3856: links8s, delete high parent10s, live-child bits14s.

        Before3840 = 32*(ATTACHED64 + parent VEHICLE_ATTACHED32 + ENCLOSED16
        + UNATTACKABLE8). Late: childAlive16,parentAlive8,ATTACHED4,ENCLOSED2,
        UNATTACKABLE1, each queried independently. No deleted-parent status read.
        MEASURED2026-11-11: before3840/3840, late3871/3856, one run PASS.
        See work/re/c/c_attach_parent_delete_report.md; no retail-module, collision,
        exact cleanup-frame or whole-item bench claim.
        """
        t=Test();start=[('MAP_REVEAL_ALL_PERM',m.player('p1'))];fire=[];stop=[]
        for phase,at in (('Fire',6.),('Stop',6+4/15),('Before',8.),('Delete',10.),('Late',14.)):
            start.append(('SET_MILLISECOND_TIMER','ParentDelete '+phase,at))
        for lane in ('base','high'):
            child,parent='Attach '+lane+' child','Attach '+lane+' parent'
            c='CNV_ParentDelete_'+lane;t.counters.append((c,lane+' parent delete'))
            start.extend(('UNIT_CHANGE_OBJECT_STATUS',v,'NO_ATTACK',1) for v in (child,parent))
            fire.extend((('UNIT_CHANGE_OBJECT_STATUS',child,'NO_ATTACK',0),('NAMED_ATTACK_NAMED',child,parent)))
            stop.append(('UNIT_CHANGE_OBJECT_STATUS',child,'NO_ATTACK',1))
            for phase,samples in (
                    ('Before',((2048,('UNIT_HAS_OBJECT_STATUS',child,status('ATTACHED'))),
                               (1024,('UNIT_HAS_OBJECT_STATUS',parent,status('VEHICLE_ATTACHED'))),
                               (512,('UNIT_HAS_OBJECT_STATUS',child,status('ENCLOSED'))),
                               (256,('UNIT_HAS_OBJECT_STATUS',child,status('UNATTACKABLE'))))),
                    ('Late',((16,('NAMED_NOT_DESTROYED',child)),(8,('NAMED_NOT_DESTROYED',parent)),
                             (4,('UNIT_HAS_OBJECT_STATUS',child,status('ATTACHED'))),
                             (2,('UNIT_HAS_OBJECT_STATUS',child,status('ENCLOSED'))),
                             (1,('UNIT_HAS_OBJECT_STATUS',child,status('UNATTACKABLE')))))):
                for weight,cond in samples:
                    t.scripts.append(Script(f'Test - parent delete {lane} {phase}{weight}',
                        [('TIMER_EXPIRED','ParentDelete '+phase),('FLAG','ParentDelete sampled '+phase,0),cond],
                        [('INCREMENT_COUNTER',weight,c)]))
        for phase in ('Before','Late'):
            t.scripts.append(Script('Test - parent delete close '+phase,[('TIMER_EXPIRED','ParentDelete '+phase)],
                                   [('SET_FLAG','ParentDelete sampled '+phase,1)]))
        t.scripts.insert(0,Script('Test - start',[],start))
        for phase,actions in (('Fire',fire),('Stop',stop),('Delete',[('NAMED_DELETE','Attach high parent')])):
            t.scripts.append(Script('Test - parent delete '+phase,[('TIMER_EXPIRED','ParentDelete '+phase)],actions))
        t.expect=[(label,16,'==',value,18) for (_,label),value in zip(t.counters,(3871,3856))]
        t.bench=[('bench_watch',dict(seconds=18.,every=.5,sheet=False,lines=2))]
        return t


    NOCOLL=('NO_COLLISIONS NON_AUTOACQUIRABLE','NO_COLLISIONS','NON_AUTOACQUIRABLE','NON_AUTOACQUIRABLE')


    def mission_nocoll():
        """Why engine_attach_parent's child reads NO_COLLISIONS 0: per lane the simple module's AttachedObjectStatus
        (NOCOLL) -- base the order swapped, high NO_COLLISIONS alone, order NON_AUTOACQUIRABLE with the script setting
        NO_COLLISIONS on the attached child at 9 s, removed the same set with no nugget (never attached: the control
        that this gun keeps a script-set bit; KNC a reads one on an infantry)."""
        m=mission();m.name='CampAttachNC'
        for lane,bits in zip(CASES,NOCOLL):
            u=next(u for u in m.units if u.id=='CNV_Attach'+lane.title())
            u.xml=re.sub(r'<AttachNugget\b.*?</AttachNugget>','',u.xml,flags=re.S)
            if lane!='removed':
                u.xml=u.xml.replace('</Nuggets>','<AttachNugget AttachModuleId="ModuleTag_Attach">'
                                    '<SpecialObjectFilter Rule="ANY" Include="VEHICLE"/></AttachNugget></Nuggets>')
            u.xml=u.xml.replace('AttachedObjectStatus="ENCLOSED UNATTACKABLE"',f'AttachedObjectStatus="{bits}"')
        return m


    def check_nocoll(m):
        """Child bits at 8 s (ATTACHED32 NON_AUTOACQUIRABLE16 NO_COLLISIONS8) and 12 s (4 2 1), each its own query.
        PREDICT 54/36/55/1: the module never gives NO_COLLISIONS (both orders), a script-set one stays on the child.
        Were it given as written: 63/45/55/1; were an attached child's NO_COLLISIONS cleared: 54/36/54/1."""
        t=Test();start=[('MAP_REVEAL_ALL_PERM',m.player('p1'))]
        for phase,at in (('Fire',6.),('Stop',6+4/15),('Before',8.),('Set',9.),('Late',12.)):
            start.append(('SET_MILLISECOND_TIMER','NoColl '+phase,at))
        acts={'Fire':[],'Stop':[],'Set':[]}
        for lane in CASES:
            child,parent='Attach '+lane+' child','Attach '+lane+' parent'
            c='CNV_NoColl_'+lane;t.counters.append((c,lane+' nocoll'))
            start.extend(('UNIT_CHANGE_OBJECT_STATUS',v,'NO_ATTACK',1) for v in (child,parent))
            acts['Fire']+=[('UNIT_CHANGE_OBJECT_STATUS',child,'NO_ATTACK',0),('NAMED_ATTACK_NAMED',child,parent)]
            acts['Stop'].append(('UNIT_CHANGE_OBJECT_STATUS',child,'NO_ATTACK',1))
            if lane in ('order','removed'):
                acts['Set'].append(('UNIT_CHANGE_OBJECT_STATUS',child,'NO_COLLISIONS',1))
            for phase,prefix in (('Before',8),('Late',1)):
                for weight,bit in ((4,'ATTACHED'),(2,'NON_AUTOACQUIRABLE'),(1,'NO_COLLISIONS')):
                    t.scripts.append(Script(f'Test - nocoll {lane} {phase}{weight}',
                        [('TIMER_EXPIRED','NoColl '+phase),('FLAG','NoColl sampled '+phase,0),
                         ('UNIT_HAS_OBJECT_STATUS',child,status(bit))],[('INCREMENT_COUNTER',prefix*weight,c)]))
        for phase in ('Before','Late'):
            t.scripts.append(Script('Test - nocoll close '+phase,[('TIMER_EXPIRED','NoColl '+phase)],
                                   [('SET_FLAG','NoColl sampled '+phase,1)]))
        t.scripts.insert(0,Script('Test - start',[],start))
        t.scripts+=[Script('Test - nocoll '+k,[('TIMER_EXPIRED','NoColl '+k)],v) for k,v in acts.items()]
        t.expect=[(label,13,'==',value,14) for (_,label),value in zip(t.counters,(54,36,55,1))]
        t.bench=[('bench_watch',dict(seconds=14.,every=.5,sheet=False,lines=4))]
        return t


    MISSION={'engine_attach':mission,'engine_attach_detach':mission_detach,'engine_attach_parent':mission_parent_death,
             'engine_attach_child':mission_child_death,'engine_attach_child_delete':mission_child_delete,
             'engine_attach_parent_delete':mission_parent_delete,'engine_attach_nocoll':mission_nocoll}
    CHECKS={'engine_attach':{'a':check},'engine_attach_detach':{'a':check_detach},'engine_attach_parent':{'a':check_parent_death},
            'engine_attach_child':{'a':check_child_death},'engine_attach_child_delete':{'a':check_child_delete},
            'engine_attach_parent_delete':{'a':check_parent_delete},'engine_attach_nocoll':{'n':check_nocoll}}
    return dict(MISSION=MISSION, CHECKS=CHECKS, shared=SimpleNamespace(
        _module_contract=_module_contract))


@cache
def engine_attachc4():
    """Native Tanya C4: nugget retained/deleted x normal/EXPLOSIVES_ATTACHED parent.

    Preserve the native host, weapon selection and AttachUpdate. Only rename the
    host/attach weapon and remove AttachNugget in high/removed. Scripted parent
    EXPLOSIVES_ATTACHED in order/removed isolates ForbiddenParentStatus; it is
    not evidence of the native explosives lifecycle. No instant-shot substitute.
    Prediction before bench: base attaches, sets MARCH_OF_DEATH, detonates the
    10000HP Hammer and survives; deleted nugget and forbidden-parent lanes do
    not attach or detonate. Module-autonomous attachment is an alternative.
    Packed: parent HP% * 100 + child alive8 + parent alive16 + ever child
    ATTACHED1 + ever parent MARCH_OF_DEATH2 + ever parent EXPLOSIVES_ATTACHED4.
    Expect15/10024/10028/10028. Latches include the scripted bit from start.
    No claim of exact dispatch, detach, damage source or complete Attach cover.
    Measured a:11/10024/10030/10028. The forbidden parent gets MARCH_OF_DEATH
    without child ATTACHED. Original expectations are retained. b removes only
    ForbiddenParentStatus from the modules; predict11/10024/15/10028.
    Measured b confirms11/10024/15/10028; both retained-nugget parents die.
    The normal parent never latched EXPLOSIVES_ATTACHED before death in either
    run. These are diagnostic observations; native module replay remains a gap.
    """
    import re
    from pathlib import Path

    from benches.weapon.firing.checks import engine_missile
    missile = engine_missile()["shared"]
    SAGE = missile.SAGE
    target = missile.target
    from maps import probe_range
    from modkit.model import status
    from modkit.parts import Mission, Script, Test, Unit

    LANES = ('base', 'high', 'order', 'removed')
    VALUES = (15, 10024, 10028, 10028)


    def mission():
        root = Path(SAGE)
        native = (root / 'Allied/Units/AlliedCommandoTech1.xml').read_text(encoding='utf-8')
        source = 'AlliedCommandoAttachWeapon'
        weapons = (root / 'GlobalData/Weapon.xml').read_text(encoding='utf-8')
        weapon = re.search(r'<WeaponTemplate\s+id="' + source + r'".*?</WeaponTemplate>', weapons, re.S).group()
        m = Mission(name='CampAttC4', map=probe_range, units=[], facts={})
        m.ext = True
        for lane in LANES:
            uid, wid = 'CNV_AttC4' + lane.title(), 'CNV_AttC4Gun' + lane.title()
            xml = native.replace('id="AlliedCommandoTech1"', f'id="{uid}"', 1)
            xml = xml.replace(f'Template="{source}"', f'Template="{wid}"')
            w = weapon.replace(f'id="{source}"', f'id="{wid}"', 1)
            if lane in ('high', 'removed'):
                w, n = re.subn(r'<AttachNugget\b.*?</AttachNugget>', '', w, flags=re.S)
                assert n == 1
            xml = xml.replace('<Behaviors>', '<Behaviors><DeletionUpdate id="ModuleTag_CNVProbe" '
                              'MinFrames="15" MaxFrames="4000"/>', 1)
            xml = xml.replace('</AssetDeclaration>', w + '</AssetDeclaration>')
            victim = target('CNV_AttC4Parent' + lane.title(), health=10000)
            victim.xml = victim.xml.replace('<Behaviors>', '<Behaviors><DeletionUpdate id="ModuleTag_CNVProbe" '
                                            'MinFrames="15" MaxFrames="4000"/>', 1)
            m.units.extend((Unit(uid, xml, link=['WeaponTemplate:' + wid]), victim))
            m.put(uid, lane + ' gun', side='p1', angle=1.5708, name='C4 ' + lane + ' child')
            m.put(victim.id, lane + ' gun', 0, 120, side='s1', angle=4.7124, name='C4 ' + lane + ' parent')
        return m


    def check(m):
        t = Test()
        start = [('MAP_REVEAL_ALL_PERM', m.player('p1')), ('SET_MILLISECOND_TIMER', 'C4 Fire', 6.)]
        fire = []
        for lane in LANES:
            child, parent = ['C4 ' + lane + ' ' + role for role in ('child', 'parent')]
            c = 'CNV_AttC4_' + lane
            start.extend(('UNIT_CHANGE_OBJECT_STATUS', who, 'NO_ATTACK', 1) for who in (child, parent))
            if lane in ('order', 'removed'):
                start.append(('UNIT_CHANGE_OBJECT_STATUS', parent, 'EXPLOSIVES_ATTACHED', 1))
            fire.extend((('UNIT_CHANGE_OBJECT_STATUS', child, 'NO_ATTACK', 0), ('NAMED_ATTACK_NAMED', child, parent)))
            t.counters.append((c, lane + ' c4 packed'))
            for weight, who, bit in ((1, child, 'ATTACHED'), (2, parent, 'MARCH_OF_DEATH'),
                                      (4, parent, 'EXPLOSIVES_ATTACHED')):
                t.scripts.append(Script('Test - latch ' + lane + bit,
                    [('NAMED_NOT_DESTROYED', who), ('UNIT_HAS_OBJECT_STATUS', who, status(bit))],
                    [('INCREMENT_COUNTER', weight, c + ' ever')]))
            t.scripts.append(Script('Test - reset ' + lane, [], [('SET_COUNTER', c, 0)], once=False))
            t.scripts.append(Script('Test - hp ' + lane, [('NAMED_NOT_DESTROYED', parent)],
                [('SET_UNIT_HEALTH_PERCENTAGE_TO_COUNTER', parent, c), ('COUNTER_MATH_VALUE', c, 2, 100),
                 ('INCREMENT_COUNTER', 16, c)], once=False))
            t.scripts.append(Script('Test - child alive ' + lane, [('NAMED_NOT_DESTROYED', child)],
                [('INCREMENT_COUNTER', 8, c)], once=False))
            t.scripts.append(Script('Test - pack ' + lane, [],
                [('COUNTER_MATH_COUNTER', c, 0, c + ' ever')], once=False))
        t.scripts.insert(0, Script('Test - start', [], start))
        t.scripts.append(Script('Test - fire', [('TIMER_EXPIRED', 'C4 Fire')], fire))
        t.expect = [(label, 22, '==', value, 24) for (_, label), value in zip(t.counters, VALUES)]
        t.bench = [('bench_watch', dict(seconds=24., every=.5, sheet=False, lines=4))]
        return t


    def without_parent_gate(m):
        m.name = 'CampAttC4Gate'
        for u in m.units:
            if u.id.startswith('CNV_AttC4') and not u.id.startswith('CNV_AttC4Parent'):
                u.xml, n = re.subn(r'\s+ForbiddenParentStatus="EXPLOSIVES_ATTACHED"', '', u.xml)
                assert n == 1
        t = check(m)
        t.expect = [(label, 22, '==', value, 24) for (_, label), value in
                    zip(t.counters, (11, 10024, 15, 10028))]
        return t


    MISSION = {'engine_attachc4': mission}
    CHECKS = {'engine_attachc4': {'a': check, 'b': without_parent_gate}}
    return dict(MISSION=MISSION, CHECKS=CHECKS, shared=SimpleNamespace(
        LANES=LANES))


def engine_attachmine():
    """Native magnetic-mine AttachNugget, retained/deleted x normal/forbidden target.

    The native SovietMagneticBomb host fires the native attach weapon on creation;
    its one-second LifetimeUpdate, geometry and AttachUpdate are unchanged. Only
    rename host/weapon and delete AttachNugget in negative controls. Create at the
    parent waypoint at6s, after SPECIAL_ARMOR_ACTIVE is set in order/removed.
    PREDICT111/110/110/110: ever ATTACHED1 + ever child alive10 + parent alive100
    at10s. This isolates native mine dispatch and the target-status gate without
    claiming the Flak Trooper projectile/OCL path or explosion damage attribution.
    Raw evidence and unresolved alternatives: work/re/c/c_attachmine_report.md.
    MEASURED a111/110/111/110: the single SPECIAL_ARMOR_ACTIVE lane attached.
    b sets all three listed forbidden statuses and latches each bit independently
    (AIRBORNE_TARGET1000, VEHICLE_ATTACHED2000, SPECIAL_ARMOR_ACTIVE4000).
    PREDICT b111/110/7110/7110; this separates an unwritten status from mask/gate
    semantics. The original a prediction remains unchanged.
    MEASURED b111/110/7111/7110: all three parent bits latch, retained mine
    still attaches. Two runs exhausted; gate/dispatch cause remains a gap.
    """
    import re
    from pathlib import Path

    from benches.weapon.firing.checks import engine_missile
    missile = engine_missile()["shared"]
    SAGE = missile.SAGE
    target = missile.target
    from maps import probe_range
    from modkit.model import status
    from modkit.parts import Mission, Script, Test, Unit

    LANES = ('base', 'high', 'order', 'removed')
    VALUES = (111, 110, 110, 110)
    SOURCE = 'SovietAntiVehicleInfantryMagneticBombAttachWeapon'


    def mission():
        root = Path(SAGE)
        native = (root/'Soviet/Props/SovietMagneticBomb.xml').read_text(encoding='utf-8')
        weapons = (root/'GlobalData/Weapon.xml').read_text(encoding='utf-8')
        weapon = re.search(r'<WeaponTemplate\s+id="'+SOURCE+r'".*?</WeaponTemplate>', weapons, re.S).group()
        m = Mission(name='CampAttMine', map=probe_range, units=[], facts={})
        m.ext = True
        for lane in LANES:
            uid, wid = 'CNV_AttMine'+lane.title(), 'CNV_AttMineGun'+lane.title()
            xml = native.replace('id="SovietMagneticBomb"', f'id="{uid}"', 1)
            xml = xml.replace(f'WeaponName="{SOURCE}"', f'WeaponName="{wid}"')
            w = weapon.replace(f'id="{SOURCE}"', f'id="{wid}"', 1)
            if lane in ('high', 'removed'):
                w, count = re.subn(r'<AttachNugget\b.*?</AttachNugget>', '', w, flags=re.S)
                assert count == 1
            xml = xml.replace('</AssetDeclaration>', w+'</AssetDeclaration>')
            parent = target('CNV_AttMineParent'+lane.title(), health=100000)
            m.units.extend((Unit(uid, xml, link=['WeaponTemplate:'+wid]), parent))
            m.put(parent.id, lane+' gun', side='s1', name='Mine '+lane+' parent')
            m.waypoint(lane+' mine', 'Mine spawn '+lane, lane+' gun', 0, 0)
        return m


    def check(m):
        t = Test()
        start = [('MAP_REVEAL_ALL_PERM', m.player('p1')),
                 ('SET_MILLISECOND_TIMER', 'Mine Spawn', 6.),
                 ('SET_MILLISECOND_TIMER', 'Mine Sample', 10.)]
        spawn = []
        for lane in LANES:
            child, parent = ['Mine '+lane+' '+role for role in ('child', 'parent')]
            c = 'CNV_AttMine_'+lane
            t.counters.append((c, lane+' mine packed'))
            start.append(('UNIT_CHANGE_OBJECT_STATUS', parent, 'NO_ATTACK', 1))
            if lane in ('order', 'removed'):
                start.append(('UNIT_CHANGE_OBJECT_STATUS', parent, 'SPECIAL_ARMOR_ACTIVE', 1))
            spawn.append(('CREATE_NAMED_ON_TEAM_AT_WAYPOINT', child, 'CNV_AttMine'+lane.title(),
                          m.team('p1'), m.mark(lane+' mine')))
            for weight, suffix, conditions in (
                (10, 'born', [('NAMED_NOT_DESTROYED', child)]),
                (1, 'attached', [('NAMED_NOT_DESTROYED', child),
                                 ('UNIT_HAS_OBJECT_STATUS', child, status('ATTACHED'))]),
                (100, 'parent', [('TIMER_EXPIRED', 'Mine Sample'), ('NAMED_NOT_DESTROYED', parent)])):
                t.scripts.append(Script('Test - '+suffix+lane, conditions,
                                        [('INCREMENT_COUNTER', weight, c)]))
        t.scripts.insert(0, Script('Test - start', [], start))
        t.scripts.append(Script('Test - spawn', [('TIMER_EXPIRED', 'Mine Spawn')], spawn))
        t.expect = [(label, 12, '==', value, 14) for (_, label), value in zip(t.counters, VALUES)]
        t.bench = [('bench_watch', dict(seconds=14., every=.5, sheet=False, lines=4))]
        return t


    def all_forbidden(m):
        m.name = 'CampMineGate'
        t = check(m)
        for lane in ('order', 'removed'):
            parent = 'Mine '+lane+' parent'
            c = 'CNV_AttMine_'+lane
            for weight, bit in ((1000, 'AIRBORNE_TARGET'), (2000, 'VEHICLE_ATTACHED'),
                                (4000, 'SPECIAL_ARMOR_ACTIVE')):
                if bit != 'SPECIAL_ARMOR_ACTIVE':
                    t.scripts[0].do.append(('UNIT_CHANGE_OBJECT_STATUS', parent, bit, 1))
                t.scripts.append(Script('Test - gate '+lane+bit,
                    [('NAMED_NOT_DESTROYED', parent), ('UNIT_HAS_OBJECT_STATUS', parent, status(bit))],
                    [('INCREMENT_COUNTER', weight, c)]))
        t.expect = [(label, 12, '==', value, 14) for (_, label), value in
                    zip(t.counters, (111, 110, 7110, 7110))]
        return t


    MISSION = {'engine_attachmine': mission}
    CHECKS = {'engine_attachmine': {'a': check, 'b': all_forbidden}}
    return dict(MISSION=MISSION, CHECKS=CHECKS)


def engine_burst():
    """Native burst drone (JapanScoutInfantry) ordered onto a Hammer: base retail, high AttachNugget deleted, order the
    dummy SpecialPowerNugget deleted, removed both deleted (only the warhead copy differs). The drone NAMED_ATTACK_NAMEDs
    its parent 60 north at 6 s; once it is inside the 25 square around the parent's start it gets NO_ATTACK (no second
    leap by auto-acquire); at 12 s the parent drives 400 north. Packed: 10000 parent at goal by 17 s (not slowed) +
    1000 drone alive + 100 drone at the landing square at 26 s + 10 drone at the goal at 26 s + 2 ever parent
    VEHICLE_ATTACHED + 1 ever drone ATTACHED. PREDICT 1013 / 11100 / 1013 / 11010: the attached drone rides a 50 %
    slowed parent (AttributeModifierAuraUpdate AffectAttacheeOnly); without the nugget the dummy power idles the drone
    where it landed; without the power too it stays in its attack and follows (the module comment's case).
    MEASURED CampBurstA_mcp_1128_181622 PASS: 3 / 0 / 3 / 0 from s7.0 (attached 0.5-1 s after the order),
    3 / 10000 / 3 / 10000 from s17.33, 1013 / 11100 / 1013 / 11010 from s26.4 (work/logs/a441_burst_a.log)."""
    import re
    from pathlib import Path

    from benches.weapon.firing.checks import engine_missile
    missile = engine_missile()["shared"]
    from maps import probe_range
    from modkit.model import square, status
    from modkit.parts import Mission, Script, Test, Unit

    LANES = ('base', 'high', 'order', 'removed')
    GUN, HEAD = 'JapanScoutInfantryAttachWeapon', 'JapanScoutInfantryAttachWeaponWarhead'

    def mission():
        root = Path(missile.SAGE)
        native = (root/'Japan/Units/JapanScoutInfantry.xml').read_text(encoding='utf-8')
        weapons = (root/'GlobalData/Weapon.xml').read_text(encoding='utf-8')
        block = {w: re.search(r'<WeaponTemplate\s+id="'+w+r'".*?</WeaponTemplate>', weapons, re.S).group()
                 for w in (GUN, HEAD)}
        m = Mission(name='CampBurst', map=probe_range, units=[], facts={})
        m.ext = True
        for lane in LANES:
            uid, gid, hid = ('CNV_Burst'+part+lane.title() for part in ('', 'Gun', 'Head'))
            xml = native.replace('id="JapanScoutInfantry"', f'id="{uid}"', 1).replace(f'="{GUN}"', f'="{gid}"')
            gun = block[GUN].replace(f'id="{GUN}"', f'id="{gid}"', 1).replace(f'="{HEAD}"', f'="{hid}"')
            head = block[HEAD].replace(f'id="{HEAD}"', f'id="{hid}"', 1)
            for gone, pattern in (('high', r'<AttachNugget\b.*?/>'), ('order', r'<SpecialPowerNugget\b.*?/>')):
                if lane in (gone, 'removed'):
                    head, n = re.subn(pattern, '', head, flags=re.S)
                    assert n == 1
            xml = xml.replace('</AssetDeclaration>', gun+head+'</AssetDeclaration>')
            parent = missile.target('CNV_BurstParent'+lane.title(), health=100000)
            m.units.extend((Unit(uid, xml, link=['WeaponTemplate:'+gid, 'WeaponTemplate:'+hid]), parent))
            m.put(uid, lane+' gun', side='p1', angle=1.5708, name='Burst '+lane+' child')
            m.put(parent.id, lane+' gun', 0, 60, side='s1', angle=1.5708, name='Burst '+lane+' parent')
            for mark, dy in (('land', 60), ('goal', 460)):
                m.waypoint(lane+' '+mark, 'Burst '+mark+' '+lane, lane+' gun', 0, dy)
        return m

    def check(m):
        t = Test()
        start = [('MAP_REVEAL_ALL_PERM', m.player('p1'))]
        for phase, at in (('Fire', 6.), ('Move', 12.), ('Slow', 17.), ('Late', 26.)):
            start.append(('SET_MILLISECOND_TIMER', 'Burst '+phase, at))
        fire, move = [], []
        for lane in LANES:
            child, parent = ['Burst '+lane+' '+role for role in ('child', 'parent')]
            c = 'CNV_Burst_'+lane
            t.counters.append((c, lane+' burst packed'))
            land, goal = 'Burst land area '+lane, 'Burst goal area '+lane
            t.areas[land], t.areas[goal] = square(*m.point(lane+' land'), 25), square(*m.point(lane+' goal'), 60)
            start.extend(('UNIT_CHANGE_OBJECT_STATUS', who, 'NO_ATTACK', 1) for who in (child, parent))
            fire.extend((('UNIT_CHANGE_OBJECT_STATUS', child, 'NO_ATTACK', 0), ('NAMED_ATTACK_NAMED', child, parent)))
            move.append(('MOVE_NAMED_UNIT_TO', parent, m.mark(lane+' goal')))
            t.scripts.append(Script('Test - landed '+lane, [('TIMER_EXPIRED', 'Burst Fire'),
                                                            ('NAMED_INSIDE_AREA', child, land)],
                                    [('UNIT_CHANGE_OBJECT_STATUS', child, 'NO_ATTACK', 1)]))
            for weight, who, bit in ((1, child, 'ATTACHED'), (2, parent, 'VEHICLE_ATTACHED')):
                t.scripts.append(Script('Test - ever '+lane+bit, [('NAMED_NOT_DESTROYED', who),
                                        ('UNIT_HAS_OBJECT_STATUS', who, status(bit))], [('INCREMENT_COUNTER', weight, c)]))
            for phase, weight, cond in (('Slow', 10000, ('NAMED_INSIDE_AREA', parent, goal)),
                                        ('Late', 1000, ('NAMED_NOT_DESTROYED', child)),
                                        ('Late', 100, ('NAMED_INSIDE_AREA', child, land)),
                                        ('Late', 10, ('NAMED_INSIDE_AREA', child, goal))):
                t.scripts.append(Script(f'Test - {phase} {lane}{weight}', [('TIMER_EXPIRED', 'Burst '+phase),
                                        ('FLAG', 'Burst sampled '+phase, 0), cond], [('INCREMENT_COUNTER', weight, c)]))
        for phase in ('Slow', 'Late'):
            t.scripts.append(Script('Test - close '+phase, [('TIMER_EXPIRED', 'Burst '+phase)],
                                    [('SET_FLAG', 'Burst sampled '+phase, 1)]))
        t.scripts.insert(0, Script('Test - start', [], start))
        t.scripts.extend((Script('Test - fire', [('TIMER_EXPIRED', 'Burst Fire')], fire),
                          Script('Test - move', [('TIMER_EXPIRED', 'Burst Move')], move)))
        t.expect = [(label, 27, '==', v, 28) for (_, label), v in zip(t.counters, (1013, 11100, 1013, 11010))]
        t.bench = [('bench_watch', dict(seconds=28., every=.5, sheet=False, lines=4))]
        return t

    return dict(MISSION={'engine_burst': mission}, CHECKS={'engine_burst': {'a': check}})


def engine_attachterror():
    """Native Terror Drone AttachNugget: retained/deleted nugget x live/killed parent.

    PREDICT before14s 127/127/3/3, late20s 127007/127000/3006/3002.
    Before packed bits: child ATTACHED64, parent VEHICLE_ATTACHED32,
    parent BOOBY_TRAPPED16, child ENCLOSED8/UNATTACKABLE4, childAlive2,
    parentAlive1. Late adds parentAlive4/childAlive2/live-parent attached1;
    before is multiplied by1000. Dead objects' status is never queried late.
    Parent NAMED_KILL at16s distinguishes native DIE_WHEN_PARENT_DIES_FROM_NOT_ME
    from the simple module's surviving child. Normal damage and exact death frame
    remain gaps. The native host, melee weapon and AttachUpdate are preserved;
    only the negative controls remove AttachNugget. Target HP is100000 to keep
    native internal damage from killing it before the scripted comparison.
    MEASURED2026-11-15: retained/deleted x live/killed reads127/127/3/3
    at14s; final127007/127000/3006/3002, PASS. First launch stopped in
    mode selection (no samples); unchanged --no-build restart reached the map.
    See work/re/c/c_attachterror_report.md. These snapshots do not publish the
    first dispatch position/frame, damage source or parent-death notification;
    complex filter and module handling remain gaps, not whole-item promotion.
    """
    import re
    from pathlib import Path

    from benches.weapon.firing.checks import engine_missile
    missile = engine_missile()["shared"]
    SAGE = missile.SAGE
    target = missile.target
    from maps import probe_range
    from modkit.model import status
    from modkit.parts import Mission, Script, Test, Unit

    LANES = ('base', 'high', 'order', 'removed')
    VALUES = (127007, 127000, 3006, 3002)


    def mission():
        root = Path(SAGE)
        native = (root/'Soviet/Units/SovietScoutVehicle.xml').read_text(encoding='utf-8')
        source = 'SovietScoutVehicleMeleeAttachWeapon'
        weapons = (root/'GlobalData/Weapon.xml').read_text(encoding='utf-8')
        weapon = re.search(r'<WeaponTemplate\s+id="'+source+r'".*?</WeaponTemplate>', weapons, re.S).group()
        m = Mission(name='CampAttTerror', map=probe_range, units=[], facts={})
        for lane in LANES:
            uid, wid = 'CNV_AttTerror'+lane.title(), 'CNV_AttTerrorGun'+lane.title()
            xml = native.replace('id="SovietScoutVehicle"', f'id="{uid}"', 1)
            xml = xml.replace(f'Template="{source}"', f'Template="{wid}"')
            w = weapon.replace(f'id="{source}"', f'id="{wid}"', 1)
            if lane in ('order', 'removed'):
                w, n = re.subn(r'<AttachNugget\b.*?</AttachNugget>', '', w, flags=re.S)
                assert n == 1
            xml = xml.replace('</AssetDeclaration>', w+'</AssetDeclaration>')
            victim = target('CNV_AttTerrorParent'+lane.title(), health=100000)
            m.units.extend((Unit(uid, xml, link=['WeaponTemplate:'+wid]), victim))
            m.put(uid, lane+' gun', side='p1', angle=1.5708, name='Terror '+lane+' child')
            m.put(victim.id, lane+' gun', 0, 120, side='s1', angle=4.7124,
                  name='Terror '+lane+' parent')
        return m


    def check(m):
        t = Test()
        start = [('MAP_REVEAL_ALL_PERM', m.player('p1'))]
        for phase, at in (('Fire', 6.), ('Before', 14.), ('Kill', 16.), ('Late', 20.)):
            start.append(('SET_MILLISECOND_TIMER', 'AttTerror '+phase, at))
        fire = []
        for lane in LANES:
            child, parent = ['Terror '+lane+' '+role for role in ('child', 'parent')]
            c = 'CNV_AttTerror_'+lane
            t.counters.append((c, lane+' terror packed'))
            start.extend(('UNIT_CHANGE_OBJECT_STATUS', who, 'NO_ATTACK', 1) for who in (child, parent))
            fire.extend((('UNIT_CHANGE_OBJECT_STATUS', child, 'NO_ATTACK', 0),
                         ('NAMED_ATTACK_NAMED', child, parent)))
            before = ((64, child, 'ATTACHED'), (32, parent, 'VEHICLE_ATTACHED'),
                      (16, parent, 'BOOBY_TRAPPED'), (8, child, 'ENCLOSED'),
                      (4, child, 'UNATTACKABLE'))
            for weight, who, bit in before:
                t.scripts.append(Script('Test - before '+lane+bit,
                    [('TIMER_EXPIRED', 'AttTerror Before'), ('FLAG', 'AttTerror sampled Before', 0),
                     ('NAMED_NOT_DESTROYED', who), ('UNIT_HAS_OBJECT_STATUS', who, status(bit))],
                    [('INCREMENT_COUNTER', 1000*weight, c)]))
            for phase, multiplier, lives in (('Before', 1000, ((2, child), (1, parent))),
                                              ('Late', 1, ((2, child), (4, parent)))):
                for weight, who in lives:
                    t.scripts.append(Script('Test - alive '+phase+who,
                        [('TIMER_EXPIRED', 'AttTerror '+phase), ('FLAG', 'AttTerror sampled '+phase, 0),
                         ('NAMED_NOT_DESTROYED', who)], [('INCREMENT_COUNTER', multiplier*weight, c)]))
            t.scripts.append(Script('Test - late parent '+lane,
                [('TIMER_EXPIRED', 'AttTerror Late'), ('FLAG', 'AttTerror sampled Late', 0),
                 ('NAMED_NOT_DESTROYED', parent), ('UNIT_HAS_OBJECT_STATUS', parent, status('VEHICLE_ATTACHED'))],
                [('INCREMENT_COUNTER', 1, c)]))
        for phase in ('Before', 'Late'):
            t.scripts.append(Script('Test - close '+phase, [('TIMER_EXPIRED', 'AttTerror '+phase)],
                                   [('SET_FLAG', 'AttTerror sampled '+phase, 1)]))
        t.scripts.insert(0, Script('Test - start', [], start))
        t.scripts.extend((Script('Test - fire', [('TIMER_EXPIRED', 'AttTerror Fire')], fire),
                          Script('Test - kill', [('TIMER_EXPIRED', 'AttTerror Kill')],
                                 [('NAMED_KILL', 'Terror '+lane+' parent') for lane in ('high', 'removed')])))
        t.expect = [(label, 22, '==', value, 24) for (_, label), value in zip(t.counters, VALUES)]
        t.bench = [('bench_watch', dict(seconds=24., every=.5, sheet=False, lines=4))]
        return t


    def forbidden(plan):
        """A420: DIE_WHEN_PARENT_HAS_FORBIDDEN_STATUS (UNDERGOING_REPAIR, ignored under UNDER_IRON_CURTAIN). plan:
        {lane: ((second, role, bit), ...)} set by script. Packed per lane: 100 child alive when the 16 s bit goes on
        (meant as a frame count; the script runs once) + at 20 s parent alive 1 / VEHICLE_ATTACHED 2 / BOOBY_TRAPPED
        4, child alive 8 / ATTACHED 16, +32 child ATTACHED at 14 s. MEASURED 11-27 (CampAttTerrorF/G_mcp_1127_1915 /
        _1914): f 133 / 133 / 109 / 109 -- the repair bit kills the drone, its parent's bits go with it, the parent's
        curtain does not spare it (predicted it would); g 163 / 163 / 109 / 109 -- the drone's own curtain does."""
        def check(m):
            t = Test()
            start = [('MAP_REVEAL_ALL_PERM', m.player('p1'))]
            for phase, at in (('Fire', 6.), ('Before', 14.), ('Curtain', 15.), ('Kill', 16.), ('Late', 20.)):
                start.append(('SET_MILLISECOND_TIMER', 'AttTerror '+phase, at))
            fire, sets = [], {}
            for lane in LANES:
                child, parent = ['Terror '+lane+' '+role for role in ('child', 'parent')]
                c = 'CNV_AttTerror_'+lane
                t.counters.append((c, lane+' terror packed'))
                start.extend(('UNIT_CHANGE_OBJECT_STATUS', who, 'NO_ATTACK', 1) for who in (child, parent))
                fire.extend((('UNIT_CHANGE_OBJECT_STATUS', child, 'NO_ATTACK', 0), ('NAMED_ATTACK_NAMED', child, parent)))
                for at, role, bit in plan.get(lane, ()):
                    who = 'Terror '+lane+' '+role
                    sets.setdefault('Curtain' if at == 15 else 'Kill', []).append(
                        ('UNIT_CHANGE_OBJECT_STATUS', who, status(bit), 1))
                t.scripts.append(Script('Test - frames '+lane,
                    [('TIMER_EXPIRED', 'AttTerror Kill'), ('FLAG', 'AttTerror sampled Late', 0),
                     ('NAMED_NOT_DESTROYED', child)], [('INCREMENT_COUNTER', 100, c)]))
                for phase, weight, who, bit in (('Before', 32, child, 'ATTACHED'), ('Late', 1, parent, None),
                                                ('Late', 2, parent, 'VEHICLE_ATTACHED'), ('Late', 4, parent, 'BOOBY_TRAPPED'),
                                                ('Late', 8, child, None), ('Late', 16, child, 'ATTACHED')):
                    t.scripts.append(Script(f'Test - {phase} {lane} {weight}',
                        [('TIMER_EXPIRED', 'AttTerror '+phase), ('FLAG', 'AttTerror sampled '+phase, 0),
                         ('NAMED_NOT_DESTROYED', who)] + ([('UNIT_HAS_OBJECT_STATUS', who, status(bit))] if bit else []),
                        [('INCREMENT_COUNTER', weight, c)]))
            for phase in ('Before', 'Late'):
                t.scripts.append(Script('Test - close '+phase, [('TIMER_EXPIRED', 'AttTerror '+phase)],
                                        [('SET_FLAG', 'AttTerror sampled '+phase, 1)]))
            t.scripts.insert(0, Script('Test - start', [], start))
            t.scripts.append(Script('Test - fire', [('TIMER_EXPIRED', 'AttTerror Fire')], fire))
            for phase, acts in sets.items():
                t.scripts.append(Script('Test - set '+phase, [('TIMER_EXPIRED', 'AttTerror '+phase)], acts))
            t.bench = [('bench_watch', dict(seconds=24., every=.5, sheet=False, lines=4))]
            return t
        return check

    def eaten(m):
        """A423: the drone eats a retail-health parent (the Hammer's 550) itself. Counters, frames from the 6 s order:
        base / high / order -- frames the parent lives + at 40 s child alive 10000 / ATTACHED 20000 / ENCLOSED 40000
        (order: no AttachNugget, the control); next -- frames a second idle car 60 beside the base parent is
        VEHICLE_ATTACHED + 10000 if it lives at 40 s (does the freed drone take the next one)."""
        m.units = [target(u.id, health=550) if u.id.startswith('CNV_AttTerrorParent') else u for u in m.units]
        m.put('CNV_AttTerrorParentBase', 'base gun', 60, 120, side='s1', angle=4.7124, name='Terror base next')
        t = Test()
        start = [('MAP_REVEAL_ALL_PERM', m.player('p1')), ('UNIT_CHANGE_OBJECT_STATUS', 'Terror base next', 'NO_ATTACK', 1)]
        for phase, at in (('Fire', 6.), ('Late', 40.)):
            start.append(('SET_MILLISECOND_TIMER', 'AttTerror '+phase, at))
        fire = []
        for lane in LANES[:3]:
            child, parent = ['Terror '+lane+' '+role for role in ('child', 'parent')]
            c = 'CNV_AttTerror_'+lane
            t.counters.append((c, lane+' terror packed'))
            start.extend(('UNIT_CHANGE_OBJECT_STATUS', who, 'NO_ATTACK', 1) for who in (child, parent))
            fire.extend((('UNIT_CHANGE_OBJECT_STATUS', child, 'NO_ATTACK', 0), ('NAMED_ATTACK_NAMED', child, parent)))
            t.scripts.append(Script('Test - lives '+lane, [('TIMER_EXPIRED', 'AttTerror Fire'), ('NAMED_NOT_DESTROYED', parent)],
                                    [('INCREMENT_COUNTER', 1, c)], once=False))
            for weight, bit in ((10000, None), (20000, 'ATTACHED'), (40000, 'ENCLOSED')):
                t.scripts.append(Script(f'Test - late {lane} {weight}',
                    [('TIMER_EXPIRED', 'AttTerror Late'), ('NAMED_NOT_DESTROYED', child)]
                    + ([('UNIT_HAS_OBJECT_STATUS', child, status(bit))] if bit else []), [('INCREMENT_COUNTER', weight, c)]))
        t.counters.append(('CNV_AttTerror_next', 'next car packed'))
        t.scripts.append(Script('Test - next held', [('NAMED_NOT_DESTROYED', 'Terror base next'),
                                ('UNIT_HAS_OBJECT_STATUS', 'Terror base next', status('VEHICLE_ATTACHED'))],
                                [('INCREMENT_COUNTER', 1, 'CNV_AttTerror_next')], once=False))
        t.scripts.append(Script('Test - next late', [('TIMER_EXPIRED', 'AttTerror Late'),
                                ('NAMED_NOT_DESTROYED', 'Terror base next')], [('INCREMENT_COUNTER', 10000, 'CNV_AttTerror_next')]))
        t.scripts.insert(0, Script('Test - start', [], start))
        t.scripts.append(Script('Test - fire', [('TIMER_EXPIRED', 'AttTerror Fire')], fire))
        t.bench = [('bench_watch', dict(seconds=44., every=.5, sheet=False, lines=4))]
        return t

    REPAIR, CURTAIN = (16, 'parent', 'UNDERGOING_REPAIR'), (15, 'parent', 'UNDER_IRON_CURTAIN')
    MISSION = {'engine_attachterror': mission}
    CHECKS = {'engine_attachterror': {'a': check,
        'f': forbidden({'base': (REPAIR,), 'high': (CURTAIN, REPAIR), 'order': (REPAIR,)}),
        'g': forbidden({'base': ((15, 'child', 'UNDER_IRON_CURTAIN'), REPAIR), 'high': (CURTAIN,)}), 'h': eaten}}
    return dict(MISSION=MISSION, CHECKS=CHECKS)


def engine_cryo():
    """Engine unit test: the freeze (SecondaryDamageTracker, ADR 0019 layer 3; engine line C round 7) -- how fast a cryo
    beam freezes a tank, how long it stays frozen once the beam is gone. The simulator's rule (Damage.chill, INFERRED from the
    SDK data, never benched): the cryocopter's beam adds 75 cold a second, the tracker melts 25 a second (BaseVehicle:
    DissipateAmount 25 per UpdateDuration, cap 200 % of max health), the highest step reached by Fraction of max health
    applies its modifier, 1.0 = UNDER_FROZEN (stopped, silent, armour CryoBeamFrozenArmor). For a Hammer (550 health):
    frozen after 550 / (75 - 25) = 11 s of beam; kept to 200 % = 1100 cold, so after the beam ends it melts 25 a second.

    On the Niagara map's west field (as engine_heal; the sim has no ground for probe_range): retail's cryocopter (AlliedSupportAircraft) and a retail Hammer (SovietAntiVehicleVehicleTech1,
    the enemy's, NO_ATTACK so it only stands), ordered at ORDER to be attacked. The copter is deleted by script at STOP
    (a beam that has run `STOP - ORDER` seconds). Variants (one a check; the idle copters are deleted at the start):
      one   one copter
      two   two copters (twice the beam)

    Counters: 先冻 = frames from the order until UNDER_FROZEN is first seen; 冻住 = frames UNDER_FROZEN is set in all;
    化冰 = of those, the frames after the copter was deleted (the melt time). The reading is the frame count the script
    saw (docs/engine/weapons.md 1: one more than the frame it happened).

    Bench 11-09 (round 7, first built on probe_range; work/bench_results/engine_cryo__<variant>.json keeps the latest run):
      one  先冻 139, 冻住 705, 化冰 334     two  先冻 79, 冻住 765, 化冰 334
    -> frozen until 844 frames after the order whatever the beam (STOP + melt), melting 334 frames = (1100 - 550) / 25 a
    second: the 200 % cap and the 25 a second are right. The simulator (Niagara) reads one 189 / 652 / 331, two 90 / 751 /
    331: the same ending, a slower copter flight. tests/test_simbench.py::test_cryo_*.

    Sim's answer (before the bench): one: 先冻 ~ 165 + the copter's flight (11 s of beam), then it melts (1100 - 550)/25 =
    22 s when the beam ran long enough to fill the cap; two: 先冻 ~ 90 (550 / 125 = 4.4 s of beam).
    """
    from modkit import resources
    from maps import niagara
    from modkit.model import status
    from modkit.parts import Mission, Script, Test

    COPTER, TANK = 'AlliedSupportAircraft', 'SovietAntiVehicleVehicleTech1'
    ORDER, STOP, RUN = 6.0, 40.0, 90.0
    VARIANTS = {'one': 1, 'two': 2}


    def mission():
        m = Mission(name='CampCryo', map=resources.measured(niagara), units=[], facts={})
        m.put(TANK, 'west field', -120.0, 560.0, side='s1', role='cryo tank', name='UNIT - CNV Cryo Tank')
        for k in range(2):
            m.put(COPTER, 'west field', -180.0 + 120.0 * k, 160.0, side='p1', role=f'cryo copter {k}',
                  name=f'UNIT - CNV Cryo Copter {k}')
        return m


    def cryo_test(m, k):
        n = VARIANTS[k]
        t = Test()
        tank = m.role('cryo tank').name
        copters = [m.role(f'cryo copter {i}').name for i in range(2)]
        frozen = ('UNIT_HAS_OBJECT_STATUS', tank, status('UNDER_FROZEN'))
        start = [('MAP_REVEAL_ALL_PERM', m.player('p1')), ('UNIT_CHANGE_OBJECT_STATUS', tank, 'NO_ATTACK', 1)]
        start += [('NAMED_DELETE', c) for c in copters[n:]]
        start += [('SET_MILLISECOND_TIMER', 'Test Order', ORDER), ('SET_MILLISECOND_TIMER', 'Test Stop', STOP)]
        t.scripts.append(Script('Test - start', [], start))
        t.scripts.append(Script('Test - order', [('TIMER_EXPIRED', 'Test Order')],
                                [('NAMED_ATTACK_NAMED', c, tank) for c in copters[:n]] + [('SET_FLAG', 'Test Ordered', 1)]))
        t.scripts.append(Script('Test - stop', [('TIMER_EXPIRED', 'Test Stop')],
                                [('NAMED_DELETE', c) for c in copters[:n]] + [('SET_FLAG', 'Test Stopped', 1)]))
        t.scripts.append(Script('Test - seen', [frozen], [('SET_FLAG', 'Test Seen', 1)]))
        rows = [('CNV_Cryo_First', '先冻', [('FLAG', 'Test Ordered', 1), ('FLAG', 'Test Seen', 0)]),
                ('CNV_Cryo_Held', '冻住', [frozen]),
                ('CNV_Cryo_Melt', '化冰', [('FLAG', 'Test Stopped', 1), frozen])]
        for c, label, cond in rows:
            t.counters.append((c, label))
            t.scripts.append(Script(f'Test - {c}', cond, [('INCREMENT_COUNTER', 1, c)], once=False))
        t.expect = [('冻住', 0, 'ever>=', 1, RUN - 1)]
        t.bench = [('bench_watch', dict(seconds=RUN, every=1, sheet=False, lines=len(t.counters)))]
        return t


    MISSION = {'engine_cryo': mission}
    CHECKS = {'engine_cryo': {k: (lambda m, k=k: cryo_test(m, k)) for k in VARIANTS}}
    return dict(MISSION=MISSION, CHECKS=CHECKS)


def engine_lift():
    """ActivateLiftObjectNugget: historical four-lane release diagnostics.

    One10UNRES marker at6s hits each1000HP passive Hammer (99%, alive).
    base has no lift; high Lifetime2s; order Lifetime.2s; removed Lifetime2s
    but no caster LiftObjectUpdate. All eligible VEHICLE targets, same geometry.
    The caster module uses LiftVelocity4, elevation cap60, TimeIncrement.5s,
    MaxTimeLifted8s; no SoftLandingWeapon or AirplaneCrashWeapon. Only caster
    module presence and nugget lifetime differ. GUESSED: activation is owned
    by the caster, LIFTED_INTO_AIR remains set during the lift lease, clears
    after release/fall. Snapshot at7s separates long and short leases;18s is
    past both leases AND the module's8s cap. Snapshot bits packed early*1e7+
    late*1e6+alive*1000+HP%. Do not infer a vertical trajectory from these bits.
    No force movement/landing damage/air targets/structures/range boundaries.
    Each gun loads an empty single clip in1s; fire6s, NO_ATTACK6+4/15.
    First bench a:1099/11001099/11001099/1099. Both durations set and
    retain the bit through18s without SoftLandingWeapon. The stock landing
    weapon applies a0.1s LIFTED_INTO_AIR modifier; landing adds ONLY that
    stock module field, no damage/geometry/timer changes, and retests the
    original snapshot hypothesis. No expiry model is fitted to the first run.
    Second bench landing:1099/10001099/10001099/1099. Landing clears the
    late bit, but short Lifetime still does not clear by7s. STOP: activation
    and landing prerequisite are observed, lifetime/renewal rule unresolved.
    Expectations below preserve OBSERVATIONS; neither run passed the original
    hypothesis. D50 (work/re/d/d50_lift_release.md) now explains the timer:
    TimeIncrement .5s gives 7 frames per hit, renewal caps at 120 frames;
    Lifetime is not used and release does not clear LIFTED. Thus a replays
    without a landing model. Landing clear remains INFERRED and unimplemented;
    its replay is a strict xfail. These snapshots do not measure timer frames.
    """
    from maps import probe_range
    from modkit.model import status
    from modkit.parts import Mission, Script, Test
    from benches.weapon.target_effects.checks import engine_weaponfx
    gun = engine_weaponfx()["shared"].gun
    from benches.weapon.firing.checks import engine_missile
    target = engine_missile()["shared"].target

    CASES=(('base',0,True),('high',2,True),('order',.2,True),('removed',2,False))


    def mission():
        m=Mission(name='CampLift',map=probe_range,units=[],facts={})
        for lane,seconds,module in CASES:
            extra=(f'<ActivateLiftObjectNugget Lifetime="{seconds:g}s">'
                   '<SpecialObjectFilter Rule="ANY" Include="VEHICLE"/></ActivateLiftObjectNugget>'
                   if seconds else '')
            u=gun('CNV_Lift'+lane.title(),10,extra)
            u.xml=u.xml.replace('DamageType="EXPLOSIVE"','DamageType="UNRESISTABLE"')
            if module:
                u.xml=u.xml.replace('<Behaviors>','<Behaviors>'+
                    '<LiftObjectUpdate id="ModuleTag_Lift" CrusherModifiesVelocity="false" '
                    'LiftVelocity="4" MaxElevationFromGround="60" TimeIncrement="0.5s" MaxTimeLifted="8s"/>',1)
            v=target('CNV_LiftVictim'+lane.title(),health=1000)
            m.units.extend((u,v))
            m.put(u.id,lane+' gun',side='p1',angle=1.5708,name='Lift '+lane+' gun')
            m.put(v.id,lane+' gun',0,450,side='s1',angle=4.7124,name='Lift '+lane+' victim')
        return m


    def check(m,landing=False):
        if landing:
            for u in m.units:
                if '<LiftObjectUpdate' in u.xml:
                    u.xml=u.xml.replace('MaxTimeLifted="8s"/>',
                        'MaxTimeLifted="8s" SoftLandingWeapon="JapanCommandoSoftLanding"/>')
        t=Test();start=[('MAP_REVEAL_ALL_PERM',m.player('p1')),
            ('SET_MILLISECOND_TIMER','Lift Fire',6.),('SET_MILLISECOND_TIMER','Lift Stop',6+4/15),
            ('SET_MILLISECOND_TIMER','Lift Early',7.),('SET_MILLISECOND_TIMER','Lift Late',18.)]
        fire=[];stop=[]
        for lane,_,_ in CASES:
            g,v='Lift '+lane+' gun','Lift '+lane+' victim';c='CNV_Lift_'+lane
            start.extend(('UNIT_CHANGE_OBJECT_STATUS',n,'NO_ATTACK',1) for n in (g,v))
            fire.extend((('UNIT_CHANGE_OBJECT_STATUS',g,'NO_ATTACK',0),('NAMED_ATTACK_NAMED',g,v)))
            stop.append(('UNIT_CHANGE_OBJECT_STATUS',g,'NO_ATTACK',1))
            t.counters.append((c,lane+' packed'))
            t.scripts.extend((Script('Test - hp '+lane,[],[
                ('SET_COUNTER',c,0),('SET_UNIT_HEALTH_PERCENTAGE_TO_COUNTER',v,c),
                ('COUNTER_MATH_COUNTER',c,0,c+'State')],once=False),
                Script('Test - alive '+lane,[('NAMED_NOT_DESTROYED',v)],[('INCREMENT_COUNTER',1000,c)],once=False)))
            for phase,weight in (('Early',10000000),('Late',1000000)):
                t.scripts.append(Script('Test - '+phase+' '+lane,
                    [('TIMER_EXPIRED','Lift '+phase),('FLAG','Lift sampled '+phase,0),
                     ('UNIT_HAS_OBJECT_STATUS',v,status('LIFTED_INTO_AIR'))],
                    [('INCREMENT_COUNTER',weight,c+'State')]))
        for phase in ('Early','Late'):
            t.scripts.append(Script('Test - close sample '+phase,[('TIMER_EXPIRED','Lift '+phase)],
                                   [('SET_FLAG','Lift sampled '+phase,1)]))
        t.scripts.insert(0,Script('Test - start',[],start))
        t.scripts.extend((Script('Test - fire',[('TIMER_EXPIRED','Lift Fire')],fire),
                          Script('Test - stop',[('TIMER_EXPIRED','Lift Stop')],stop)))
        observed=(1099,10001099,10001099,1099) if landing else (1099,11001099,11001099,1099)
        t.expect=[(label,20,'==',n,22) for (_,label),n in zip(t.counters,observed)]
        t.bench=[('bench_watch',dict(seconds=22.,every=.5,sheet=False,lines=4))]
        return t


    MISSION={'engine_lift':mission}
    CHECKS={'engine_lift':{'a':check,'landing':lambda m:check(m,landing=True)}}
    return dict(MISSION=MISSION, CHECKS=CHECKS)


def engine_lift_probe():
    """Engine line A round 169 (for C's ActivateLiftObjectNugget, work/re/handoff-c.md): a lifted body's height frame by
    frame and the frame it lands.

    engine_lift's counters are two snapshots (7 s / 18 s) of LIFTED_INTO_AIR: they cannot give the lift's height or the
    landing frame. Here every victim is engine_lift's 1000-health Hammer carrying ra3ext's CNVProbe (the same
    DeletionUpdate tag as engine_knock_probe's CNV_KnockHammer), so the run folder's ra3ext.log has its x / y / z; and a
    script counts, every frame, whether the victim has LIFTED_INTO_AIR (one counter a lane: the frames it was set).

    Four lanes (probe_range's base / high / order / removed sites), engine_lift's gun (one 10 UNRESISTABLE shot at 6 s,
    the ActivateLiftObjectNugget Lifetime 2 s -- unused, D50) and caster module (LiftVelocity 4, MaxTimeLifted 8 s);
    each check sets TimeIncrement, MaxElevationFromGround and SoftLandingWeapon (JapanCommandoSoftLanding) a lane:
      fall    base: no nugget, no module (control) / soft 0.5 s / bare 0.5 s without SoftLandingWeapon / long 1 s
      height  lowlong 1 s capped at 28 / long 1 s (on soft's old site) / mid 0.7 s / soft 0.5 s (on long's old site)
    Prediction from the data (D50 / D52, work/re/d/d50_lift_release.md): a hit lifts trunc(TimeIncrement x 15) frames --
    soft / bare 7, long 15 -- z + 4 a frame while under the cap (soft / bare 28 up, long 60), then the physics drops it;
    on touching down the SoftLandingWeapon puts a 0.1 s LIFTED_INTO_AIR modifier whose expiry clears the bit (landing
    + 1..2 frames). Without it (bare) the bit stays. The fall is not in the data (knock-back's 64 / 15^2 a frame^2 would
    take 14 frames from 28, 21 from 60).

    Bench 11-11 fall CampLPFall_mcp_1111_202526 PASS as written (work/logs/a169_liftfall.log): the hit at frame 93 (90 +
    3; both releases 7 / 15 frames after it). Release = a shock with zero velocity through knock-back's own curve (the
    `shock ... v=0` line from the lift's release, then a second from the physics the same frame): soft from z 240.5
    (212.5 + 28 = 7 x 4) at frame 100, `build land=2310,850,212.5 a=0 b=1.75` (the +10 on the 20 grid, as knock-back),
    N 20; long from 272.5 (+60, the cap: 15 x 4) at frame 108, b 2.6087, N 26 then 25. The probe writes no line while
    the body is lifted or falling; its first line after is at the landing spot, soft frame 120 (= 100 + 20), long 133
    (= 108 + 25), x moved 10. Counters: soft lifted 28 frames (93 .. 120: cleared one frame after it lands); bare and
    long never cleared (150 frames at the end) -- long has the SoftLandingWeapon (the shock line carries it) but kept
    the bit, against D52. height asks why.
    """
    from maps import probe_range
    from modkit.model import status
    from modkit.parts import Mission, Script, Test
    from benches.weapon.target_effects.checks import engine_weaponfx
    gun = engine_weaponfx()["shared"].gun
    from benches.weapon.firing.checks import engine_missile
    target = engine_missile()["shared"].target
    from benches.weapon.target_effects.checks import engine_suppress_probe
    suppress_probe = engine_suppress_probe()["shared"]
    EVERY = suppress_probe.EVERY
    LINES = suppress_probe.LINES

    FIRE, RUN = 6.0, 13.0
    SITES = ('base', 'high', 'order', 'removed')       # probe_range lanes, one caster + victim each
    # check -> {site: (label, TimeIncrement s or None = no nugget and no module, SoftLandingWeapon, MaxElevationFromGround)}
    CONFIGS = {
        'fall': {'base': ('base', None, False, 60), 'high': ('soft', 0.5, True, 60),
                 'order': ('bare', 0.5, False, 60), 'removed': ('long', 1.0, True, 60)},
        # why long (60 up) kept the bit: lowlong lifts as long as long but no higher than soft; mid 40 up; long moved
        # to soft's site and soft to long's (the site ruled out)
        'height': {'base': ('lowlong', 1.0, True, 28), 'high': ('long', 1.0, True, 60),
                   'order': ('mid', 0.7, True, 60), 'removed': ('soft', 0.5, True, 60)},
    }
    # from RUN - 1 s. fall: as first written (passed). height: the prediction if the fall's height decides
    EXPECT = {'fall': [('base lifted frames', RUN - 1, '==', 0), ('soft lifted frames', RUN - 1, '>=', 7),
                       ('long lifted frames', RUN - 1, '>=', 15), ('bare lifted frames', RUN - 1, '>=', 60)],
              'height': [('lowlong lifted frames', RUN - 1, '<=', 40), ('long lifted frames', RUN - 1, '>=', 60),
                         ('soft lifted frames', RUN - 1, '==', 28)]}


    def victim(uid):
        v = target(uid, health=1000)
        v.xml = v.xml.replace('<Behaviors>', (
            f'<Behaviors>\n'
            f'\t\t\t<DeletionUpdate id="ModuleTag_CNVProbe" MinFrames="{EVERY}" MaxFrames="{LINES}"/>'
        ), 1)
        v.what += '；多一个 ra3ext 的 CNVProbe 模块，逐帧记位置'
        return v


    def caster(site, config):
        _, inc, soft, cap = config[site]
        extra = ('<ActivateLiftObjectNugget Lifetime="2s"><SpecialObjectFilter Rule="ANY" Include="VEHICLE"/>'
                 '</ActivateLiftObjectNugget>' if inc else '')
        u = gun('CNV_LiftP' + site.title(), 10, extra)
        u.xml = u.xml.replace('DamageType="EXPLOSIVE"', 'DamageType="UNRESISTABLE"')
        if inc:
            landing = ' SoftLandingWeapon="JapanCommandoSoftLanding"' if soft else ''
            u.xml = u.xml.replace('<Behaviors>', '<Behaviors><LiftObjectUpdate id="ModuleTag_Lift" '
                                  f'CrusherModifiesVelocity="false" LiftVelocity="4" MaxElevationFromGround="{cap:g}" '
                                  f'TimeIncrement="{inc:g}s" MaxTimeLifted="8s"{landing}/>', 1)
        return u


    def name(site, part):
        return f'Lift probe {site} {part}'


    def mission():
        m = Mission(name='CampLP', map=probe_range, units=[], facts={})
        m.ext = True                  # + the check's name: CampLPFall / CampLPHeight (<= 15)
        for site in SITES:
            u, v = caster(site, CONFIGS['fall']), victim('CNV_LiftPVictim' + site.title())
            m.units.extend((u, v))
            m.put(u.id, site + ' gun', side='p1', angle=1.5708, name=name(site, 'gun'))
            m.put(v.id, site + ' gun', 0, 450, side='s1', angle=4.7124, name=name(site, 'victim'))
        return m


    def check(m, which):
        config = CONFIGS[which]
        for i, site in enumerate(SITES):   # this check's casters (the mission is built with fall's); same ids
            m.units[2 * i] = caster(site, config)
        t = Test()
        start = [('MAP_REVEAL_ALL_PERM', m.player('p1')), ('SET_MILLISECOND_TIMER', 'Lift probe fire', FIRE),
                 ('SET_MILLISECOND_TIMER', 'Lift probe stop', FIRE + 4 / 15)]
        fire, stop = [], []
        for site in SITES:
            g, v, c = name(site, 'gun'), name(site, 'victim'), 'CNV_LiftP_' + site
            start.extend(('UNIT_CHANGE_OBJECT_STATUS', n, 'NO_ATTACK', 1) for n in (g, v))
            fire.extend((('UNIT_CHANGE_OBJECT_STATUS', g, 'NO_ATTACK', 0), ('NAMED_ATTACK_NAMED', g, v)))
            stop.append(('UNIT_CHANGE_OBJECT_STATUS', g, 'NO_ATTACK', 1))
            t.counters.append((c, config[site][0] + ' lifted frames'))
            t.scripts.append(Script('Test - lifted ' + site, [('UNIT_HAS_OBJECT_STATUS', v, status('LIFTED_INTO_AIR'))],
                                    [('INCREMENT_COUNTER', 1, c)], once=False))
        t.scripts.insert(0, Script('Test - start', [], start))
        t.scripts.extend((Script('Test - fire', [('TIMER_EXPIRED', 'Lift probe fire')], fire),
                          Script('Test - stop', [('TIMER_EXPIRED', 'Lift probe stop')], stop)))
        t.expect = EXPECT[which]
        t.bench = [('bench_watch', dict(seconds=RUN, every=.5, sheet=False, lines=4))]
        return t


    MISSION = {'engine_lift_probe': mission}
    CHECKS = {'engine_lift_probe': {k: (lambda m, k=k: check(m, k)) for k in CONFIGS}}
    return dict(MISSION=MISSION, CHECKS=CHECKS)


def engine_liftretail():
    """Six native Lift weapons through Yuriko and occupied IFV/turret hosts.

    PREDICT ground/air: ever LIFTED +10 alive +100 crew ENCLOSED gives
    11/111/111/10. Negative is native Yuriko with only the selected Lift
    nugget removed; no substituted damage, filters, module or firing cadence.
    Crew enters at2s, attack8s, stop9s, final16s. These latch observations
    cover activation only: landing cleanup, full filters and flight stay gaps.
    Ground targets are passive100000HP Hammers; air targets native Twinblades.
    No scripted lift bits, forced weapon slots or manual upgrades.
    MEASURED2026-11-16 ground PASS11/111/111/10; air0/100/100/10:
    all three native air targets died without a latched LIFTED bit; deleted
    nugget target survived. Preserve the original air hypothesis in t.expect;
    replay tests assert the actual air readings, not the rejected hypothesis.
    Air crash/death dispatch and landing cleanup remain gaps. Evidence:
    work/re/c/c_liftretail_report.md. No whole-consumer promotion.
    """
    import re
    from pathlib import Path

    from benches.weapon.firing.checks import engine_missile
    missile = engine_missile()["shared"]
    SAGE = missile.SAGE
    target = missile.target
    from maps import probe_range
    from modkit.model import status
    from modkit.parts import Mission, Script, Test, Unit

    LANES = ('base', 'high', 'order', 'removed')
    GROUND = ('JapanCommandoTech1PsyonicCrush',
              'AAAVT1_JapanCommandoTech1PsyonicCrush', 'ABD_JapanCommandoTech1PsyonicCrush')
    AIR = ('JapanCommandoTech1AirborneKiller',
           'AAAVT1_JapanCommandoTech1PsyonicAntiAirCrush', 'ABD_JapanCommandoTech1PsyonicAntiAirCrush')
    VALUES = (11, 111, 111, 10)


    def mission(air=False):
        m = Mission(name='CampLiftAir' if air else 'CampLiftGnd', map=probe_range, units=[], facts={})
        root = Path(SAGE)
        selected = (AIR if air else GROUND)[0]
        native = (root/'Japan/Units/JapanCommandoTech1.xml').read_text(encoding='utf-8')
        weapons = (root/'GlobalData/Weapon.xml').read_text(encoding='utf-8')
        weapon = re.search(r'<WeaponTemplate\s+id="'+selected+r'".*?</WeaponTemplate>', weapons, re.S).group()
        weapon, count = re.subn(r'<ActivateLiftObjectNugget\b.*?</ActivateLiftObjectNugget>', '', weapon, flags=re.S)
        assert count == 1
        weapon = weapon.replace('id="'+selected+'"', 'id="CNV_LiftNegativeWeapon"', 1)
        native = native.replace('id="JapanCommandoTech1"', 'id="CNV_LiftNegative"', 1)
        native = native.replace('Template="'+selected+'"', 'Template="CNV_LiftNegativeWeapon"')
        native = native.replace('</AssetDeclaration>', weapon+'</AssetDeclaration>')
        m.units.append(Unit('CNV_LiftNegative', native, link=['WeaponTemplate:CNV_LiftNegativeWeapon']))
        hosts = ('JapanCommandoTech1', 'AlliedAntiAirVehicleTech1', 'AlliedBaseDefense', 'CNV_LiftNegative')
        for lane, host in zip(LANES, hosts):
            m.put(host, lane+' gun', side='p1', angle=1.5708, name='RetailLift '+lane+' gun')
            if lane in ('high', 'order'):
                m.put('JapanCommandoTech1', lane+' gun', 40, 0, side='p1', name='RetailLift '+lane+' crew')
            if air:
                victim = 'SovietAntiGroundAircraft'
            else:
                unit = target('CNV_RetailLiftVictim'+lane.title(), health=100000)
                m.units.append(unit)
                victim = unit.id
            m.put(victim, lane+' gun', 0, 100, side='s1', angle=4.7124, name='RetailLift '+lane+' victim')
        m.put('AlliedPowerPlant', 'order gun', -200, 0, side='p1', name='RetailLift power')
        return m


    def check(m):
        t = Test()
        start = [('MAP_REVEAL_ALL_PERM', m.player('p1'))]
        for phase, seconds in (('Enter', 2.), ('Fire', 8.), ('Stop', 9.), ('Sample', 16.)):
            start.append(('SET_MILLISECOND_TIMER', 'RetailLift '+phase, seconds))
        enter, fire, stop = [], [], []
        for lane in LANES:
            g, v = ['RetailLift '+lane+' '+role for role in ('gun', 'victim')]
            c = 'CNV_RetailLift_'+lane
            t.counters.append((c, lane+' native lift'))
            start += [('UNIT_CHANGE_OBJECT_STATUS', who, 'NO_ATTACK', 1) for who in (g, v)]
            if lane in ('high', 'order'):
                crew = 'RetailLift '+lane+' crew'
                start.append(('UNIT_CHANGE_OBJECT_STATUS', crew, 'NO_ATTACK', 1))
                enter.append(('NAMED_GARRISON_SPECIFIC_BUILDING_INSTANTLY', crew, g))
                t.scripts.append(Script('Test - crew '+lane,
                    [('TIMER_EXPIRED', 'RetailLift Sample'), ('UNIT_HAS_OBJECT_STATUS', crew, status('ENCLOSED'))],
                    [('INCREMENT_COUNTER', 100, c)]))
            fire += [('UNIT_CHANGE_OBJECT_STATUS', g, 'NO_ATTACK', 0), ('NAMED_ATTACK_NAMED', g, v)]
            stop.append(('UNIT_CHANGE_OBJECT_STATUS', g, 'NO_ATTACK', 1))
            t.scripts += [
                Script('Test - ever lifted '+lane,
                    [('NAMED_NOT_DESTROYED', v), ('UNIT_HAS_OBJECT_STATUS', v, status('LIFTED_INTO_AIR'))],
                    [('INCREMENT_COUNTER', 1, c)]),
                Script('Test - alive '+lane,
                    [('TIMER_EXPIRED', 'RetailLift Sample'), ('NAMED_NOT_DESTROYED', v)],
                    [('INCREMENT_COUNTER', 10, c)])]
        t.scripts.insert(0, Script('Test - start', [], start))
        for phase, actions in (('Enter', enter), ('Fire', fire), ('Stop', stop)):
            t.scripts.append(Script('Test - '+phase, [('TIMER_EXPIRED', 'RetailLift '+phase)], actions))
        t.expect = [(label, 17, '==', value, 19) for (_, label), value in zip(t.counters, VALUES)]
        t.bench = [('bench_watch', dict(seconds=19., every=.5, sheet=False, lines=4))]
        return t


    MISSION = {'engine_liftground': mission, 'engine_liftair': lambda: mission(air=True)}
    CHECKS = {name: {'a': check} for name in MISSION}
    return dict(MISSION=MISSION, CHECKS=CHECKS)


@cache
def engine_knock_arc():
    """C: retail shotgun's narrow-arc payload versus its unfiltered control.

    Copy the retail MetaImpactNugget, including Arc=5d and forbidden flailing,
    onto a V4 warhead so a detonation is positively observed. The other lane
    removes only those two restrictions. Both neighbours stand 20 east of the
    victim (inside Radius40, transverse to the incoming rocket). Prediction:
    plain neighbour moves, restricted neighbour stays; both victims99/near100.
    No delay, stunned victim, instant-shot dispatch or whole-shotgun coverage.
    Bench 11-11: health99/100/99/100. Plain neighbour moves at frames175..177
    to (2320,3740,212.5); restricted victim AND neighbour remain stationary.
    This establishes a payload difference, not an arc-axis rule. The incoming
    direction/arc dispatch interface remains a gap; do not register filter cover.
    Line A, b (CampKArcB): one field each -- yuri keeps only Arc=5d, rocket
    keeps only the forbidden STUNNED_FLAILING; each lane adds a counterless
    probe man 20 behind the victim along the rocket's way in (+y), read off the
    position log. Prediction: a standing man is not flailing, so rocket moves
    like a's plain lane; yuri stays as a's restricted lane (Arc decides). If
    yuri's behind man alone moves, the arc points along the way in.
    Bench 11-24 CampKArcB_mcp_1124_225031 PASS 99/100/99/100: rocket shocks all three at 174 (centre
    (2300,3750,219), the same flights as a's plain lane); yuri shocks none, the behind man too. Arc decides, and
    not about the way in: retail's entry is the shooter's own position (engine_knock_self).
    engine_knock_kami a (A393): the kamikaze's shock (Arc 5d, Radius 20, LEECHED + STUNNED*) on yuri's V4, rocket's
    without the arc, near 12 east; counters still-on-spot. Predicted (as b) yuri none, rocket both. Bench 11-26
    CampKKamiA_mcp_1126_211950 PASS: 1 1 0 0 from s11.73; rocket's two shocked at 174, yuri's none.
    """
    import os
    import re

    import labpaths
    from modkit.model import Obj, square
    from modkit.parts import Script
    probe = engine_knock_probe()["shared"]

    DROP = {'a': {'yuri': (), 'rocket': ('ShockWaveArc', 'ForbiddenTargetModelCondition')},
            'b': {'yuri': ('ForbiddenTargetModelCondition',), 'rocket': ('ShockWaveArc',)},
            'kami': {'yuri': (), 'rocket': ('ShockWaveArc',)}}
    SHOTGUN, KAMI = 'AlliedAntiInfantryInfantryShotgun', 'JapanFinalSquadronAircraftKamikazeWarhead'


    def retail_shock(weapon_id=SHOTGUN):
        with open(os.path.join(labpaths.SDK3, 'SageXML', 'GlobalData', 'Weapon.xml'), encoding='utf-8') as f:
            text = f.read()
        weapon = re.search(rf'<WeaponTemplate\s+id="{weapon_id}".*?</WeaponTemplate>', text, re.S).group(0)
        shock, = re.findall(r'<MetaImpactNugget\b[^>]*/>', weapon)
        assert 'ShockWaveArc="5d"' in shock
        return shock


    def mission(gap=20, name='CampKArc'):
        m = probe.mission()
        m.name = name
        for lane in ('yuri', 'rocket'):
            victim = next(o for o in m.objects if o.name == probe.name(lane, 'man'))
            near = next(o for o in m.objects if o.name == probe.name(lane, 'near'))
            near.x = victim.x + gap
        return m


    def check(m, which='a'):
        t = probe.check(m, 'retail')
        shock = retail_shock(KAMI if which == 'kami' else SHOTGUN)
        for lane, uid in (('yuri', 'CNV_KnockYuri'), ('rocket', 'CNV_KnockRocket')):
            gun = probe.rocket_gun(uid)
            payload = shock
            for field in DROP[which][lane]:
                payload, n = re.subn(rf'\s+{field}="[^"]*"', '', payload)
                assert n == 1
            gun.xml, n = re.subn(r'<MetaImpactNugget\b[^>]*/>', lambda _: payload, gun.xml)
            assert n == 1
            m.units = [gun if u.id == uid else u for u in m.units]
        # Both guns are projectiles now: retain their half-second pre-attack delay.
        for script in t.scripts:
            script.do = [(a[0], a[1], probe.ORDER + 2.0)
                         if a[0] == 'SET_MILLISECOND_TIMER' and a[1] == 'Knock Stop 0' else a
                         for a in script.do]
        if which == 'b':
            start = next(s for s in t.scripts if s.name == 'Test - start')
            for lane in ('yuri', 'rocket'):
                victim = next(o for o in m.objects if o.name == probe.name(lane, 'man'))
                t.objects.append(Obj(probe.PROBE, victim.x, victim.y + 20, side=victim.side,
                                     name=probe.name(lane, 'behind'), site=victim.site))
                start.do.append(('UNIT_CHANGE_OBJECT_STATUS', probe.name(lane, 'behind'), 'NO_ATTACK', 1))
        if which == 'kami':     # A393: the victim and his neighbour 12 east still on their spot (a 3 box)
            t.scripts = [s for s in t.scripts if not s.name.startswith(('Test - health', 'Test - dead'))]
            t.counters, t.expect = [], []
            for lane in ('yuri', 'rocket'):
                for part in ('man', 'near'):
                    o = next(o for o in m.objects if o.name == probe.name(lane, part))
                    c, area = f'CNV_Kami_{lane}_{part}', probe.name(lane, part + ' home')
                    t.areas[area] = square(o.x, o.y, 3)
                    t.counters.append((c, f'{lane} {part}'))
                    t.scripts += [Script(f'Test - away {lane} {part}', [], [('SET_COUNTER', c, 0)], once=False),
                                  Script(f'Test - home {lane} {part}', [('NAMED_INSIDE_AREA', o.name, area)],
                                         [('SET_COUNTER', c, 1)], once=False)]
                    t.expect.append((f'{lane} {part}', 18, '==', int(lane == 'yuri'), 20))
            t.bench = [('bench_watch', dict(seconds=20, every=.5, sheet=False, lines=4))]
        return t


    MISSION = {'engine_knock_arc': mission, 'engine_knock_kami': lambda: mission(12, 'CampKKami')}
    CHECKS = {'engine_knock_arc': {k: (lambda m, k=k: check(m, k)) for k in ('a', 'b')},
              'engine_knock_kami': {'a': lambda m: check(m, 'kami')}}
    return dict(MISSION=MISSION, CHECKS=CHECKS, shared=SimpleNamespace(
        check=check, mission=mission, retail_shock=retail_shock))


def engine_knock_delay():
    """C: ordinary delayed detonation, 1.9s / 1.2s in one bench run.

    Reuse knock_z's observable tall neighbour and default Physics. The second
    rocket uses the strong lane (1500 south), with identical local geometry.
    Prediction before bench: 15fps gives 28.5 / 18 delay frames (integer rounding
    of 28.5 must be read, not assumed). Collision damage remains immediate99%,
    neighbours100%; no push before delay, then the same14-frame trajectory as Z.
    Observed corrected bench: health-frame counters174/173, shocks204/192.
    A380: the simulator sends the shock off Damage's queue (engine/combat/meta_impact);
    b's reading (engine_knock_delay.readings.toml) counts both frames. Delayed sample1 occurs in the shock frame, is held
    next frame, then samples2..14 follow. See the private C handoff for evidence.
    """
    import copy
    from modkit.model import square
    from modkit.parts import Script
    base = engine_knock_z()["shared"]
    probe = engine_knock_probe()["shared"]

    SHORT = 'CNV_DelayShort'


    def mission():
        m = base.mission()
        m.name = 'CampKD'
        for o in m.objects:
            if o.name == probe.name('strong', 'gun'):
                o.template = SHORT
            if o.name == probe.name('strong', 'near'):
                o.template = base.TALL
        return m


    def check(m):
        t = base.check(m)
        gun = next(u for u in m.units if u.id == 'CNV_KnockRocket')
        short = copy.deepcopy(gun)
        short.id = SHORT
        short.xml = short.xml.replace('CNV_KnockRocket', SHORT)
        short.names = {k: v.replace('CNV_KnockRocket', SHORT) for k, v in short.names.items()}
        short.files = {k.replace('CNV_KnockRocket', SHORT): v.replace('CNV_KnockRocket', SHORT)
                       for k, v in short.files.items()}
        short.also = [v.replace('CNV_KnockRocket', SHORT) for v in short.also]
        short.link = [v.replace('CNV_KnockRocket', SHORT) for v in short.link]
        for u, delay in ((gun, '1.9s'), (short, '1.2s')):
            old = '<MetaImpactNugget ShockWaveAmount="89" ShockWaveRadius="250"/>'
            assert u.xml.count(old) == 1
            u.xml = u.xml.replace(old, old[:-2] + f' ShockwaveDelaySeconds="{delay}"/>')
        m.units.append(short)
        fire = next(s for s in t.scripts if s.name == 'Test - fire')
        # Use the existing delayed-fire/stop script phases, not a second timer.
        fire.do += [('UNIT_CHANGE_OBJECT_STATUS', probe.name('strong', 'gun'), 'NO_ATTACK', 0),
                         ('NAMED_ATTACK_NAMED', probe.name('strong', 'gun'), probe.name('strong', 'man'))]
        stop = next(s for s in t.scripts if s.name == 'Test - stop 0')
        stop.do.append(('UNIT_CHANGE_OBJECT_STATUS', probe.name('strong', 'gun'), 'NO_ATTACK', 1))
        # Count full-health script frames. Their exact offset from the collision's
        # engine frame must be supplied by D; do not infer it from these counters.
        # Two target counters pack first-hit frame +1000 for the one percent loss;
        # the two neighbours retain health counters. This prevents a silent gun
        # from passing a health-only neighbour check.
        t.scripts = [s for s in t.scripts if not s.name.startswith(('Test - health', 'Test - dead'))]
        t.counters, t.expect = [], []
        for lane in ('rocket', 'strong'):
            victim = probe.name(lane, 'man')
            c = 'CNV_Delay_' + lane
            t.counters.extend([(c, lane+' hit'), (c+'HP', lane+' near')])
            t.scripts.extend([
                Script('Test - frames '+lane, [('UNIT_HEALTH', victim, 2, 100)],
                       [('INCREMENT_COUNTER', 1, c)], once=False),
                Script('Test - lost '+lane, [('UNIT_HEALTH', victim, 0, 100)],
                       [('INCREMENT_COUNTER', 1000, c)]),
                Script('Test - neighbour '+lane, [],
                       [('SET_UNIT_HEALTH_PERCENTAGE_TO_COUNTER', probe.name(lane, 'near'), c+'HP')], once=False)])
            t.expect.extend([(lane+' hit', 18, 'ever>=', 1000, 20),
                             (lane+' near', 18, '==', 100, 20)])
        t.bench = [('bench_watch', dict(seconds=probe.RUNS['land'], every=.5, sheet=False, lines=4))]
        return t


    def home(m):
        """b (A380): a, each neighbour's health counter swapped for its script frames still on its spot (a 3 box), so
        one run gives the collision (hit - 1000) and the shock (home) of each lane. Prediction from a's raw ra3ext.log
        (shocks 204 / 192) and counters: hit 1174 / 1173, home 204 / 192 -- home - (hit - 1000) = D + 1 = 30 / 19."""
        t = check(m)
        t.scripts = [s for s in t.scripts if not s.name.startswith('Test - neighbour')]
        t.counters, t.expect = [c for c in t.counters if not c[1].endswith('near')], []
        for lane in ('rocket', 'strong'):
            near = next(o for o in m.objects if o.name == probe.name(lane, 'near'))
            c, area = 'CNV_Delay_' + lane + 'Home', probe.name(lane, 'near home')
            t.areas[area] = square(near.x, near.y, 3)
            t.counters.append((c, lane + ' home'))
            t.scripts.append(Script('Test - home ' + lane, [('NAMED_INSIDE_AREA', near.name, area)],
                                    [('INCREMENT_COUNTER', 1, c)], once=False))
            t.expect.extend([(lane + ' hit', 18, 'ever>=', 1000, 20), (lane + ' home', 18, '>=', 150, 20)])
        return t


    MISSION = {'engine_knock_delay': mission}
    CHECKS = {'engine_knock_delay': {'a': check, 'b': home}}
    return dict(MISSION=MISSION, CHECKS=CHECKS)


def engine_knock_filter():
    """Retail MagneticSingularity filter, real template identities, two controls.

    a retains the retail filter, b removes only that filter. Both lanes invert.
    Prediction: normal Hammer moves in both; ordinary infantry/aircraft and the
    iron-curtained Hammer are rejected by a; the two IncludeThing identities
    (Terror Drone and Tesla Trooper, both INFANTRY) override kind exclusion.
    Their status precedence is tested by the iron-curtained Tesla Trooper.
    No whole-power, airborne radius or native Iron Curtain lifecycle claim.
    Bench a/b PASS: both99/99/status3/status3; shocks per lane4/7.
    Aircraft has no shock in either control and no probe-position record: gap.
    Retail candidates publish shock records but not the attempted probe module;
    only the Hammer probes' positions are used in landing assertions.
    c (A394): yuri the retail filter, rocket without it; still-on-its-spot (a 3 box)
    counters for the plain Hammer, infantry, iron-curtained Hammer ('near') and Tesla Trooper.
    A counter per lane: 1 Hammer + 2 infantry + 4 near + 8 Tesla Trooper. Prediction: yuri 6, rocket 0.
    Bench CampKFilterC_mcp_1126_230211 PASS: 15 15 to s11.53, 6 0 from s12.0.
    """
    import os
    import re

    import labpaths
    from modkit.model import Obj, Script, Unit, square, status
    invert = engine_knock_invert()["shared"]
    probe = engine_knock_probe()["shared"]


    # Keep original IDs: renaming a copy would invalidate IncludeThing evidence.
    CANDIDATES = {
        'drone': ('SovietScoutVehicle', 0, 65),
        'tesla': ('SovietHeavyAntiVehicleInfantry', -65, 0),
        'teslaic': ('SovietHeavyAntiVehicleInfantry', -45, -45),
        'infantry': ('AlliedAntiInfantryInfantry', 0, -65),
        'aircraft': ('SovietAntiGroundAircraft', 45, 45),
        'normal': (probe.PROBE_TANK, 45, -45),
    }


    def observed_template(template):
        side = 'Allied' if template.startswith('Allied') else 'Soviet'
        path = os.path.join(labpaths.SDK3, 'SageXML', side, 'Units', template + '.xml')
        with open(path, encoding='utf-8') as f:
            xml = f.read()
        assert xml.count('<Behaviors>') == 1
        xml = xml.replace('<Behaviors>', '<Behaviors><DeletionUpdate id="ModuleTag_CNVProbe" '
                          'MinFrames="15" MaxFrames="3000"/>', 1)
        return Unit(template, xml, names={'unit': template},
                    what='Retail identity with read-only position probe')


    def mission():
        m = invert.mission()
        m.name = 'CampKFilter'
        for lane in ('yuri', 'rocket'):
            victim = next(o for o in m.objects if o.name == probe.name(lane, 'man'))
            for part, (template, dx, dy) in CANDIDATES.items():
                m.objects.append(Obj(template, victim.x + dx, victim.y + dy,
                                     side=victim.side, name=probe.name(lane, part), site=victim.site))
        return m


    HOME = ('normal', 'infantry', 'near', 'tesla')


    def check(m, plain=False, home=False):
        t = invert.check(m, plain=True)
        payload = invert.retail_shock()
        for uid in ('CNV_KnockYuri', 'CNV_KnockRocket'):
            gun = next(u for u in m.units if u.id == uid)
            if plain or (home and uid == 'CNV_KnockRocket'):
                payload = re.sub(r'<SpecialObjectFilter\b.*?</SpecialObjectFilter>', '', payload, flags=re.S)
            gun.xml, n = re.subn(r'<MetaImpactNugget\b.*?</MetaImpactNugget>', lambda _: payload, gun.xml, flags=re.S)
            assert n == 1
        m.units += [observed_template(tpl) for tpl in sorted({c[0] for c in CANDIDATES.values()})
                    if tpl != probe.PROBE_TANK]
        start = next(s for s in t.scripts if s.name == 'Test - start')
        for lane in ('yuri', 'rocket'):
            for part in CANDIDATES:
                start.do.append(('UNIT_CHANGE_OBJECT_STATUS', probe.name(lane, part), 'NO_ATTACK', 1))
            for part in ('near', 'teslaic'):
                start.do.append(('UNIT_CHANGE_OBJECT_STATUS', probe.name(lane, part), 'UNDER_IRON_CURTAIN', 1))
        # Observe the two actual status bits rather than equating a script command
        # with successful state creation. Health of the direct victims is retained.
        t.counters = [c for c in t.counters if c[1].endswith('man')]
        t.scripts = [s for s in t.scripts if not (s.name.startswith('Test - health') and s.name.endswith('near'))]
        for lane in ('yuri', 'rocket'):
            counter = 'CNV_KFilter_' + lane
            t.counters.append((counter, lane + ' status'))
            t.scripts.append(Script('Test - status reset ' + lane, [], [('SET_COUNTER', counter, 0)], once=False))
            for part, weight in (('near', 1), ('teslaic', 2)):
                t.scripts.append(Script('Test - status ' + lane + part,
                    [('UNIT_HAS_OBJECT_STATUS', probe.name(lane, part), status('UNDER_IRON_CURTAIN'))],
                    [('INCREMENT_COUNTER', weight, counter)], once=False))
        t.expect = [(lane + ' man', 22, '==', 99, 24) for lane in ('yuri', 'rocket')]
        t.expect += [(lane + ' status', 22, '==', 3, 24) for lane in ('yuri', 'rocket')]
        if home:
            t.counters, t.expect = [], []
            t.scripts = [s for s in t.scripts if not s.name.startswith(('Test - status', 'Test - health', 'Test - dead'))]
            for lane in ('yuri', 'rocket'):      # one counter a lane: the sum of 2^k for each HOME[k] still on its spot
                c = 'CNV_KFilter_' + lane
                t.counters.append((c, lane + ' home'))
                t.scripts.append(Script('Test - away ' + lane, [], [('SET_COUNTER', c, 0)], once=False))
                for k, part in enumerate(HOME):
                    o = next(o for o in m.objects if o.name == probe.name(lane, part))
                    area = probe.name(lane, part + ' home')
                    t.areas[area] = square(o.x, o.y, 3)
                    t.scripts.append(Script(f'Test - home {lane} {part}', [('NAMED_INSIDE_AREA', o.name, area)],
                                            [('INCREMENT_COUNTER', 2 ** k, c)], once=False))
                t.expect.append((lane + ' home', 22, '==', 6 if lane == 'yuri' else 0, 24))
            t.bench = [('bench_watch', dict(seconds=24, every=.5, sheet=False, lines=len(t.counters)))]
        return t


    MISSION = {'engine_knock_filter': mission}
    CHECKS = {'engine_knock_filter': {'a': check, 'b': lambda m: check(m, plain=True),
                                      'c': lambda m: check(m, home=True)}}
    return dict(MISSION=MISSION, CHECKS=CHECKS)


@cache
def engine_knock_grid():
    """Synthetic knock landing classifier: KindOf versus NORMAL Locomotor.

    Reuse kindgate b's unfiltered positive shock. Only the synthetic noninf
    neighbours change: a adds VEHICLE, b swaps HUMAN for the Hammer locomotor
    without adding VEHICLE. Physics, geometry, speed and all other data stay.
    Predict a keeps the infantry grid, b uses the vehicle grid if locomotion
    determines the landing. Neither check claims retail vehicle coverage.
    """
    import re

    kg = engine_knock_kindgate()["shared"]

    HUMAN = 'TestReactiveLocomotorHUMAN'
    TREADS = 'SovietAntiVehicleVehicleTech1Locomotor'


    def mission():
        m = kg.mission()
        m.name = 'CampKGrid'
        return m


    def check(m, locomotor=False):
        t = kg.check(m, without_filter=True)
        other = next(u for u in m.units if u.id == kg.NONINF)
        if locomotor:
            assert other.xml.count('Locomotor="' + HUMAN + '"') == 1
            other.xml = other.xml.replace('Locomotor="' + HUMAN + '"', 'Locomotor="' + TREADS + '"')
        else:
            other.xml, n = re.subn(r'(\bKindOf=")([^"]*)(")',
                                  lambda x: x[1] + x[2] + ' VEHICLE' + x[3], other.xml)
            assert n == 1
        other.what = '合成落点对照：仅改VEHICLE标签或NORMAL移动器，非原版车辆'
        return t


    MISSION = {'engine_knock_grid': mission}
    CHECKS = {'engine_knock_grid': {'a': check, 'b': lambda m: check(m, locomotor=True)}}
    return dict(MISSION=MISSION, CHECKS=CHECKS, shared=SimpleNamespace(
        HUMAN=HUMAN, TREADS=TREADS))


@cache
def engine_knock_invert():
    """C: MagneticSingularity payload versus only InvertShockWave=false.

    Both lanes use the retail filter and probe Hammers, with a neighbour 80 east
    of the direct victim (inside Radius100). Prediction: inverse pulls the
    neighbour west, ordinary pushes east; health99/100 in each lane. Arrival,
    filter eligibility and horizontal Physics are observed, not assumed covered.
    No Arc, delay, native player-power lifetime or whole-nugget coverage.
    """
    import os
    import re

    import labpaths
    arc = engine_knock_arc()["shared"]
    probe = engine_knock_probe()["shared"]


    def retail_shock():
        with open(os.path.join(labpaths.SDK3, 'SageXML', 'GlobalData', 'Weapon.xml'), encoding='utf-8') as f:
            text = f.read()
        weapon = re.search(r'<WeaponTemplate\s+id="MagneticSingularityWeapon".*?</WeaponTemplate>', text, re.S).group(0)
        shock, = re.findall(r'<MetaImpactNugget\b.*?</MetaImpactNugget>', weapon, re.S)
        assert 'InvertShockWave="true"' in shock
        return shock


    def mission():
        m = arc.mission()
        m.name = 'CampKInv'
        for lane in ('yuri', 'rocket'):
            victim = next(o for o in m.objects if o.name == probe.name(lane, 'man'))
            near = next(o for o in m.objects if o.name == probe.name(lane, 'near'))
            victim.template = near.template = probe.PROBE_TANK
            near.x = victim.x + 80
        return m


    def check(m, plain=False):
        t = arc.check(m)
        shock = retail_shock()
        if plain:
            # Second run isolates the numerical inversion from the retail filter.
            shock = re.sub(r'<SpecialObjectFilter\b.*?</SpecialObjectFilter>', '', shock, flags=re.S)
        for lane, uid in (('yuri', 'CNV_KnockYuri'), ('rocket', 'CNV_KnockRocket')):
            gun = probe.rocket_gun(uid)
            payload = shock if lane == 'yuri' else shock.replace('InvertShockWave="true"', 'InvertShockWave="false"')
            gun.xml, n = re.subn(r'<MetaImpactNugget\b[^>]*/>', lambda _: payload, gun.xml)
            assert n == 1
            m.units = [gun if u.id == uid else u for u in m.units]
        if plain:
            # First run's capture clock lagged the mission clock: keep its failed
            # 12..14s verdict; this independent run observes a longer stable tail.
            t.bench = [('bench_watch', dict(seconds=24, every=.5, sheet=False, lines=4))]
            t.expect = [(label, 22, '==', hp, 24) for label, hp in
                        [('yuri man', 99), ('yuri near', 100), ('rocket man', 99), ('rocket near', 100)]]
        return t


    MISSION = {'engine_knock_invert': mission}
    CHECKS = {'engine_knock_invert': {'a': check, 'b': lambda m: check(m, plain=True)}}
    return dict(MISSION=MISSION, CHECKS=CHECKS, shared=SimpleNamespace(
        check=check, mission=mission, retail_shock=retail_shock))


@cache
def engine_knock_kind():
    """Sickle retail INFANTRY inclusion versus removal of only that inclusion.

    Enemy infantry and a real Hammer stand 40 east of identical infantry targets.
    a retains the retail payload; b removes Include=INFANTRY, retaining relation,
    status exclusion and forbidden conditions. Predict only b dispatches to Hammer.
    Bench 11-16: both health99/100/99/100; a pushes infantry, rejects Hammer.
    b unexpectedly dispatches no shock at all (empty Rule=ANY is not an all-kind
    positive control). Original prediction retained; see work/re/c/c_kind_report.md.
    No synthetic KindOf, native status lifecycle or retail landing-entry claim.
    """
    import re

    relation = engine_knock_relation()["shared"]
    probe = engine_knock_probe()["shared"]


    def mission():
        m = relation.mission()
        m.name = 'CampKKind'
        for lane in ('yuri', 'rocket'):
            victim = next(o for o in m.objects if o.name == probe.name(lane, 'man'))
            near = next(o for o in m.objects if o.name == probe.name(lane, 'near'))
            near.side = victim.side
            near.x = victim.x + 40
            if lane == 'rocket':
                near.template = probe.PROBE_TANK
        return m


    def check(m, plain=False):
        t = relation.check(m)
        payload = relation.retail_shock()
        if plain:
            assert payload.count('Include="INFANTRY"') == 1
            payload = payload.replace('Include="INFANTRY"', '')
        for uid in ('CNV_KnockYuri', 'CNV_KnockRocket'):
            gun = next(u for u in m.units if u.id == uid)
            gun.xml, n = re.subn(r'<MetaImpactNugget\b.*?</MetaImpactNugget>',
                                 lambda _: payload, gun.xml, flags=re.S)
            assert n == 1
        t.expect = [(lane + ' ' + part, 22, '==', 99 if part == 'man' else 100, 24)
                    for lane in ('yuri', 'rocket') for part in ('man', 'near')]
        t.bench = [('bench_watch', dict(seconds=24, every=.5, sheet=False, lines=4))]
        return t


    MISSION = {'engine_knock_kind': mission}
    CHECKS = {'engine_knock_kind': {'a': check, 'b': lambda m: check(m, plain=True)}}
    return dict(MISSION=MISSION, CHECKS=CHECKS, shared=SimpleNamespace(
        check=check, mission=mission))


@cache
def engine_knock_kindgate():
    """Rush infantry filter combined with the scripted leech-status gate.

    a keeps the retail infantry selector, b removes only that selector. Each
    lane has an infantry neighbour and a synthetic non-infantry copy (only its
    INFANTRY KindOf removed, same Physics). Yuri neighbours have the bit; rocket
    neighbours do not. Predict only rocket infantry moves in a, both rocket
    neighbours in b. Arc/model conditions/native leech lifecycle remain gaps.
    """
    from copy import deepcopy
    import re

    from modkit.model import Script, status
    gate = engine_knock_objectgate()["shared"]
    probe = engine_knock_probe()["shared"]

    NONINF = 'CNV_KGNonInf'


    def mission():
        m = gate.mission()
        m.name = 'CampKKG'
        for lane in ('yuri', 'rocket'):
            near = next(o for o in m.objects if o.name == probe.name(lane, 'near'))
            other = deepcopy(near)
            other.template, other.name, other.x = NONINF, probe.name(lane, 'noninf'), near.x + 20
            m.objects.append(other)
        return m


    def payload(without_filter=False):
        # Reuse the exact retail numeric/status fields; restore its original selector.
        shock = gate.payload().replace('</MetaImpactNugget>',
            '<SpecialObjectFilter Rule="ANY" Include="INFANTRY"></SpecialObjectFilter></MetaImpactNugget>')
        if without_filter:
            shock = re.sub(r'<SpecialObjectFilter\b.*?</SpecialObjectFilter>', '', shock, flags=re.S)
        return shock


    def check(m, without_filter=False):
        t = gate.check(m)
        unit = deepcopy(next(u for u in m.units if u.id == probe.PROBE))
        unit.id, unit.xml = NONINF, unit.xml.replace(probe.PROBE, NONINF)
        unit.xml, n = re.subn(r'(\bKindOf=")([^"]*)(")',
            lambda match: match[1] + ' '.join(k for k in match[2].split() if k != 'INFANTRY') + match[3], unit.xml)
        assert n == 1
        unit.what = '筛选对照：维和探针复制件只移除INFANTRY标签；不是原版非步兵消费者'
        m.units.append(unit)
        for u in m.units:
            if u.id in ('CNV_KnockYuri', 'CNV_KnockRocket'):
                u.xml = re.sub(r'<MetaImpactNugget\b.*?</MetaImpactNugget>',
                               lambda _: payload(without_filter), u.xml, flags=re.S)
        start = next(s for s in t.scripts if s.name == 'Test - start')
        for lane in ('yuri', 'rocket'):
            target = probe.name(lane, 'noninf')
            start.do += [('UNIT_CHANGE_OBJECT_STATUS', target, 'NO_ATTACK', 1),
                         ('UNIT_CHANGE_OBJECT_STATUS', target, gate.BIT, int(lane == 'yuri'))]
            # Existing reset/status scripts encode infantry as 1, noninf as 10.
            t.scripts.append(Script('Test - noninf status ' + lane,
                [('UNIT_HAS_OBJECT_STATUS', target, status(gate.BIT))],
                [('INCREMENT_COUNTER', 10, 'CNV_KNC_' + lane)], once=False))
        t.expect = [(label, start, op, 11 if label == 'yuri status' else value, end)
                    for label, start, op, value, end in t.expect]
        return t


    MISSION = {'engine_knock_kindgate': mission}
    CHECKS = {'engine_knock_kindgate': {'a': check, 'b': lambda m: check(m, without_filter=True)}}
    return dict(MISSION=MISSION, CHECKS=CHECKS, shared=SimpleNamespace(
        NONINF=NONINF, check=check, mission=mission, payload=payload))


@cache
def engine_knock_nocoll():
    """Sickle NO_COLLISIONS exclusion, with an independently observed bit.

    Both lanes retain the complete retail landing payload and enemy infantry.
    a sets only yuri neighbour NO_COLLISIONS, b swaps that bit to rocket.
    Prediction: the set neighbour receives no shock; the clear neighbour moves.
    Counters retain direct health99 and publish neighbour bits1/0 or0/1.
    Scripted status only: native collision-state lifecycle and stun timing gap.
    """
    from modkit.model import Script, status
    relation = engine_knock_relation()["shared"]
    probe = engine_knock_probe()["shared"]


    def mission():
        m = relation.mission()
        m.name = 'CampKNC'
        for lane in ('yuri', 'rocket'):
            next(o for o in m.objects if o.name == probe.name(lane, 'near')).side = 's1'
        return m


    def check(m, swap=False):
        t = relation.check(m)
        # Both payloads must be retail ENEMIES; the only variable is a status bit.
        for unit in m.units:
            if unit.id in ('CNV_KnockYuri', 'CNV_KnockRocket'):
                unit.xml = unit.xml.replace('Relationship="ALLIES"', 'Relationship="ENEMIES"')
        start = next(s for s in t.scripts if s.name == 'Test - start')
        t.counters = [c for c in t.counters if c[1].endswith('man')]
        t.scripts = [s for s in t.scripts if not (s.name.startswith('Test - health') and s.name.endswith('near'))]
        t.expect = [(lane + ' man', 22, '==', 99, 24) for lane in ('yuri', 'rocket')]
        for lane in ('yuri', 'rocket'):
            bit = int((lane == 'yuri') != swap)
            target = probe.name(lane, 'near')
            start.do.append(('UNIT_CHANGE_OBJECT_STATUS', target, 'NO_COLLISIONS', bit))
            counter = 'CNV_KNC_' + lane
            t.counters.append((counter, lane + ' status'))
            t.scripts.append(Script('Test - reset ' + lane, [], [('SET_COUNTER', counter, 0)], once=False))
            t.scripts.append(Script('Test - status ' + lane,
                [('UNIT_HAS_OBJECT_STATUS', target, status('NO_COLLISIONS'))],
                [('SET_COUNTER', counter, 1)], once=False))
            t.expect.append((lane + ' status', 22, '==', bit, 24))
        t.bench = [('bench_watch', dict(seconds=24, every=.5, sheet=False, lines=4))]
        return t


    MISSION = {'engine_knock_nocoll': mission}
    CHECKS = {'engine_knock_nocoll': {'a': check, 'b': lambda m: check(m, swap=True)}}
    return dict(MISSION=MISSION, CHECKS=CHECKS, shared=SimpleNamespace(
        check=check, mission=mission))


@cache
def engine_knock_objectgate():
    """Isolate the retail RushAttack forbidden object-status gate.

    Both lanes use enemy probe infantry, neighbour 20 east. The retail payload
    keeps numerical fields and ForbiddenTargetObjectStatus; Arc, model-condition
    and infantry filter are removed to isolate this gate, not claim full Rush.
    a retains the gate, b deletes only it. Yuri neighbour has the scripted bit;
    rocket neighbour does not. Predict a rejects yuri, b admits both. Native
    leech lifecycle and the removed restrictions remain gaps.
    """
    import os
    import re

    import labpaths
    from modkit.model import status
    nocoll = engine_knock_nocoll()["shared"]

    BIT = 'LEECHED_TARGET_ACTIVE'


    def payload():
        with open(os.path.join(labpaths.SDK3, 'SageXML', 'GlobalData', 'Weapon.xml'), encoding='utf-8') as f:
            text = f.read()
        weapon = re.search(r'<WeaponTemplate\s+id="JapanAntiVehicleVehicleTech3RushAttackWeapon".*?</WeaponTemplate>', text, re.S).group(0)
        shock, = re.findall(r'<MetaImpactNugget\b.*?</MetaImpactNugget>', weapon, re.S)
        shock = re.sub(r'\s+(?:ShockWaveArc|ForbiddenTargetModelCondition)="[^"]*"', '', shock)
        shock = re.sub(r'<SpecialObjectFilter\b.*?</SpecialObjectFilter>', '', shock, flags=re.S)
        assert f'ForbiddenTargetObjectStatus="{BIT}"' in shock
        return shock


    def mission():
        m = nocoll.mission()
        m.name = 'CampKOG'
        return m


    def check(m, without_gate=False):
        t = nocoll.check(m)
        for script in t.scripts:
            script.do = [tuple(BIT if x == 'NO_COLLISIONS' else x for x in action) for action in script.do]
            # Rebuild status condition because status() publishes a numeric enum.
            if script.name.startswith('Test - status '):
                script.when = [(a[0], a[1], status(BIT)) for a in script.when]
        shock = payload()
        if without_gate:
            shock = shock.replace(f'ForbiddenTargetObjectStatus="{BIT}"', '')
        for unit in m.units:
            if unit.id in ('CNV_KnockYuri', 'CNV_KnockRocket'):
                unit.xml, n = re.subn(r'<MetaImpactNugget\b.*?</MetaImpactNugget>', lambda _: shock, unit.xml, flags=re.S)
                assert n == 1
        return t


    MISSION = {'engine_knock_objectgate': mission}
    CHECKS = {'engine_knock_objectgate': {'a': check, 'b': lambda m: check(m, without_gate=True)}}
    return dict(MISSION=MISSION, CHECKS=CHECKS, shared=SimpleNamespace(
        BIT=BIT, check=check, mission=mission, payload=payload))


def engine_knock_oni():
    """Line A: King Oni's two MetaImpactNugget spellings (Arc 135d / 180d + LEECHED + STUNNED* + Rule ANY Include INFANTRY).

    Each lane a probe Peacekeeper copy (facing +y, the target man 25 ahead) armed with retail
    JapanAntiVehicleVehicleTech3MeleeAttackWeapon (Damage 10 Radius 1, range 50). 'melee' carries it verbatim
    (DamageDealtAtSelfPosition, Arc 135d); 'rush' the same without DamageDealtAtSelfPosition and with the
    RushAttackWeapon's MetaImpactNugget (Arc 180d, TaperOff 1) -- the Rush weapon itself kills the man (Damage 500).
    Spots from the shooter: melee 'in' (35, 25) 54.5 deg off its line, 'out' (35, 5) 82 deg off; rush 'beyond' (0, 45)
    20 past the man, 'before' (15, 10) 135 deg off the shooter->man line about the man. Counters: still on its spot
    (a 3 box) for melee in / out, rush beyond / before.
    Prediction (half-angle arc/2, the melee as the shotgun about the shooter's feet, the rush centred on the man with
    the arc along the shooter->man line): 0 1 0 1.
    Bench 11-26 (A393) CampKOniA_mcp_1126_211718: 1 1 1 1 to s5.87, 0 0 0 0 from s6.6 -- wrong twice. ra3ext: every shock
    at frame 92 centred on its shooter's feet ((800 | 2300, 3300, 212.5)), the rush lane's too (no
    DamageDealtAtSelfPosition: an instant shot's shock is the shooter's); melee out v (3.0536, 0.4362, 0.5671): 82 deg
    off is inside 135d, so the half-angle is not arc / 2. Rush (TaperOff 1) beyond v (0, 5.8724, 0.8482), before
    (4.6442, 3.0961, 2.0125), the man (0, 5.7424, 1.4930); the shooters none.
    """
    import os
    import re

    import labpaths
    from maps import probe_range
    from modkit.model import square
    from modkit.parts import Mission, Script, Test, Unit
    self_ = engine_knock_self()["shared"]
    from benches.weapon.target_effects.checks import engine_suppress_probe

    PROBE = engine_suppress_probe()["shared"].PROBE
    MELEE = 'JapanAntiVehicleVehicleTech3MeleeAttackWeapon'
    SITE = {'melee': 'removed gun', 'rush': 'switch gun'}
    SPOTS = {'melee': {'man': (0, 25), 'in': (35, 25), 'out': (35, 5)},
             'rush': {'man': (0, 25), 'beyond': (0, 45), 'before': (15, 10)}}
    COUNT = (('melee', 'in'), ('melee', 'out'), ('rush', 'beyond'), ('rush', 'before'))
    PREDICT = (0, 0, 0, 0)      # the bench's (the prediction 0 1 0 1 was wrong)


    def weapon(lane):
        with open(os.path.join(labpaths.SDK3, 'SageXML', 'GlobalData', 'Weapon.xml'), encoding='utf-8') as f:
            text = f.read()
        w = re.search(rf'<WeaponTemplate\s+id="{MELEE}".*?</WeaponTemplate>', text, re.S).group(0)
        if lane == 'rush':
            rush = re.search(r'<WeaponTemplate\s+id="JapanAntiVehicleVehicleTech3RushAttackWeapon".*?</WeaponTemplate>',
                             text, re.S).group(0)
            shock = re.search(r'<MetaImpactNugget\b.*?</MetaImpactNugget>', rush, re.S).group(0)
            assert 'ShockWaveArc="180d"' in shock
            w, n = re.subn(r'\s+DamageDealtAtSelfPosition="true"', '', w)
            assert n == 1
            w, n = re.subn(r'<MetaImpactNugget\b.*?</MetaImpactNugget>', lambda _: shock, w, flags=re.S)
            assert n == 1
        return w.replace(f'id="{MELEE}"', f'id="CNV_KOni{lane.title()}Weapon"')


    def shooter(lane):
        unit, wid = f'CNV_KOni{lane.title()}', f'CNV_KOni{lane.title()}Weapon'
        man = self_.probe_man()
        x = man.xml.replace(f'id="{PROBE}"', f'id="{unit}"', 1).replace(f'EditorName="{PROBE}"', f'EditorName="{unit}"')
        assert x.count(f'Template="{self_.RETAIL}"') == 1
        x = x.replace(f'Template="{self_.RETAIL}"', f'Template="{wid}"')
        x = x.replace('</AssetDeclaration>', f'\t{weapon(lane)}\n</AssetDeclaration>', 1)
        u = Unit(unit, x, names=dict(unit=unit), params=dict(man.params),
                 what=f'维和探针的复制：武器换成鬼王近战（{lane}）')
        u.link = list(u.link) + [f'WeaponTemplate:{wid}']
        return u


    def name(lane, part):
        return f'UNIT - CNV KOni {lane} {part}'


    def units():
        return [self_.probe_man(), shooter('melee'), shooter('rush')]


    def mission():
        m = Mission(name='CampKOni', map=probe_range, units=units(), facts={})
        m.ext = True
        for lane, site in SITE.items():
            m.put(f'CNV_KOni{lane.title()}', site, 0, 0, side='p1', angle=1.5708, name=name(lane, 'gun'))
            for part, (dx, dy) in SPOTS[lane].items():
                m.put(PROBE, site, dx, dy, side='s1', angle=-1.5708, name=name(lane, part))
        return m


    def check(m):
        m.units = units()
        t = Test()
        start = [('MAP_REVEAL_ALL_PERM', m.player('p1'))]
        start += [('UNIT_CHANGE_OBJECT_STATUS', name(k, p), 'NO_ATTACK', 1) for k in SITE for p in ('gun', *SPOTS[k])]
        start += [('SET_MILLISECOND_TIMER', 'KOni Fire', float(self_.ORDER)),
                  ('SET_MILLISECOND_TIMER', 'KOni Stop', float(self_.ORDER + self_.STOP))]
        t.scripts.append(Script('Test - start', [], start))
        t.scripts.append(Script('Test - fire', [('TIMER_EXPIRED', 'KOni Fire')], [
            a for k in SITE for a in (('UNIT_CHANGE_OBJECT_STATUS', name(k, 'gun'), 'NO_ATTACK', 0),
                                      ('NAMED_ATTACK_NAMED', name(k, 'gun'), name(k, 'man')))]))
        t.scripts.append(Script('Test - stop', [('TIMER_EXPIRED', 'KOni Stop')],
                                [('UNIT_CHANGE_OBJECT_STATUS', name(k, 'gun'), 'NO_ATTACK', 1) for k in SITE]))
        for (k, p), stays in zip(COUNT, PREDICT):
            x, y = m.site(SITE[k])[:2]
            dx, dy = SPOTS[k][p]
            c, area = f'CNV_KOni_{k}_{p}', name(k, p + ' home')
            t.areas[area] = square(x + dx, y + dy, 3)
            t.counters.append((c, f'{k} {p}'))
            t.scripts += [Script(f'Test - away {k} {p}', [], [('SET_COUNTER', c, 0)], once=False),
                          Script(f'Test - home {k} {p}', [('NAMED_INSIDE_AREA', name(k, p), area)],
                                 [('SET_COUNTER', c, 1)], once=False)]
            t.expect.append((f'{k} {p}', self_.RUN - 2, '==', stays, self_.RUN))
        t.bench = [('bench_watch', dict(seconds=self_.RUN, every=.5, sheet=False, lines=len(t.counters)))]
        return t


    MISSION = {'engine_knock_oni': mission}
    CHECKS = {'engine_knock_oni': {'a': check}}
    return dict(MISSION=MISSION, CHECKS=CHECKS)


@cache
def engine_knock_probe():
    """Engine line D, round 23 (ADR 0027/0028): knock-back (MetaImpactNugget -> Physics) read by ra3ext's probe.

    The counters see only whether a man lives and how hurt he is; the trajectory of a knocked-back man is inside the
    engine. The men here are engine_suppress_probe's CNV_SuppProbeMan (a Peacekeeper copy carrying ra3ext's CNVProbe,
    read-only); since round 23 CNVProbe writes a line every frame its host's x / y / z moves, so
    ra3ext.log in the run folder holds each man's path frame by frame.

    Two lanes, one instant shot each at ORDER (V4 copies from engine_clip, rocket swapped for an instant 1.5 UNRESISTABLE
    DamageNugget plus a retail MetaImpactNugget): 'mild' = Weapon.xml's ShockWaveAmount 89 / Radius 50 / ZMult 1.5,
    'strong' = Amount 89 / Radius 250 / ZMult 8.5 (the retail one with ShockwaveDelaySeconds, here without the delay).
    Each lane: the target man 450 in front of the gun and a neighbour NEAR to his side (inside the radius) -- the target
    is hit at his own position (no horizontal direction), the neighbour off-centre (pushed away from the hit).
    Everyone is NO_ATTACK but the gun's one shot. The expectations are the health predictions (target 99 = 1.5 of 150,
    neighbour 100: the DamageNugget has Radius 0); the trajectories are read off ra3ext.log.
    Bench 11-10 PASS, but no man moved at all (x / y / z the same every frame): this is the Peacekeeper's reading, not
    yet a knock-back trajectory -- see the line's private handoff for what to try next.
    Round 24 adds a third lane, 'tank' (its own check, `cnv_check engine_knock_probe tank`, CampKPTank: four counter
    lines at most, so a check fires two lanes; the others stand by NO_ATTACK): the 'strong' shot at a Hammer copy carrying the same probe (CNV_KnockHammer,
    MaxHealth 550: 1.5 reads 99), a second Hammer 80 to its side -- does a vehicle move where the infantry did not?
    Bench 11-10 PASS, and neither tank moved either.
    Round 25, `retail` (CampKPRetail): 'yuri' = the instant gun with retail PsyonicBlast's MetaImpactNugget verbatim,
    'rocket' = the strong shock in the warhead of retail's V4 rocket. Bench 11-10 PASS (all four health readings as
    predicted); the yuri men stay put, the rocket's target flies (from frame 175, still airborne when the run ends at 266)
    and its neighbour hops ~20 away: MetaImpact pushes only from a detonation (a projectile's), not from an instant hit.
    Round 26, `land` (CampKPLand): the rocket lane alone, RUN = ORDER + 14 s. Bench 11-10 PASS (man 99, neighbour 100,
    not dead): the flung man lands at frame 300 at (2300, 3060), 690 back towards the gun, and lies still; no fall damage.
    This run's flight is higher than round 25's (vz 111 / frame against 65, horizontal 5.4 against 7.9), but both last
    ~127 frames and both are a clean parabola, z - ground = c n (N - n) for flight frame n of N.
    Round 27: not chance -- four `land` runs and two `retail` runs repeat their own check's trajectory frame for frame
    (retail's man lands at frame 301 at (2300, 2740)), and the neighbour's hop is the same in both checks, so the
    detonation point is the same too; what differs is the mission (retail also fires the yuri lane, 1 500 away, and its
    rocket man lifts a frame later).
    Round 28, `late` / `late1` (CampKPLate / CampKPLate1): `land` with the rocket fired ORDER + 1/15 s / + 0.03 s. Bench
    11-10 PASS both (99 / 100 / alive); both lift at 176, two frames after `land` (the script timer moves the shot in steps
    of two frames, so retail's 175 is out of its reach), and the two runs are the same frame for frame: a third flight,
    33 frames, apex 62 above the ground, landing at (2300, 3500). The neighbour's hop is the same as ever. Three hit frames,
    three flights; the same hit frame, the same flight: the hit frame decides (hypothesis 7), the flight time is not fixed.
    """
    import os
    import re

    import labpaths
    from maps import probe_range
    from modkit.parts import Mission, Obj, Script, Test, Unit
    from benches.weapon.firing.checks import engine_clip
    clip = engine_clip()["shared"]
    ORDER = clip.ORDER
    clip_v4 = clip.clip_v4
    from benches.weapon.target_effects.checks import engine_suppress_probe
    suppress_probe = engine_suppress_probe()["shared"]
    EVERY = suppress_probe.EVERY
    LINES = suppress_probe.LINES
    PROBE = suppress_probe.PROBE
    probe_man = suppress_probe.probe_man

    # amount, radius, z mult, neighbour offset; 'tank' (round 24) = 'strong' aimed at a vehicle (hypothesis: RA3 pushes
    # only vehicles), its neighbour a second tank
    # 'yuri' (round 25): the MetaImpactNugget of retail's JapanCommandoTech1PsyonicBlast copied as it is (the same 89 /
    # 250 / 8.5 plus ShockwaveDelaySeconds 1 s and an INFANTRY SpecialObjectFilter; retail flings infantry with it), on
    # the instant gun; 'rocket' (round 25): 'strong' fired the retail way, retail's V4 rocket projectile whose warhead
    # carries the 1.5 hit and the strong MetaImpactNugget
    LANES = {'mild': (89, 50, 1.5, 30), 'strong': (89, 250, 8.5, 60), 'tank': (89, 250, 8.5, 80),
             'yuri': (89, 250, 8.5, 60), 'rocket': (89, 250, 8.5, 60)}
    SITE = {'mild': 'base gun', 'strong': 'high gun', 'tank': 'order gun',   # probe_range sites
            'yuri': 'removed gun', 'rocket': 'switch gun'}
    TANK, PROBE_TANK = 'SovietAntiVehicleVehicleTech1', 'CNV_KnockHammer'    # the Hammer, MaxHealth 550
    TARGET = {k: PROBE for k in LANES}
    TARGET['tank'] = PROBE_TANK
    YURI = 'JapanCommandoTech1PsyonicBlast'
    STOP = {k: 4 / 15 for k in LANES}
    STOP['rocket'] = 2.0                # retail's 0.5 s pre-attack must pass before NO_ATTACK; reload 4.5 s: one rocket
    RUN = ORDER + 8.0
    # round 26, `land`: the rocket lane alone, run long enough for the flung man to come down (round 25: apex ~frame 238
    # at z 2278, gravity ~1.02 / frame^2 -> ground 212.5 ~frame 302, the run ended at 266) and stand up again
    # (Physics ShockStandingTime 1.5 s default); the yuri / shot / tank lanes keep RUN
    RUNS = {'land': ORDER + 14.0, 'late': ORDER + 14.0, 'late1': ORDER + 14.0}
    # round 28, `late`: `land` with the rocket fired one frame later (ORDER + 1/15; the stop timer moves with it). Round 27:
    # retail's rocket man lifts at 175 and flies lower (vz0 64.55) than land's (174, 111.16). If `late` flies retail's way,
    # the hit frame decides (hypothesis 7: the man's own state at that frame); if it flies land's way one frame later, what
    # else fires in the mission does (hypothesis 6: shared state such as the random sequence)
    FIRE = {'late': 1 / 15, 'late1': 0.03}
    # engine line A round 162, `stand` / `standlate` (CampKPStand / CampKPStandlate): `land`, and at ORDER + MOVE the flung
    # man is sent east (MOVE_STAND: off his landing spot, clear ground) and, on the same frame, the mild lane's man (not
    # shot at: the control) the same 400 east -- the control's first move frame is the order's frame plus the start
    # latency, so how long the flung man is held after landing reads off the probe log. Prediction from the data: the
    # Peacekeeper's Physics is all defaults, ShockStunnedTimeLow / High 1 s + ShockStandingTime 1.5 s (PhysicsBehavior.xsd):
    # held 15 + 22.5 frames after landing. Bench 11-11 `stand` PASS: the order came at frame 248 (the control moves at
    # 249; script frame = mission seconds x 15), the man still in the air (lift 174, last airborne frame 299, on the
    # ground at (2300, 3060) from 300), and he kept it: first step at 338 = landing + 38. `standair` (ORDER + 5, frame
    # 165) came before the rocket's hit at 174: the man walked off and the rocket missed -- replaced by `standlate`,
    # the order 10 frames after the landing (frame 310): the same 338 = a lock from the landing, not from the order.
    MOVE = {'stand': 10.5, 'standlate': 310 / 15 - ORDER}
    RUNS.update({k: ORDER + 20.0 for k in MOVE})
    MOVE_STAND, MOVE_CONTROL = 'Test Knock Stand Away', 'Test Knock Control Away'
    # engine line A round 165, `fire` (CampKPFire): Physics P4, can a knocked man shoot? `land`, and at ORDER + SHOOT
    # (frame 240, the man in the air: lift 174, down at 300) the flung man is ordered to attack a Hammer standing 100 east
    # of his landing spot (in his 150 range there, out of it at the start and most of the flight), and on the same frame
    # the mild lane's man (not shot at: the control) a Hammer 100 east of him -- the control's first hit is the order's
    # frame plus the Peacekeeper's own aim / fire delay. Everyone else stays NO_ATTACK; the Hammers too (no return fire).
    # Prediction from the data (Generals: a stunned body's AI does not run; INFERRED for RA3): no shot in the air nor lying,
    # the first hit at the end of the landing hold (338) plus the control's delay. Bench 11-11 PASS, and not so: this
    # man lands at (2300, 3180) at 300 (not land's 3060) and stays there; his Hammer first drops ~frame 300-316 (timed
    # by the rocket hit, frame 173), the control's within ~1 s of the order: he fires lying, before he stands (the hold
    # stops his feet only), on the order he got in the air. Whether he can fire in the air is not told (out of range).
    # round 167, `fireup` (CampKPFireup): P4b, can he fire IN the air? `fire` with his Hammer under the middle of his
    # flight -- (2300, 3450): his launch (2300, 3750) 300 off, his landing (2300, 3180) 270 off, both out of his 150 --
    # and the order at ORDER + 6 (frame 180, just after the lift at 174): over the Hammer (2-D within 150) about frames
    # 207..273, up to ~840 above it. Hit before 300 = he fires in the air (and the range is 2-D); after the hold (338) and
    # a walk = he does not fire there (the simulator's INFERRED rule; a 3-D range would look the same).
    # Bench 11-11 CampKPFireup_mcp_1111_174842 (predicted a hit, FAIL = the reading): the same flight (lift 173, landing
    # (2300, 3180) by the `build` line, apex a 377), the control hits from s11, and the target under the flight is never
    # hit to the end (s26): no shot in the air (nor, by the run's end, after he stands 270 off). In the air he does not
    # fire -- or the range is 3-D (840 up); at that height the two look the same. Expected now as read.
    SHOOT = {'fire': 10.0, 'fireup': 6.0}
    UNHIT = {'fireup': {'fire target'}}                           # Hammers left at 100 by the end
    RUNS.update({k: ORDER + 20.0 for k in SHOOT})
    SHOOT_AT = {'target': ('rocket', (2400.0, 3060.0)), 'control': ('mild', (100.0, 450.0))}   # landing + 100 / site offset
    AIR_AT = {'fireup': (2300.0, 3450.0)}                         # the target under the flight instead
    # bench 11-10: ORDER + 1/15 came out two frames late (lift 176 against land's 174); `late1` (+0.03 s) aimed at one
    # frame, retail's hit frame (lift 175), and came out two frames late as well
    HIT = '<DamageNugget Damage="1.5" DamageType="UNRESISTABLE" DeathType="NORMAL" Radius="0"/>'


    def yuri_shock():
        """Retail's PsyonicBlast MetaImpactNugget, verbatim."""
        with open(os.path.join(labpaths.SDK3, 'SageXML', 'GlobalData', 'Weapon.xml'), encoding='utf-8') as f:
            w = f.read()
        s = re.search(rf'<WeaponTemplate\s+id="{YURI}".*?</WeaponTemplate>', w, re.S).group(0)
        found = re.findall(r'<MetaImpactNugget.*?</MetaImpactNugget>', s, re.S)
        assert len(found) == 1 and 'ShockwaveDelaySeconds="1.0s"' in found[0] and 'Include="INFANTRY"' in found[0]
        return found[0]


    def rocket_gun(uid='CNV_KnockRocket', shock=None):
        """Retail's V4 with its retail rocket (no scatter), the rocket's warhead swapped for <uid>Warhead: the 1.5 hit
        and the strong MetaImpactNugget (or `shock` = (amount, radius, z mult)), retail warhead's collide / affects flags."""
        from benches.weapon.firing.checks import engine_missile
        home_v4 = engine_missile()["shared"].home_v4
        amount, radius, zmult = shock or LANES['rocket'][:3]
        u = home_v4(uid, adjust=10.0, scatter=False)
        old = 'WarheadTemplate="SovietAntiStructureVehicleV4RocketWarhead"'
        assert u.xml.count(old) == 1
        u.xml = u.xml.replace(old, f'WarheadTemplate="{uid}Warhead"')
        warhead = (f'\t<WeaponTemplate id="{uid}Warhead" ProjectileCollidesWith="ALLIES ENEMIES NEUTRAL STRUCTURES '
                   'WALLS" RadiusDamageAffects="ALLIES ENEMIES NEUTRALS SELF" Flags="ATTACK_NEEDS_LINE_OF_SIGHT '
                   'NOT_ATTRACTED_BY_MAGNETS" RequiredAntiMask="ANTI_WATER ANTI_GROUND ANTI_STRUCTURE">'
                   f'<Nuggets>{HIT}<MetaImpactNugget ShockWaveAmount="{amount}" ShockWaveRadius="{radius}" '
                   f'ShockWaveZMult="{zmult}"/></Nuggets></WeaponTemplate>\n')
        u.xml = u.xml.replace('</AssetDeclaration>', warhead + '</AssetDeclaration>', 1)
        u.link = list(u.link) + [f'WeaponTemplate:{uid}Warhead']
        u.what = f'击飞 V4（探针）：原版火箭弹体，弹头 1.5 伤害 + MetaImpactNugget 冲击 {amount} 半径 {radius} 竖直倍数 {zmult}'
        return u


    def probe_tank():
        with open(os.path.join(labpaths.SDK3, 'SageXML', 'Soviet', 'Units', TANK + '.xml'), encoding='utf-8') as f:
            x = f.read()
        assert x.count(f'id="{TANK}"') == 1 and x.count('<Behaviors>') == 1
        x = x.replace(f'id="{TANK}"', f'id="{PROBE_TANK}"', 1).replace(f'EditorName="{TANK}"', f'EditorName="{PROBE_TANK}"')
        x = x.replace('<Behaviors>', (
            f'<Behaviors>\n'
            f'\t\t\t<DeletionUpdate id="ModuleTag_CNVProbe" MinFrames="{EVERY}" MaxFrames="{LINES}"/>'
        ), 1)
        return Unit(PROBE_TANK, x, names=dict(unit=PROBE_TANK),
                    what='锤子坦克的复制（探针）：多一个 ra3ext 的 CNVProbe 模块，逐帧记位置（击飞车道的目标）',
                    params=dict(of=TANK, every=EVERY, lines=LINES))


    def units():
        return [gun(k) for k in LANES] + [probe_man(), probe_tank()]


    def name(lane, part):
        return f'UNIT - CNV Knock {lane} {part}'


    def gun(lane):
        if lane == 'rocket':
            return rocket_gun()
        amount, radius, zmult, _ = LANES[lane]
        uid = 'CNV_Knock' + lane.title()
        u = clip_v4('bare', hit=1.5, uid=uid, spec=(0, 1 / 15, 1.0, 1, 'PRE_FIRE', (), RUN, 'knock'))
        shock = yuri_shock() if lane == 'yuri' else (f'<MetaImpactNugget ShockWaveAmount="{amount}" '
                                                     f'ShockWaveRadius="{radius}" ShockWaveZMult="{zmult}"/>')
        u.xml, n = re.subn(r'<Nuggets>.*?</Nuggets>', lambda _: f'<Nuggets>{HIT}{shock}</Nuggets>', u.xml, flags=re.S)
        assert n == 1
        u.what = (f'击飞 V4（探针）：瞬发 1.5 伤害 + ' +
                  ('原版百合子念力爆的 MetaImpactNugget 原样（延迟 1 秒、只含步兵）' if lane == 'yuri' else
                   f'MetaImpactNugget 冲击 {amount} 半径 {radius} 竖直倍数 {zmult}'))
        return u


    def mission():
        m = Mission(name='CampKP', map=probe_range, units=units(), facts={})
        m.ext = True                  # + the check's name: CampKPShot (<= 15)
        for lane, site in SITE.items():
            m.put('CNV_Knock' + lane.title(), site, 0, 0, side='p1', angle=1.5708, name=name(lane, 'gun'))
            m.put(TARGET[lane], site, 0, 450, side='s1', role=lane, name=name(lane, 'man'))
            m.put(TARGET[lane], site, LANES[lane][3], 450, side='s1', name=name(lane, 'near'))
        return m


    CHECK_LANES = {'shot': ('mild', 'strong'), 'tank': ('tank',),    # four counter lines at most: two lanes a check
                   'retail': ('yuri', 'rocket'), 'land': ('rocket',), 'late': ('rocket',),
                   'late1': ('rocket',), 'stand': ('rocket',), 'standlate': ('rocket',), 'fire': ('rocket',),
                   'fireup': ('rocket',)}
    # `land` also counts whether the flung man died (a dead man's health counter keeps its last reading). Prediction from
    # the data: no fall damage -- PhysicsBehavior.xsd has no fall / splat damage field and the Peacekeeper's Physics is
    # all defaults -- so alive, 99.
    DEAD = {'land': ('rocket',), 'late': ('rocket',), 'late1': ('rocket',), 'stand': ('rocket',), 'standlate': ('rocket',)}


    def check(m, which):
        m.units = units()
        fired = CHECK_LANES[which]          # the other lanes stand there, every gun NO_ATTACK
        run = RUNS.get(which, RUN)
        late = FIRE.get(which, 0.0)
        t = Test()
        start = [('MAP_REVEAL_ALL_PERM', m.player('p1'))]
        start += [('UNIT_CHANGE_OBJECT_STATUS', name(k, p), 'NO_ATTACK', 1) for k in LANES for p in ('gun', 'man', 'near')]
        stops = sorted({STOP[k] for k in fired})
        start += [('SET_MILLISECOND_TIMER', 'Knock Fire', float(ORDER + late))]
        start += [('SET_MILLISECOND_TIMER', f'Knock Stop {i}', ORDER + late + s) for i, s in enumerate(stops)]
        start += [('SET_COUNTER', f'CNV_Knock_{k}_dead', 0) for k in DEAD.get(which, ())]
        t.scripts.append(Script('Test - start', [], start))
        fire = []
        for k in fired:
            fire += [('UNIT_CHANGE_OBJECT_STATUS', name(k, 'gun'), 'NO_ATTACK', 0),
                     ('NAMED_ATTACK_NAMED', name(k, 'gun'), name(k, 'man'))]
        t.scripts.append(Script('Test - fire', [('TIMER_EXPIRED', 'Knock Fire')], fire))
        if which in MOVE:
            t.waypoints[MOVE_STAND] = (2700.0, 3060.0)          # `land`'s landing spot (2300, 3060), 400 east
            t.waypoints[MOVE_CONTROL] = tuple(m.site(SITE['mild'], 400.0, 450.0))
            t.scripts[0].do.append(('SET_MILLISECOND_TIMER', 'Knock Move', float(ORDER + late + MOVE[which])))
            t.scripts.append(Script('Test - move', [('TIMER_EXPIRED', 'Knock Move')],
                                    [('MOVE_NAMED_UNIT_TO', name('rocket', 'man'), MOVE_STAND),
                                     ('MOVE_NAMED_UNIT_TO', name('mild', 'man'), MOVE_CONTROL)]))
        if which in SHOOT:
            shoot = []
            for part, (lane, at) in SHOOT_AT.items():
                if lane == 'rocket':
                    at = AIR_AT.get(which, at)
                x, y = at if lane == 'rocket' else m.site(SITE[lane], *at)
                t.objects.append(Obj(TANK, x, y, side='p1', name=name('fire', part), site=SITE[lane]))
                t.scripts[0].do.append(('UNIT_CHANGE_OBJECT_STATUS', name('fire', part), 'NO_ATTACK', 1))
                shoot += [('UNIT_CHANGE_OBJECT_STATUS', name(lane, 'man'), 'NO_ATTACK', 0),
                          ('NAMED_ATTACK_NAMED', name(lane, 'man'), name('fire', part))]
            t.scripts[0].do.append(('SET_MILLISECOND_TIMER', 'Knock Shoot', float(ORDER + late + SHOOT[which])))
            t.scripts.append(Script('Test - shoot', [('TIMER_EXPIRED', 'Knock Shoot')], shoot))
        for i, s in enumerate(stops):
            t.scripts.append(Script(f'Test - stop {i}', [('TIMER_EXPIRED', f'Knock Stop {i}')],
                                    [('UNIT_CHANGE_OBJECT_STATUS', name(k, 'gun'), 'NO_ATTACK', 1)
                                     for k in fired if STOP[k] == s]))
        expect = {}
        for k in fired:
            for p, hp in (('man', 99), ('near', 100)):
                c = f'CNV_Knock_{k}_{p}'
                t.counters.append((c, f'{k} {p}'))
                t.scripts.append(Script(f'Test - health {k} {p}', [],
                                        [('SET_UNIT_HEALTH_PERCENTAGE_TO_COUNTER', name(k, p), c)], once=False))
                expect[f'{k} {p}'] = hp
        for k in DEAD.get(which, ()):
            c = f'CNV_Knock_{k}_dead'
            t.counters.append((c, f'{k} dead'))
            t.scripts.append(Script(f'Test - dead {k}', [('NAMED_DESTROYED', name(k, 'man'))], [('SET_COUNTER', c, 1)]))
            expect[f'{k} dead'] = 0
        hit = set()
        for part in SHOOT_AT if which in SHOOT else ():     # each Hammer's health: hit by the end (when: the series)
            c = f'CNV_Knock_fire_{part}'
            t.counters.append((c, f'fire {part}'))
            t.scripts.append(Script(f'Test - health fire {part}', [],
                                    [('SET_UNIT_HEALTH_PERCENTAGE_TO_COUNTER', name('fire', part), c)], once=False))
            expect[f'fire {part}'] = 100
            if f'fire {part}' not in UNHIT.get(which, ()):
                hit.add(f'fire {part}')
        t.expect = [(label, run - 2, '<' if label in hit else '==', expect[label], run) for _, label in t.counters]
        t.bench = [('bench_watch', dict(seconds=run, every=.5, sheet=False, lines=len(t.counters)))]
        return t


    MISSION = {'engine_knock_probe': mission}
    CHECKS = {'engine_knock_probe': {k: (lambda m, k=k: check(m, k)) for k in CHECK_LANES}}
    return dict(MISSION=MISSION, CHECKS=CHECKS, shared=SimpleNamespace(
        MOVE=MOVE, ORDER=ORDER, PROBE=PROBE, PROBE_TANK=PROBE_TANK, RUNS=RUNS, SITE=SITE, TANK=TANK,
        TARGET=TARGET, check=check, mission=mission, name=name, probe_tank=probe_tank,
        rocket_gun=rocket_gun, yuri_shock=yuri_shock))


def engine_knock_psy():
    """A391: retail PsyonicBlast's MetaImpactNugget (1.0 s delay, Z 8.5, ShockWaveClearRadius false = the SDK default,
    SpecialObjectFilter Rule NONE Include INFANTRY + StatusBitFlagsExclude NO_COLLISIONS) on the V4 rocket.

    Each lane's rocket hits an enemy man; 40 east stands a second man, 40 west a Hammer copy with ShockwaveResistance 0
    (BaseVehicle's 90 is over the nugget's 89: a real Hammer never lifts, engine_knock_water). 'yuri' carries the nugget
    verbatim, 'rocket' the same with the SpecialObjectFilter removed. Counters: script frames each neighbour is still
    on its spot (a 3 box). Prediction (Rule NONE = none of the Include kinds): yuri's man stays, its tank flies ~1 s after
    the hit; the rocket lane's man and tank both fly. Bench 11-26 (A391): the other way -- yuri's man leaves at 190, its
    tank never moves; rocket's both at 191 / 190 (NONE + a list = the list). Readings: engine_knock_psy.readings.toml.
    """
    import re

    from modkit.model import square
    from modkit.parts import Script
    kind = engine_knock_kind()["shared"]
    probe = engine_knock_probe()["shared"]

    SOFT = 'CNV_KnockSoftTank'
    LANES = ('yuri', 'rocket')


    def soft_tank():
        u = probe.probe_tank()
        u.id = SOFT
        u.names = dict(unit=SOFT)
        u.xml = u.xml.replace(probe.PROBE_TANK, SOFT)
        head = re.search(r'<GameObject\b', u.xml)
        u.xml = u.xml[:head.end()] + ' ShockwaveResistance="0"' + u.xml[head.end():]
        u.what = '击飞探针：锤子坦克的复制，ShockwaveResistance 0（基类 90 高过念力爆的 89）'
        return u


    def mission():
        m = kind.mission()
        m.name = 'CampKPsy'
        for lane in LANES:
            man = next(o for o in m.objects if o.name == probe.name(lane, 'man'))
            near = next(o for o in m.objects if o.name == probe.name(lane, 'near'))
            near.template, near.side, near.x = probe.TARGET[lane], man.side, man.x + 40
            m.put(SOFT, probe.SITE[lane], -40, 450, side=man.side, name=probe.name(lane, 'tank'))
        return m


    def check(m):
        t = kind.check(m)
        payload = probe.yuri_shock()
        plain = re.sub(r'\s*<SpecialObjectFilter\b[^>]*/>', '', payload)
        assert plain != payload and 'SpecialObjectFilter' not in plain
        for lane, uid in (('yuri', 'CNV_KnockYuri'), ('rocket', 'CNV_KnockRocket')):
            gun = next(u for u in m.units if u.id == uid)
            gun.xml, n = re.subn(r'<MetaImpactNugget\b.*?</MetaImpactNugget>',
                                 lambda _, p=(payload if lane == 'yuri' else plain): p, gun.xml, flags=re.S)
            assert n == 1
        m.units.append(soft_tank())
        t.scripts[0].do += [('UNIT_CHANGE_OBJECT_STATUS', probe.name(lane, 'tank'), 'NO_ATTACK', 1) for lane in LANES]
        t.scripts = [s for s in t.scripts if not s.name.startswith(('Test - health', 'Test - dead'))]
        t.counters, t.expect = [], []
        for lane in LANES:
            for part in ('near', 'tank'):
                o = next(o for o in m.objects if o.name == probe.name(lane, part))
                c, area = f'CNV_Psy_{lane}_{part}', probe.name(lane, part + ' home')
                t.areas[area] = square(o.x, o.y, 3)
                t.counters.append((c, f'{lane} {part}'))
                t.scripts.append(Script(f'Test - home {lane} {part}', [('NAMED_INSIDE_AREA', o.name, area)],
                                        [('INCREMENT_COUNTER', 1, c)], once=False))
                t.expect.append((f'{lane} {part}', 18, '>=', 150, 20))
        t.bench = [('bench_watch', dict(seconds=20, every=.5, sheet=False, lines=4))]
        return t


    MISSION = {'engine_knock_psy': mission}
    CHECKS = {'engine_knock_psy': {'a': check}}
    return dict(MISSION=MISSION, CHECKS=CHECKS)


@cache
def engine_knock_relation():
    """C: Sickle landing payload; change only its ENEMIES filter to ALLIES.

    Both V4 lanes target enemy infantry with a friendly infantry neighbour 20 east.
    Prediction: retail pushes the enemy only; ALLIES pushes the neighbour only.
    This isolates relationship filtering with identical forbidden conditions and
    NO_COLLISIONS exclusion. No stunned-state or full retail landing coverage.
    Bench 11-13: health99/100/99/100; enemy-only versus friendly-only motion.
    Launcher relation replay is implemented; forbidden-state timing remains INFERRED.
    """
    import os
    import re

    import labpaths
    arc = engine_knock_arc()["shared"]
    probe = engine_knock_probe()["shared"]


    def retail_shock():
        with open(os.path.join(labpaths.SDK3, 'SageXML', 'GlobalData', 'Weapon.xml'), encoding='utf-8') as f:
            text = f.read()
        weapon = re.search(r'<WeaponTemplate\s+id="SovietAntiInfantryVehicleLandWeapon".*?</WeaponTemplate>',
                           text, re.S).group(0)
        shock, = re.findall(r'<MetaImpactNugget\b.*?</MetaImpactNugget>', weapon, re.S)
        assert 'Relationship="ENEMIES"' in shock
        return shock


    def mission():
        m = arc.mission()
        m.name = 'CampKRel'
        for lane in ('yuri', 'rocket'):
            near = next(o for o in m.objects if o.name == probe.name(lane, 'near'))
            near.side = 'p1'
        return m


    def check(m):
        t = arc.check(m)
        shock = retail_shock()
        for lane, uid in (('yuri', 'CNV_KnockYuri'), ('rocket', 'CNV_KnockRocket')):
            gun = probe.rocket_gun(uid)
            payload = shock if lane == 'yuri' else shock.replace('Relationship="ENEMIES"', 'Relationship="ALLIES"')
            gun.xml, n = re.subn(r'<MetaImpactNugget\b[^>]*/>', lambda _: payload, gun.xml)
            assert n == 1
            m.units = [gun if u.id == uid else u for u in m.units]
        return t


    MISSION = {'engine_knock_relation': mission}
    CHECKS = {'engine_knock_relation': {'a': check}}
    return dict(MISSION=MISSION, CHECKS=CHECKS, shared=SimpleNamespace(
        check=check, mission=mission, retail_shock=retail_shock))


@cache
def engine_knock_self():
    """Line A: the retail shotgun's own entry -- a Peacekeeper's instant shot, DamageDealtAtSelfPosition.

    engine_knock_arc b (CampKArcB_mcp_1124_225031): on a V4 detonation, Forbidden STUNNED_FLAILING alone still
    shocks every standing man (as the plain lane), Arc 5d alone shocks none -- the victim, his side neighbour and
    the man 20 behind him along the rocket's way in. So the arc does not point along the projectile's way in from
    the detonation. Retail's shotgun is instant with DamageDealtAtSelfPosition (its DamageNugget: Radius 155,
    DamageArc 5d, from the shooter). Here two lanes, each a probe Peacekeeper (retail shotgun) facing +y at the
    target 25 ahead: 'retail' with the weapon as it is, 'plain' a copy without ShockWaveArc only. Each lane: 'man'
    (0, 25), 'behind' (0, 38: in line, 38 from the shooter), 'side' (20, 25: 32 off, 39 deg out of line) and 'far'
    (0, 60: 35 from the man, 60 from the shooter). ra3ext's shockinfo logs each shock's centre.
    Prediction (self position for the shock too, the arc about the shooter's line): retail shocks man and behind,
    plain also side, far in neither; the man hit (< 100), the side man unhurt by the 5d damage arc (100).
    Bench 11-24 CampKSelfA_mcp_1124_225511 PASS, as predicted: every shock at frame 92 is centred on the shooter's
    feet ((x, 3300, 212.5); dir = the body's feet + 6.5 less the centre). retail: man v (0, 3.2261, 0.8388) lands
    (+0, 3340) N=6, behind v (0, 3.2856, 0.5620) lands 3340 N=3; side and far none. plain: the same two plus side
    v (2.0407, 2.5509, 0.6632) lands (2320, 3320) N=3; far none. Health man 74 / side 100 in both (behind 113 / far
    115.13 of 150 off the damage log: the 155 damage arc reaches them in line).
    b (A364): the same shot, counting instead whether man / side are still on their spot (a 3 box): CampKSelfB_mcp_1124_231636
    PASS, retail 0 / 1, plain 0 / 0 from s6.47.
    """
    import os
    import re

    import labpaths
    from maps import probe_range
    from modkit.parts import Mission, Script, Test, Unit
    from modkit.model import square
    from benches.weapon.firing.checks import engine_clip
    ORDER = engine_clip()["shared"].ORDER
    from benches.weapon.target_effects.checks import engine_suppress_probe
    suppress_probe = engine_suppress_probe()["shared"]
    PROBE = suppress_probe.PROBE
    probe_man = suppress_probe.probe_man

    RETAIL = 'AlliedAntiInfantryInfantryShotgun'
    PLAIN, PLAIN_WEAPON = 'CNV_KnockShot', 'CNV_KnockShotWeapon'
    SITE = {'retail': 'removed gun', 'plain': 'switch gun'}
    SPOTS = {'man': (0, 25), 'behind': (0, 38), 'side': (20, 25), 'far': (0, 60)}
    STOP = 1.0          # FiringDuration 0.5 s, ClipReloadTime 1 s: one shot
    RUN = ORDER + 6.0


    def name(lane, part):
        return f'UNIT - CNV KSelf {lane} {part}'


    def plain_shooter(unit=PLAIN, wid=PLAIN_WEAPON, delay=None):
        """The probe Peacekeeper with its shotgun copied without ShockWaveArc (and with ShockwaveDelaySeconds=delay)."""
        man = probe_man()
        with open(os.path.join(labpaths.SDK3, 'SageXML', 'GlobalData', 'Weapon.xml'), encoding='utf-8') as f:
            text = f.read()
        weapon = re.search(rf'<WeaponTemplate\s+id="{RETAIL}".*?</WeaponTemplate>', text, re.S).group(0)
        weapon, n = re.subn(r'\s+ShockWaveArc="5d"', f' ShockwaveDelaySeconds="{delay}"' if delay else '',
                            weapon.replace(f'id="{RETAIL}"', f'id="{wid}"'))
        assert n == 1
        if delay:       # Omega's spelling: no forbidden model condition either
            weapon, n = re.subn(r'\s+ForbiddenTargetModelCondition="STUNNED_FLAILING"', '', weapon)
            assert n == 1
        x = man.xml.replace(f'id="{PROBE}"', f'id="{unit}"', 1).replace(f'EditorName="{PROBE}"', f'EditorName="{unit}"')
        assert x.count(f'Template="{RETAIL}"') == 1
        x = x.replace(f'Template="{RETAIL}"', f'Template="{wid}"')
        x = x.replace('</AssetDeclaration>', f'\t{weapon}\n</AssetDeclaration>', 1)
        u = Unit(unit, x, names=dict(unit=unit), params=dict(man.params),
                 what='维和探针的复制：散弹只删 ShockWaveArc' + (f'、加延迟 {delay}' if delay else '（对照）'))
        u.link = list(u.link) + [f'WeaponTemplate:{wid}']
        return u


    def mission():
        m = Mission(name='CampKSelf', map=probe_range, units=[probe_man(), plain_shooter()], facts={})
        m.ext = True
        for lane, site in SITE.items():
            m.put(PROBE if lane == 'retail' else PLAIN, site, 0, 0, side='p1', angle=1.5708, name=name(lane, 'gun'))
            for part, (dx, dy) in SPOTS.items():
                m.put(PROBE, site, dx, dy, side='s1', angle=-1.5708, name=name(lane, part))
        return m


    def check(m, home=False):
        m.units = [probe_man(), plain_shooter()]
        t = Test()
        parts = ('gun',) + tuple(SPOTS)
        start = [('MAP_REVEAL_ALL_PERM', m.player('p1'))]
        start += [('UNIT_CHANGE_OBJECT_STATUS', name(k, p), 'NO_ATTACK', 1) for k in SITE for p in parts]
        start += [('SET_MILLISECOND_TIMER', 'KSelf Fire', float(ORDER)),
                  ('SET_MILLISECOND_TIMER', 'KSelf Stop', float(ORDER + STOP))]
        t.scripts.append(Script('Test - start', [], start))
        fire, stop = [], []
        for k in SITE:
            fire += [('UNIT_CHANGE_OBJECT_STATUS', name(k, 'gun'), 'NO_ATTACK', 0),
                     ('NAMED_ATTACK_NAMED', name(k, 'gun'), name(k, 'man'))]
            stop += [('UNIT_CHANGE_OBJECT_STATUS', name(k, 'gun'), 'NO_ATTACK', 1)]
        t.scripts.append(Script('Test - fire', [('TIMER_EXPIRED', 'KSelf Fire')], fire))
        t.scripts.append(Script('Test - stop', [('TIMER_EXPIRED', 'KSelf Stop')], stop))
        for k in SITE if not home else ():
            for p, op, hp in (('man', '<', 100), ('side', '==', 100)):
                c = f'CNV_KSelf_{k}_{p}'
                t.counters.append((c, f'{k} {p}'))
                t.scripts.append(Script(f'Test - health {k} {p}', [],
                                        [('SET_UNIT_HEALTH_PERCENTAGE_TO_COUNTER', name(k, p), c)], once=False))
                t.expect.append((f'{k} {p}', RUN - 2, op, hp, RUN))
        # b (A364): still on its spot (a 3 box) instead of health -- a lands man 15 on, plain's side 5 back (the 20 grid)
        for k, site in SITE.items() if home else ():
            x, y = m.site(site)[:2]
            for p, moved in (('man', True), ('side', k == 'plain')):
                c, area = f'CNV_KSelf_{k}_{p}_home', name(k, p + ' home')
                t.areas[area] = square(x + SPOTS[p][0], y + SPOTS[p][1], 3)
                t.counters.append((c, f'{k} {p} home'))
                t.scripts += [Script(f'Test - away {k} {p}', [], [('SET_COUNTER', c, 0)], once=False),
                              Script(f'Test - home {k} {p}', [('NAMED_INSIDE_AREA', name(k, p), area)],
                                     [('SET_COUNTER', c, 1)], once=False)]
                t.expect.append((f'{k} {p} home', RUN - 2, '==', int(not moved), RUN))
        t.bench = [('bench_watch', dict(seconds=RUN, every=.5, sheet=False, lines=len(t.counters)))]
        return t


    DELAYED = 'CNV_KnockShotD'
    DLANES = {'stay': 'removed gun', 'moved': 'switch gun'}


    def delayed_mission():
        """engine_knock_selfd (A381, Omega's spelling: DamageDealtAtSelfPosition + ShockwaveDelaySeconds, no Arc): both lanes
        a shooter whose shotgun has ShockWaveArc swapped for a 1.2 s delay; 'moved''s shooter is teleported 150 back the
        frame after its hit, 'stay''s stands. Counters a lane: hit (full-health script frames of the man, +1000 at the
        loss) and home (the side man's frames still on his spot). Prediction (the shock queued at the shooter's feet at
        the shot, as a delayed rocket's at its collision): both lanes home - (hit - 1000) == D + 1 = 19; if the centre
        followed the shooter at expiry, 'moved''s side man would never leave (home = the run)."""
        m = Mission(name='CampKSelfD', map=probe_range, units=[plain_shooter(DELAYED, DELAYED + 'Weapon', '1.2s')],
                    facts={})
        m.ext = True
        for lane, site in DLANES.items():
            m.put(DELAYED, site, 0, 0, side='p1', angle=1.5708, name=name(lane, 'gun'))
            for part, (dx, dy) in SPOTS.items():
                m.put(DELAYED, site, dx, dy, side='s1', angle=-1.5708, name=name(lane, part))
        return m


    def delayed_check(m):
        m.units = [plain_shooter(DELAYED, DELAYED + 'Weapon', '1.2s')]
        t = Test()
        start = [('MAP_REVEAL_ALL_PERM', m.player('p1'))]
        start += [('UNIT_CHANGE_OBJECT_STATUS', name(k, p), 'NO_ATTACK', 1) for k in DLANES for p in ('gun',) + tuple(SPOTS)]
        t.scripts.append(Script('Test - start', [], start + [('SET_MILLISECOND_TIMER', 'KSelf Fire', float(ORDER))]))
        t.scripts.append(Script('Test - fire', [('TIMER_EXPIRED', 'KSelf Fire')], [
            a for k in DLANES for a in (('UNIT_CHANGE_OBJECT_STATUS', name(k, 'gun'), 'NO_ATTACK', 0),
                                        ('NAMED_ATTACK_NAMED', name(k, 'gun'), name(k, 'man')))]))
        for k, site in DLANES.items():
            x, y = m.site(site)[:2]
            c, area = f'CNV_KSelfD_{k}', name(k, 'side home')
            t.areas[area] = square(x + SPOTS['side'][0], y + SPOTS['side'][1], 3)
            t.counters += [(c, f'{k} hit'), (c + 'Home', f'{k} home')]
            after = [('UNIT_CHANGE_OBJECT_STATUS', name(k, 'gun'), 'NO_ATTACK', 1)]    # one shot, no walking back
            if k == 'moved':
                t.waypoints['Test KSelfD Back'] = (x, y - 150.0)
                after.append(('UNIT_TELEPORT_TO_WAYPOINT', name(k, 'gun'), 'Test KSelfD Back'))
            t.scripts += [Script(f'Test - frames {k}', [('UNIT_HEALTH', name(k, 'man'), 2, 100)],
                                 [('INCREMENT_COUNTER', 1, c)], once=False),
                          Script(f'Test - lost {k}', [('UNIT_HEALTH', name(k, 'man'), 0, 100)],
                                 [('INCREMENT_COUNTER', 1000, c)] + after),
                          Script(f'Test - home {k}', [('NAMED_INSIDE_AREA', name(k, 'side'), area)],
                                 [('INCREMENT_COUNTER', 1, c + 'Home')], once=False)]
            t.expect += [(f'{k} hit', RUN - 2, 'ever>=', 1000, RUN), (f'{k} home', RUN - 2, '>=', 50, RUN)]
        t.bench = [('bench_watch', dict(seconds=RUN, every=.5, sheet=False, lines=len(t.counters)))]
        return t


    MISSION = {'engine_knock_self': mission, 'engine_knock_selfd': delayed_mission}
    CHECKS = {'engine_knock_self': {'a': check, 'b': lambda m: check(m, home=True)},
              'engine_knock_selfd': {'a': delayed_check}}
    return dict(MISSION=MISSION, CHECKS=CHECKS, shared=SimpleNamespace(
        ORDER=ORDER, RETAIL=RETAIL, RUN=RUN, STOP=STOP, probe_man=probe_man))


@cache
def engine_knock_sickle():
    """Real Sickle leap: retail ground-hit weapon versus only MetaImpact removed.

    Two identical lanes jump 250 north, with enemy infantry 40 east and friendly
    infantry 40 west of the landing waypoint. No KindOf or locomotion edits.
    Prediction: both land and damage enemies equally; only a shocks enemy infantry.
    Friendly infantry must not receive shock. Landing dispatch/time are measured,
    not supplied by a V4. Native stunned-state lifecycle remains outside this slice.
    c/d repeat NO_ATTACK from 7.4 s to isolate landing health from the machine gun;
    the two retail DamageNuggets, armour and KindOf remain identical to a/b.
    """
    import os
    import re

    import labpaths
    from maps import probe_range
    from modkit.model import Mission, Script, Test, Unit, square
    from benches.weapon.target_effects.checks import engine_suppress_probe
    suppress_probe = engine_suppress_probe()["shared"]
    probe_man = suppress_probe.probe_man
    PROBE = suppress_probe.PROBE
    EVERY = suppress_probe.EVERY
    LINES = suppress_probe.LINES

    STOCK = 'SovietAntiInfantryVehicle'
    LAND = STOCK + 'LandWeapon'
    UID = 'CNV_SickleLanding'
    WEAPON = UID + 'Weapon'
    LANES = ('removed', 'switch')


    def retail_weapon():
        with open(os.path.join(labpaths.SDK3, 'SageXML', 'GlobalData', 'Weapon.xml'), encoding='utf-8') as f:
            return re.search(r'<WeaponTemplate\s+id="' + LAND + r'".*?</WeaponTemplate>', f.read(), re.S).group(0)


    def sickle(without_meta=False):
        with open(os.path.join(labpaths.SDK3, 'SageXML', 'Soviet', 'Units', STOCK + '.xml'), encoding='utf-8') as f:
            xml = f.read()
        xml = xml.replace('id="' + STOCK + '"', 'id="' + UID + '"', 1)
        xml = xml.replace('GroundHitWeapon="' + LAND + '"', 'GroundHitWeapon="' + WEAPON + '"')
        xml = xml.replace('<Behaviors>', '<Behaviors><DeletionUpdate id="ModuleTag_CNVProbe" '
                          f'MinFrames="{EVERY}" MaxFrames="{LINES}"/>', 1)
        weapon = retail_weapon().replace('id="' + LAND + '"', 'id="' + WEAPON + '"', 1)
        if without_meta:
            weapon, n = re.subn(r'<MetaImpactNugget\b.*?</MetaImpactNugget>', '', weapon, flags=re.S)
            assert n == 1
        xml = xml.replace('</AssetDeclaration>', weapon + '</AssetDeclaration>')
        return Unit(UID, xml, names=dict(unit=UID), link=['WeaponTemplate:' + WEAPON],
                    what='原版镰刀跳跃落地对照，仅可删除落地武器 MetaImpact', params=dict(of=STOCK))


    def name(lane, part):
        return 'Sickle ' + lane + ' ' + part


    def mission():
        m = Mission(name='CampKSickle', map=probe_range, units=[sickle(), probe_man()], facts={})
        m.ext = True
        for lane in LANES:
            site = lane + ' gun'
            m.put(UID, site, side='p1', angle=1.5708, name=name(lane, 'gun'))
            m.put(PROBE, site, 40, 250, side='s1', name=name(lane, 'enemy'))
            m.put(PROBE, site, -40, 250, side='p1', name=name(lane, 'friend'))
            m.waypoint(lane, name(lane, 'land'), site, 0, 250)
        return m


    def check(m, without_meta=False, hold_fire=False):
        m.units = [sickle(without_meta), probe_man()]
        t = Test()
        start = [('MAP_REVEAL_ALL_PERM', m.player('p1')),
                 ('SET_MILLISECOND_TIMER', 'Sickle jump', 6.)]
        if hold_fire:
            # Before the observed f114 landing, and every script pass afterwards.
            # Leap can clear the initial NO_ATTACK; do not alter its retail weapon.
            start.append(('SET_MILLISECOND_TIMER', 'Sickle cease fire', 7.4))
        for lane in LANES:
            start += [('UNIT_CHANGE_OBJECT_STATUS', name(lane, part), 'NO_ATTACK', 1)
                      for part in ('gun', 'enemy', 'friend')]
            x, y = m.site(lane + ' gun')[:2]
            area = name(lane, 'area')
            t.areas[area] = square(x, y + 250, 20)
            hp, land = 'CNV_Sickle_' + lane + '_hp', 'CNV_Sickle_' + lane + '_land'
            t.counters += [(hp, lane + ' hp'), (land, lane + ' land')]
            t.scripts += [Script(name(lane, 'hp'), [], [
                ('SET_UNIT_HEALTH_PERCENTAGE_TO_COUNTER', name(lane, 'enemy'), hp)], once=False),
                Script(name(lane, 'reset'), [], [('SET_COUNTER', land, 0)], once=False),
                Script(name(lane, 'count'), [('NAMED_INSIDE_AREA', name(lane, 'gun'), area)],
                       [('SET_COUNTER', land, 1)], once=False)]
            t.expect += [(lane + ' land', 10, '==', 1, 16)]
            if hold_fire:
                t.expect += [(lane + ' hp', 10, '==', 100, 16)]
        t.scripts.insert(0, Script('Test - start', [], start))
        t.scripts.append(Script('Test - leap', [('TIMER_EXPIRED', 'Sickle jump')], [
            ('NAMED_USE_COMMANDBUTTON_ABILITY_AT_WAYPOINT', name(lane, 'gun'),
             'Command_ActivateLeapSpecialPower', m.mark(lane)) for lane in LANES]))
        if hold_fire:
            t.scripts.append(Script('Test - hold fire', [('TIMER_EXPIRED', 'Sickle cease fire')], [
                ('UNIT_CHANGE_OBJECT_STATUS', name(lane, 'gun'), 'NO_ATTACK', 1)
                for lane in LANES], once=False))
        t.bench = [('bench_watch', dict(seconds=16., every=.5, sheet=False, lines=4))]
        return t


    MISSION = {'engine_knock_sickle': mission}
    CHECKS = {'engine_knock_sickle': {
        'a': check, 'b': lambda m: check(m, True),
        'c': lambda m: check(m, hold_fire=True),
        'd': lambda m: check(m, True, hold_fire=True)}}
    return dict(MISSION=MISSION, CHECKS=CHECKS, shared=SimpleNamespace(
        LANES=LANES, PROBE=PROBE, UID=UID, WEAPON=WEAPON, name=name))


def engine_knock_statusgate():
    """Isolate the Sickle XML exclusion from an independent collision-status gate.

    a retains retail XML; b removes only StatusBitFlagsExclude. Both have enemy
    infantry neighbours 20 east, yuri NO_COLLISIONS=1 and rocket=0.
    Prediction: a rejects yuri; b admits both if XML is the only gate, otherwise
    still rejects yuri. Native status creation/cleanup is outside this slice.
    """
    nocoll = engine_knock_nocoll()["shared"]


    def mission():
        m = nocoll.mission()
        m.name = 'CampKSG'
        return m


    def check(m, without_exclusion=False):
        t = nocoll.check(m)
        if without_exclusion:
            for unit in m.units:
                if unit.id in ('CNV_KnockYuri', 'CNV_KnockRocket'):
                    old = 'StatusBitFlagsExclude="NO_COLLISIONS"'
                    assert unit.xml.count(old) == 1
                    unit.xml = unit.xml.replace(old, '')
        return t


    MISSION = {'engine_knock_statusgate': mission}
    CHECKS = {'engine_knock_statusgate': {
        'a': check, 'b': lambda m: check(m, without_exclusion=True)}}
    return dict(MISSION=MISSION, CHECKS=CHECKS)


@cache
def engine_knock_water():
    """Engine line A round 163 (Physics P3, work/re/a/a_physics_plan.md): does a body knocked back into water die?

    Generals' PhysicsBehavior kills a stunned (knocked-back) unit that comes to rest where it cannot be -- water for a
    land unit, a cliff, off the map (PhysicsUpdate.cpp testStunnedUnitForDestruction). RA3's PhysicsBehavior.xsd keeps
    the knock-back curve and the stun times; whether the rule is still there is what this reads.

    On maps/probe_air's sea lane (y 3300: ground 340 ours, the water at 320, a trench x 2100..2500 with a floor at 250)
    one rocket a lane (engine_knock_probe's retail V4 rocket, its warhead the 1.5 hit and a MetaImpactNugget of
    ShockWaveAmount 200 -- retail's top -- radius 250, z mult 8.5) hits a target standing on the bank, its two
    neighbours on either side of it: the one on the trench's side is pushed over the water, the other the same distance
    onto dry ground (the control). Every unit is NO_ATTACK but the gun's one shot; the DamageNugget has Radius 0, so the
    neighbours take no damage.

      man   Peacekeeper probes (engine_suppress_probe's CNV_SuppProbeMan), target at x 2000, neighbours 60 east / west
      tank  Hammer probes (engine_knock_probe's CNV_KnockHammer), target at x 2600 (the far bank), neighbours 80 west / east

    Prediction from the data (engine.objects.knock.meta_impact_velocity / _ground_launch on level ground): the man's wet neighbour
    flies 17 frames and lands at x 2220 (trench floor, 70 under water), the dry one at x 1780; the Hammer's at 2380 /
    2820. Generals' rule: the wet one dies, the dry one lives (no fall damage: engine_knock_probe land).
    The two lanes are 600 apart (the shock's radius is 250), one check each (four counter lines at most).

    Bench 11-11 (ra3ext.log `build ... land=` lines; work/logs/a163_water_*.log):
      man  CampKWMan_mcp_1111_151010: NOBODY dies. The wet man's own landing (2060 + 10.11 x 17 = 2232, in the trench) is
           moved by the engine to (2080, 3280) on his own bank (z 212.5, flat), N 5 points -- he never reaches the water;
           the dry one lands at (1760, 3280) as predicted. The target (direct hit, vertical) is flung to (2000, -1660),
           far off the map, and lives (health 99 to the end): no off-map kill.
      tank CampKWTank_mcp_1111_151445: PASS as written. The wet Hammer's own landing (2404, 3325) is moved to
           (2490, 3330, 203.1) -- the far bank's slope (rising 156 -> 212 over 2440..2500), 10-unit steps, not the
           20 grid -- and it is gone the frame it lands (178); the target, flung to (2490, 3530, 203.1), likewise (192).
           The dry one at (2830, 3330, 212.5) lives.
      So: RA3 keeps a knocked body out of water by moving the landing point (the end cell is tested
      for the body's locomotor; when it fails another cell is searched for -- work/re/asm/a163_*.txt, A handoff); what lands on
      the slope dies (Generals' cliff rule, INFERRED). far tells the two searches apart (along the line / nearest cell).
      far  CampKWFar_mcp_1111_151821: PASS. The wet man's own landing (2400, in the trench, 100 short of the far bank)
           is moved to (2500, 3280, 212.5) -- the FAR bank's flat top, the nearest standable cell, not back along the
           line -- and he lives. (The dry one lands at 1560, not the 1580 predicted: n 26-27, not 25 -- unexplained.)
      ramp CampKWRamp_mcp_1111_172522 (round 166, PASS as written): the tank lane on probe_air's dry table (y 800,
           amount 130). The wet Hammer lands where predicted, its own landing not moved: (2470, 810, 240.6) on the
           ramp's slope (the trench bank's 15 a cell, 65 ours above the water), and LIVES to the end (frame 375); the
           dry one (2730, 810) and the direct hit (2650, 890) on the table live too. So the slope does not kill: the
           tank lane's Hammer died for the water's nearness (its slope cell 5 over the water, the 20 cell round its
           +10 point reaching under it, INFERRED), not Generals' cliff rule.
      edge CampKWEdge_mcp_1111_174551 (round 167, PASS as written): the tank lane 40 east, amount 130. The wet Hammer's
           engine landing (`build` line) is (2510, 3310, 212.5) -- the far bank's flat top, right at the slope's edge,
           its cell [2510, 2520) 20 over the water, the 5-over slope cell 2490 within 20 of its +10 point -- and it LIVES
           to the end. So it is the landing cell itself that kills (2490: 5 over the water, dead; 2510: 20 over, alive;
           ramp 2470: 65 over, alive), not a footprint round it: the threshold lies between 5 and 20 (the men's
           stand test's 10, INFERRED). The landings are on the 20 grid +10 in both x and y (2510, 3310 / 2770, 3310 /
           the direct hit 2690, 3390). The first try (amount 60, the lane unshifted, CampKWEdge_mcp_1111_174217)
           launched nobody, not even the direct hit (v 34 up by the formula): below some shock amount no knock at all.
    """
    from maps import probe_air
    from modkit.parts import Mission, Obj, Script, Test
    from benches.weapon.firing.checks import engine_clip
    ORDER = engine_clip()["shared"].ORDER
    knock_probe = engine_knock_probe()["shared"]
    PROBE_TANK = knock_probe.PROBE_TANK
    TANK = knock_probe.TANK
    probe_tank = knock_probe.probe_tank
    rocket_gun = knock_probe.rocket_gun
    from benches.weapon.target_effects.checks import engine_suppress_probe
    suppress_probe = engine_suppress_probe()["shared"]
    PROBE = suppress_probe.PROBE
    probe_man = suppress_probe.probe_man

    GUN = 'CNV_KnockShore'
    SHOCK = (200, 250, 8.5)                                       # amount, radius, z mult
    # check -> (its lane, the gun's shock). far = the man lane pushed harder: the wet one's own landing at x 2400 in the
    # trench, 100 short of the far bank (amount 285: v 14.35/frame, n 25, 2060 + 359 = 2419 -> 2400) -- does the engine
    # put him back on his own bank (along the line) or on the nearer far bank (nearest standable cell)?
    # ramp = the tank lane's layout on probe_air's dry table (y 800), pushed softer (amount 130: the wet Hammer's own
    # landing 2520 - 5.4 x 9 = 2471 -> the 20 grid's +10 point 2470, on the ramp's slope, z 385 ours, 65 above the
    # water) -- the trench's slope without the water: dies = the slope kills (Generals' cliff rule), lives = the water's
    # nearness killed the tank lane's one
    # edge = the tank lane 40 east (SHIFT: target 2640, the wet Hammer 2560) pushed as ramp (amount 130: ramp's wet one
    # moved 49, so 2560 - 49 = 2511 -> the +10 point 2510): the far bank's flat top, its cell [2510, 2520) 20 over the
    # water, the slope cell 2490 (5 over) 10..20 away -- lives = only the landing cell's own nearness to the water kills,
    # dies = the body's footprint round it does. (Round 167's first try, amount 60 unshifted, launched nobody, not even
    # the direct hit: CampKWEdge_mcp_1111_174217, no `build` line, all three at their spots to frame 345.)
    CHECK_LANES = {'man': ('man', SHOCK), 'tank': ('tank', SHOCK), 'far': ('man', (285, 250, 8.5)),
                   'ramp': ('ramp', (130, 250, 8.5)), 'edge': ('tank', (130, 250, 8.5))}
    # gate<A> = edge's layout pushed with amount A round the Hammer's ShockwaveResistance 90 (BaseVehicle; round 167's 60
    # launched nobody, 130 all three): does the raw amount gate the knock (A > 90: all three fly, the dry one too though
    # its falloff leaves 0.63 A; A < 90: no `shock` line at all), or the amount after falloff? Bench 11-11 (all PASS,
    # read in ra3ext.log): 91 CampKWGate91_mcp_1111_205100 and 90 CampKWGate90_mcp_1111_205701 all three fly, landing
    # 2750 / 2530 / 2670,3350, N 9 / 8 / 11; 89 CampKWGate89_mcp_1111_205321 no `shock` line. The raw amount, >= 90 flies.
    GATES = (89, 90, 91)
    CHECK_LANES.update({f'gate{a}': ('tank', (a, 250, 8.5)) for a in GATES})
    SHIFT = {'edge': 40.0, **{f'gate{a}': 40.0 for a in GATES}}   # the lane's units moved east for that check
    # what dies (bench 11-11): man lane nobody (the wet one lands on his own bank), tank lane the wet one
    DEAD = {'man': 0, 'tank': 1, 'far': 0, 'ramp': 0, 'edge': 0, **{f'gate{a}': 0 for a in GATES}}
    # farfire (Physics P4b): can a knocked man fire IN the air? far's push; the dry man's low flat flight (1940 -> 1560,
    # 27 points, frames 173..199, ~22 over the flat bank) passes a retail Hammer (TANK, p1, NO_ATTACK) at (1730, 3350),
    # 60 off his line: within his 150 (2-D, and 3-D at that height alike) over x 1593..1867, ~frames 177..196; his
    # launch and landing both ~185+ off. He is ordered at ORDER + SHOOT (frame ~176, just after the lift): a hit by s14
    # (his landing ~s13.3, out of range there) = he fires in the air; none until after his hold and a walk (~s17) = he
    # does not (the simulator's INFERRED rule) -- 22 up, the 3-D range cannot be what stops him.
    # Bench 11-11 CampKWFarfire_mcp_1111_212052 (ra3ext.log probe lines): shock at 175, N 25, he passes the Hammer at
    # 20-22 up from frame ~182 to 196 within its 150 (2-D gap) -- the Hammer stays 100 to s15: NO fire in the air. He
    # lies at (1560, 3280) (gap 152, out of reach) to frame 248, first step 249 = landing 199 + 50 (move orders: + 38,
    # engine_knock_probe stand), walks 5 frames to (1575.8, 3274.7), gap 140.2 -- 10 inside his 150 -- and fires from
    # there (first damage s16). farwalk tells the 12 extra frames apart: the same flight, the Hammer straight ahead of
    # him, west of his landing and out of reach (gap ~169 at (1360, 3280)): first step at 237 = his turn to face the
    # Hammer (here ~158 degrees, stand's 90), at 249 = the attack order's own wait. Bench 11-11
    # CampKWFarwalk_mcp_1111_212626 PASS: still 249 (engine.objects.knock.KNOCK_ATTACK_WAIT); he walks 11 frames west and stops at
    # (1524.0, 3272.8), centre 164.2 off, gap 132.8 (farfire's 140.2: where the approach ends is unexplained).
    CHECK_LANES['farfire'] = CHECK_LANES['farwalk'] = ('man', (285, 250, 8.5))
    DEAD['farfire'] = DEAD['farwalk'] = 0
    FIRE_AT = {'farfire': ('dry', (1730.0, 3350.0)),              # the shooter, the Hammer he is ordered on
               'farwalk': ('dry', (1360.0, 3280.0))}
    SHOOT = 5.7                                                   # after ORDER: frame ~176 (the lift is 173)
    AIR_BY = 14.0                                                 # his landing ~13.3 s: hit before = in the air
    # climb (Physics, the curve up to higher ground): ramp's layout moved 560 east, so the wet Hammer stands on the flat
    # east of the table's east ramp (3000..3060) and the burst pushes it west, up onto the table. From the data (burst
    # ~10.7 west of the target, as ramp / edge) its level-ground landing is ~2920, the +10 grid 2930 on the table top
    # (268.75, 56 over its launch); man and dry land on the flat east. Bench 11-11 CampKWClimb_mcp_1111_214128 PASS (all
    # live): the wet one's `build` land=(2930, 850, 268.75) a 9.49, N 18, its own landing not moved; the curve climbs
    # over the ramp (no dip into it) to an apex 275.00 at frame 185 and comes down onto the top at 190 -- both controls
    # at the landing + 1.3 a (281.09, the probe points fitted to 0.005; engine.objects.knock.meta_impact_trajectory). The direct hit
    # lands (3290, 1030) N 21, the dry one (3350, 830) N 14.
    CHECK_LANES['climb'] = ('ramp', SHOCK)
    SHIFT['climb'] = 560.0
    DEAD['climb'] = 0
    # lane: (target template, its site, target's x on site..E, the wet neighbour's x offset)
    LANES = {'man': (PROBE, 'air sea S', 300.0, 60.0), 'tank': (PROBE_TANK, 'air sea S', 900.0, -80.0),
             'ramp': (PROBE_TANK, 'air ramp S', 900.0, -80.0)}     # sea S (1700, 3300), ramp S (1700, 800)
    RANGE = 450.0                                                 # the gun south of its target
    STOP = 2.0                                                    # retail's 0.5 s pre-attack, reload 4.5 s: one rocket
    RUN = ORDER + 14.0
    PARTS = ('man', 'wet', 'dry')


    def name(lane, part):
        return f'UNIT - CNV Shore {lane} {part}'


    def units(shock=SHOCK):
        return [rocket_gun(GUN, shock), probe_man(), probe_tank()]


    def mission():
        m = Mission(name='CampKW', map=probe_air, units=units(), facts={})
        m.ext = True                  # + the check's name: CampKWMan (<= 15)
        for lane, (target, site, x, wet) in LANES.items():
            m.put(GUN, site, x, -RANGE, side='p1', angle=1.5708, name=name(lane, 'gun'))
            m.put(target, site, x, 0.0, side='s1', role=lane, name=name(lane, 'man'))
            m.put(target, site, x + wet, 0.0, side='s1', name=name(lane, 'wet'))
            m.put(target, site, x - wet, 0.0, side='s1', name=name(lane, 'dry'))
        return m


    def check(m, which):
        lane, shock = CHECK_LANES[which]
        m.units = units(shock)
        moved = {name(lane, p) for p in ('gun',) + PARTS}
        for o in m.objects:
            if o.name in moved:
                o.x += SHIFT.get(which, 0.0)
        t = Test()
        start = [('MAP_REVEAL_ALL_PERM', m.player('p1'))]
        start += [('UNIT_CHANGE_OBJECT_STATUS', name(k, p), 'NO_ATTACK', 1) for k in LANES for p in ('gun',) + PARTS]
        start += [('SET_MILLISECOND_TIMER', 'Shore Fire', float(ORDER)),
                  ('SET_MILLISECOND_TIMER', 'Shore Stop', ORDER + STOP)]
        start += [('SET_COUNTER', f'CNV_Shore_{p}_dead', 0) for p in ('wet', 'dry')]
        t.scripts.append(Script('Test - start', [], start))
        t.scripts.append(Script('Test - fire', [('TIMER_EXPIRED', 'Shore Fire')],
                                [('UNIT_CHANGE_OBJECT_STATUS', name(lane, 'gun'), 'NO_ATTACK', 0),
                                 ('NAMED_ATTACK_NAMED', name(lane, 'gun'), name(lane, 'man'))]))
        t.scripts.append(Script('Test - stop', [('TIMER_EXPIRED', 'Shore Stop')],
                                [('UNIT_CHANGE_OBJECT_STATUS', name(lane, 'gun'), 'NO_ATTACK', 1)]))
        expect, run, healths = {}, RUN, (('man', 99), ('dry', 100))
        if which in FIRE_AT:            # four counter lines at most: the shooter's health and death give way
            shooter, (x, y) = FIRE_AT[which]
            run, healths = ORDER + 18.0, (('man', 99),)
            m.objects.append(Obj(TANK, x, y, side='p1', name=name(lane, 'target'), site=LANES[lane][1]))
            t.scripts[0].do += [('UNIT_CHANGE_OBJECT_STATUS', name(lane, 'target'), 'NO_ATTACK', 1),
                                ('SET_MILLISECOND_TIMER', 'Shore Shoot', ORDER + SHOOT)]
            t.scripts.append(Script('Test - shoot', [('TIMER_EXPIRED', 'Shore Shoot')],
                                    [('UNIT_CHANGE_OBJECT_STATUS', name(lane, shooter), 'NO_ATTACK', 0),
                                     ('NAMED_ATTACK_NAMED', name(lane, shooter), name(lane, 'target'))]))
        for p, hp in healths:
            c = f'CNV_Shore_{p}'
            t.counters.append((c, f'{p} health'))
            t.scripts.append(Script(f'Test - health {p}', [],
                                    [('SET_UNIT_HEALTH_PERCENTAGE_TO_COUNTER', name(lane, p), c)], once=False))
            expect[f'{p} health'] = hp
        for p, dead in (('wet', DEAD[which]),) + ((('dry', 0),) if which not in FIRE_AT else ()):
            c = f'CNV_Shore_{p}_dead'
            t.counters.append((c, f'{p} dead'))
            t.scripts.append(Script(f'Test - dead {p}', [('NAMED_DESTROYED', name(lane, p))], [('SET_COUNTER', c, 1)]))
            expect[f'{p} dead'] = dead
        t.expect = [(label, run - 2, '==', expect[label], run) for _, label in t.counters]
        if which in FIRE_AT:
            c = 'CNV_Shore_target'
            t.counters.append((c, 'target health'))
            t.scripts.append(Script('Test - health target', [],
                                    [('SET_UNIT_HEALTH_PERCENTAGE_TO_COUNTER', name(lane, 'target'), c)], once=False))
            # untouched while he flies (prediction: no fire in the air), hit by the end (he walks in and fires)
            t.expect += [('target health', AIR_BY - 2, '==', 100, AIR_BY + 1), ('target health', run - 2, '<', 100, run)]
        t.bench = [('bench_watch', dict(seconds=run, every=.5, sheet=False, lines=len(t.counters)))]
        return t


    MISSION = {'engine_knock_water': mission}
    CHECKS = {'engine_knock_water': {k: (lambda m, k=k: check(m, k)) for k in CHECK_LANES}}
    return dict(MISSION=MISSION, CHECKS=CHECKS, shared=SimpleNamespace(
        CHECK_LANES=CHECK_LANES, DEAD=DEAD, LANES=LANES, name=name))


@cache
def engine_knock_z():
    """C line: omitted ShockWaveZMult (SDK default 1), one projectile detonation.

    Reuse engine_knock_probe land, removing only the rocket warhead's explicit Z.
    The neighbour has geometry height 93 instead of 13 so its half-height is 40
    above the detonation. This makes Z observable rather than multiplying zero.
    Before bench: centre (2300,3750,219), neighbour (2360,3750,212.5), height93.
    Predict v=(3.7451,0,2.4967), fourteen frames to landing (2420,3740,212.5).
    Health remains target99/neighbour100, no death. Arrival frame and direct-hit
    noise are not predicted; replay starts at the observed collision event.
    """
    import copy

    probe = engine_knock_probe()["shared"]

    TALL = 'CNV_KnockTall'


    def mission():
        m = probe.mission()
        m.name = 'CampKZ'
        for o in m.objects:
            if o.name == probe.name('rocket', 'near'):
                o.template = TALL
        return m


    def check(m):
        t = probe.check(m, 'land')
        gun = next(u for u in m.units if u.id == 'CNV_KnockRocket')
        assert gun.xml.count('ShockWaveZMult="8.5"') == 1
        gun.xml = gun.xml.replace(' ShockWaveZMult="8.5"', '', 1)
        tall = copy.deepcopy(next(u for u in m.units if u.id == probe.PROBE))
        tall.id = TALL
        tall.names = dict(unit=TALL)
        tall.xml = tall.xml.replace(probe.PROBE, TALL)
        assert tall.xml.count('Height="13.0"') == 1
        tall.xml = tall.xml.replace('Height="13.0"', 'Height="93.0"', 1)
        tall.what = '击飞默认Z探针：维和兵几何高度93，物理参数仍为默认'
        m.units.append(tall)
        return t


    MISSION = {'engine_knock_z': mission}
    CHECKS = {'engine_knock_z': {'a': check}}
    return dict(MISSION=MISSION, CHECKS=CHECKS, shared=SimpleNamespace(
        TALL=TALL, check=check, mission=mission))


BENCHES = (
    engine_attach, engine_attachc4, engine_attachmine, engine_attachterror,
    engine_burst, engine_cryo, engine_lift, engine_lift_probe,
    engine_liftretail, engine_knock_arc, engine_knock_delay, engine_knock_filter,
    engine_knock_grid, engine_knock_invert, engine_knock_kind, engine_knock_kindgate,
    engine_knock_nocoll, engine_knock_objectgate, engine_knock_oni, engine_knock_probe,
    engine_knock_psy, engine_knock_relation, engine_knock_self, engine_knock_sickle,
    engine_knock_statusgate, engine_knock_water, engine_knock_z,
)
