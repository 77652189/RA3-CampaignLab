"""Three isolated ore lines, each with one collector and no refinery spawn."""
from types import SimpleNamespace

from modkit import resources
from maps import probe_range
from missions.queuedock_bench import mission as dock_mission


def mission():
    m = dock_mission()
    m.name = 'CampTrade'
    m.ext, m.ext_logs = True, ('dock',)
    lanes = ('p1', 's1', 's2')
    m.facts['ore lanes'] = lanes
    fields = [resources.Field(side, x, 4200.0, 45.0, 0)
              for side, x in zip(lanes, (3000.0, 1500.0, 4300.0))]
    m.map = SimpleNamespace(**vars(probe_range))
    m.map.SITES = {**probe_range.SITES, **resources.sites(fields)}
    m.map.FIELDS = fields
    m.map.OBJECTS = resources.objects(fields, node_facing=resources.MEASURED)
    m.put('AlliedConstructionYard', 'pace goal')
    m.waypoint('cast', 'Free Trade cast', 'pace goal')
    for side in lanes[1:]:
        site = f'{side} refinery'
        team = m.crew(f'Trade{side}', side=side)
        m.put(m.role('refinery').template, site, side=side, props={'originalOwner': team})
        m.put('AlliedMiner', site, -110, 0, side=side, props={'originalOwner': team})
    caster, ally, enemy = (m.player(side) for side in lanes)
    m.sides['p1'] = {'playerAllies': ally, 'playerEnemies': enemy}
    m.sides['s1'] = {'playerFaction': 'PlayerTemplate:Allies', 'playerAllies': caster, 'playerEnemies': enemy}
    m.sides['s2'] = {'playerFaction': 'PlayerTemplate:Allies', 'playerAllies': '', 'playerEnemies': f'{caster} {ally}'}
    m.relations = {(caster, ally): 'Friend', (ally, caster): 'Friend',
                   (caster, enemy): 'Enemy', (enemy, caster): 'Enemy',
                   (ally, enemy): 'Enemy', (enemy, ally): 'Enemy'}
    return m


MISSION = {'engine_freetrade_x': mission}
