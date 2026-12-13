"""The capability table (engine/ports/capability.py, ADR 0045 3 / 4; docs/engine/sdk-surface.md 3): 同速 (CNVSync) is
the first registered feature retail lacks -- injected through the launcher, hidden without it, not in the simulator."""
import dataclasses

import pytest

from test_plans import small  # noqa: F401,I001  (puts lab/core on the path)
from modkit import build  # noqa: E402
from simhost import simsmall  # noqa: E402
from engine.ports import capability  # noqa: E402
from engine.ports.observe import Observe  # noqa: E402

SYNC = dict(name='同速', sim=False, fallback='按钮藏、功能缺席')


def test_a1_uses_sync_injected_through_the_launcher_hidden_without_it():
    m, _, _ = build.resolve('a1', '')                       # formation.panel: ext on, word uicell15
    assert capability.table(m) == [dict(SYNC, game='inject')]
    assert capability.table(m, launched=False) == [dict(SYNC, game='fallback')]
    assert capability.table(dataclasses.replace(m, ext_logs=())) == []


def test_a_beacon_trooper_blinks_on_a_right_click_through_the_launcher_walks_without_it():
    m, _, _ = build.resolve('beacon', '')                   # units/beacon.py: every beacon trooper has BLINK
    blink = dict(name='右键闪现', sim=False, fallback='右键走路')
    assert capability.table(dataclasses.replace(m, ext=True)) == [dict(blink, game='inject')]
    assert capability.table(m) == capability.table(m, launched=False) == [dict(blink, game='fallback')]


def test_an_injected_capability_with_no_fallback_is_none_without_the_launcher():
    cap = capability.Capability('x', capability.INJECT, sim=True, fallback='', uses=lambda m: True)
    m = simsmall.small_world().m
    assert [capability.source(cap, dataclasses.replace(m, ext=e), launched=k) for e, k in
            ((True, True), (True, False), (False, True))] == ['inject', 'none', 'none']


@pytest.mark.parametrize('name, game', [('同速', 'inject'), ('y', 'engine')])
def test_a_twice_registered_or_unknown_kind_is_refused(name, game):
    with pytest.raises(ValueError):
        capability.register(capability.Capability(name, game, sim=False, fallback='', uses=bool))
    assert 'y' not in capability.REGISTRY


def test_the_runs_gaps_join_the_registered_rows_as_native_ones_not_modelled():
    s = simsmall.small_world()
    s.m = dataclasses.replace(s.m, ext=True, ext_logs=('uicell15',))
    s.unmodeled[('命令', '技能 X')] = dict(n=1, t=0.0, what='')
    assert Observe(s).capabilities(launched=False) == [
        dict(SYNC, game='fallback'), dict(name='命令 技能 X', game='native', sim=False, fallback='')]
