"""队伍 (a_sim_split_plan cluster 3): script teams -- their members, lookups, reinforcements, the AI's tactical flag."""
import math

import engine.world.handle as simworld
from engine.script.act_world import nearest_reference
from engine.script.common import SURFACES
from engine.world.handle import inside, same_team

# The container's (Heidelberg, retail a03's SidesList) sides with aiTactical 255 (aiTeamBuilder alike); StartingUnits
# and Soviet_5 are 240 (retail data read 11-14, round 216): Sim.tactical
TACTICAL_SIDES = {'Player_1', 'Player_2', 'Soviet_1', 'Soviet_2', 'Soviet_3', 'Soviet_4', 'Soviet_6'}
SPREAD = 30.0                   # a reinforcement team's units this far apart round its waypoint (Sim.reinforce, INFERRED)


class TeamsPart:
    def members(self, team):
        """A team's living members; a team template's (several instances: CREATE_REINFORCEMENT_TEAM) the OLDEST
        instance's that still has any (bench 11-10 engine_reinf old: the order by the name moved the first instance,
        not the one made since; an emptied one giving the name on: INFERRED). A map team before an AI's (1122ss #3)."""
        named = None if self.team_active(team) else self.named_team(team)
        if named is not None:
            return named[1]
        crew = [b for b in self.living() if same_team(b.team, team)]
        first = min((b.instance for b in crew), default=0)
        return [b for b in crew if b.instance == first]

    def add_team_lookup(self, look):
        """An AI's team-name lookup (team -> (exists, living members) or None), asked by named_team (simai Brain)."""
        self.team_names.append(look)

    def take_personality(self, player, personality):
        """The personality an AI player took when not the map's aiPersonality (simai; PLAYER_HAS_PERSONALITY reads it)."""
        self.personality_of[player] = personality

    def named_team(self, team):
        """(exists, living members) of a team only a name gives (self.team_names: an AI's), None for any other."""
        for look in self.team_names:
            got = look(team)
            if got is not None:
                return got
        return None

    def reinforce(self, team, waypoint, script, at=None):
        """CREATE_REINFORCEMENT_TEAM(team, waypoint): a new instance of the team template (mission.templates:
        {'Owner/name': {'units': [(template, min, max)], 'instances': n}}), every line's MAX count of its template, at
        the waypoint -- made again on every call, teamMaxInstances or not (bench 11-10 engine_reinf two: 3 A + 2 B of
        a min 2 / max 3, min 1 / max 2 template, a second call 6 / 4 with teamMaxInstances 1). On a grid of SPREAD
        round the waypoint, or `at` (a unit's spot, the caller's pick; INFERRED: the bench counts inside 250 of it)."""
        key = next((k for k in self.templates if same_team(k, team)), None)
        p = at if at is not None else self.point(waypoint)
        if key is None or p is None:
            self.used.add('reinforcement team unknown' if key is None else 'reinforcement waypoint unknown')
            return
        owner = key.split('/')[0]
        self.instances[key] = k = self.instances.get(key, 0) + 1
        self.made_frame[key] = self.frame_now()
        made = [t for t, _, hi in self.templates[key]['units'] for _ in range(hi)]
        side = math.ceil(math.sqrt(len(made)))
        for i, t in enumerate(made):
            dx, dy = (i % side - (side - 1) / 2) * SPREAD, (i // side - (side - 1) / 2) * SPREAD
            b = self.add(simworld.free_name(self, '#reinforcement', t), t, owner, p[0] + dx, p[1] + dy, by=script.name,
                         at=self.t)
            b.team, b.instance = key, k
            if self.blocks(b):
                self.reblock()
        self.active.add(key)
        self.note('出现', f'增援 {key.split("/", 1)[-1]} 第 {k} 队（{len(made)} 个，{self.who(owner)}）在 {waypoint}')
        self.change()

    def off_teams(self, players):
        """UNIT_AI_TRANSFER_ALL(p, 1): p's units now are taken off every team (its default one too); units made later
        join theirs as ever (bench 11-09 engine_scripts9 memb3: teamSoviet_1 counts 0 while its placed dummy lives;
        memb11 / memb12: with Lib_Skirmish_Setup the crews go empty, without it they die)."""
        for b in self.living():
            if b.owner in players:
                b.team = ''
        self.hidden_home -= set(players)

    def hidden_members(self, team):
        """The hidden objects on a map default team (Sim.hidden_home), for the member counts."""
        return sum(1 for s, p in self.players.items() if p in self.hidden_home and same_team(self.mm.team(s), team))

    def tactical(self, player):
        """The player's SidesList aiTactical switch is on (255): its TEAM_HUNT hunts (bench 11-14 engine_acts_w). A
        retail map's own sides; ours: the mission's side props (Mission.sides) over the container's (TACTICAL_SIDES)."""
        if player == self.human:            # bench 11-08 engine_scripts1 hunt: the player's own team stayed
            return False
        sides = getattr(self.m, 'sides', None) or {}
        key = player if self.retail else next((s for s, p in self.players.items() if p == player), None)
        got = (sides.get(key) or {}).get('aiTactical')
        if got is not None:
            return int(got) == 255
        return not self.retail and player in TACTICAL_SIDES

    def team_active(self, team):
        return any(same_team(t, team) for t in self.active)

    def of_types(self, name):
        """A script's object type argument (type 61): an object list's types (any player's list, any case) or that
        one type, lower case."""
        return self.object_lists.get(str(name).lower()) or {str(name).lower()}

    def nearest_ref(self, template, owner, team, ref, unnamed=True):
        """R2: SET_REF_TO_NEREST_TEAM_OF_UNNAMED_TYPE_OWNED_BY_PLAYER -- point `ref` at the living `template` of
        `owner` nearest to `team`'s middle (its members' mean place; bench 2026-11-07 engine_ref a / a2: not the first
        member's nor any member's nearest, whatever order they were made in), objects with a script name skipped
        (ref_b); an empty team's middle reads (0, 0) (ref_c: the wall nearest the map's corner was picked -- a
        guess as to why). None of the type: `ref` left as it was (not read on the bench)."""
        self.used.add('nearest ref')
        crew, want = self.members(team), self.of_types(template)
        if (body := nearest_reference(self.living(), crew, want, owner, unnamed)) is not None:
            self.refs[ref] = body

    def team_entered(self, a, *, exiting=False):
        """One frame per crossing by an eligible team member (engine_enter:all/exit).

        INFERRED entry rule (round 245): a member first seen inside counts again on its first departure."""
        team, area, k = a
        key = ('team exited' if exiting else 'entered', team, area, int(k))
        st = self.cond_memory.setdefault(key, {'frame': None, 'val': False, 'was': {}, 'start': set()})
        now = self.frame_now()
        if st['frame'] == now:
            return st['val']
        face = SURFACES[int(k)] if 0 <= int(k) < len(SURFACES) else None
        crew = [b for b in self.members(team) if not ({'INERT', 'MOVE_ONLY'} & set(b.kinds)) and face in self.surfaces(b)]
        positions = {} if exiting else st['was']
        val = False
        for b in crew:
            ins = inside(self.areas[area], b.x, b.y)
            was = st['was'].get(b.serial)
            left = was is True and not ins
            if exiting:
                hit = left
            else:
                hit = (ins and not was) or (left and b.serial in st['start'])
                if was is None and ins:
                    st['start'].add(b.serial)
                elif left:
                    st['start'].discard(b.serial)
            positions[b.serial] = ins
            val = val or hit
        st['frame'], st['val'], st['was'] = now, val, positions
        return val
