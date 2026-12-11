"""The tech / ore share's players (Facts.tech_buildings): distinct players + 1, a retail skirmish map's Skirmish* template
sides and the p1 / s1 aliases not counted (B 12-11: map_mp_2_rao1 read 15, so the ore share kept expansion off)."""
from types import SimpleNamespace as NS

from test_plans import small  # noqa: F401,I001  (puts experimental/cnv on the path)
from engine.ai.facts import Facts  # noqa: E402


def test_players_are_distinct_and_leave_the_skirmish_templates_out():
    players = {'p1': 'Player_1', 's1': 'Player_2', 'Player_1': 'Player_1', 'Player_2': 'Player_2',
               'PlyrCivilian': 'PlyrCivilian', 'SkirmishSoviet': 'SkirmishSoviet', 'SkirmishNull': 'SkirmishNull'}
    me = NS(living=lambda: [], player='Player_1', world=NS(players=players))
    assert Facts.tech_buildings(me) == (0, 0, 4)
