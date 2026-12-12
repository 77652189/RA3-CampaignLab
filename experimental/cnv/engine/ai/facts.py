"""The skirmish AI's facts (B 12-07, work/re/sim_split/center_split_plan.md 二 step 9): the ctx the strategic states
read off the world -- who is where, income, tech, ore share, enemies near, power, attacks, energy, targets."""
import functools
import math

from engine.ai.consts import FPS

INCOME_WINDOW = 90.0    # s: IncomeAdvantage's deposit window (read 11-25, the tracker's constant; game speed 1)


class Facts:
    """Brain's part (a mixin, methods as they were in core.py): the facts the states read."""
    def facts(self):
        """The ctx the strategic states read, from the world."""
        mine = [b for b in self.living() if b.owner == self.player]
        building = set()
        for t in [j['template'] for q in self.yard_q.values() for j in q] + self.unit_q:
            building |= self.host.kinds(t)
        near = functools.partial(self.enemy_near, tuple(self.home))     # a partial, not a closure: the AI's
        foes = sorted(self.view.enemies)                                # snapshot keeps it (simaisnap)
        # TimeSinceLastExpansion's clock restarts as an outpost of its own comes and keeps that frame (bench ailastx200:
        # the miner's unpack f1061, the base f1070, the Time=150s team at f3326 = ailastx50's f2261 + 1065; which of
        # the two frames, and an outpost lost, INFERRED)
        self.last_expansion = max([self.last_expansion] + [round(b.made_at * FPS) for b in mine if 'OUTPOST' in b.kinds])
        out = {'flags': self.host.flags(self.player), 'has': {b.template for b in mine}, 'building': building,
               'last expansion': self.last_expansion,
               'enemy nearby': near,
               # ObjectOfTypeExists by the filter's Relationship (bench aihoe*): the enemies' / allies' / neutral's
               'has enemy': {t.template for t in self.view.things if t.owner in self.view.enemies},
               'has ally': {t.template for t in self.view.things
                            if t.owner and t.owner != self.player and t.owner not in self.view.enemies},
               'has neutral': {t.template for t in self.view.things if not t.owner},
               'located': self.located,                  # and its Location (bench aihol / aihow / aihoww / aihold)
               'kindof': self.host.kinds,                # an ObjectFilter's KindOf Include / Exclude (D61 3)
               'harvesters': sum('HARVESTER' in b.kinds for b in mine),               # INFERRED category 0x14
               'money': self.money_in,          # one account in the simulator
               'beacons': set(),                                                     # no beacons in the simulator
               'power advantage': self.power_advantage,
               'tech buildings': (tech := self.tech_buildings()), 'nodes': self.node_share(tech[2]),
               'nodes full': not self.open_nodes(miners=True),            # AllNearbyNodesFull (B208 / B210)
               'open node': self.open_node,                               # OpenNodeHeuristic
               'placeable cells': self.placeable_cells,                   # CanBuildBuildingsOnSurface
               'attacked': self.attacked, 'energy': self.energy,
               # the private AIPlayer.available: no income -> the budget share pays nothing (bench engine_aitower e).
               # A refinery counts: the retail one brings its own miner (SpawnBehavior SpawnOnUnpack), which the
               # simulator's skirmish runs (aiskirm) do not show -- B handoff 137
               'own income': int(any('REFINERY' in b.kinds for b in mine))}
        if foes:                                     # INFERRED (work/re/l/l4_states.md): the engine's enemy = the first of the enemies here
            out['opponent funds'] = self.observe.money().get(foes[0], 0)
            out['income'] = (self.income(self.player), self.income(foes[0]))
        if 'targets' in self.host.blocks:
            out['target'], out['free start'] = self.has_target, self.starts_free
        return out

    def located(self):
        """ctx 'located': the 'has' / 'has enemy' / 'has ally' / 'has neutral' templates by where each stands (Land /
        Water: the terrain under it, View.location), for ObjectOfTypeExists' Location (read, work/re/l/l4_states.md)."""
        out = {}
        for t in self.view.things:
            key = ('has' if t.owner == self.player else 'has neutral' if not t.owner
                   else 'has enemy' if t.owner in self.view.enemies else 'has ally')
            out.setdefault(key, {}).setdefault(self.view.location(t), set()).add(t.template)
        return out

    def income(self, owner):
        """ctx 'income' (IncomeAdvantageHeuristic, read, work/re/l/l4_states.md: each side's value x 1/90; both 0 -> 1, the
        enemy's <= 0 -> 9999): the owner's mining deposits of the last 90 s (read 11-25: the window is ceil(game speed x
        logic frames a second x 90) frames, an entry kept while its frame >= now - window; when the game drops the old
        ones -- each evaluation or less often -- is not read, INFERRED each)."""
        return self.systems.mined_since(owner, self.frame - math.ceil(FPS * INCOME_WINDOW), self.frame)

    def tech_buildings(self):
        """ctx 'tech buildings' (TechBuildingShareHeuristic, work/re/l/l4_states.md): (own, all, players).
        own = the player's registered set 0xc, all = the global set 2; by the SetId enum order (SDK xsd
        RegisteredObjectSetId: 0xa STRUCTURES, 0xd UNITS, 0x14 HARVESTERS as read elsewhere) those are
        PLAYER_NEUTRAL_TECH and NEUTRAL_TECH, both KindOf CAPTUREFLAG or NEUTRAL_TECH (GlobalData
        RegisteredObjectSets.xml; the player's one SAME_PLAYER). all counts every owner's (bench aitechsn: the two
        others' made neutral, the share stays 200 %). players: the map's declared players + 1 (benches aitechsl /
        aitechsh / aitechsn, Island's 7 declared: 1 of 4 owned reads 180-375 %, 2 of 4 375-1000 % = x 8; read: the
        count walks the player list's slots by a type flag -- whether the one extra is the neutral side or the human
        is left out is not read, the same with one human). Declared = distinct players, a retail skirmish map's
        Skirmish* template sides left out (Generals' prepareForMP_or_Skirmish moves them off the sides list; bench
        n1, map_mp_2_rao1 with an observer: the two AIs are players 3 and 4 of 0-6)."""
        tech = [b for b in self.living() if {'CAPTUREFLAG', 'NEUTRAL_TECH'} & set(b.kinds)]
        players = {p for p in self.world.players.values() if not p.startswith('Skirmish')}
        return sum(b.owner == self.player for b in tech), len(tech), len(players) + 1

    def node_share(self, players):
        """ctx 'nodes' (ResourceNodeShareHeuristic, work/re/l/l4_states.md): (own, known, players), players the tech
        share's. own = the map's nodes an own refinery serves (open_nodes' test; the engine counts its node table's
        wrappers owned by the AI and taken, the wrapper unread -- INFERRED). known = 2 x (ore nodes - 1): benches
        ains* (B 11-25, work/re/b/b1125_nodeshare.md) put 2 served of Niagara's 9 in [100, 104) % (1 below 80) and 2 of
        11 below 84 -- only 2(n - 1) fits both (which node the -1 drops, and why each counts twice: INFERRED)."""
        n = sum('orenode' in b.template.lower() for b in self.living())
        return n - len(self.open_nodes(near=False)), max(0, 2 * (n - 1)), players

    def _related(self, owner, relationship):
        # an ObjectFilter's Relationship (D59 2: the ally bit takes the player itself, SAME_PLAYER only it);
        # none written: the enemies (INFERRED, EnemyNearby before its EnemyFilter was read)
        enemy, mine_ = owner in self.view.enemies, owner == self.player
        return any((r == 'ENEMIES' and enemy) or (r == 'SAME_PLAYER' and mine_) or (r == 'NEUTRAL' and not owner)
                   or (r == 'ALLIES' and owner and not enemy) for r in relationship) if relationship else enemy

    def enemy_near(self, home, distance, min_value, things=(), relationship=(), passes=None):
        """facts' 'enemy nearby' (home: the yard's point when the facts were read). passes: the EnemyFilter's
        template test (the private model's), None = every template."""
        hx, hy = home
        v = sum(t.value for t in self.view.things if self._related(t.owner, relationship)
                and math.hypot(t.x - hx, t.y - hy) <= distance and (not things or t.template in things)
                and (passes is None or passes(t.template)))
        return v > 0 and v >= min_value

    def money_in(self, account):
        """facts' 'money': the player's money, whatever the account (one account in the simulator). A method, not a
        closure, so the AI's snapshot keeps it (simaisnap)."""
        return self.observe.money().get(self.player, 0)

    def power_advantage(self, own_kindof, enemy_kindof, own_defenses, enemy_defenses):
        """ctx 'power advantage' (PowerAdvantageHeuristic, read, work/re/l/l4_states.md): (the enemy's time to kill all of ours,
        ours to kill all of theirs), tactics.army_time -- template health, not what is left. A side = its units of
        the KindOf (category 0xd: INFERRED every unit, armed or not) and, if asked, its defences (category 0x2e,
        no KindOf: INFERRED structures with a weapon). The enemy is one player: INFERRED the first of the enemies,
        as 'opponent funds' (the engine's list order not read, work/re/l/l4_states.md)."""
        foes = sorted(self.view.enemies)
        if not foes:
            return None
        tc = self.host.mod['tactics']

        def side(owner, kinds, defenses):
            kinds = set(kinds.split())
            return [b for b in self.living() if not b.scenery and b.owner == owner
                    and (b.weapons and defenses if 'STRUCTURE' in b.kinds else not kinds or kinds & set(b.kinds))]
        mine = self.fighters(side(self.player, own_kindof, own_defenses), True)
        theirs = self.fighters(side(foes[0], enemy_kindof, enemy_defenses), True)
        return tc.army_time(theirs, mine), tc.army_time(mine, theirs)

    def attacked(self, seconds):
        """ctx 'attacked' (StructureOrHarvesterUnderAttackHeuristic, work/re/l/l4_states.md,
        read): one of our structures (category 0xb) or harvesters (0x14) last hurt no longer than 15 x seconds
        frames ago, and the one who hurt it last still there (the scan answers the source; bench aistategone: deleted
        -> no hit). A hit with no source (a script's) counts as gone, INFERRED."""
        due, there = self.frame - FPS * seconds, {b.serial for b in self.living()}
        return any(t.owner == self.player and ('STRUCTURE' in t.kindof or 'HARVESTER' in t.kindof)
                   and self.hurt_at.get(t.id, -10 ** 9) >= due and self.hurt_by.get(t.id) in there
                   for t in self.view.things)

    def energy(self, relationship):
        """ctx 'energy' (EnergyHeuristic, read, work/re/l/l4_states.md): produced - used of us (Relationship SAME_PLAYER) or else
        of the enemy (the first, as 'opponent funds'); None = no enemy. Sim.power (EnergyProduction)."""
        if relationship == 'SAME_PLAYER':
            who = self.player
        else:
            foes = sorted(self.view.enemies)
            if not foes:
                return None
            who = foes[0]
        sup, dem = self.systems.power(who)
        return sup - dem

    def has_target(self, st):
        """ctx 'target' (states._draw): one of the state's target heuristics finds a Thing now (claims count)."""
        tg, td = self.host.mod['targets'], self.host.data_of('targets')
        table = self.ai.enemy_table             # fixed by script: tiers by score ([[]] = no enemy), as TargetsBlock
        tiers = None if table is None else tg.table_tiers(table, self.view.enemies)
        return any(tg.find(td.heuristic(hid), self.view, self.home, tiers, None, self.home) is not None
                   for hid, _ in st.targets)

    def starts_free(self, st):
        """ctx 'free start' (states.evaluate): a heuristic of the state starts it with no target (targets.FREE_START)."""
        tg, td = self.host.mod['targets'], self.host.data_of('targets')
        return any(td.heuristic(hid).type in tg.FREE_START for hid, _ in st.targets)
