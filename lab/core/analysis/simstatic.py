r"""Every way a level could go, without running it (the plan simulator's static half, sim.py the running one): which
scripts can ever fire, so which phases can be reached, whether the level can be won and lost, which objectives can
be done -- and the wiring: flags, timers and counters waited on that no script sets.

What can happen is grown to a fixed point over the mission as built (parts.merged): a flag's possible values (0 at
the start, and each value a script that can fire sets), the timers some firable script starts, the counters one
changes, the objects that are there or some firable script makes, the objectives' statuses. A script can fire when
each of its conditions could hold, each taken alone (more than can really happen: two conditions that never hold at
once still pass). The world's own conditions -- a named object destroyed, one in an area, a count of a type -- could
hold whenever the object can be there: the player can take it anywhere, kill anything. So a script reported never
firing really never fires; one reported firing might still never fire in play (sim.py shows how it goes).

  python -I -X utf8 lab/core/analysis/simstatic.py <level> [--check <check>]
"""
import argparse
import os
import re
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [p for p in (HERE, os.path.join(os.path.dirname(HERE), 'campaign')) if p not in sys.path]

from modkit import parts  # noqa: E402
from simhost import sim  # noqa: E402

LEVEL_NAMES = ('easy', 'normal', 'hard')
CREATES = ('CREATE_NAMED_ON_TEAM_AT_WAYPOINT', 'CREATE_NAMED_ON_TEAM_AT_WAYPOINT_WITH_ORIENTATION')


class Reach:
    def __init__(self, mm, level):
        self.mm, self.level = mm, level
        self.flags = {}                         # name -> possible values
        self.timers, self.counters, self.set_to = set(), {}, {}   # counters: name -> {'+', '-'}; set_to: values
        self.objects = {o.name for o in list(getattr(mm.map, 'OBJECTS', [])) + mm.objects if o.name}
        self.templates = {o.template.lower() for o in list(getattr(mm.map, 'OBJECTS', [])) + mm.objects}
        self.status = {}                        # objective -> possible statuses
        self.fires = set()
        self.makers = {mm.map.PLAYERS['p1']} | {a[0] for s in mm.scripts for n, *a in s.do
                                                if n in ('UNIT_AI_TRANSFER_ALL', 'SKIRMISH_AI_MAKE_BASE')}
        scripts = [s for s in mm.scripts if s.levels[level]]
        grew = True
        while grew:
            grew = False
            for s in scripts:
                if s.name not in self.fires and all(self.could(c) for c in s.when):
                    self.fires.add(s.name)
                    for name, *a in s.do:
                        self.effect(name, a)
                    grew = True
        self.scripts = scripts

    def values(self, f):
        return self.flags.get(f, {0})

    def counter_could(self, name, op, v):
        ch = self.counters.get(name, set())
        vals = {0} | self.set_to.get(name, set())
        if any(sim.CMP[op](x, v) for x in vals):
            return True
        if '+' in ch and op in (2, 3, 4, 5) and v >= 0:
            return True
        if '-' in ch and op in (0, 1, 2, 5):
            return True
        return False

    def could(self, c):
        c = list(c)
        neg = c and c[-1] == parts.NOT
        name, a = c[0], (c[1:-1] if neg else c[1:])
        if name == 'FLAG':
            vals = self.values(a[0])
            return any(v != int(a[1]) for v in vals) if neg else int(a[1]) in vals
        if neg:
            return True                         # not yet / not there: possible somewhere along the way
        if name == 'TIMER_EXPIRED':
            return a[0] in self.timers
        if name == 'COUNTER':
            return self.counter_could(a[0], a[1], a[2])
        if name in ('NAMED_DESTROYED', 'NAMED_NOT_DESTROYED', 'NAMED_INSIDE_AREA', 'NAMED_OUTSIDE_AREA',
                    'UNIT_HEALTH', 'NAMED_ATTACKED_BY_PLAYER'):
            return a[0] in self.objects
        if name in ('NAMED_OWNED_BY_PLAYER', 'NAMED_DISCOVERED'):
            return a[1] in self.objects
        if name in ('PLAYER_HAS_OBJECT_COMPARISON', 'PLAYER_HAS_COMPARISON_UNIT_TYPE_IN_TRIGGER_AREA'):
            needs = sim.CMP[a[1]](0, a[2]) is False
            # the player and a skirmish AI make things in play no script makes (an engineer's ice, a factory's
            # tanks): theirs could be there
            return not needs or a[3].lower() in self.templates or a[0] in self.makers
        return True

    def effect(self, name, a):
        if name == 'SET_FLAG':
            self.flags.setdefault(a[0], {0}).add(int(a[1]))
        elif name in ('SET_MILLISECOND_TIMER', 'SET_RANDOM_MSEC_TIMER'):
            self.timers.add(a[0])
        elif name == 'SET_COUNTER':
            self.set_to.setdefault(a[0], set()).add(a[1])
        elif name in ('INCREMENT_COUNTER', 'DECREMENT_COUNTER'):
            self.counters.setdefault(a[1], set()).add('+' if (name == 'INCREMENT_COUNTER') == (a[0] > 0) else '-')
        elif name in ('SET_UNIT_HEALTH_PERCENTAGE_TO_COUNTER', 'SET_PLAYER_OWNERSHIP_OF_TYPE_COUNTER',
                      'SET_PLAYER_MONEY_TO_COUNTER', 'SET_COUNTER_TO_COUNTER', 'COUNTER_MATH_COUNTER',
                      'COUNTER_MATH_VALUE'):
            k = (a[2] if name == 'SET_PLAYER_OWNERSHIP_OF_TYPE_COUNTER' else
                 a[0] if name in ('SET_COUNTER_TO_COUNTER', 'COUNTER_MATH_COUNTER', 'COUNTER_MATH_VALUE') else a[1])
            self.counters.setdefault(k, set()).update('+-')
        elif name in CREATES:
            self.objects.add(a[0])
            self.templates.add(a[1].lower())
        elif name == 'SET_MISSION_OBJECTIVE_STATUS':
            self.status.setdefault(a[0], set()).add(a[1])


def wiring(mm):
    """Flags, timers, counters some condition waits on that no script (firable or not) ever sets."""
    set_f, set_t, set_c = set(), set(), set()
    for s in mm.scripts:
        for name, *a in s.do:
            if name == 'SET_FLAG':
                set_f.add(a[0])
            elif name in ('SET_MILLISECOND_TIMER', 'SET_RANDOM_MSEC_TIMER'):     # a random time: 'from ~ to'
                set_t.add(a[0])
            elif name in ('SET_COUNTER',):
                set_c.add(a[0])
            elif name in ('INCREMENT_COUNTER', 'DECREMENT_COUNTER'):
                set_c.add(a[1])
            elif name in ('SET_UNIT_HEALTH_PERCENTAGE_TO_COUNTER', 'SET_PLAYER_MONEY_TO_COUNTER'):
                set_c.add(a[1])
            elif name == 'SET_PLAYER_OWNERSHIP_OF_TYPE_COUNTER':
                set_c.add(a[2])
            elif name in ('SET_COUNTER_TO_COUNTER', 'COUNTER_MATH_COUNTER', 'COUNTER_MATH_VALUE'):
                set_c.add(a[0])
    out = []
    for s in mm.scripts:
        for c in s.when:
            c = [x for x in c if x != parts.NOT]
            if c[0] == 'FLAG' and c[1] not in set_f and int(c[2]) != 0:
                out.append(f'{s.name}: 等旗标 {c[1]} = {c[2]}，没有脚本设它')
            elif c[0] == 'TIMER_EXPIRED' and c[1] not in set_t:
                out.append(f'{s.name}: 等计时 {c[1]}，没有脚本开它')
            elif c[0] == 'COUNTER' and c[1] not in set_c and not sim.CMP[c[2]](0, c[3]):
                out.append(f'{s.name}: 等计数 {c[1]}，没有脚本改它')
    return sorted(set(out))


DETOUR_LIMIT = 1400.0               # a way round longer than this the game does not take (docs/engine/pathing.md 1: 1 400 does,
BENT = 1.5                          # 1 800 does not); only a way that bends round something counts: longer than this x the straight
                                    # (measured: 1 400 round for 400 straight; a long straight way is not what was measured)
TEAM_MOVES = ('MOVE_TEAM_TO', 'ATTACK_MOVE_TEAM_TO')


def long_detours(mm, ground=None):
    """Whole-team moves whose way round, over the map's passable cells, is longer than DETOUR_LIMIT and bends (BENT x the
    straight line): the units would stop partway (pathing.md 1). Where the team starts is known when the same script
    makes its units at a waypoint, or they stand named in the map (where placed); other orders are not looked at.
    Returns lines naming the script, the team, the straight and the way lengths and the surface."""
    import math

    import engine.data.units as simunits
    ground = ground or sim.Ground(mm.map)
    own = {u.id: u.xml for u in mm.units}
    placed = {o.name: o for o in mm.objects if o.name}
    out = []
    for s in mm.scripts:
        if s.name.startswith('Test'):
            continue
        made, members = {}, {}
        for name, *a in s.do:
            if name in CREATES:
                made[a[0]] = (a[1], a[3])
                members.setdefault(a[2], []).append(a[0])
            elif name == 'UNIT_SET_TEAM':
                members.setdefault(a[1], []).append(a[0])
            elif name in TEAM_MOVES and a[1] in mm.waypoints:
                goal, seen = mm.waypoints[a[1]], set()
                for obj in members.get(a[0], []):
                    if obj in made and made[obj][1] in mm.waypoints:
                        tmpl, start = made[obj][0], mm.waypoints[made[obj][1]]
                    elif obj in placed:
                        tmpl, start = placed[obj].template, (placed[obj].x, placed[obj].y)
                    else:
                        continue
                    st = simunits.stats(tmpl, own)
                    surf = 'both' if st['surface'] == 'both' else st['surface']
                    if surf == 'air' or 'STRUCTURE' in st['kinds'] or (surf, start, goal) in seen:
                        continue
                    seen.add((surf, start, goal))
                    path = ground.route(surf, start, goal)
                    if not path:
                        continue
                    way = sum(math.hypot(q[0] - p[0], q[1] - p[1]) for p, q in zip([start] + path, path))
                    line = math.hypot(goal[0] - start[0], goal[1] - start[1])
                    if way > DETOUR_LIMIT and way > BENT * line:
                        out.append(f'{s.name}: {name} {a[0]} to {a[1]}: {way:.0f} round for {line:.0f} straight ({surf}); '
                                   f'over {DETOUR_LIMIT:.0f} the game stops partway: order it by legs (pathing.md 1)')
    return sorted(set(out))


def landings(mm, ground=None):
    """Amphibious units (surface 'both': the Riptide, the Bullfrog, the Ghost King's boats) in the mission -- placed in the
    map or made at a waypoint by a script -- that cannot reach, over water and land, a dry published site: the banks are
    steep (platmap.apply blocks ground steeper than STEEP, and a bank is 22..35 a cell unless a Ramp is cut), so an
    amphibian leaves the water only at a slip (docs/story/handoff-phase4.md, A5 2026-11-04: the Riptide that was to
    carry the beacon across could not land anywhere). Sites no ground unit can stand on (the air's, a cliff's top
    nobody climbs to) are not asked for: only land that touches the water (a land mass cut off by cliffs and away from
    the water is no landing's business). Returns lines naming the unit's template and start and the sites it cannot reach."""
    import numpy as np
    from scipy import ndimage

    import engine.data.units as simunits
    ground = ground or sim.Ground(mm.map)
    own = {u.id: u.xml for u in mm.units}
    sites = getattr(mm.map, 'SITES', {})
    land, _ = ndimage.label(ground.grids['ground'])
    coast = set(np.unique(land[ndimage.binary_dilation(ground.grids['water'], iterations=3) & (land > 0)]))
    dry = {k: (s.x, s.y) for k, s in sites.items()
           if ground.grids['ground'][ground.cell(s.x, s.y)] and land[ground.cell(s.x, s.y)] in coast}
    starts = {}
    for o in mm.objects:
        if o.template and (o.x, o.y) != (0, 0):
            starts.setdefault(o.template, (o.x, o.y))
    for s in mm.scripts:
        if s.name.startswith('Test'):
            continue
        # a 载 wave (plan.ferry): its men go into the transport in the frame they are made, and the transport throws
        # them and is sent off -- neither ever lands from that waypoint
        ferried = {a[0] for name, *a in s.do if name == 'NAMED_GARRISON_SPECIFIC_BUILDING_INSTANTLY'}
        ferried |= {a[0] for name, *a in s.do if name == 'NAMED_USE_COMMANDBUTTON_ABILITY_AT_WAYPOINT'
                    and 'EjectPassengers' in a[1]}
        for name, *a in s.do:
            if name in CREATES and a[3] in mm.waypoints and a[0] not in ferried:
                starts.setdefault(a[1], mm.waypoints[a[3]])
    out = []
    for tmpl, start in starts.items():
        st = simunits.stats(tmpl, own)
        if st['surface'] != 'both' or 'STRUCTURE' in st['kinds']:
            continue
        lost = sorted(k for k, p in dry.items() if ground.route('both', start, p) is None)
        if lost:
            out.append(f'{tmpl} from ({start[0]:g}, {start[1]:g}) cannot reach: {", ".join(lost)}')
    return out


def report(m, t=None):
    """The lines: per difficulty, what can never happen; the wiring once."""
    mm = parts.merged(m, t)
    tag = next((re.match(r'CNV (\w+) - ', s.name).group(1) for s in mm.scripts if re.match(r'CNV (\w+) - ', s.name)),
               None)
    out, seen = [], {}
    for lv in range(3):
        r = Reach(mm, lv)
        # a cap of 0 (plan 上限: none at all) is never lifted: its 'off' script waits for fewer than 0 -- as meant
        never = [s.name for s in r.scripts if s.name not in r.fires and not
                 (s.name.endswith(' off') and any(c[0] == 'PLAYER_HAS_OBJECT_COMPARISON' and c[2] == 0 and c[3] == 0
                                                  for c in s.when))]
        phases = sorted({f for f in {f for s in mm.scripts for n, *a in s.do if n == 'SET_FLAG'
                                      for f in [a[0]]} if tag and re.fullmatch(f'CNV_{tag}_Phase_\\d+', f)})
        lost_phases = [f for f in phases if 1 not in r.values(f)]
        ends = [s for s in r.scripts if s.name in m.endings]
        won = [s.name for s in ends if s.name in r.fires and any(n == 'SET_FLAG' and a[0] == sim.WON
                                                                 for n, *a in s.do)]
        lose = [s.name for s in r.scripts if s.name in r.fires and any(n == 'SET_FLAG' and a[0] == sim.LOST
                                                                       for n, *a in s.do)]
        mains = [g.name for g in m.objectives if not g.bonus]
        ticked = {a[0] for s in mm.scripts for n, *a in s.do if n == 'SET_MISSION_OBJECTIVE_STATUS' and a[1] == 2}
        undone = [g for g in mains if g in ticked and 2 not in r.status.get(g, set())]
        unticked = [g for g in mains if g not in ticked]
        lines = []
        lines.append('能赢' if won else '问题：赢不了，没有一条胜利脚本能触发')
        lines.append('能输' if lose else '注意：输不了，没有一条失败脚本能触发（没有失败条件，或者接不上）')
        if lost_phases:
            lines.append('问题：永远到不了的段：' + '、'.join(lost_phases))
        if undone:
            lines.append('问题：永远完成不了的主目标：' + '、'.join(undone))
        if unticked:
            lines.append('问题：没有脚本给它打勾的主目标（赢的时候也不打）：' + '、'.join(unticked))
        if never:
            lines.append(f'永远触发不了的脚本 {len(never)} 条：' + '；'.join(never[:12]) + ('……' if len(never) > 12 else ''))
        key = tuple(lines)
        if key in seen:
            seen[key].append(LEVEL_NAMES[lv])
            continue
        seen[key] = [LEVEL_NAMES[lv]]
    for lines, lvs in seen.items():
        out.append(f'[{"/".join(lvs)}] ' + lines[0] + '；' + lines[1])
        out += ['  ' + x for x in lines[2:]]
    w = wiring(mm)
    out.append('接线：' + ('没发现等了却没人设的旗标、计时、计数' if not w else f'{len(w)} 处'))
    out += ['  ' + x for x in w[:20]]
    d = long_detours(mm)
    out.append('绕路：' + ('没发现要绕过 1400 的整队移动' if not d else f'注意：{len(d)} 处整队移动要绕很远，游戏会走到半路停下'))
    out += ['  ' + x for x in d[:20]]
    lz = landings(mm)
    out.append('上岸：' + ('两栖单位都能上岸到每处靠水的地点' if not lz else f'问题：{len(lz)} 处两栖单位上不了岸（岸太陡，要开滑道）'))
    out += ['  ' + x for x in lz[:20]]
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('name')
    ap.add_argument('--check', default='')
    a = ap.parse_args()
    from modkit import build
    m, t, _ = build.resolve(a.name, a.check)
    print('\n'.join(report(m, t)))


if __name__ == '__main__':
    main()
