"""The A1 rewrite's ownership, unlock and loss rules."""
from test_plans import small  # noqa: F401, I001
import build  # noqa: E402
import sim  # noqa: E402
from parts import NOT  # noqa: E402
from engine.data.units import engineer_contain  # noqa: E402


def state():
    m, _, _ = build.resolve('a1', '')
    return m, sim.Sim(m, script='不打')


def test_four_plants_held_trigger_the_prototype_only_once():
    m, s = state()
    role = lambda k: m.role(k).name  # noqa: E731
    held = next(g.held_counter for g in m.objectives if g.title_text == '占领电站')
    light = held + ' light 4'

    def owner(plant, side):  # an engineer's capture (bench engine_techcap): the plant changes hands
        s.act('NAMED_TRANSFER_OWNERSHIP_PLAYER', [role(f'st_p{plant}'), m.player(side)], 'test')

    assert {m.role(f'st_p{k}').template for k in range(1, 8)} == {'NR_PowerPlnt'}
    s.advance(700)  # beyond the opening (about 29 s, 15 frames a second) and into the street fight
    for plant in (1, 4, 5):
        owner(plant, 'p1')
    s.advance(120)  # the objective's normal reveal delay
    assert s.counters[held] == 3
    assert s.body(light).alive
    assert not s.flags.get('CNV_A1_Phase_4')
    assert all('SCRIPT_DISABLED' in s.script_disabled[s.body(role(coil)).serial] for coil in ('coil_n', 'coil_s'))

    owner(4, 's1')  # taken back
    s.advance(2)
    assert s.counters[held] == 2
    assert not s.body(light).alive
    assert not any(s.body(role(coil)).serial in s.script_disabled for coil in ('coil_n', 'coil_s'))
    for plant in (2, 3):
        owner(plant, 'p1')
    s.advance(4)
    assert s.counters[held] == 4
    assert s.flags['CNV_A1_Phase_4'] == 1

    def delivered():
        return [b.serial for b in s.living() if b.template in ('AlliedCommandoTech1', 'AlliedAntiAirVehicleTech1')]

    squad = delivered()
    assert len(squad) == 2
    owner(3, 's1')
    s.advance(2)
    assert s.counters[held] == 3
    owner(3, 'p1')
    s.advance(4)
    assert delivered() == squad


def test_forward_radio_buys_time_for_one_truck_without_giving_the_perfect_bonus():
    from checks import a1
    from parts import Script

    m, _, _ = build.resolve('a1', '')
    t = a1.bridge(m, late=30, over=2)
    player = m.player('p1')
    t.scripts.append(Script('Test - captured radio', [('FLAG', 'CNV_A1_Phase_3', 1)],
                            [('NAMED_TRANSFER_OWNERSHIP_PLAYER', m.role('sov_forward').name, player)]))
    s = sim.Sim(m, t, script='不打').run(248)
    assert s.counters['BridgeStage'] == 11
    assert s.counters['BridgeArrived'] == 2
    assert s.body(m.role('truck 3').name).owner == player
    assert s.counters['BridgeGoal'] == 1


def test_the_docks_send_engineers_to_take_the_plants_back():
    m, _, _ = build.resolve('a1', '')
    takes = {a[1:] for s in m.scripts for a in s.do if a[0] == 'NAMED_USE_COMMANDBUTTON_ABILITY_ON_NAMED'}
    assert {(who.split()[-2], what, at) for who, what, at in takes} == {
        ('SovietEngineer', 'Command_CaptureBuilding', m.role(p).name) for p in ('st_p5', 'st_p3')}
    # no wave while its plant is the enemy's already (else its engineer lands and stands by it)
    waves = [s for s in m.scripts if any(a[0] == 'CREATE_NAMED_ON_TEAM_AT_WAYPOINT' and 'SovietEngineer' in a[1] for a in s.do)]
    assert waves and all(any(c[0] == 'NAMED_OWNED_BY_PLAYER' and c[1] == m.player('s1') and c[-1] == NOT for c in s.when)
                         for s in waves)
    # by Bullfrog (载): each wave's engineer is thrown next to its plant (east sea: P5, west bay: P3)
    assert any(a[0] == 'NAMED_USE_COMMANDBUTTON_ABILITY_AT_WAYPOINT' and 'EjectPassengers' in a[2]
               for s in m.scripts for a in s.do)


def test_only_forward_barracks_has_an_engineer_entry():
    m, _, _ = build.resolve('a1', '')
    own = {u.id: u.xml for u in m.units}
    assert engineer_contain(m.role('sov_forward').template, own)
    assert all(engineer_contain(m.role(part).template, own) is None for part in ('sov_dock_w', 'sov_dock_e'))


def test_generated_a1_preserves_the_white_box_mission_contract():
    from dataclasses import replace

    from engine.data.units import module_blocks
    from engine.modules.contain import ContainData
    from engine.objects.garrison import TAGS
    from maps import a1old
    from missions import a1

    white = a1.mission('CampA1', 'a1mc')  # the white box A1 ran on before the default moved to a1old (11-29)
    dressed = a1.mission('CampA1', 'a1old')
    assert white.map.__name__ == 'maps.a1mc' and dressed.map.__name__ == 'maps.a1old'
    assert build.parts.contract(dressed) == []
    assert dressed.map.BORDERS == white.map.BORDERS
    escape = dressed.site('convoy_escape')  # the trucks get away on the bridge deck, past the map's road exit
    assert dressed.site('road exit') == dressed.site('bridgehead') != escape
    assert dressed.areas == white.areas | {'CNV A1 Exit Area': build.parts.square(*escape, 60)}
    white_gate, = (name for name in white.views if ' Cam gate_main ' in name)
    waypoints = white.waypoints.copy()
    x, y = waypoints.pop(white_gate)
    gate_view = f'CNV A1 Cam gate_main {x:.0f} {y - 250:.0f}'
    assert dressed.waypoints == waypoints | {gate_view: (x, y - 250), 'CNV A1 Exit': escape}
    assert dressed.links == white.links and dressed.labels == white.labels
    assert dressed.cast.keys() == white.cast.keys()
    for role, original in white.cast.items():
        strongpoint = a1old.STRONGPOINTS.get(role)
        if strongpoint and engineer_contain(original.template, {}) is None:  # the plants stay the plan's
            expected = replace(original, template=strongpoint.template)
        elif role in ('gate_s', 'gate', 'gate_n'):
            expected = replace(original, template='SovietWallSegmentPiece')
        else:
            expected = original
        assert dressed.cast[role] == expected
    strongpoints = {white.role(role).name: obj for role, obj in a1old.STRONGPOINTS.items() if role in white.cast}
    templates = {role.name: role.template for role in dressed.cast.values()}
    assert [obj for obj in dressed.objects if obj.template != 'CNV_GoldenGate'] == [
        replace(o, template=templates.get(o.name, o.template),
                angle=strongpoints[o.name].angle if o.name in strongpoints else o.angle)
        for o in white.objects]
    assert [s.do for s in dressed.scripts] == [
        [('MOVE_CAMERA_TO', gate_view, *a[2:]) if a[:2] == ('MOVE_CAMERA_TO', white_gate) else a for a in s.do]
        for s in white.scripts]
    for name, site in white.map.SITES.items():
        expected = white.where('bridgehead') if name == 'road exit' else site
        assert (dressed.where(name).at(), dressed.where(name).r) == (expected.at(), expected.r)
    placed = [*dressed.map.OBJECTS, *dressed.objects]
    assert not [o for o in placed if o.template.startswith('MJ_')]
    assert not any(o.template in ('HB_Bridge_02', 'TH_rainbow_bridgeB01') for o in placed)
    bridge, = (o for o in placed if o.template == 'CNV_GoldenGate')
    assert bridge.flags not in (16, 32) and bridge.props['z'] > 0
    assert any(unit.id == bridge.template for unit in dressed.units)
    copies = {o.template for o in placed if o.template.startswith('CNV_NoGarrison_')}  # the map's generated lots
    assert copies and copies <= {unit.id for unit in dressed.units}

    from mapterrain import CELL

    _, _, pad = dressed.map.DIMS
    heights = dressed.map.ground().e

    def height(site):
        x, y = dressed.site(site)
        return heights[round(y / CELL) + pad, round(x / CELL) + pad]

    assert height('bridge_end') == height('toll') == height('bridgehead')

    def capacity(template):
        return max((ContainData.parse(head, body).rule['max']
                    for tag in TAGS for head, body in module_blocks(template, tag)), default=0)

    by_name = {o.name: o for o in white.map.OBJECTS if o.name}
    for role, obj in a1old.STRONGPOINTS.items():
        if role in by_name and (seats := capacity(by_name[role].template)):
            assert (obj.x, obj.y) == (by_name[role].x, by_name[role].y)
            assert capacity(obj.template) >= seats
    for key in ('fwd_n_2', 'fwd_n_3', 'fwd_cover'):
        assert a1old.STRONGPOINTS[key].template == 'HB_House04'
    for key in ('wash_guard', 'wash_house'):
        template = a1old.STRONGPOINTS[key].template
        assert template.startswith('SA_') and capacity(template) >= capacity('MJ_Structure_02') > 0
    for i in range(1, 8):
        name = f'st_p{i}'
        house = a1old.STRONGPOINTS[name]
        assert (house.x, house.y) == white.site(name)
        assert house not in dressed.map.OBJECTS  # Plan places and names its own cast object once.
        assert dressed.strongpoint(name) == dressed.role(name).name
        if i <= 3:
            assert house.template == 'OD_Warehouse01'


def test_a1_art_uses_the_native_borders_cast_and_bridge(tmp_path):
    from mapscript import MapFile
    from mapxml import objects
    from package import preview

    m, _, _ = build.resolve('a1', '')
    assert m.map.__name__ == 'maps.a1art'
    assert m.map.DIMS == (490, 430, 30)
    assert build.parts.contract(m) == []
    x0, y0, x1, y1 = m.map.BORDERS['whole']
    assert all(x0 <= o.x <= x1 and y0 <= o.y <= y1 for o in (*m.map.OBJECTS, *m.objects))
    for role in ('p4_guard', 'sov_dock_e', 'home_barracks', 'toll_troop'):
        obj = m.find(m.role(role).name)
        native = m.map.CAST_PLACEMENTS[role]
        assert (obj.x, obj.y) == (native['x'], native['y'])
        assert not any((o.x, o.y) == (obj.x, obj.y) and o.template == native['template']
                       for o in m.map.OBJECTS)
    assert [(o.x, o.y, o.flags) for o in m.map.OBJECTS if o.template == 'CNV_A1HYSpan'] == [
        (850, 3210, 16), (850, 3660, 32),
    ]
    assert m.waypoints['CNV A1 Exit'] == m.site('convoy_escape')
    path = tmp_path / 'a1art.map'
    preview(m, out=str(path))
    baked = MapFile(path.read_bytes())
    assert all(x0 <= row['x'] <= x1 and y0 <= row['y'] <= y1 for row in objects(baked))


def test_losing_both_starting_buildings_before_retake_loses():
    m, s = state()
    s.advance(440)
    s.act('NAMED_KILL', [m.role('home_barracks').name], 'test')
    s.advance(75)
    assert s.ending is None
    s.act('NAMED_KILL', [m.role('home_power').name], 'test')
    s.advance(75)
    assert s.ending is None
    s.act('NAMED_KILL', [m.role('home_power_2').name], 'test')
    s.advance(75)
    assert s.ending and s.ending[0] == '输'


def test_the_outpost_lets_the_home_barracks_build_spies_and_javelins():
    """User 11-29: retail T2 infantry, an outpost giving the tech. The spy alone needs Upgrade_AlliedTech2 (SDK); the
    outpost holds it from the start and passes it to the barracks in range; its Tech3 button is banned."""
    m, s = state()
    s.advance(2)
    me, barracks, outpost = m.player('p1'), s.body(m.role('home_barracks').name), s.body(m.role('home_outpost').name)
    assert s.can_build(me, 'AlliedInfiltrationInfantry', barracks)
    assert s.can_build(me, 'AlliedAntiVehicleInfantry', barracks)
    assert not s.upgrade_sellers(me, 'Upgrade_AlliedTech3')
    outpost.x += 700                                    # past the barracks' receiver radius (600, rectangular)
    assert not s.can_build(me, 'AlliedInfiltrationInfantry', barracks)
