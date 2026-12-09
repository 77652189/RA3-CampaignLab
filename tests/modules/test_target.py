"""engine.orders.target (command family C1): the picks on stand-ins -- the host's queries a plain reach rule."""
import itertools
import types

import numpy as np
from test_plans import small  # noqa: F401,I001  (tests/ is on the path by its conftest; puts experimental/cnv on it)
from engine.orders import target  # noqa: E402

Q = types.SimpleNamespace(hostile=lambda a, t: a.owner != t.owner, can_hit=lambda w, t: True,
                          in_range=lambda a, t, w, d=None: np.hypot(t.x - a.x, t.y - a.y) - a.radius - t.radius <= 20,
                          side_sees=lambda s, t: True, shot_blocked=lambda a, t, w: False, reach_of=lambda w: 20,
                          unshot={'Ice'}, ai=(), frame_now=lambda: 0, garrison=types.SimpleNamespace(track=lambda a, out, blocked: None,
                                                                         settling=lambda a: False, where={}))
SERIAL = itertools.count()


def body(x, owner='them', template='Tank', status=(), kinds=(), radius=0.0, **kw):
    kw = dict(mode='attack', acquire=(), ai_acquire=False, goal=None, weapons=[{}], aiupdate=types.SimpleNamespace()) | kw
    return types.SimpleNamespace(x=x, y=0.0, owner=owner, template=template, status=set(status), kinds=set(kinds),
                                 radius=radius, alive=True, serial=next(SERIAL), **kw)


def pick(a, targets, aimable=None):
    got = target.picks(a, targets, {t.serial for t in targets} if aimable is None else aimable,
                       np.array([t.x for t in targets]), np.array([t.y for t in targets]), Q)
    return got and got[2][0]


def test_the_order_first_then_the_nearest_it_may_take():
    a, far = body(0, 'us'), body(15)
    skip = [body(5, template='Ice'), body(5, status={'NON_AUTOACQUIRABLE'}), body(5, kinds={'STRUCTURE'})]
    ties = [body(10) for _ in range(3)]                         # one point: the first in the list
    assert pick(a, skip + ties + [far]) is ties[0]
    a.goal = far
    assert pick(a, skip + ties + [far]) is far
    assert pick(a, skip + ties + [far], aimable=set()) is ties[0]        # the order's target out of the fight
    a.goal, a.mode = None, 'move'
    assert pick(a, ties) is None                                 # idle without AutoAcquireEnemiesWhenIdle YES
    assert pick(body(0, 'us', mode='move', acquire=('YES',)), ties) is ties[0]
    assert pick(a, [body(0, 'us')]) is None and target.picks(a, [], set(), np.array([]), np.array([]), Q) is None


def test_an_unforced_order_leaves_a_target_turned_neutral():
    """A461 bench a1old fall: the Hammer left P5 at 33 % once it went civilian; a forced attack takes any relation."""
    house, foe = body(5, 'civ'), body(15)
    a = body(0, 'us', goal=house, aiupdate=types.SimpleNamespace(forced=False))
    q, Q.hostile = Q.hostile, lambda a, t: t.owner == 'them'
    try:
        assert pick(a, [house, foe]) is foe
        a.aiupdate.forced = True
        assert pick(a, [house, foe]) is house
    finally:
        Q.hostile = q


def test_structures_and_the_reach_cut():
    hq, gun = body(5, kinds={'STRUCTURE'}), body(5, kinds={'STRUCTURE', 'FS_BASE_DEFENSE'})
    assert pick(body(0, 'us'), [hq, gun]) is gun
    assert pick(body(0, 'us', acquire=('ATTACK_BUILDINGS',)), [hq]) is hq
    assert target.takes_by_itself(body(0, 'us'), hq, types.SimpleNamespace(unshot=set(), ai={'us'}))
    near = body(3)                                              # review ll #4: a nearer tank, both rules still pick hq
    assert pick(body(0, 'us', ai_acquire=True), [hq]) is hq      # AI auto-acquire takes a plain structure
    assert pick(body(0, 'us', goal=hq), [near, hq]) is hq       # an order naming the structure beats the nearer foe
    big = body(60, radius=50.0)                                 # 60 by centre, 10 by edge: the biggest radius pads it
    assert pick(body(0, 'us'), [big]) is big


def test_a_passenger_picks_from_its_house_not_its_seat():
    house = body(0, 'us', template='Nope', kinds={'STRUCTURE'}, radius=10.0)   # no box: a circle
    a, man = body(8, 'us'), body(28)                            # the seat 20 off the man, the centre 28
    held = body(-26, template='Nope', kinds={'STRUCTURE'}, status={'CONTAINER_OCCUPIED'}, radius=5.0)
    assert pick(a, [man, held]) is man                          # standing at 8: the man is nearer and in reach
    Q.garrison.where[a.serial] = house
    try:                                                        # A487: by the house's centre (26 < 28) and circle
        assert pick(a, [man, held]) is held
    finally:
        Q.garrison.where.clear()


def test_what_it_took_by_itself_is_kept_while_it_may():
    """A571 ② (bench a1pick ret 兵 222): a passenger is not drawn off its own pick by a nearer foe; a lost one is
    replaced. Standing units and turrets take the nearest each time (aitargetnear a, aipullpctlo b: they focus)."""
    from engine.kernel import interfaces
    ai = types.SimpleNamespace(victim=None)
    a = body(0, 'us', aiupdate=ai, modules=[ai], find=lambda k: ai if k is interfaces.AIUpdate else None)
    old, new = body(15), body(5)
    assert pick(a, [old]) is old and pick(a, [new, old]) is new  # standing: the nearest
    Q.garrison.where[a.serial] = body(0, 'us', template='Nope', kinds={'STRUCTURE'})
    try:
        assert pick(a, [old]) is old and ai.victim is old
        assert pick(a, [new, old]) is old                       # a nearer one now: it keeps on its own target
        assert pick(a, [new, body(40)]) is new and ai.victim is new  # the old one gone: the nearest again
    finally:
        Q.garrison.where.clear()
