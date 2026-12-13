"""基地: a group of base buildings laid out like retail's pre-placed bases (level line 11-29): one 45-degree facing, a row
across it with a gap between the boxes, power plants in touching back-to-back columns of two."""
import math

import pytest

from test_plans import small as _  # noqa: F401,I001  (puts lab/core on the path)
from plans import plan  # noqa: E402


def small(*units):
    group = {'基地': [{'单位': '兵营', '角色': 'camp'}, *units], '在': 'north base', '偏移': [0, -40], '朝向': '西北'}
    return plan.Compiler({'关卡': 'zz', '地图': 'festival', '阵营': {'我': '盟军', '敌': '帝国'},
                          '开局': {'资金': 0, '部队': [group]}, '段': [{'名字': '一'}]}).compile()


def test_a_row_and_a_block_of_plants_at_one_diagonal():
    m = small(*['电厂'] * 4)
    camp = next(o for o in m.objects if o.template.endswith('AlliedBarracks'))
    plants = [o for o in m.objects if o.template.endswith('AlliedPowerPlant')]
    assert camp.angle == pytest.approx(3 * math.pi / 4) and len(plants) == 4
    across = (math.sin(camp.angle), -math.cos(camp.angle))            # left to right, seen along the facing
    def along(o):
        return (o.x - camp.x) * across[0] + (o.y - camp.y) * across[1]
    first, second = sorted(plants, key=along)[:2], sorted(plants, key=along)[2:]
    # boxes: barracks 45 x 45, plant 30 deep x 45 wide; the 紧凑 gap 20
    assert [round(along(o)) for o in first + second] == [110, 110, 200, 200]
    x, y = m.site('north base', 0, -40)                                 # the row is 290 wide, centred there
    assert (camp.x - x) * across[0] + (camp.y - y) * across[1] == pytest.approx(-100)
    for pair in (first, second):
        assert math.dist((pair[0].x, pair[0].y), (pair[1].x, pair[1].y)) == pytest.approx(60)
        assert abs(pair[0].angle - pair[1].angle) == pytest.approx(math.pi)
    assert all(round(o.angle / (math.pi / 4)) % 2 for o in plants)


def test_bad_groups():
    with pytest.raises(plan.PlanError):
        plan.Compiler({'关卡': 'zz', '地图': 'festival', '阵营': {'我': '盟军', '敌': '帝国'},
                       '开局': {'部队': [{'基地': ['兵营'], '在': 'north base', '朝向': '北'}]}, '段': [{'名字': '一'}]}).compile()
