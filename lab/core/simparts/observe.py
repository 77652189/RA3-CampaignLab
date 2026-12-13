"""观测 (a_sim_split_plan cluster 2): the threat and what the player has seen, sampled through a run; the report."""
import math

import numpy as np

from modkit import parts
import terrain_rules
from engine.kernel import factory as kernel_factory
import engine.objects.heal as simheal
from engine.world.handle import GRID, mmss

NEAR = 800.0                    # an enemy this close to something of the player's is a threat (the tension curve)

# what the simulator assumes of the engine ("待对齐清单"): printed with every run that leans on one of them. Settled
# by the Generals / Zero Hour source (docs/engine/script-semantics.md, the section given) unless marked 未对齐: those
# the source cannot tell for RA3, for the bench to settle last
ALIGN = {**kernel_factory.align(), **simheal.ALIGN,     # the kernel modules' own lines, the area heal's
    'levelup': '部分对齐：创建升级触发升阶、移除重给、等级伤害/血量、英雄射程RANGE125%及幻影英雄离散射速120%有效周期25→20帧（engine_levelup a/b/c、engine_leveldamage a、engine_levelhealth a/b、engine_levelrange a、engine_levelrate a）；其他武器射速、计时分段、其余等级属性与经验成长未模拟',
    'protocols': '未对齐: protocol points as the program keeps them (simtech.py: rank experience 1 a second, 360 a '
                 'rank, the cap, the set-points rule; bench 11-08 engine_protocol pts / ailock); kill experience x the '
                 'red alert multiplier (engine_threatxp); a computer player spends its points at once on a protocol of its '
                 'faction, which one a guess (its personality\'s choice: engine line B)',
    'timer unset': 'TIMER_EXPIRED of a timer never set: false (源码 3)',
    'destroyed unborn': 'NAMED_DESTROYED / NAMED_NOT_DESTROYED of a named object never made: both false (源码 4.2)',
    'deleted': 'NAMED_DELETE: destroyed for NAMED_DESTROYED from the next frame, never "attacked" (源码 4.2)',
    'kind all players': '未对齐（红警3与《将军》不同）: PLAYER_HAS_COMPARISON_UNIT_KIND_IN_TRIGGER_AREA counts every '
                        'player\'s objects, the scenery\'s buildings too (bench 2026-10-25 probe/count; the Generals '
                        'source counts the one player\'s only)',
    'units in area': 'SKIRMISH_PLAYER_HAS_UNITS_IN_AREA: any object of that player, buildings and the still too (源码 '
                     '4.1)',
    'discovered': '未对齐: NAMED_DISCOVERED: inside the player\'s sight (vision / shroud range) or a reveal; on the '
                  'bench 2026-10-27 (sight look) it read 1 for every target, 400 off too (the source: ALWAYS_VISIBLE '
                  'objects and ones out of the partition count as clear -- a guess why)',
    'group move': 'units ordered together stop apart, each where it stood from the one nearest the goal (cut to 6 '
                  'radii) on a free spot (Generals AIGroup::groupMoveToPosition; RA3 not read)',
    'column march': '3+ infantry sent together stop in a block, ceil(sqrt(n)) files 40 apart, rows 40 back from the '
                    'point, turned with the way in (bench 2026-11-17 engine_column; simpath.block)',
    'death linger': 'a death no SlowDeath takes is gone from areas and counts the next reading, LINGER 0 (2026-10-28 '
                    'probe death); one its DieMuxData takes lies its DestructionDelay (E228; 源码 4.2)',
    'both endings': '未对齐: won and lost in one frame: Generals runs the frame\'s later scripts and takes the last; '
                    'RA3\'s "Mission Won" / "Mission Lost" flags are its own (源码 4.5)',
    'inverted': 'a NOT condition is read off a flag two every-frame scripts first in the list keep (parts.unnot), so '
                'it sees the frame\'s top (bench engine_toggle 第四行 1001) -- the game ignores the inverted bit of a .map\'s own scripts (bench 2026-10-29, '
                'probe align; retail\'s scripts are compiled into the stream)',
    'frame rate': 'the scripts run in the public executor (engine/script/executor.py, script-semantics.md): 15 frames a '
                  'second (bench 10-28 probe align), a timer ceil(seconds x 15) frames counted down before the scripts, '
                  'counters and timers in one table (源码 3); units move and fight once a DT tick, on its first frame',
    'engine model': 'the scripts run in the engine line\'s script engine model (ADR 0019 layer 1: RA3-EngineModel '
                    'ra3model/scripts.py, labpaths.ENGINE_MODEL): 15 frames a mission second, a timer ceil(seconds x '
                    '15) frames counted down before the scripts, counters and timers in one table, ENABLE_SCRIPT arms '
                    'a fired once-script again, a NOT read off the flags parts.unnot writes (as the game runs them); '
                    'units move and fight once a DT tick, on its first frame',
    'difficulty side':'未对齐: a script\'s difficulty bits are taken at the level the run is given; the game takes '
                       'the difficulty of the side the script list belongs to, that side\'s AI\'s if it has one '
                       '(源码 1) -- which side our scripts belong to is to check',
    'border reveal': 'a permanent reveal made before MAP_SWITCH_BORDER covers the new ground too (bench 2026-10-28, '
                     'probe reveal; the Generals source says the two go badly together: 源码 4.4)',
    'ra3 only': '未对齐: actions RA3 has and Generals does not, as we understand them (源码 6): ',
    'superweapon': 'a script\'s superweapon cast (SUPERWEAPON_HITS rows, CURTAIN): fires though the power is not '
                   'charged (bench engine_super p / q), but not again in the reload its own last cast started '
                   '(bench engine_scripts8b pdis; INFERRED rule)',
    'unpack': 'NAMED_USE_COMMANDBUTTON_ABILITY_AT_WAYPOINT with a ReplaceSelfSpecialAbility button (an MCV, a Japanese '
              'egg): it drives to the point, 6 frames after it is there the replacement stands there with its name and '
              'health share (bench engine_unpack mcv / egg, engine_build a)',
    'special power': 'NAMED_FIRE_SPECIAL_POWER_AT_WAYPOINT / NAMED_USE_COMMANDBUTTON_ABILITY: logged, no effect '
                     '(a jump, a carrier\'s drop: the device\'s own scripts say what follows)',
    'ai': 'a skirmish AI (UNIT_AI_TRANSFER_ALL, SKIRMISH_AI_*): woken and logged; what it builds and when it '
          'attacks is not simulated (bench 2026-10-27 aistep: it may never build a kind it is let to)',
    'freeze': 'the cryo beam (SecondaryDamageNugget, engine/modules/freeze.py): its Amount a shot (x RATE_OF_FIRE) adds to '
              'the target\'s cold, DissipateAmount comes off a second (spread over the second), held up to '
              'MaxDamageClampScaler x max health; the highest EffectInfo Fraction x max health reached hangs its '
              'modifier (0.2 .. 0.8: speed and rate of fire 80 .. 20 %), 1.0 freezes: UNDER_FROZEN, stopped and '
              'silent (OnEnterDisable), the ArmorSet of Conditions SECONDARY_DAMAGE (CryoBeamFrozenArmor, Default '
              '90000 %: any hit breaks it), DIE_ON_ENTER kills. INFERRED from the SDK data (the tracker\'s update '
              'not read in the program, not benched): Fraction of max health, only the highest step\'s modifier, '
              'no armour on the Amount, the Iron Curtain keeps it off',
    'modifier': 'attribute modifiers (simunits.effect, simmodifier.modify / aura_tick) from upgrades held and aura objects '
                'near: SPEED x speed, RANGE x weapon range only, VISION x sight, INVULNERABLE + UNDER_IRON_CURTAIN '
                'no damage, a Duration runs out (bench docs/engine/upgrades.md 1, 2, 4); an aura hangs its modifier '
                'on its filter\'s units within Range for the Duration, IN_STASIS stops, silences, shields (5: the '
                'stasis zone). INFERRED: ARMOR / DAMAGE_MULT / RATE_OF_FIRE x damage (weapons.md, read), '
                'StatusBitsUpgrade, NON_AUTOACQUIRABLE not taken by itself, the aura edge by centre. Not read: '
                'modifiers a ToggleState or a weapon nugget hangs',
    'assemble': 'NAMED_FIRE_SPECIAL_POWER_AT_WAYPOINT to a unit with an AssembleStructureSpecialAbilityUpdate for it '
                '(the ice engineer): he walks till within its StartAbilityRange of the spot, stops, and the structure '
                'is made there the next frame (bench 2026-11-07 engine_life: within range, the core one frame after '
                'the order). A script\'s cast heeds neither the power\'s reload nor its placing rules (bench '
                '2026-11-07 engine_skill: again 8 s into a 20 s reload, 20 from a tank, on a cliff, in the sea -- '
                'all built), it starts the reload anew. The player\'s click (Sim.order_power) is refused while '
                'reloading, off pathable ground, within ForbiddenObjectRange of an object (INFERRED: not measured). '
                'Not modelled: his being busy while it builds',
    'capture': 'NAMED_USE_COMMANDBUTTON_ABILITY_ON_NAMED Command_CaptureBuilding: at its side the building changes hands, '
               'a deposit building pays its bonus then its amount each interval (R4, bench 2026-11-07 a4 derrick)',
    'nearest ref':'SET_REF_TO_NEREST_TEAM_OF_UNNAMED_TYPE_OWNED_BY_PLAYER: the unnamed one nearest the team\'s middle (R2, bench 2026-11-07 engine_ref)',
    'create unnamed': '未对齐: CREATE_UNNAMED_ON_TEAM_AT_WAYPOINT (_WITH_ORIENTATION): the named one\'s maker without a '
                      'name, a new object each run, on the team (RA3 1.13: the same three calls as the named one); '
                      'not benched',
    'nearest ref any': '未对齐:SET_REF_TO_NEREST_TEAM_OF_TYPE_OWNED_BY_PLAYER: as the unnamed one\'s (nearest ref), '
                       'named objects too; not read, not benched',
    'team destroyed': '未对齐: TEAM_DESTROYED: no object of the team left, the dying counted (Generals '
                      'evaluateIsDestroyed; not read in RA3, not benched); a team nobody was ever in is not destroyed',
    'production': 'Sim.order_build (simproxy\'s player): BuildTime x 15 frames, paid frame by frame up to '
                  'ceil(cost x progress) (single-float progress), a frame it cannot pay does not go on, the unit out '
                  'DoorOpeningTime (10 frames) after it is full at UnitCreatePoint, walking to NaturalRallyPoint '
                  '(bench 2026-11-05 engine_production a-d); short of power (supply < demand: EnergyProduction of the '
                  'owner\'s living objects) 15 x trunc(BuildTime / f), f 0.3 to 0.5 (engine_production c / d). Not '
                  'modelled: the factory\'s veterancy',
    'power': 'PLAYER_EXCESS_POWER_COMPARE_VALUE: supply - demand of the player\'s living objects (EnergyProduction; '
             'not measured)',
    'attack': 'NAMED_ATTACK_NAMED: the attacker goes to its target; the fight is the script\'s (摧毁)',
    'guard': 'UNIT_GUARD_AREA: goes to the area\'s middle and stays',
    'bridge deck': 'a bridge is walkable deck from its start to its end object (BRIDGE_DECK wide); bench '
                   '2026-10-27 (reroute): a wall on a deck stops nobody',
    'health of the dead': 'SET_UNIT_HEALTH_PERCENTAGE_TO_COUNTER of a dead object: 0 in the frame a script killed it '
                          '(bench 2026-10-28, probe death), else the counter keeps its last value (bench 11-09 '
                          'pend_scripts9 rel; engine_float / engine_spawn / engine_super)',
    'combat': '未对齐: the fight model -- each armed unit fires each weapon (its PRIMARY one a slot) at the nearest '
              'enemy in that weapon\'s range it can hit, damage per second (one clip, then the reload) x the '
              'target\'s armour percent (a type its armour does not name: 100 %); an attack-mover holds while it '
              'fights, a plain move goes on (stopped short of where it was sent, it holds its fire till its next '
              'order: held_up, bench 2026-11-07 a4 demoeng); the range is measured between the two bounding circles (R8, bench '
              '2026-11-07 engine_acquire: a Guardian 150 fires at a tank 180 off, centre to centre); '
              'no veterancy, no splash, no garrisons, no abilities; '
              'health, damage, range, rate, armour from SageXML (simunits.fight); a script\'s 摧毁 / 自动打掉 '
              'overrides it, 不打 turns it off -- to be tuned on the bench at the end. One rule measured: nobody '
              'fires at our ice walls unless ordered to (bench 2026-10-28, a4 hold: four tank busters let out '
              'behind plaza 2\'s ice left the 1500-health wall whole its 30 s; the fight model had it down in 7 s)',
    'acquire': 'an idle unit goes after the nearest enemy within its VisionRange plus the enemy\'s radius, fires, and '
               'walks back to where it stood (bench 2026-11-07 engine_acquire: a Guardian, vision 200, goes at 200 '
               'and 220, not at 240; guarding or attack-moving past at 260 / 400: nothing); the exact limit, and how '
               'near it stops (beyond 11.6 inside its reach at 200), are not read',
    'high ground': '未对齐: the discovery rule is the bench\'s (docs/engine/vision.md): a unit does not discover a '
                   'cell its own ShroudClearingHeight (default 50) or more above the one it stands on, cell by cell, '
                   'no line of sight (aircraft see anyhow); 高地不挡 turns it off. Not aligned: nobody fires at what '
                   'its side does not see, a bombarder that fired in the last FIRE_SEEN s is seen by all (guesses, '
                   'the design line\'s terrain card, docs/design/teardowns/terrain.md 2); a script\'s reveal that '
                   'shuts again (about 9 s by default) and ENEMY_SIGHTED (a range query: true on the high ground '
                   'where NAMED_DISCOVERED is not) are not modelled',
}


def describe(c):
    """A condition as one short line: FLAG(CNV_A4_Phase_2=1), NOT NAMED_DESTROYED(x)."""
    c = list(c)
    neg = c and c[-1] == parts.NOT
    args = [a[2] if isinstance(a, tuple) and len(a) == 3 else a for a in (c[1:-1] if neg else c[1:])]
    return ('NOT ' if neg else '') + f'{c[0]}(' + ', '.join(str(a) for a in args) + ')'


class ObservePart:
    def sample(self):
        """Every 10 seconds: the threat; every 30: what the player has seen (a check's counters: simloop.counters)."""
        if int(round(self.t)) % 10 == 0:
            # can the player hold: the enemy's fire within NEAR of the player's things against the player's own
            # there, and how much of the player's units' health is left (of all they ever had: the dead at 0,
            # units given later count from then)
            mine = [b for b in self.living() if b.owner == self.human]
            near = [b for b in self.living() if self.enemy(self.human, b.owner) and not b.scenery and b.speed > 0
                    and any(math.hypot(b.x - o.x, b.y - o.y) <= NEAR for o in mine)]
            foe = sum(w['dps'] for b in near for w in b.weapons)
            ours = sum(w['dps'] for b in mine for w in b.weapons
                       if any(math.hypot(b.x - e.x, b.y - e.y) <= NEAR for e in near))
            ever = [b for b in self.bodies.values() if b.owner == self.human and b.speed > 0]
            alive = {b.serial for b in mine}
            left = sum(b.hp for b in ever if b.serial in alive) /(sum(b.max_hp for b in ever) or 1.0)
            self.threat.append((self.t, len(near), foe, ours, left))
            if near and self.first_threat is None:
                b = min(near, key=lambda b: b.made_at)
                self.first_threat = (self.t, b)
        if int(round(self.t)) % 30 == 0:
            self.see()

    def see(self):
        g = self.ground.grids['both'] | self.ground.grids['ground'] | ~self.ground.grids['both']
        if self.known is None:
            self.known = np.zeros(g.shape, bool)
        if '_xy' not in self.__dict__:      # a cache (a run written back from a snapshot makes its own)
            self._xy = self.ground.world(tuple(np.mgrid[0:g.shape[0], 0:g.shape[1]]))
        x, y = self._xy
        if self.all_revealed():
            self.known[:] = True
        for rx, ry, r in list(self.reveals.values()) + self.peeking():
            self.known |= (x - rx) ** 2 + (y - ry) ** 2 <= r * r
        for b in self.living():
            if b.owner == self.human and b.vision:
                seen = (x - b.x) ** 2 + (y - b.y) ** 2 <= b.vision ** 2
                if self.high and b.surface != 'air':
                    seen &= self.ground.zgrid[:seen.shape[0], :seen.shape[1]] <= self.ground.z(b.x, b.y) + terrain_rules.ours(b.clear_height)
                self.known |= seen
        rect = list(getattr(self.m.map, 'BORDERS', {'': (0, 0, 1e9, 1e9)}).values())
        x0, y0, x1, y1 = rect[self.border] if self.border < len(rect) else rect[0]
        inb = (x >= x0) & (x <= x1) & (y >= y0) & (y <= y1)
        self.known_at.append((self.t, round(float((self.known & inb).sum()) * GRID * GRID / 1e6, 2)))

    def ending_line(self):
        if self.ending:
            how, t, by = self.ending
            return f'结局：{how}，{mmss(t)}（{by}）'
        head = f'结局：{mmss(self.t)} 内没有结束' if self.pending() else \
            f'结局：卡住，{mmss(self.t)} 以后什么都不会再发生'
        return head + '；还差：' + '；'.join(self.missing())

    def missing(self):
        """What each ending (win / lose script) still waits for: its conditions false now."""
        out = []
        for s in self.mm.scripts:
            if s.name in self.m.endings and s.levels[self.level]:
                false = [c for c in s.when if not self.holds(c)]
                out.append(f'{s.name} ← ' + ', '.join(describe(c) for c in false))
        return out or ['（这一关没有写输赢）']

    def report(self, every=False):
        """The ending, the timeline (units made in one tick folded into one line, a line said again and again
        given once with how often), the measures, what the run assumed."""
        out = [self.ending_line()]
        if every:
            out += [f'{mmss(t)} [{k}] {x}' for t, k, x in self.log]
        else:
            rows, made, again = [], {}, {}
            for t, k, x in self.log:
                if k == '出现':
                    if t not in made:
                        made[t] = []
                        rows.append([t, k, made[t]])
                    made[t].append(x)
                elif (k, x) in again:
                    again[(k, x)].append(t)
                else:
                    again[(k, x)] = [t]
                    rows.append([t, k, x])
            for t, k, x in rows:
                if k == '出现':
                    out.append(f'{mmss(t)} [出现] {len(x)} 个：{x[0]}' + ('……' if len(x) > 1 else ''))
                    continue
                ts = again[(k, x)]
                more = f'（又 {len(ts) - 1} 次，到 {mmss(ts[-1])}）' if len(ts) > 1 else ''
                out.append(f'{mmss(t)} [{k}] {x}{more}')
        out.append(self.metrics())
        if self.ra3_only:
            self.used.add('ra3 only')
        if self.used:
            out.append('待对齐（这次推演用到的假设）：' + '；'.join(
                ALIGN.get(k, k + '（未写说明）') + (', '.join(sorted(self.ra3_only)) if k == 'ra3 only' else '')
                for k in sorted(self.used)))        # an unwritten key still prints (tests/guards/test_align.py)
        if self.unmodeled:                  # Sim.unknown's names are among them
            out.append('这次碰到、模拟器没模拟的（Sim.unmodeled）：' + '；'.join(
                f'[{k}] {n}×{g["n"]}（{mmss(g["t"])} 起）{g["what"]}' for (k, n), g in self.unmodeled.items()))
        if self.areas.missing:
            self.guessed.add('地图里没有的区域（按空区域算）：' + ', '.join(sorted(self.areas.missing)))
        if self.guessed:
            out.append('数据里没有、用了默认值：' + '；'.join(sorted(self.guessed)))
        return out

    def metrics(self):
        def ratio(foe, ours):
            return '—' if not foe else ('∞' if not ours else f'{foe / ours:.1f}')
        peak = max(self.threat, key=lambda x: x[2], default=(0, 0, 0, 0, 1))
        curve = ' '.join(f'{mmss(t)}:{n}个/{ratio(foe, ours)}/{left:.0%}' for t, n, foe, ours, left in self.threat
                         if int(t) % 60 == 0)
        known = ' '.join(f'{mmss(t)}:{v:g}' for t, v in self.known_at if int(t) % 120 == 0)
        if self.first_death:
            t, b, by = self.first_death
            dead = f'第一次有单位阵亡 {mmss(t)}：{self.label(b)}（{self.who(b.owner)}），{self.label(by)} 打的'
        else:
            dead = '没有单位在交战里阵亡' + ('（不打）' if not self.combat else '')
        if self.first_threat:
            t, b = self.first_threat
            s = next((s for s in self.mm.scripts if s.name == b.made_by), None)
            why = f'由 {b.made_by} 造出（条件 {s.when}）' if s else '开局就在图上'
            first = f'第一股敌人 {mmss(t)} 到玩家 {NEAR:g} 以内：{self.label(b)}，{why}'
        else:
            first = '没有敌人走到玩家附近'
        return (f'张力（每分钟：玩家 {NEAR:g} 以内的敌人数 / 敌我火力比 / 玩家剩余血量）：{curve or "—"}；'
                f'敌方火力最猛 {mmss(peak[0])}，{peak[1]} 个、火力比 {ratio(peak[2], peak[3])}\n'
                f'已知区域（km²，每 2 分钟）：{known or "—"}\n{first}\n{dead}')
