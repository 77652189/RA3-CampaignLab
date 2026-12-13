"""Three owners with identical witnesses for the High Technology player upgrade."""
from benches.weapon.firing.checks import engine_missile
from maps import probe_range
from modkit.parts import Mission


def mission():
    witness = engine_missile()['shared'].target('CNVHighTechWitness')
    witness.xml = witness.xml.replace('<Behaviors>', '<Behaviors>'
        '<StatusBitsUpgrade id="ModuleTag_HighTechWitness" StatusToSet="WEAPON_UPGRADED_01">'
        '<TriggeredBy>Upgrade_AlliedHighTechnology</TriggeredBy></StatusBitsUpgrade>', 1)
    sides = ('p1', 's1', 's2')
    m = Mission(name='CampHTech', map=probe_range, units=[witness], facts={'witness sides': sides})
    m.ext = True
    caster, ally, control = (m.player(side) for side in sides)
    m.sides['p1'] = {'playerAllies': ally, 'playerEnemies': control}
    m.sides['s1'] = {'playerFaction': 'PlayerTemplate:Allies', 'playerAllies': caster, 'playerEnemies': control}
    m.sides['s2'] = {'playerFaction': 'PlayerTemplate:Allies', 'playerAllies': '', 'playerEnemies': f'{caster} {ally}'}
    m.relations = {(caster, ally): 'Friend', (ally, caster): 'Friend',
                   (caster, control): 'Enemy', (control, caster): 'Enemy',
                   (ally, control): 'Enemy', (control, ally): 'Enemy'}
    m.put('AlliedConstructionYard', 'pace goal')
    m.waypoint('cast', 'High Technology cast', 'pace goal')
    for side, site in zip(sides, ('base gun', 'high gun', 'order gun')):
        crew = m.crew(f'HighTech{side}', side=side)
        m.put(witness.id, site, side=side, name=f'HighTech {side}', props={'originalOwner': crew})
    return m


MISSION = {'engine_hightech_x': mission}
