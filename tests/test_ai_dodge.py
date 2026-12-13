"""Native-beacon DodgeThreats contrast; bounded single-threat consumer; exact timing remains a gap."""
import importlib.util
from pathlib import Path
import xml.etree.ElementTree as ET

import pytest


ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location('simhost.simai_run', ROOT / 'lab/core/simhost/simai_run.py')
simai_run = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(simai_run)
simai = simai_run.simai    # one copy of simai, the run's (R3 13f-2d)


def test_micro_dodge_fixture_changes_only_the_switch():
    from modkit import build
    from modkit.contract import contract
    from modkit.model import merged

    views = []
    for name, enabled in (('aidodgeon', 'true'), ('aidodgeoff', 'false')):
        m, t, _ = build.resolve(name, 'r')
        assert contract(merged(m, t)) == []
        xml = ET.fromstring(m.assets[0][1])
        micro = next(e for e in xml.iter() if e.tag.endswith('}AIMicroManagerData'))
        assert micro.attrib.pop('DodgeThreats') == enabled
        assert micro.get('DodgeThreatsReactionTimeMin') == '0.5s'
        assert micro.get('DodgeThreatsReactionTimeMax') == '0.5s'
        assert micro.get('UseSpecialPowers') == 'false'
        assert micro.get('PullbackInjured') == 'false'
        views.append((ET.tostring(xml), m.objects, m.scripts, m.waypoints))
    assert views[0] == views[1]


# 12-12 (B): since 189fef63 the warriors come out when the bench's do (~f230 / ~f320; before, 15 frames late), and
# the simulator's warriors then lose to the immortal conscripts too soon: off's first dies ~f490 (bench f577), zero's
# 'left' f475 is a warrior nearly dead in the conscripts' melee north of the square (bench f490), two's death f490
# (bench f500-506). The fight's length, not the dodge, is off; the old passes were the late production hiding it.
FIGHT_TOO_SHORT = pytest.mark.xfail(strict=True, reason='simulator warriors die early vs the immortal conscripts (12-12, '
                                    'work/re/handoff-b.md); production timing matched in 189fef63')


@pytest.fixture(scope='module')
def dodge_replay(request):
    if not simai.available():
        pytest.skip('no ra3model.ai (labpaths.ENGINE_MODEL)')
    return simai_run.run(request.param, 'r', until=36.0)


@pytest.mark.parametrize('dodge_replay', ['aidodgeon', pytest.param('aidodgeoff', marks=FIGHT_TOO_SHORT)], indirect=True)
def test_micro_dodge_replay_has_living_members_and_named_threat(dodge_replay):
    # Keep prerequisites separate from the movement observation.
    # Align by the displayed game-frame counter, not capture wall seconds.
    series = dodge_replay.sim.series
    before = [values for _, values in series if 27 * simai.FPS <= values[0] < 29 * simai.FPS]
    assert before and all(values[1:] == [2, 2, 0] for values in before), before
    rows = [values for _, values in series if 31 * simai.FPS <= values[0] < 34 * simai.FPS]
    assert rows and all(values[1] == 2 for values in rows), rows
    assert any(values[3] == 1 for values in rows), rows


@pytest.mark.parametrize('dodge_replay,limit', [
    ('aidodgeon', 1),
    pytest.param('aidodgeoff', 2, marks=FIGHT_TOO_SHORT),
], indirect=['dodge_replay'])
def test_micro_dodge_replays_named_beacon_observation(dodge_replay, limit):
    # Native on: f468 [2,1,1], f479..509 [2,0,1]; off: f456..501 [2,2,1].
    # work/re/c_dodge_logs/aidodge{on,off}__r.json. This proves movement in the
    # threat's presence, not an exact reaction clock, member filter or safety circle.
    rows = [values for _, values in dodge_replay.sim.series
            if 31 * simai.FPS <= values[0] < 34 * simai.FPS and values[3] == 1]
    assert rows, 'named threat must be present in the movement observation'
    assert all(values[1] == 2 for values in rows), rows
    near = [values[2] for values in rows]
    if limit == 1:
        assert min(near) <= limit, rows
    else:
        assert set(near) == {limit}, rows


@pytest.mark.parametrize('dodge_replay', ['aidodgeon', 'aidodgeoff'], indirect=True)
def test_micro_dodge_replay_expires_the_native_threat(dodge_replay):
    # Retail beacon lifetime is 4s. This checks eventual cleanup, not its exact frame.
    beacon = dodge_replay.sim.body('CNV Dodge Beacon')
    assert beacon is not None and not beacon.alive
    managers = [m for b in dodge_replay.brains.values() if hasattr(b, 'micro')
                for m in b.micro.managers.values()]
    assert managers and all(not m.dodging for m in managers)



def test_micro_dodge_timing_fixture_changes_only_fixed_wait():
    from modkit import build
    from modkit.contract import contract
    from modkit.model import merged

    views = []
    for name, wait in (('aidodgezero', '0s'), ('aidodgetwo', '2s')):
        m, t, _ = build.resolve(name, 'r')
        assert contract(merged(m, t)) == []
        xml = ET.fromstring(m.assets[0][1])
        micro = next(e for e in xml.iter() if e.tag.endswith('}AIMicroManagerData'))
        assert micro.attrib.pop('DodgeThreatsReactionTimeMin') == wait
        assert micro.attrib.pop('DodgeThreatsReactionTimeMax') == wait
        assert micro.get('DodgeThreats') == 'true'
        views.append((ET.tostring(xml), m.objects, m.scripts, m.waypoints, t))
    assert views[0] == views[1]



@FIGHT_TOO_SHORT
def test_micro_dodge_fixed_wait_replays_latched_order():
    # Bench A265, check y (timing's latches with s1's player powers off -- the simulator casts none; e117's r
    # reading, zero left f454, was s1's freezing power, A262/A263): both born f451, warriors in y 2850-2950 before;
    # zero: both into 2750-2850 by f466, first leaves the square f490; two: a warrior dies ~f500-506 before any
    # leaves, the latch is that death, f506. Simulator: 482 / 511. Departures include walking, not just reaction.
    if not simai.available():
        pytest.skip('no ra3model.ai (labpaths.ENGINE_MODEL)')
    lefts = []
    for name, bench in (('aidodgezero', 490), ('aidodgetwo', 506)):
        run = simai_run.run(name, 'y', until=36.0)
        rows = [v for _, v in run.sim.series]
        _, born, left, _ = rows[-1]
        assert born == 451, rows
        assert abs(left - bench) <= 10, (name, left, bench)
        lefts.append(left)
    assert lefts[0] < lefts[1], lefts
