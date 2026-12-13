"""A2「坝上风云」on the generated dam map. The mission lives in docs/story/plans/a2.md."""
from plans import plan


def mission(name='CampA2'):
    return plan.mission('a2', name)


MISSION = {'a2': mission}
