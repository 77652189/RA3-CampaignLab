"""Standalone orders scenes."""


def ally():
    """A side allied to the player, on the bench (plan.py 阵营 其他 对我 / 对敌, devices/convoy.py 车 / 分批): a tiny plan on
    the festival map. The convoy is 护送队's -- a side of its own, the player's ally (retail Odessa, Stalingrad: the
    transports a side of their own) -- and sets off in batches; truck 3 and a guardian tank of the player's start at
    half health. With depot, the player owns a retail repair depot (GarageTechStructure: its PassiveAreaEffectBehavior
    heals ALLIES' vehicles, the whole map, 2 % a second) -- does it mend the ally's truck, and the player's own tank (the
    control)? (A4 redesign, docs/design/a4-redesign.md: the back lane's depot.)

    Published (the cast): truck 1-3 (护送队's, the player's ally on Soviet_2), own tank, depot; facts leaves, batch 2,
    batch 3.
    """
    from plans import plan

    LEAVES, BATCHES = 5.0, [0, 25, 50]
    PLAN = {
        '关卡': 'al', '名字': '盟友试验', '地图': 'festival',
        '阵营': {'我': '盟军', '敌': '帝国', '其他': {'护送队': {'阵营': '盟军', '对我': '盟友', '对敌': '敌人'}}},
        '开局': {'资金': 0, '部队': [{'单位': 'GarageTechStructure', '在': 'base barracks', '角色': 'depot'},
                                 {'单位': '守护者坦克', '在': 'west field', '角色': 'own tank'}]},
        '机关': {'车队': {'类型': '车队', '出发': f'开局 + {LEAVES:g}', '车': '护送队', '分批': BATCHES}},
        '段': [{'名字': '一'}],
    }


    def mission(name='CampAly', depot=True):
        d = dict(PLAN)
        if not depot:
            d['开局'] = {'资金': 0, '部队': [u for u in PLAN['开局']['部队'] if u['角色'] != 'depot']}
        m = plan.Compiler(d, name).compile()
        m.facts.update({'leaves': LEAVES, 'batch 2': BATCHES[1], 'batch 3': BATCHES[2]})
        return m


    # the builds this module makes (core/modkit/registry.py): build name -> mission factory
    MISSION = {
        'ally': lambda: mission(),
        'ally_bare': lambda: mission(name='CampAly', depot=False),
    }
    return dict(MISSION=MISSION)


def engine_ref():
    """Engine probe mission: how SET_REF_TO_NEREST_TEAM_OF_UNNAMED_TYPE_OWNED_BY_PLAYER (type, player, team, ref) picks
    (benches/script/orders/checks.py#engine_ref; A4's Ghost King pick, devices/horn.py ghost_scripts).

    The west field (island map). A team (Mission.crew 'Ref', the player's) gets two members by script, made in order
    M1 (0, -400) then M2 (0, 400) -- ref_a2 makes them the other way round. Three walls of the player's own (a ice-wall
    kind with no lifetime), placed by the map:
      A (-250, -400): 250 from M1, 838 from M2, 472 from the middle   (nearest to the FIRST member)
      B (-100,  400): 100 from M2, 806 from M1, 412 from the middle   (nearest to ANY member, nearest to M2)
      C ( 150,    0): 427 from each, 150 from the middle              (nearest to the CENTRE of the team)
    (offsets from 'west field'). ref_a: all three unnamed. ref_b: the nearest of the pair (B) is named, A and C unnamed
    stay. ref_c: the pick is made, then asked again with a type nobody owns, again, and with the team emptied. ref_d:
    the members are made by ONE script run twice, CREATE_UNNAMED_ON_TEAM_AT_WAYPOINT at M2 both times (on the team: the
    pick takes B; not on it: an empty team's (0, 0) takes A).
    """
    from maps import island
    from modkit.parts import Mission
    from units import icewall as iw

    WALL, NONE = 'CNV_RefWall', 'CNV_RefNone'
    MEMBER = 'AlliedAntiVehicleVehicleTech1'
    M1, M2 = (0.0, -400.0), (0.0, 400.0)
    WALLS = {'A': (-250.0, -400.0), 'B': (-100.0, 400.0), 'C': (150.0, 0.0)}


    def mission(name, named=(), swap=False, extra=False, unnamed=False):
        wall = iw.wall(WALL, length=60, shape='square', lifetime=None)
        m = Mission(name=name, map=island, facts={'swap': int(swap), 'extra': int(extra), 'unnamed': int(unnamed)})
        m.units += [wall] + ([iw.wall(NONE, length=60, shape='square', lifetime=None)] if extra else [])
        m.crew('Ref')
        if unnamed:                                 # ref_d counts and picks the members' type
            m.spawns |= {MEMBER}
        m.waypoint('m1', 'CNV Ref M1', 'west field', *M1)
        m.waypoint('m2', 'CNV Ref M2', 'west field', *M2)
        for k, (dx, dy) in WALLS.items():
            m.put(WALL, 'west field', dx, dy, role=f'wall {k}' if k in named else '',
                  name=f'UNIT - CNV Ref Wall {k}' if k in named else '')
            m.waypoint(f'spot {k}', f'CNV Ref Spot {k}', 'west field', dx, dy)     # published: the check counts here
        return m


    MISSION = {'ref_a': lambda: mission('CampRefA'),
               'ref_a2': lambda: mission('CampRefA2', swap=True),
               'ref_b': lambda: mission('CampRefB', named='C'),
               'ref_c': lambda: mission('CampRefC', extra=True),
               'ref_d': lambda: mission('CampRefD', unnamed=True)}
    return dict(MISSION=MISSION)


BENCHES = (
    ally, engine_ref,
)
