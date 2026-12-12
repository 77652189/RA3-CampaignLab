"""Fallback replay: return, home wait and measured second-departure ordering."""
from test_simai_bench_b import lib, _probe_run, pytestmark  # noqa: F401
import pytest


@pytest.fixture(scope='module')
def trips(lib):
    return {b: _probe_run(b, lib, 60.0)[1] for b in ('aifbshort', 'aifblong')}


def test_fallback_distance_both_teams_return_alive(trips):
    # B 12-11: A572 H24c's xfail (a trip lost one at the guarded plant, as aipullpctlo b) passes since the team's two
    # formation moves follow FormationAssistant (model tactics._formation: the go a row about the target, not one spot)
    # B 11-23 K3's xfail (the first trip walked into the guards' reach) passes since A486: the reach to a BOX
    # structure is its box (engine/combat/range.gap), so the team stops nearer the plant; not traced further
    # B round 230's xfail (aifbshort lost one Peacekeeper on the way home since 65873f7c) passes since structures
    # dead in a fight leave their survivor (E, CreateObjectDie, model da5b198 and be5d767 alike); why not traced
    """benches/ai/tactics/checks.py#engine_aifallback: both reach the far area and return with four."""
    for build in ('aifbshort', 'aifblong'):
        rows = trips[build]
        out = next(i for i, r in enumerate(rows) if r['步兵在家'] == 0)
        back = next(i for i in range(out, len(rows)) if rows[i]['步兵在家'] == 4)
        assert any(r['到远厂'] >= 1 for r in rows[out:back])
        assert any(r['中途人数'] >= 1 for r in rows[out:back])
        assert all(r['步兵数'] == 4 for r in rows[:back + 1])


def test_fallback_distance_first_return_and_departure(trips):
    # B 12-11: its xfail (B205 / B230: aifbshort lost one on the return, so never four home) passes with the same change
    """benches/ai/tactics/checks.py#engine_aifallback: the measured second-departure ordering."""
    returns, departures = [], []
    for build in ('aifbshort', 'aifblong'):
        rows = trips[build]
        out = next(i for i, r in enumerate(rows) if r['步兵在家'] == 0)
        back = next(i for i in range(out, len(rows)) if rows[i]['步兵在家'] == 4)
        departure = next(i for i in range(back + 1, len(rows)) if rows[i]['步兵在家'] < 4)
        returns.append(back)
        departures.append(departure)
        # Bench: each team waits 18 one-second samples at home (s35..52 /
        # s31..48). Allow phase/path differences without accepting an instant rejoin.
        assert 15 <= departure - back <= 20
        assert all(r['步兵数'] == 4 for r in rows[:departure + 1])
    assert returns[0] > returns[1]
    # Bench: short leaves again s53, long s49; assert behavior, not exact seconds.
    assert departures[0] > departures[1]
