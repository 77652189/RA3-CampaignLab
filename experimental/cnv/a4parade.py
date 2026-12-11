"""A4 standalone escort from the tower parade to the third square.

From the repository root, with experimental/campaign and experimental/mapio on PYTHONPATH:
    python -X utf8 experimental/cnv/a4parade.py
Builds work/A4Parade. Requires the same stock game data and CNConvoyCargo as A4.
The normal editor map, the old A4 mission and the engine are left untouched.
"""
import json
import struct
from math import atan2, dist, pi
from pathlib import Path
from types import SimpleNamespace

import a4festival as fete
import maplight
import mapsprite
import mapstudy
import mapxml
import newmap
from ctx import CAPTION
from mapscript import MapFile
from model import NOT, Script, square, unnot
from package import NO_AI, ModSpec, _put_waypoints, _script_nodes, _unit_parts, build_mod
from units import convoy, icewall

ART = Path(__file__).parent / 'maps' / 'hokkaido-art'
NAME = 'A4Parade'
VANS = ('Van1', 'Van2', 'Van3', 'Van4')
FLOATS = ('Float1', 'Float2', 'Float3')
FIGURES = ('th_statuedragon01.new_skin', 'th_statuedragonhorse01.new_skin', 'th_statuelion01.new_skin')


def vehicles():
    """Fit original festival props and lanterns to the unarmed convoy chassis, using its existing atlas."""
    yield convoy.truck(speed=52)
    rm = mapsprite._load('retail_mesh')
    by = rm.library()

    def mesh(name):
        return rm.load(by, name)

    for i, figure in enumerate(FIGURES, 1):
        model = f'CNParadeCar{i}'
        unit = convoy.truck(id=f'CNV_Festival{i}', cargo=model, speed=21.6, look_as=None)
        unit.xml = unit.xml.replace(f'ART:{model}.w3x', f'DATA:CNVUnits/Data/{model}.xml')
        fete.dress_float(unit, model, i, mesh, mesh(figure))
        yield unit
    yield from fete.performers(mesh)
    yield from fete.illuminations()
    yield icewall.engineer(voice=None)
    yield icewall.wall()


def scene(sites, units):
    x, y = sites['plaza_2']
    ax, ay = sites['procession_8']   # where the back lane rejoins the convoy
    marks = {'Tower View': (x+12, y+125), 'Alley': (ax-4, ay-4), 'Queue': (ax+64, ay-22),
             'Wait here': (ax, ay+180), 'Crossing': (x+79, y-8), 'Turn': (x+236, y+41), 'Harbour road': (x+360, y+114)}
    actors = {}
    for i, van in enumerate(VANS[:3]):
        actors[van] = (units[0].id, (x-87-66*i, y+27+27.5*i), atan2(-5, 12))
    extra = VANS[-1]
    actors[extra] = (units[0].id, (ax, ay+242), -pi/2)
    for i, car in enumerate(FLOATS):
        d = 291+99*i
        actors[car] = (units[i+1].id, (x-.40*d, y+.9165*d), atan2(-.9165, .40))
        marks['End '+car] = (x+.40*(451-i*91), y-.9165*(451-i*91))
    for i, van in enumerate(VANS):
        marks['Park '+van] = (x+641-76*i, y+244-35*i)

    # The outside lane cuts the bend differently. Listen across both lanes, not at a single stopping point.
    areas = {'Banner': square(x-6, y+14, 43), 'Clear': square(x+43, y-99, 49),
             'Emerging': square(ax, ay+4, 25), 'Joined': square(*marks['Queue'], 23)}
    hx, hy = marks['Harbour road']
    for key, dx, dy in [('Cross', 25, 0), ('Corner', 165, 12), ('East', hx-x-41, hy-y-16)]:
        areas[key] = [(x+dx-26, y+dy-124), (x+dx+61, y+dy-124), (x+dx+61, y+dy+124), (x+dx-26, y+dy+124)]

    # The two crews start off the carriageway. Leave space for the dancers to turn.
    for i in range(8):
        actors['Guard'+str(i)] = ('AlliedAntiInfantryInfantry',
                                   (x+106+22*(i%4), y-100-24*(i//4)), .4)
    for i in range(2):
        actors['Ice'+str(i)] = ('CNV_IceEngineer', (x-145+32*i, y-47), pi)
    areas['Rear'] = square(ax+54, ay-9, 104)
    areas['Bend'] = square(x+321, y+96, 143)
    px, py = sites['plaza_3']
    areas['Square'] = square(px-36, py-14, 167)
    marks['Square View'] = (px-205, py-60)
    marks['Checkpoint'] = (px-418, py-164)
    areas['Checkpoint'] = square(*marks['Checkpoint'], 96)
    for i, van in enumerate(VANS[:3]):
        marks['Finish '+van] = (px+58-64*i, py+21-27*i)
        areas['Bay '+van] = square(*marks['Finish '+van], 62)
    scripts, strings = [], {}

    def add(label, when, *actions):
        scripts.append(Script('A4 parade '+label, when, list(actions)))

    def say(key, text, duration):
        label = 'SCRIPT:TOWER_'+key
        strings[label] = text
        return CAPTION, label, duration

    def move(actor, target):
        team = 'Player_2/team'+actor
        return [('UNIT_SET_TEAM', actor, team), ('MOVE_TEAM_TO', team, target)]

    def arm(k, t):
        return 'SET_MILLISECOND_TIMER', 'Festival '+k, float(t)

    def alarm(k):
        return 'TIMER_EXPIRED', 'Festival '+k

    def flag(k, v=1):
        return 'FLAG', 'Festival '+k, v

    def set_flag(k):
        return 'SET_FLAG', 'Festival '+k, 1

    def inside(actor, zone):
        return 'NAMED_INSIDE_AREA', actor, zone

    # The dragon and its seven carriers walk down the diagonal ahead of the three floats.
    troupe = []
    for i in range(fete.DANCERS):
        d = 84+21.8*i
        tag = f'Dancer{i}'
        offset = 0 if i == 0 else (-13 if i % 2 else 13)
        u, v = x+.9165*offset-.4*d, y+.4*offset+.9165*d
        actors[tag] = ('CNFestivalLead' if not i else 'CNFestivalBearer', (u, v), atan2(-.9165, .40))
        marks[tag+' south'] = (u+.4*670, v-.9165*670)
        troupe.extend(move(tag, tag+' south'))

    def present(owner, area):
        return 'SKIRMISH_PLAYER_HAS_UNITS_IN_AREA', owner, area

    def escorts(area):
        return ('PLAYER_HAS_COMPARISON_UNIT_TYPE_IN_TRIGGER_AREA', 'Player_1', 3, 1,
                'AlliedAntiInfantryInfantry', area)

    def kerb(at, side):
        return x-.4*at+.9165*side, y+.9165*at+.4*side

    walkers = []
    for i, (d, side) in enumerate([(105, 69), (148, -62), (302, -64), (331, 69)]):
        tag = f'Visitor{i}'
        actors[tag] = (fete.GUESTS[i%2], kerb(d, side), atan2(-.9165, .40))
        marks[tag+' rail'] = kerb(d-54, side)
        walkers.extend(move(tag, tag+' rail'))

    def sky(index, dx, dy):
        key = 'Sky'+str(index)
        marks[key] = (x+dx, y+dy)
        return ('CREATE_NAMED_ON_TEAM_AT_WAYPOINT', 'Light'+str(index), fete.FIRE[index%2],
                'Player_2/teamSnowSky', key)

    # The camera settles and the fireworks stop before the extra van joins.
    add('open', [], ('MAP_REVEAL_ALL_PERM', 'Player_1'), arm('brief', 6.), arm('view', .55), arm('roll', 6.5),
        arm('dance', 1.15), arm('spark', 2.55), arm('echo', 3.22), arm('bloom', 5.55), arm('jam', 86.))
    add('dance', [alarm('dance')], *troupe)
    add('gold', [alarm('spark')], sky(0, 110, 55), *walkers)
    add('sky blue', [alarm('echo')], sky(1, 192, 8))
    add('second gold', [alarm('bloom')], sky(2, -160, 99))
    add('finale', [flag('go')], sky(3, 304, 129), arm('salute', .82), arm('last', 2.33))
    add('twin lights', [alarm('salute')], sky(4, 93, 59), sky(5, -86, 124))
    add('last peony', [alarm('last')], sky(6, 221, 33))
    add('view', [alarm('view')], ('MOVE_CAMERA_TO', 'Tower View', .35, 0., 1., 1.), ('ZOOM_CAMERA', 1.35, .4, 0., 0.),
        say('COUNT', '沃斯：三辆，都到了。让舞龙队先过吧。', 4.8))
    add('brief', [alarm('brief')], say('ORDER', '护送三辆车到三号广场。花车过后，维和步兵到东弯接应。', 7.))
    add('street', [alarm('roll')], *(action for car in FLOATS for action in move(car, 'End '+car)))
    add('procession reaches tower', [inside(FLOATS[0], 'Banner')], set_flag('crowd'), *move(extra, 'Alley'),
        say('CHECK', '沃斯：这条街今天只发了三张通行证。', 5.0))
    add('turn out', [flag('crowd'), inside(extra, 'Emerging')], set_flag('turning'), *move(extra, 'Queue'))
    add('fourth queued', [flag('turning'), inside(extra, 'Joined')], set_flag('joined'), arm('inspect', 6.6))
    for car in FLOATS:
        add('clear '+car, [inside(car, 'Clear')], set_flag(car))
    add('inspect', [flag('joined'), flag('go', 0), present('Player_1', 'Rear')],
        set_flag('checked'), *move(extra, 'Wait here'),
        say('FOUND', '沃斯：这辆车没有通行证。留在侧街，原车队准备出发。', 4.1))
    add('right of way', [flag('joined'), alarm('inspect'), *[flag(car) for car in FLOATS]],
        set_flag('go'), arm('delay', 5.), arm('late', 18.), arm('limit', 34.))
    add('unnoticed', [flag('go'), flag('checked', 0)], say('GREEN', '调度：花车通过。东弯接应后放行。', 3.6))

    def rivals(prefix, count, origin, dest, when):
        map_team = 'Soviet_1/teamFestival'+prefix
        marks[prefix+' exit'] = dest
        for i in range(count):
            key = prefix+str(i)
            marks[key] = (origin[0]+18*(i%3), origin[1]+18*(i//3))
            add('enter '+key, when, ('CREATE_NAMED_ON_TEAM_AT_WAYPOINT', key,
                                    'JapanAntiInfantryInfantry', map_team, key))
        add('advance '+prefix, when, ('ATTACK_MOVE_TEAM_TO', map_team, prefix+' exit'))

    live = flag('complete', 0)
    add('ready', [flag('go'), escorts('Bend'), live], set_flag('ready'), arm('depart', 1.8), arm('blocked', 35.))
    add('where', [alarm('delay'), flag('ready', 0), live],
        say('WAIT', '调度：东弯无人接应，车队在等。还有 29 秒。', 5.))
    add('late', [alarm('late'), flag('ready', 0), live],
        say('LATE', '沃斯：再等十六秒，转运窗口就关了。', 5.))
    add('wave through', [alarm('depart'), flag('go')], *[arm(van, 1.04*i+.15) for i, van in enumerate(VANS)])
    for van in VANS:
        conditions = [flag('go'), alarm(van)]
        if van == extra:
            conditions.append(flag('checked', 0))
        add('start '+van, conditions, set_flag('left '+van), *move(van, 'Crossing'))
        for lane, dest in [('Cross', 'Turn'), ('Corner', 'Park '+van)]:
            add(van+' '+lane, [flag('left '+van), inside(van, lane)], *move(van, dest))
        add('pass '+van, [flag('left '+van), inside(van, 'East')], set_flag('east '+van))
    # The impostor only changes the encounter if it physically gets past the bend.
    add('breach', [flag('east '+extra), live], ('NAMED_STOP', extra),
        say('BREACH', '沃斯：第四辆车不对劲！当心后面！', 3.))
    rivals('Intruders', 4, (x+305, y+82), (x+447, y+164), [flag('east '+extra), live])
    add('relay', [flag('east Van1'), live], arm('arrival', 58.), arm('warning', 40.),
        ('MOVE_CAMERA_TO', 'Square View', 3., 1., 1., 1.),
        say('RELAY', '调度：东弯已过。护卫随车向东北走，在三号广场会合。', 6.))
    rivals('Square', 5, (px+90, py+67), (px-80, py-35), [flag('east Van1'), live])
    for van in VANS[:2]:
        add('continue '+van, [flag('east '+van), live], *move(van, 'Finish '+van))

    # A late check needs witnesses at both ends of the same street. With a clean
    # manifest the third truck never has to stop. No click on an allied truck.
    add('hold third', [flag('east Van3'), flag('checked', 0), live], *move('Van3', 'Checkpoint'))
    add('verify pair', [inside('Van3', 'Checkpoint'), inside('Van2', 'Bay Van2'), flag('checked', 0), live],
        set_flag('recount'), arm('compare', 4.),
        say('PAIR', '调度：车数不符！第三辆留在西边。请派维和步兵同时核对车头和车尾。', 9.))
    add('verified', [alarm('compare'), escorts('Checkpoint'), escorts('Square'), live],
        set_flag('checked'), say('CLEAR', '沃斯：两边的车号都对上了。让第三辆进站。', 4.))
    add('release third', [flag('east Van3'), flag('checked'), live], *move('Van3', 'Finish Van3'))
    parked = [inside(v, 'Bay '+v) for v in VANS[:3]]
    add('unload', [flag('checked'), live, *parked], arm('transfer', 8.),
        say('UNLOAD', '三辆车已靠站。维和步兵留在广场，交接期间不能有敌人。', 6.))
    add('warning', [alarm('warning'), flag('checked'), live], say('WARN', '调度：还有十八秒，三辆车必须在广场完成交接。', 5.))

    add('missing', [alarm('warning'), flag('checked', 0), live],
        say('MISSING', '还有十八秒。西侧落单的车和广场都需要维和步兵。', 5.))

    def finish(key, conditions, message, won=False):
        add(key, [live, *conditions], set_flag('complete'), say(key, message, 5.),
            arm('success' if won else 'failure', 5.))

    for van in VANS[:3]:
        finish('lost '+van, [('NAMED_DESTROYED', van)], '护送失败　运输车损毁。')
    finish('delivered', [flag('checked'), alarm('transfer'), *parked, escorts('Square'), present('Soviet_1', 'Square')+(NOT,)],
           '三号广场：三辆车已交接。下一站，运河桥。', True)
    finish('jam', [alarm('jam'), flag('go', 0)], '护送失败　游行路线受阻，未能放行。')
    finish('blocked', [alarm('blocked'), flag('east Van1', 0)], '护送失败　车队未能驶出东弯。')
    finish('missed', [alarm('limit'), flag('ready', 0)], '护送失败　东弯未能按时接应。')
    finish('unverified', [alarm('arrival'), flag('recount'), flag('checked', 0)],
           '护送失败　西侧车尾与广场未能同时核验。')
    finish('stranded', [alarm('arrival')], '护送失败　车队和护卫未能在三号广场会合。')
    for key, result in [('success', 'Mission Won'), ('failure', 'Mission Lost')]:
        add('end '+key, [alarm(key)], ('SET_FLAG', result, 1))
    return actors, marks, areas, unnot(scripts), strings


def prototype(units):
    sites = json.loads((ART/'places.json').read_text(encoding='utf8'))['points']
    actors, marks, areas, scripts, labels = scene(sites, units)

    def edit(container):
        m = MapFile((ART/'A4Hokkaido.map').read_bytes())
        m.version = {n.name: n.ver for _, n in container.walk()}.__getitem__
        for player, props in mapstudy.players(m).items():
            if props.get('aiPersonality', NO_AI) != NO_AI:
                mapxml.set_player(m, player, aiPersonality=NO_AI)
        objs = next(n for n in m.nodes if n.name == 'ObjectsList')
        rows = mapxml.objects(m)
        bases = [(o['x'], o['y']) for o in rows if o['props']['uniqueID'].endswith(' float')]
        assert len(bases) == 3
        keep = []
        for node, row in zip(objs.kids, rows, strict=True):
            uid = row['props']['uniqueID']
            if uid.endswith((' convoy', ' float', ' float figure')):
                continue
            if uid.endswith(' snowlight') and min(dist((row['x'], row['y']), pt) for pt in bases) < 28:
                continue  # two lanterns on each former static float
            if row['props'].get('waypointName') == 'InitialCameraPosition':
                node.head = struct.pack('<ff', *marks['Tower View'])+node.head[8:]
            keep.append(node)
        assert len(rows)-len(keep) == 15
        objs.kids = keep
        wp = next(mapxml.typed_props_of(m, n) for n in keep if mapxml.typed_props_of(m, n)[0].get('waypointName'))
        _put_waypoints(m, objs, {'wp': wp}, marks, {})
        for actor, (model, pt, angle) in actors.items():
            owner = 'Player_1' if actor.startswith(('Guard', 'Ice')) else 'Player_2'
            mapxml.add_team(m, 'team'+actor, owner)
            objs.kids.append(mapxml.object_node(m, {}, 0, model, *pt, 0, angle, objectName=actor,
                                               originalOwner=owner+'/team'+actor, uniqueID='Tower '+actor))
        mapxml.add_team(m, 'teamSnowSky', 'Player_2')
        for party in ('Intruders', 'Square'):
            mapxml.add_team(m, 'teamFestival'+party, 'Soviet_1')
        extras = fete.streets(*sites['plaza_2'], mapxml.objects(m))
        for i, (typ, px, py, z, angle) in enumerate(extras):
            objs.kids.append(mapxml.object_node(m, {}, 0, typ, px, py, z, angle,
                                               originalOwner='PlyrCivilian/teamPlyrCivilian', uniqueID=f'Snow spectator {i}'))
        newmap.clear_scripts(m)[2].kids += _script_nodes(m, scripts)
        m.set_trigger_areas(areas)
        light = maplight.lighting(m)
        for q in light['lights'][::3]:
            q.update(ambient=[.57, .60, .74], color=[.84, .77, .70])
        maplight.set_lighting(m, light)
        m.cnv_own_atlas = True

        def cache(data):
            starts = [(key, *sites[key], 0.) for key in ('Player_1_Start', 'Player_2_Start')]
            data.update(width=560, height=360, border=30, starts=starts+[('InitialCameraPosition', *marks['Tower View'], 0.)])
            return data

        m.cnv_cache_entry = cache
        container.__dict__.update(m.__dict__)
        return {k: (ART/('A4Hokkaido'+suffix+'.tga')).read_bytes() for k, suffix in [('small', ''), ('art', '_art')]}

    placed = [SimpleNamespace(template=u.id) for u in units if u.id not in (*fete.FIRE, 'CNV_IceWall')]
    files, templates, extra, own, strings = _unit_parts(units, placed, set())
    return ModSpec(name=NAME, mission=NAME, map_name=NAME, map_edits=(edit,), border_names=('Hokkaido',),
                   unit_files=tuple(files), templates=templates, extra_all=tuple(extra), extra_own=tuple(own),
                   strings={**strings, **labels})


if __name__ == '__main__':
    build_mod(prototype(list(vehicles())), str(ART.parents[3]/'work'/NAME))
