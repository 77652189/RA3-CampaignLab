"""A4 playable crossing, independent of the full mission and its old map.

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
from model import Script, square
from package import NO_AI, ModSpec, _put_waypoints, _script_nodes, _unit_parts, build_mod
from units import convoy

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


def scene(sites, units):
    x, y = sites['plaza_2']
    ax, ay = sites['procession_8']   # where the back lane rejoins the convoy
    marks = {'Dance View': (x-28, y+71), 'Tower View': (x+12, y+125), 'Alley': (ax-4, ay-4), 'Queue': (ax+64, ay-22),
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
    add('open', [], ('MAP_REVEAL_ALL_PERM', 'Player_1'), arm('view', .55), arm('roll', 6.5), arm('pull back', 9.2),
        arm('dance', 1.15), arm('spark', 2.55), arm('echo', 3.22), arm('bloom', 5.55))
    add('dance', [alarm('dance')], *troupe)
    add('gold', [alarm('spark')], sky(0, 110, 55), *walkers)
    add('sky blue', [alarm('echo')], sky(1, 192, 8))
    add('second gold', [alarm('bloom')], sky(2, -160, 99))
    add('finale', [flag('go')], sky(3, 304, 129), arm('salute', .82), arm('last', 2.33))
    add('twin lights', [alarm('salute')], sky(4, 93, 59), sky(5, -86, 124))
    add('last peony', [alarm('last')], sky(6, 221, 33))
    add('view', [alarm('view')], ('MOVE_CAMERA_TO', 'Dance View', .35, 0., 1., 1.), ('ZOOM_CAMERA', 1.04, .4, 0., 0.),
        say('COUNT', '沃斯：三辆，都到了。让舞龙队先过吧。', 4.8))
    add('open the view', [alarm('pull back')], ('MOVE_CAMERA_TO', 'Tower View', 2.9, 0., 1., 1.),
        ('ZOOM_CAMERA', 1.35, 2.9, .45, .45))
    add('street', [alarm('roll')], *(action for car in FLOATS for action in move(car, 'End '+car)))
    add('procession reaches tower', [inside(FLOATS[0], 'Banner')], set_flag('crowd'), *move(extra, 'Alley'),
        say('CHECK', '沃斯：这条街今天只发了三张通行证。', 5.0))
    add('turn out', [flag('crowd'), inside(extra, 'Emerging')], set_flag('turning'), *move(extra, 'Queue'))
    add('fourth queued', [flag('turning'), inside(extra, 'Joined')], set_flag('joined'), arm('inspect', 6.6))
    for car in FLOATS:
        add('clear '+car, [inside(car, 'Clear')], set_flag(car))
    add('inspect', [flag('joined'), flag('go', 0), ('NAMED_SELECTED', extra)],
        set_flag('checked'), *move(extra, 'Wait here'),
        say('FOUND', '沃斯：这辆车没有通行证。留在侧街，原车队准备出发。', 4.1))
    add('right of way', [flag('joined'), alarm('inspect'), *[flag(car) for car in FLOATS]],
        set_flag('go'), arm('depart', 1.8))
    add('unnoticed', [flag('go'), flag('checked', 0)], say('GREEN', '调度：最后一辆花车已通过，放行。', 3.6))
    add('wave through', [alarm('depart'), flag('go')], *[arm(van, 1.04*i+.15) for i, van in enumerate(VANS)])
    for van in VANS:
        conditions = [flag('go'), alarm(van)]
        if van == extra:
            conditions.append(flag('checked', 0))
        add('start '+van, conditions, set_flag('left '+van), *move(van, 'Crossing'))
        for lane, dest in [('Cross', 'Turn'), ('Corner', 'Park '+van)]:
            add(van+' '+lane, [flag('left '+van), inside(van, lane)], *move(van, dest))
        add('pass '+van, [flag('left '+van), inside(van, 'East')], set_flag('east '+van))
    passed = [flag('east '+van) for van in VANS[:3]]
    add('all four', [*passed, flag('east '+extra)],
        say('LATE', '沃斯：等等，怎么过去了四辆？刚才明明只有三辆。', 5.6), set_flag('complete'))
    add('manifest', [*passed, flag('checked')],
        say('SAFE', '调度：核验完毕。三辆运输车已驶向港口。', 5.6), set_flag('complete'))
    return actors, marks, areas, scripts, strings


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
            mapxml.add_team(m, 'team'+actor, 'Player_2')
            objs.kids.append(mapxml.object_node(m, {}, 0, model, *pt, 0, angle, objectName=actor,
                                               originalOwner='Player_2/team'+actor, uniqueID='Tower '+actor))
        mapxml.add_team(m, 'teamSnowSky', 'Player_2')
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

    placed = [SimpleNamespace(template=u.id) for u in units if u.id not in fete.FIRE]
    files, templates, extra, own, strings = _unit_parts(units, placed, set())
    return ModSpec(name=NAME, mission=NAME, map_name=NAME, map_edits=(edit,), border_names=('Hokkaido',),
                   unit_files=tuple(files), templates=templates, extra_all=tuple(extra), extra_own=tuple(own),
                   strings={**strings, **labels})


if __name__ == '__main__':
    build_mod(prototype(list(vehicles())), str(ART.parents[3]/'work'/NAME))
