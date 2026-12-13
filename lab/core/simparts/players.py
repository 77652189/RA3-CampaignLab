"""玩家系统 (a_sim_split_plan cluster 5): a player's tech, upgrades, building and production, power, relations."""
import math
import re

import numpy as np

import engine.data.units as simunits
import engine.objects.locomotion as simlocomotion
import engine.objects.modifier as simmodifier
import engine.players.power as simplayerpower
import engine.players.tech as simtech
import engine.world.handle as simworld
from engine.world.handle import CIV, same_team
import engine.world.living as simliving

RALLY_PUSH = 40.0              # a new unit stops this far beyond its factory's NaturalRallyPoint, on the line from
                               # the factory's centre through it: INFERRED, fitted to bench 11-11 engine_production
                               # h / i (barracks, (40, 18): stops ~(75-80, 24-33)) and engine_rally tank (war
                               # factory, (80, 20): ~(112-127, 25-34); x 1.9 from the centre would be (152, 38))


def f32(x):
    """x as a single float (the game's production progress, docs/engine/production.md)."""
    return float(np.float32(x))


LOW_POWER = {'penalty': 1.0, 'min': 0.3, 'max': 0.5}   # GameData LowEnergyPenaltyModifier, Min / Max-
                                                        # LowEnergyProductionSpeed (retail; work/re/l/l2_production.md)


class Relations(dict):
    """(a, b) -> Enemy / Neutral / Friend (Sim.relations; Sim.ai, the woken AIs, too, sharing `memo`): a write counts
    in `writes` and empties `memo`, Players.enemy's answers (B 12-09: 7.7M calls in a five-minute AI game)."""
    writes = 0
    KEPT_AS_DICT = True     # a snapshot keeps it as a dict, written back in place (engine/state/snapshot.py)

    def __init__(self, *a, memo=None):
        super().__init__(*a)
        self.memo = {} if memo is None else memo


def _counted(name):
    def write(self, *a, **k):
        self.writes += 1
        self.memo.clear()
        return getattr(dict, name)(self, *a, **k)
    return write


for _n in ('__setitem__', '__delitem__', 'update', 'setdefault', 'pop', 'popitem', 'clear', '__ior__'):
    setattr(Relations, _n, _counted(_n))


def owned(living, owner):
    """The templates (lower case) of owner's things among `living`: can_build's RequiredObject test."""
    return {b.template.lower() for b in living if b.owner == owner}


def power_factor(supply, demand, rules=LOW_POWER):
    """A player's low-power speed (RA3 1.13, work/re/l/l2_production.md; docs/engine/production.md): 1 - (1 - min(1, supply / demand))
    x penalty, at least min, and while short at most max (retail: short of power is 0.3 to 0.5 whatever the
    shortfall); <= 0 -> 0.01. 1.0 with enough power."""
    r = 1.0 if demand == 0 else min(1.0, f32(supply / demand))
    f = 1.0 - (1.0 - r) * rules['penalty']
    f = max(f, rules['min'])
    if r < 1.0:
        f = min(f, rules['max'])
    return f32(f) if f > 0 else f32(0.01)


class PlayersPart:
    def books_of(self, player):
        return [self.books[n] for n in self.book_players(player)]

    def book_players(self, player, books=True):
        """The players (`books`: with a protocol book) a script's player mask names, slot order (l2_scripts1 1, A344,
        A346): <X's Enemies / Allies (incl Self)>, X This Player (port.this_player's side; ours: Player_1's list)."""
        m, every = re.fullmatch(r"<(.+)'s (Enemies|Allies incl Self|Allies)>", str(player)), list(dict.fromkeys(self.players.values()))
        x = m and (self.human if m[1] in ('This Player', '1st Human Player') else m[1])
        return [n for n in ([p for p in every if (self.enemy(x, p) if m[2] == 'Enemies' else self.relation(x, p) ==
                'ALLIES' and (p != x or 'Self' in m[2]))] if m else every if player == '<All Players>' else
                [self.human] if player in ('<All Human Players>', '<1st Human Player>', '<This Player>') else [player])
                if n in self.books or not books]

    def spellbook_ready(self, player, power):
        """SKIRMISH_SPECIAL_POWER_READY for a PlayerSpellBook power (its RequiredPlayerTech, simtech.power_needs): held,
        its countdown run out, its GameDependency's RequiredObject standing. Bench 11-13 engine_acts_u: ready the
        frame PLAYER_GRANT_SPECIAL_POWER gives it; false once the player's SovietConstructionYard was deleted (the
        protocol kept); a countdown of 5 s false for 5 s. A protocol bought or held from the start: ready (INFERRED)."""
        tech, objs = simtech.power_needs(power)
        for p in self.book_players(player):
            have = {b.template.lower() for b in self.living() if b.owner == p}
            if self.books[p].has(tech) and self.frame_now() >= self.power_at.get((p, power.lower()), 0) and \
                    all(o in have for o in objs):
                return True
        return False

    def tech_due(self, frame):
        """Rank experience frame by frame up to `frame` (simtech.Book.frame); the player's rank goes on the timeline
        where the scripts deal in protocols."""
        for f in range(self.tech_to + 1, frame + 1):
            for p, book in self.books.items():
                n = len(book.log)
                book.frame(f)
                if p != self.human:
                    book.ai_buy(f)
                if p == self.human and 'protocols' in self.used:
                    for _, what in book.log[n:]:
                        self.note('协议', f'玩家：{what}')
        self.tech_to = max(self.tech_to, frame)

    def engineer_entry(self, b, target):
        """The target building's EngineerContain admits the entering template/relation.
        Unmeasured replacement/filters are gaps, never unconditional captures."""
        cache = self._engineer_rules
        if target.template not in cache:
            cache[target.template] = simunits.engineer_contain(target.template, self.own)
        rule = cache[target.template]
        if rule is None or not rule['enabled']:
            return None
        if not rule['supported']:
            self.gap('EngineerContain', target.template, '替换或复杂进入筛选未对拍')
            return None
        if b.template.lower() not in rule['allowed']:
            return None
        if rule['relations'] and self.relation(target.owner, b.owner) not in rule['relations']:
            return None
        return rule

    def factories(self, owner, yard=False):
        """The owner's living structures that build units (their CommandSet has UNIT_BUILD buttons; yard: or structures)."""
        return [b for b in self.living() if b.owner == owner and 'STRUCTURE' in b.kinds and not b.scenery and any(
            simunits.menu(b.template, self.own, b.upgrades, y) for y in {False, yard})]

    def holds_upgrade(self, owner, up, factory=None):
        """Whether `factory` (else any of owner's structures) has the upgrade a unit's NeededUpgrade asks for. A PLAYER
        upgrade: owner holds it (GIVE_PLAYER_UPGRADE). An OBJECT upgrade (the tiers): a factory with a
        TechUpgradeReceiver for it (the Allied ones) has it while a yard / outpost of owner's holding it stands within
        the radius (600, RECTANGULAR: |dx| and |dy| both, an inference); one without (Japan's) holds it itself
        (bench 2026-11-07 engine_tech: GIVE_PLAYER_UPGRADE Tech2 builds no Guardian, the yard's Tech2 lets a factory
        300 off build and not one 750 off, the factory's own Tech2 builds nothing, with or without the yard's)."""
        low = up.lower()
        if simunits.upgrade_type(up) != 'OBJECT':
            return low in {u.lower() for u in self.player_ups.get(owner, ())}
        fs = [factory] if factory is not None else \
            [b for b in self.living() if b.owner == owner and 'STRUCTURE' in b.kinds and not b.scenery]
        return any(self._tier_held(owner, f, low) for f in fs)

    def _tier_held(self, owner, f, low):
        recv = [r for r in simunits.tech_receivers(f.template, self.own) if low in r[0]]
        if not recv:
            return low in {u.lower() for u in f.upgrades}
        for _, radius, rect, sources in recv:
            for b in self.living():
                if b.owner == owner and b.template.lower() in sources and low in {u.lower() for u in b.upgrades}:
                    dx, dy = abs(b.x - f.x), abs(b.y - f.y)
                    if (max(dx, dy) if rect else math.hypot(dx, dy)) <= radius:
                        return True
        return False

    def can_build(self, owner, template, factory=None, ban=True, have=None):
        """Whether owner's sidebar button for `template` is lit (at `factory`, else at any of owner's that builds it):
        not banned (ALLOW_DISALLOW_ONE_BUILDING; ban=False: the ban not asked), every RequiredObject standing, every
        NeededUpgrade held there (holds_upgrade; all of them is an inference). have: owned(self.living(), owner), when the
        caller asks of many templates at once (offers)."""
        if ban and (owner, template.lower()) in self.banned:
            return False
        status = self.buildable.get(template.lower(), 0)
        if status == 1:                     # IGNORE_PREREQUISITES (bench 11-13 engine_acts_u: the press built a spy
            return True                     # without Upgrade_AlliedTech2, the press before it refused)
        if ban and status in (2, 3):        # NO / ONLY_BY_AI: a script's press builds all the same (bench, same run);
            return False                    # the player's button refused (INFERRED, not benched)
        objs, ups = simunits.needs(template, self.own)
        if objs and not set(o.lower() for o in objs) <= (have or owned(self.living(), owner)):
            return False
        if not ups:
            return True
        fs = [factory] if factory is not None else \
            [f for f in self.factories(owner) if template in simunits.menu(f.template, self.own, f.upgrades)] or [None]
        return any(all(self.holds_upgrade(owner, u, f) for u in ups) for f in fs)

    def upgrade_sellers(self, owner, up):
        """The owner's living structures whose buttons buy `up` now: not banned (ALLOW_DISALLOW_ONE_UPGRADE 0), its
        GameDependency met (RequiredObject owned; NeededUpgrade held by the structure: inference), not held yet
        (OBJECT: by that structure; PLAYER: by the owner), not in any of the owner's queues already."""
        low = up.lower()
        if (owner, low) in self.banned_ups or ('<All Players>', low) in self.banned_ups:
            return []
        objs, ups = simunits.upgrade_needs(up)
        if objs and not set(o.lower() for o in objs) <= owned(self.living(), owner):
            return []
        queued = self.production.buying(owner, low)
        out = []
        for b in self.living():
            if b.owner != owner or 'STRUCTURE' not in b.kinds or b.scenery or queued:
                continue
            for u, kind in simunits.upgrade_menu(b.template, self.own, b.upgrades):
                if u.lower() == low and all(n in b.upgrades for n in ups) and not (
                        u in b.upgrades if kind == 'OBJECT' else u in self.player_ups.get(owner, ())):
                    out.append(b)
        return out

    def offers(self, owner):
        """[(template or upgrade, cost, seconds)] owner can build or buy now, each once: the factories' units in their
        sidebar order, then the upgrades its structures' buttons buy (Upgrade_AlliedTech2 at the yard)."""
        out, have = {}, owned(self.living(), owner)
        for f in self.factories(owner):
            for t in simunits.menu(f.template, self.own, f.upgrades):
                if t not in out and self.can_build(owner, t, f, have=have):
                    out[t] = (t,) + simunits.production(t, self.own)
        for b in self.living():
            if b.owner == owner and 'STRUCTURE' in b.kinds and not b.scenery:
                for u, _ in simunits.upgrade_menu(b.template, self.own, b.upgrades):
                    if u not in out and self.upgrade_sellers(owner, u):
                        out[u] = (u,) + simunits.upgrade_cost(u)
        return list(out.values())

    def order_build(self, owner, template, factory=None, press=False):
        """Queue `template` at the owner's factory that builds it with the shortest queue (`factory`: that one only -- a
        script's press, the same as the player's click: bench engine_production e) -- or an upgrade at the structure
        whose button buys it; nothing is paid now (production.due pays frame by frame, an upgrade as a unit).
        press: a script's press, queued even while the unit is banned (ALLOW_DISALLOW_ONE_BUILDING 0) -- it waits
        unbuilt until let go (bench 2026-11-09 engine_production g); the player's click is not (the button is locked).
        False: nothing of the owner's builds / buys it now (`factory`: that one does not, review 1120cc P2 #3)."""
        sellers = [b for b in self.upgrade_sellers(owner, template) if factory is None or b is factory]
        if sellers:
            b = min(sellers, key=lambda b: len(self.production.jobs(b.serial)))
            cost, secs = simunits.upgrade_cost(template)
            kind = dict(simunits.upgrade_menu(b.template, self.own, b.upgrades))[template]
            self.production.queue(b.serial,
                {'template': template, 'upgrade': template, 'kind': kind, 'owner': owner, 'cost': cost,
                 'secs': secs, 'progress': 0.0, 'paid': 0, 'full': None})
            self.used.add('production')
            self.note('生产', f'{self.who(owner)} 在 {self.label(b)} 买 {template}（{cost}，{secs:g} 秒）')
            return True
        fs = [f for f in self.factories(owner, 1) if any(template in simunits.menu(f.template, self.own, f.upgrades, y)
              for y in (0, 1)) and self.can_build(owner, template, f, ban=not press) and (factory is None or f is factory)
              and self.production.admits(f, template)]       # an airfield's spots (engine/modules/parking.py)
        if not fs:
            return False
        f = min(fs, key=lambda f: len(self.production.jobs(f.serial)))
        cost, secs = simunits.production(template, self.own)
        self.production.queue(f.serial,
            {'template': template, 'owner': owner, 'cost': cost, 'secs': secs, 'progress': 0.0, 'paid': 0,
             'full': None})
        self.used.add('production')
        self.note('生产', f'{self.who(owner)} 在 {self.label(f)} 排 {template}（{cost}，{secs:g} 秒）')
        return True

    def upgrade_done(self, b, job):
        """A bought upgrade arrives: OBJECT on the structure that bought it, PLAYER on its owner."""
        up = job['upgrade']
        if job['kind'] == 'OBJECT':
            simmodifier.upgrade(self, b, up, True)
        else:
            self.player_ups.setdefault(job['owner'], set()).add(up)
        self.note('生产', f'{self.who(job["owner"])} 的 {self.label(b)} 买好 {up}')
        self.change()

    def weapon_upgrades(self, b):
        """The upgrade names a <Weapon Upgrade="X"> line tests (simunits.pick_weapons): the object's and its
        player's (INFERRED: the engine's object test also takes the player's upgrades, as Generals').
        simgarrison handles the bounded single-passenger SecondaryObjectListener grant."""
        return set(b.upgrades) | set(getattr(self, 'player_ups', {}).get(b.owner, ()))

    def relation(self, a, b):
        """ENEMIES / NEUTRAL / ALLIES: how owner b stands to owner a (an aura's ObjectFilter Relationship)."""
        if self.enemy(a, b):
            return 'ENEMIES'
        if a != b and CIV in (a, b):
            return 'NEUTRAL'
        return 'ALLIES'

    def power(self, owner):
        sup, dem = simplayerpower.balance(owner, simliving.having(self, simplayerpower.energetic), self.frame_now(), self.relations,
                                          self.energies, self.own, self.emp_disabled)
        sup += self.base_power.get(owner, 0)
        return (0 if self.infiltrators.disabled(owner) else sup), dem

    def short_of_power(self, owner):
        sup, dem = self.power(owner)        # dark already zeroes sup: ask again only when that alone can tell
        return sup < dem or (not sup and self.infiltrators.disabled(owner))

    def unpowered(self, b):
        """Holds its fire: still unpacking, or POWERED while its owner is short of power (bench 2026-11-07
        engine_powerdef: a Tesla coil of a player with supply 0 < 75 never fires; the plant deleted, it stops within a
        shot's interval; a plant made by script unpacks 255 frames short of power, the coil's next kill 70 frames
        after that)."""
        if b.unpack_end is not None and self.frame_now() < b.unpack_end:
            return True
        return 'POWERED' in b.kinds and self.short_of_power(b.owner)

    def build_frames(self, secs, owner):
        """A unit's build frames, worked out again every frame (RA3 1.13, work/re/l/l2_construction.md): BuildTime x 15 with enough power;
        short of it 15 x trunc(BuildTime / power_factor) -- the division and its truncation on the seconds (bench
        2026-11-05 engine_production c: supply 0, f 0.3, 10 s -> 495 frames; d: 50 / 75, f 0.5 -> 300)."""
        f = power_factor(*self.power(owner))
        if f >= 1.0:
            return max(1, int(round(secs * simunits.LIFE_FPS)))
        return max(1, math.trunc(secs / f) * simunits.LIFE_FPS)

    def produce_out(self, f, job, create, rally):
        c, s = math.cos(f.angle), math.sin(f.angle)

        def at(p):
            return f.x + p[0] * c - p[1] * s, f.y + p[0] * s + p[1] * c
        b = self.add(simworld.free_name(self, '#made', job['template']), job['template'], job['owner'], *at(create),
                     by=f.name, at=self.t)
        self.production.initialize_recruit(f, b, self.living(), job)
        self.note('生产', f'{self.label(f)} 出 {job["template"]}')
        if rally is not None:               # pushed out RALLY_PUSH along the factory's centre -> rally line
            r = math.hypot(*rally)
            k = (r + RALLY_PUSH) / r if r else 1.0
            b.mode = 'move'
            simlocomotion.go_to(self, b, at((rally[0] * k, rally[1] * k)))
        self.change()

    def enemy(self, a, b):
        """Player a takes player b as an enemy; kept in Relations.memo, which a relation written or an AI woken empties
        (the human, the foe and the players are fixed at the start)."""
        key, memo = (a, b), getattr(self.relations, 'memo', {})
        got = memo.get(key)
        if got is not None:
            return got
        if key in self.relations:
            got = self.relations[key] == 'Enemy'
        else:   # the container (Heidelberg, maps/island.py) has Soviet_1..6 all in Player_1's playerEnemies, and they
            # fire unprompted, woken or not (bench 11-09 engine_scripts9b rel 丁: Soviet_4's tank, no AI script, shoots at s1)
            a, b = (self.human if p in simworld.OBJECTLESS and not self.retail else p for p in key)   # as the human
            got = {a, b} == {self.human, self.foe} or (a != b and CIV not in (a, b) and self.human in (a, b) and (
                a in self.ai or b in self.ai or {a, b} <= set(self.players.values())))
        memo[key] = got
        return got

    def hostile(self, a, t):
        """Body a takes body t as an enemy: the team overrides first, then the players (Generals Team::getRelationship:
        a's team to t's team, a's team to t's owner, a's owner to t's team, the players). INFERRED; pending_scripts9 rel"""
        at, tt = a.team or '', t.team or ''
        tests = ((self.team_team_rel, lambda x, y: same_team(at, x) and same_team(tt, y)),
                 (self.team_player_rel, lambda x, y: same_team(at, x) and t.owner == y),
                 (self.player_team_rel, lambda x, y: a.owner == x and same_team(tt, y)))
        for table, hit in tests:
            for (x, y), r in table.items():
                if hit(x, y):
                    return r == 'Enemy'
        return self.enemy(a.owner, t.owner)
