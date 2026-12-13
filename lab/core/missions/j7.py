"""J7「拜科努尔」: the mission is its plan, docs/story/plans/j7.md (compiled by plan.py), on S6's map from the other
side. Change the plan to change the level.

Published (the cast, as the checks ask for it): tengu, tsunami, hunter, shikigami, crane (the player's); launch
tower, north / middle / south jammer, their guards, pad guard, west yard ... (the enemy's).
"""
from plans import plan


def mission(name='CampJ7'):
    return plan.mission('j7', name)


# the builds this module makes (core/modkit/registry.py): build name -> mission factory
MISSION = {
    'j7': lambda: mission(),
}
