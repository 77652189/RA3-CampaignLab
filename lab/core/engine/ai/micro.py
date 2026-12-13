"""The skirmish AI's micro view (B 12-07, work/re/sim_split/center_split_plan.md 二 step 4): a team as the
micro manager sees it (micro_team, its names, its toggles and dodge threats) and the outlets it fires and moves
through (fire_unit, dodge_move)."""
from collections import Counter
import xml.etree.ElementTree as ET

import engine.data.units as simunits
import engine.orders.micro as simmicro
from engine.ports import templates
from engine.ai.consts import reaches


class LockView:
    """micro.Team.lock (TOGGLE_LOCKDOWN, work/re/l/l4_toggle.md hint 9): the micro view's units and enemies back to
    objects. Rates are fight's (Brain.dps; INFERRED for the program's damage rates); a StateWeapon is its template's
    weapon; an enemy can attack while it holds a weapon (INFERRED)."""

    def __init__(self, brain):
        self.brain = brain

    def _body(self, x):
        b = self.brain.micro_body(x) or (self.brain.body_of(int(x.name)) if x.name.isdigit() else None)
        return b if b is not None and b.alive else None

    def _gun(self, u, name):
        b = self.brain.micro_body(u)
        got = b and self.brain.__dict__.get('_toggles', {}).get(b.template)
        return got[2].get(name) if got else None        # Brain.toggles_of's StateWeapons

    def rate(self, u, weapon, e):
        w, t = self._gun(u, weapon), self._body(e)
        return self.brain.dps([w], t) if w and t else 0.0

    def hits(self, u, weapon, e):
        w, t = self._gun(u, weapon), self._body(e)
        return bool(w and t and self.brain.observe.can_hit(w, t))

    def armed(self, e):
        t = self._body(e)
        return bool(t and t.weapons)

    def threat(self, e, m):
        t, v = self._body(e), self._body(m)
        return self.brain.dps(t.weapons, v) if t and v else 0.0


class Micro:
    """Brain's part (a mixin, methods as they were in core.py): the micro view and its outlets."""
    def toggles_of(self, b, powers, mc):
        """The ToggleStates (mc.parse_toggle) of the module b's first TOGGLE button presses, and the state it is in
        (the program takes a unit's first TOGGLE power, l4_toggle.md); ([], 0) without one. Was the miner's armour
        alone: the Peacekeeper's shield and the rest never switched (B 11-24, aidelaytog)."""
        cache = self.__dict__.setdefault('_toggles', {})
        if b.template not in cache:
            cache[b.template] = None
            c = next((c for c in self.host.command_set(b.template) if c in powers and powers[c].heuristic == 'TOGGLE'),
                     None)
            own = self.world.own
            power = c and simunits.command_power(c, own)
            blocks = list(templates.blocks(self.world.xml_of(b.template), 'ToggleStatusSpecialAbilityUpdate'))
            for i, (h, inner) in enumerate(blocks):
                if power and templates.attr(h, 'SpecialPowerTemplate') == power:
                    rules, table = mc.parse_toggle(ET.fromstring('<update>' + inner + '</update>')), simunits.weapon_table(own)
                    # each state's StateWeapon resolved (LockView: TOGGLE_LOCKDOWN rates them)
                    cache[b.template] = i, rules, {r.weapon: simunits._resolve(table[r.weapon], table)
                                                   for r in rules if r.weapon in table}
                    break
        got = cache[b.template]
        return ([], 0) if got is None else (got[1], b.toggle_at.get(got[0], 0))

    def micro_team(self, ai, frame, team):
        mc, sp = self.host.mod['micro'], self.host.mod['specials']
        powers = self.host.data_of('unit powers')
        units = []
        # the view's units -> the objects they were made of: the manager fires / moves this same batch right after
        # (MicroBlock.tick), so the outlets take the object, not a lookup of its name (same-name sweep S6b)
        self._micro_units = seen = []
        # the model keys its plans / dodges by name: two members of one name are told apart by serial (review 11-19
        # q P3 #3); a name alone in the team stays as it is -- unless an earlier object of this brain's view held it
        # (same-name sweep 11-19b N01: the model keeps a dodge job by (unit name, threat name), so a member or a
        # beacon made again under the old one's name got the old one's flight point)
        names = Counter(u.body.name for u in team.members)
        view = lambda b: self.view_name(b, names[b.name] > 1)  # noqa: E731
        # targeted (work/re/b/b1125_miner_selfdef.md): an enemy has the member as its target -- ordered or chased with
        # one of its weapons reaching it, or aimed at this tick (volleys not asked). INFERRED: any enemy the AI sees,
        # not only the team's hostile list; the reach is the program's third test read as range (bench airet: a
        # chaser out of reach raised the Peacekeeper's shield on the way home and one died, the bench's four live);
        # a weapon that cannot hit the member (a Bullfrog's flak at a Peacekeeper) does not count, nor for the member's
        # own target_reached (an Apollo by a Peacekeeper; review 134 P2, as Unit.engaged; no bench, INFERRED)
        foes, thing, memo = self.view.enemies, self.observe.is_thing, self.still()
        if ('aimed', frame) not in memo:       # once a frame for all the teams (the other brain orders between frames)
            memo['aimed', frame] = {t.serial for e in self.living() if e.owner in foes for t in
                                    (e.goal, getattr(e, 'chase', None)) if thing(t) and reaches(self.observe, e, t)} \
                | {pick.serial for pick, _, a in self.observe.firing() if a.owner in foes}
        aimed = memo['aimed', frame]
        for u in team.members:
            b = u.body
            reach = max((w.get('range') or 0.0 for w in b.weapons), default=0.0)
            t = self.aim_of(b, reach)
            toggles, at = self.toggles_of(b, powers, mc)
            units.append(mu := mc.Unit(view(b), (b.x, b.y), b.hp, b.max_hp,
                                 [powers[c] for c in self.host.command_set(b.template)
                                  if c in powers and simmicro.ready(self.world, b, c)],
                                 target=None if t is None else sp.Thing((t.x, t.y), t.kinds, 0, name=str(self.tid(t))),
                                 weapon_range=reach, cost=self.host.cost(b.template),
                                 damage=lambda behind, ahead, b=b: self.observe.expected_damage(b, behind, ahead, now=frame),
                                 toggles=toggles, toggle_index=at, targeted=b.serial in aimed,
                                 target_reached=t is not None and reaches(self.observe, b, t)))
            seen.append((mu, b))
        enemies = [sp.Thing((t.x, t.y), t.kindof, int(t.value), name=str(t.id)) for t in self.view.things
                   if t.owner in self.view.enemies]
        threats = []
        for b in self.living():
            if 'SKIRMISH_AI_ATTEMPT_TO_DODGE' not in b.kinds or b.owner not in self.view.enemies:
                continue
            # Bounded native-beacon contract: reject unsupported filters rather than
            # treating all enemies as threats. Multi-threat selection remains a gap.
            # a retail GameObject fragment uses xai: undeclared (the Kirov: an AI team facing one crashed here)
            root = ET.fromstring('<x xmlns:xai="uri:ea.com:eala:asset:instance">'
                                 + self.world.xml_of(b.template) + '</x>')
            info = next((e for e in root.iter() if e.tag.endswith('}SkirmishAIInformation')
                         or e.tag == 'SkirmishAIInformation'), None)
            if info is None or 'DodgeSafetyDistance' not in info.attrib:
                continue
            filt = next((e for e in info if e.tag.endswith('DodgeWithUnits')), None)
            if filt is None or dict(filt.attrib) != {'Rule': 'ALL', 'StatusBitFlagsExclude': 'AIRBORNE_TARGET'}:
                continue
            if b.life_end is None:
                life = next((e for e in root.iter() if e.tag.endswith('LifetimeUpdate')), None)
                if life is None or life.get('MinLifetime') != life.get('MaxLifetime'):
                    continue
                # Retail fixed lifetime was not loaded by simunits' bounded reader.
                # INFERRED first-seen birth frame; Sim owns expiry/deletion thereafter.
                die = frame + mc.frames(mc.seconds(life.get('MinLifetime')))
                self.give('set_lifetime', b, args=(('die_frame', die),))
            eligible = frozenset(view(u.body) for u in team.members if u.body.alive
                                 and 'AIRCRAFT' not in u.body.kinds
                                 and not (getattr(u.body, 'z', None) or 0) > 0)
            threats.append(mc.DodgeThreat(self.view_name(b), (b.x, b.y),
                                          float(info.get('DodgeSafetyDistance')),
                                          b.owner, b.life_end - frame, eligible))
        return mc.Team(units, enemies=enemies, threats=threats, lock=LockView(self))

    def first_of(self, b):
        """Whether b is the first object the micro view met under its name (`_view_names` name -> that serial)."""
        return self.__dict__.setdefault('_view_names', {}).setdefault(b.name, b.serial) == b.serial

    def view_name(self, b, twins=False):
        """b's name in the micro view: `name#serial` for one of twins, one not first_of its name, or a name with a #
        in it (so a thing named `lead#1` never reads as lead's serial 1: review 11-19 w #6), else the name."""
        first = self.first_of(b)            # asked every time: it marks the name's first holder
        return f'{b.name}#{b.serial}' if twins or not first or '#' in b.name else b.name

    def micro_body(self, u):
        """The object micro_team made the view's unit u of (None for a unit of no view of this brain's)."""
        return next((b for mu, b in self.__dict__.get('_micro_units', ()) if mu is u), None)

    def dodge_move(self, ai, key, unit, point):
        """E micro threat outlet (coordinator authorization); ordinary movement path."""
        b = self.micro_body(unit)
        member = next((u for u in ai.teams.teams[key].members if u.body is b), None) if b else None
        if member is not None:
            self.order(member, 'move', point)

    def fire_unit(self, ai, key, u, info):
        """Execute toggles and C's bounded self-power bridge; otherwise record intent."""
        self.fired.append((self.frame, key, u.name, info.command))
        b = self.micro_body(u)
        if b and b.owner == self.player and self.give('toggle', b, args=(('button', info.command),))[0]:
            self.world.note('AI', f'{u.name} 执行 {info.command}')
            n = u.target.name if u.target is not None else ''
            if u.toggles and u.toggles[(u.toggle_index + 1) % len(u.toggles)].hint == 'TOGGLE_LOCKDOWN' and n.isdigit():
                t = self.body_of(int(n))        # the lock's target micro.toggle wrote out: attack it (hint 9)
                if t is not None:
                    self.give('attack', b, target=t)
            return
        if b and b.owner == self.player and self.give('power', b, power=info.command, args=(('via', 'micro'),))[0]:
            state = self.__dict__.get('_hunt_goals', {}).get(b.serial)
            if (state is not None and state.state == 33
                    and info.command == simmicro.COMMAND):
                state.charge_finished()
                if state.pursuit is not None and state.pursuit.alive:
                    self.give('attack_move', b, pos=(state.pursuit.x, state.pursuit.y), args=(('drop_target', True),))
                else:                           # the charge's target dropped, no order after it
                    self.give('attack', b, target='', args=(('goal_only', True),))
            return
        self.world.note('AI', f'{self.world.who(self.player)} 微操想用 {info.command}（{u.name}；模拟器未接技能）')
