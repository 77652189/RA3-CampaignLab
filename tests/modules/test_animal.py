"""The AnimalAIUpdate module (engine/modules/animal.py, A587): an idle civilian wanders off, one given its way or drawing
none does not. On the bench: experimental/cnv/checks/engine_animal_e.py check w."""
import math

import pytest

from test_plans import small  # noqa: F401,I001  (tests/ is on the path by its conftest; puts experimental/cnv on it)
import simsmall  # noqa: E402
from engine.modules import locomotor  # noqa: E402

CIV = ('<GameObject id="CNV_TestCiv" Side="Civilian" KindOf="INFANTRY"><Behaviors><AnimalAIUpdate id="AI" '
       'WanderUpdateTimer="1.0s" WanderPercentage="{p}" MinDistance="15" MaxDistance="50"/></Behaviors></GameObject>')


@pytest.mark.parametrize('percent, busy, moves', [(100, False, True), (0, False, False), (100, True, False)],
                         ids=['wanders', 'never-draws', 'has-its-way'])
def test_an_idle_civilian_wanders_off_a_busy_or_unlucky_one_stays(percent, busy, moves):
    s = simsmall.small_world()
    s.own['CNV_TestCiv'] = CIV.format(p=percent)
    s.add('civ', 'CNV_TestCiv', 'Player_1', 100.0, 100.0)
    b = s.bodies['civ']
    locomotor.write(s.world, b, speed=17.0)
    if busy:
        b.dest = (100.0, 100.0)
    for f in range(s.world.frame, s.world.frame + 31):
        s.world.schedule.run('frame_movers', f)
    assert (math.hypot(b.x - 100.0, b.y - 100.0) > 8) is moves
