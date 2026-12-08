"""An approach stays pending until movement reaches entry range."""
import math

import engine.testing.small as simsmall
from engine.kernel import interfaces
from engine.modules import locomotor  # noqa: E402
from engine.orders import order as simorder  # noqa: E402


def test_garrison_approach_enters_with_a_route_still_pending_at_the_building_edge():
    s = simsmall.small_world(model=False)
    house = s.add('house', 'AM_Apartments_01', 'PlyrCivilian', 1400, 2500)
    b = s.add('walker', 'AlliedAntiInfantryInfantry', 'Player_1', 1240, 2500)
    locomotor.write(s.world, b, speed=120)
    b.goal = house                      # sending it (and putting it in, below) drops a goal it had
    assert s.garrison.send(b, house)
    assert s.garrison.going[b.serial] == (b, house) and s.garrison.held(house) == [] and b.goal is None

    route = b.path.copy()
    assert route
    b.path, b.goal = [], None  # the approach was interrupted 160 units from the building
    s.garrison.due()
    assert s.garrison.going[b.serial] == (b, house) and s.garrison.held(house) == []
    assert b.path == route

    # Each half-second tick covers 60. After one move x=1300,
    # still 100 away; after two x=1360, now within the footprint plus 20.
    s.move()
    s.garrison.due()
    assert (b.x, b.y) == (1300, 2500) and s.garrison.held(house) == []
    s.t = 0.5
    s.move()
    assert (b.x, b.y) == (1360, 2500) and b.path
    b.goal = house
    s.garrison.due()
    assert b.serial not in s.garrison.going and s.garrison.held(house) == [b]
    assert 'ENCLOSED' in b.script_status and b.path == [] and b.goal is None


def test_a_man_walked_in_and_seated_off_the_centre_is_not_held_up():
    """A466 (bench a1:hold): the six peacekeepers walked into P1 (OD_Warehouse01, seats off its centre) clear each
    conscript wave in 2-3 s; still on their plain move to the centre (held_up) they never fired."""
    s = simsmall.small_world(model=False)
    house = s.add('house', 'OD_Warehouse01', 'PlyrCivilian', 1400, 2500)
    b = s.add('walker', 'AlliedAntiInfantryInfantry', 'Player_1', 1240, 2500)
    locomotor.write(s.world, b, speed=400)
    assert s.garrison.send(b, house) and b.mode == 'move'
    s.move()
    s.garrison.due()
    assert s.garrison.held(house) == [b] and math.dist((b.x, b.y), (house.x, house.y)) > simorder.ARRIVE
    assert not simorder.held_up(b)


def test_a_man_turned_away_from_a_full_house_stops_at_its_side():
    """A459 (bench a1:hold): the five P1 had no room for stood around it, not on its centre."""
    s = simsmall.small_world(model=False)
    house = s.add('house', 'AM_Apartments_01', 'PlyrCivilian', 1400, 2500)
    for k in range(s.garrison.box(house)['max']):
        assert s.garrison.put(s.add(f'in {k}', 'AlliedAntiInfantryInfantry', 'Player_1', 1400, 2500), house, script=True)
    b = s.add('walker', 'AlliedAntiInfantryInfantry', 'Player_1', 1240, 2500)
    locomotor.write(s.world, b, speed=120)
    assert s.garrison.send(b, house)
    s.move()
    s.t = 0.5
    s.move()
    s.garrison.due()
    assert b.serial not in s.garrison.going and b not in s.garrison.held(house)
    assert b.dest[0] < 1380 and abs(b.dest[1] - 2500) < 1e-6     # its side, on its way in: not the centre
    second = s.add('second', 'AlliedAntiInfantryInfantry', 'Player_1', 1240, 2500)
    s.garrison._turn_away(second, house, 50.0)                     # the next one round the other side
    assert second.dest[0] > 1440


def test_a_house_empties_only_on_a_hit_crossing_its_line():
    """A566 (bench engine_pkgar pko / pkp): UNIT_SET_HEALTH 30 % on a held house lets nobody out, nor do hits once it is
    under; a hit taking it from above the line to under it does."""
    s = simsmall.small_world(model=False)
    house = s.add('house', 'AM_Apartments_01', 'PlyrCivilian', 1400, 2500)
    assert s.garrison.put(s.add('in', 'SovietAntiInfantryInfantry', 'Player_2', 1400, 2500), house, script=True)
    body = house.find(interfaces.Body)
    for pct, hit, out in ((30.0, False, False), (20.0, True, False), (50.0, False, False), (30.0, True, True)):
        body.set_percent(pct)
        if hit:
            body.set_last_damage(None)
        s.garrison.due()
        assert (s.garrison.held(house) == []) == out, pct
