"""Compile A1's plan, with its fortress reserve, street waves and convoy route."""
from types import ModuleType

import plan
from model import view_rect
from parts import Mission, Script, square


MOLOTOV = 'Command_ToggleMolotovCocktailSpecialPower'
A1OLD_CONVOY_SPEED = 27.0  # convoy_escape on the bridge is the exit. Keep the lead truck's original interception window.


class A1Compiler(plan.Compiler):
    @staticmethod
    def map_mission(mapmod, name):
        # A1 publishes the same plan interface on both layouts. The native map also has survey points,
        # a probe route and a preview camera for its standalone build.
        if not hasattr(mapmod, 'STATE_BORDERS'):
            return Mission(name=name, map=mapmod)
        native = ModuleType(mapmod.__name__)
        vars(native).update(vars(mapmod))
        native.game_file = mapmod.MAP.game_file
        plan.load_generated_ground(native)
        m = Mission(name=name, map=native)
        mapmod.MAP.add_map_units(m)
        if register_units := getattr(mapmod, 'register_units', None):
            register_units(m)
        return m

    def bases(self, specs):
        placed = super().bases(specs)
        if not hasattr(self.m.map, 'CAST_PLACEMENTS'):
            return placed
        authored = self.m.map.CAST_PLACEMENTS
        out = []
        for spec in placed:
            role = spec.get('角色')
            if role in self.m.map.OMIT_LAYOUT_ROLES:
                continue
            if role == 'fort_infantry':
                # The two existing roles have their own positions on the art map.
                out.extend({**spec, '角色': key, '数量': 1, '在': key, '偏移': (0, 0),
                            '朝向': authored[key]['angle']} for key in ('fort_infantry 1', 'fort_infantry 2'))
                continue
            if role in authored:
                spec = {**spec, '在': role, '偏移': (0, 0), '朝向': authored[role]['angle']}
            elif spec.get('驻守') in ('dock_e_house', 'dock_w_house'):
                spec = {**spec, '在': spec['驻守'], '偏移': (0, 0)}
            out.append(spec)
        return out

    def action(self, action):
        if isinstance(action, dict) and action.get('揭开') == 'p6_gate_reveal':
            name = action['揭开']
            self.m.areas[name] = square(*self.m.site(name), self.m.where(name).r)
            return [('MAP_REVEAL_PERMANENTLY_IN_TRIGGER', name, self.m.player('p1'), name)]
        return super().action(action)

    def camera(self, a, secs, ease_in, ease_out, tight=False):
        if tight and self.m.map.__name__ == 'maps.a1old' and a['镜头'] == 'gate_main':
            # At the opening's low pitch the road slips below the frame unless the aim moves south.
            a = {'偏移': [0, -250], **a}
        return super().camera(a, secs, ease_in, ease_out, tight)

    def orders(self, spec, names, wave, side='s1'):
        if spec not in (self.d.get('进攻') or []) or spec.get('守'):
            return super().orders(spec, names, wave, side)
        m = self.m
        house = m.role(spec['打']).name
        # Newly sent conscripts occupy a building if it is open, or switch to Molotovs if the player holds it.
        orders = []
        for k, man in enumerate(names):
            target = m.role('wash_house').name if k == 0 and spec['名字'] == '东码头' else house
            at = ('NAMED_OWNED_BY_PLAYER', m.player('p1'), target)
            orders.append(('NAMED_GARRISON_SPECIFIC_BUILDING', man, target))
            label = man.removeprefix('UNIT - CNV A1 ').replace('SovietAntiInfantryInfantry', '')
            title = f'A1 - Molotov {label}'
            if not any(s.name == title for s in m.scripts):
                m.scripts.append(Script(title, [('NAMED_NOT_DESTROYED', man), at],
                    [('NAMED_USE_COMMANDBUTTON_ABILITY', man, MOLOTOV)]
                    + self.ctx.order('attack', [man], target, side)))
        return orders

    def troops(self, names):
        """A1's reserve counts only its listed troops near the fortress, once as the convoy leaves."""
        m = self.m
        total, sampled = 'A1 Fort Troops', 'A1 Fort Troops Sampled'
        area = self.area('fort_support')
        gate = self.cond('车队.出发')[0] + [('FLAG', sampled, 0)]
        m.scripts.append(Script('A1 - Reset reserve count', gate, [('SET_COUNTER', total, 0)]))
        for j, name in enumerate(names):
            template = self.unit(name.strip())
            m.spawns.add(template)
            for n in range(1, 4):  # each successful >= comparison contributes one, capped at the aid threshold
                condition = ('PLAYER_HAS_COMPARISON_UNIT_TYPE_IN_TRIGGER_AREA', m.player('p1'), 3, n, template, area)
                m.scripts.append(Script(f'A1 - Reserve count {j + 1}.{n}', gate + [condition],
                                        [('INCREMENT_COUNTER', 1, total)]))
        m.scripts.append(Script('A1 - Latch reserve count', gate, [('SET_FLAG', sampled, 1)]))
        return total

    def compile(self):
        m = super().compile()
        # Bind the plan's named areas to their exported polygons, including the convoy device's exit.
        regions = getattr(m.map, 'REGIONS', {})
        m.areas.update({name: list(regions[name]) for name in m.areas.keys() & regions.keys()})
        if 'convoy_escape' in m.map.SITES:      # the trucks get away on the Golden Gate deck, past the toll
            cv, escape = self.devices['车队'].cv, m.where('convoy_escape')
            m.waypoints[cv.exit] = m.site('convoy_escape')
            m.areas[cv.exit_area] = square(escape.x, escape.y, escape.r)
        # The generated map supplies the mesh and frontage. The plan owns the script names and sides.
        if strongpoints := getattr(m.map, 'STRONGPOINTS', {}):
            placed = {o.name: o for o in m.objects if o.name}
            replacements = {}
            for role, obj in strongpoints.items():
                if role in m.cast and (new := placed.get(m.role(role).name)) is not None:
                    if (new.x, new.y) != (obj.x, obj.y):
                        raise plan.PlanError(f'{role}: map strongpoint moved from its plan site')
                    m.role(role).template = new.template = obj.template
                    new.angle = obj.angle
                    replacements[obj.name] = new
            m.map.OBJECTS = [o for o in m.map.OBJECTS if o.name not in replacements]
            m.map.STRONGPOINTS = {key: replacements.get(obj.name, obj) for key, obj in strongpoints.items()}
        if m.map.__name__ == 'maps.a1old':
            # The breakable plug belongs to the mission. The generator checks the opening after it is blown.
            template = 'SovietWallSegmentPiece'
            gates = [m.role(part) for part in ('gate_s', 'gate', 'gate_n')]
            plug = {gate.name for gate in gates}
            for gate in gates:
                gate.template = template
            for obj in m.objects:
                if obj.name in plug:
                    obj.template = template
        self.when('Gate flanks', '摧毁 gate', [('NAMED_DELETE', m.role(p).name) for p in ('gate_s', 'gate_n')])
        convoy = self.devices['车队']
        paths = getattr(m.map, 'PATHS', None)
        for j, flag in enumerate(convoy.go, 1):
            role = m.role(f'truck {j}')
            lane = f'A1 Toll Road {j}'
            stop = f'toll_stop_{j}'
            if paths is None:
                route = ('gate_north', 'toll_lane', stop)
                m.waypoint(stop, f'A1 Toll Stop {j}', 'toll_lane', 0, (j - 2) * 25)
            else:
                route = paths[lane]
                m.waypoint(stop, f'A1 Toll Stop {j}', stop)
            m.path(lane, *(self.mark(point) for point in route))
            # the lane through the jam to the toll, once; the device's roll to the exit only after 车队.继续
            k, roll = next((k, s) for k, s in enumerate(m.scripts) if s.name == f'CNV A1 - Roll {j}')
            m.scripts.insert(k, Script(f'CNV A1 - Lane {j}', [('FLAG', flag, 1), ('FLAG', convoy.halted, 0)],
                                       [a for a in roll.do if a[0] == 'UNIT_SET_TEAM'] +
                                       [('NAMED_FOLLOW_WAYPOINTS', role.name, lane)]))
            roll.when = roll.when + [('FLAG', convoy.resumed, 1)]
            safe = next(s for s in m.scripts if s.name == f'CNV A1 - Safe {j}')    # Berezin's trucks: no escort's
            safe.do = [a for a in safe.do if not (a[0] == 'SET_FLAG' and a[1].startswith('CNV_A1_Show_'))]  # notice
        for part in ('spy_start', 'spy_bend', 'spy_alley', 'spy_hill', 'spy_corner', 'spy_return', 'forward_mouth',
                     'gate_main', 'forward_rally'):
            self.mark(part)
        return m


def mission(name='CampA1', map_name=None):
    data = plan.load('a1')
    if map_name is not None:
        data = {**data, '地图': map_name}
    if data.get('地图') == 'a1old':
        devices = data['机关']
        data['机关'] = {**devices, '车队': {**devices['车队'], '速度': A1OLD_CONVOY_SPEED}}
    return A1Compiler(data, name).compile()


def probe_scene():
    from maps import a1old

    m = Mission(name='A1Old214', map=a1old, units=[])
    a1old.MAP.add_map_units(m)
    m.waypoint('st_p6', 'A1 Probe st_p6', 'st_p6')
    mark = m.mark('st_p6')
    m.views[mark] = view_rect([m.map.BORDERS['whole']])
    m.scripts.append(Script('Probe opening camera', [], [('MOVE_CAMERA_TO', mark, 0.5, 0.0, 1.0, 1.0)]))
    return m


MISSION = {'a1': mission, 'a1old': lambda: mission('CampA1Old', 'a1old'), 'a1old214': probe_scene}
