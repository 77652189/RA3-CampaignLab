"""Compile A1's plan, with its fortress reserve, street waves and convoy route."""
import plan
from parts import Script, square


MOLOTOV = 'Command_ToggleMolotovCocktailSpecialPower'


class A1Compiler(plan.Compiler):
    def action(self, action):
        if isinstance(action, dict) and action.get('揭开') == 'p6_gate_reveal':
            name = action['揭开']
            self.m.areas[name] = square(*self.m.site(name), self.m.where(name).r)
            return [('MAP_REVEAL_PERMANENTLY_IN_TRIGGER', name, self.m.player('p1'), name)]
        return super().action(action)

    def orders(self, spec, names, wave, side='s1'):
        if spec not in (self.d.get('进攻') or []):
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
        self.when('Gate flanks', '摧毁 gate', [('NAMED_DELETE', m.role(p).name) for p in ('gate_s', 'gate_n')])
        convoy = self.devices['车队']
        for j, flag in enumerate(convoy.go, 1):
            role = m.role(f'truck {j}')
            lane = f'A1 Toll Road {j}'
            stop = f'toll_stop_{j}'
            m.waypoint(stop, f'A1 Toll Stop {j}', 'toll_lane', 0, (j - 2) * 25)
            m.path(lane, self.mark('gate_north'), self.mark('toll_lane'), m.mark(stop))
            roll = next(s for s in m.scripts if s.name == f'CNV A1 - Roll {j}')
            roll.when = [('FLAG', flag, 1)]
            roll.once = True
            roll.do = [a for a in roll.do if a[0] == 'UNIT_SET_TEAM']
            roll.do.append(('NAMED_FOLLOW_WAYPOINTS', role.name, lane))
        for part in ('spy_start', 'spy_bend', 'spy_alley', 'spy_hill', 'spy_corner', 'spy_return', 'forward_mouth',
                     'gate_main', 'forward_rally'):
            self.mark(part)
        return m


def mission(name='CampA1'):
    return A1Compiler(plan.load('a1'), name).compile()


MISSION = {'a1': mission}
