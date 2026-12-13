"""Retail Iron Curtain RESET: separate enemy and friendly owners, powered pads."""
from types import SimpleNamespace

from maps import island, probe_range
from modkit.model import Mission


def mission():
    m = Mission(name='CampInfReset', map=probe_range, units=[])
    for role, lane, side in (('enemy', 'base', 's1'), ('ally', 'high', 's2')):
        m.put('SovietSuperWeapon', lane + ' gun', side=side,
              role=role, name='Reset building ' + role)
        m.put('SovietPowerPlant', lane + ' gun', 350, 0, side=side,
              role=role + ' plant', name='Reset plant ' + role)
        m.put('AlliedInfiltrationInfantry', lane + ' gun', 0, -180,
              role=role + ' spy', name='Reset spy ' + role)
    return m


def prototype(enemy=False):
    bench_map = SimpleNamespace(**vars(probe_range))
    bench_map.PLAYERS = {**probe_range.PLAYERS, 'civ': island.NEUTRAL['civ']}
    m = Mission(name='CampInfA1', map=bench_map, units=[])
    m.put('AlliedSuperWeapon', 'west field', side='s1' if enemy else 'civ',
          role='prototype', name='Reset prototype')
    m.put('AlliedInfiltrationInfantry', 'west field', 0, -180, role='spy', name='Reset spy')
    m.waypoint('prototype', 'Reset prototype pad', 'west field')
    m.waypoint('spy', 'Reset spy pad', 'west field', 0, -180)
    return m


def timers():
    """A543: enemy Iron Curtain (spy), untouched Iron Curtain, enemy Chronosphere (spy), each powered."""
    m = Mission(name='CampInfRstT', map=probe_range, units=[])
    for role, lane, template, spy in (('ic', 'base', 'SovietSuperWeapon', True), ('still', 'high', 'SovietSuperWeapon', False),
                                      ('chrono', 'order', 'AlliedSuperWeapon', True)):
        m.put(template, lane + ' gun', side='s1', role=role, name='Reset host ' + role)
        m.put('SovietPowerPlant', lane + ' gun', 350, 0, side='s1', role=role + ' plant', name='Reset plant ' + role)
        if spy:
            m.put('AlliedInfiltrationInfantry', lane + ' gun', 0, -180, role=role + ' spy', name='Reset spy ' + role)
    return m


MISSION = {'engine_infreset_t': timers, 'engine_infreset': mission, 'engine_infreset_a1': prototype,
           'engine_infreset_a1_enemy': lambda: prototype(enemy=True)}
