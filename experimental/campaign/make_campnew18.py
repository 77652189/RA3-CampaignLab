"""A map generated from scratch (CampNew18): Heidelberg's .map only as the container (dimensions 560 x 560, chunk
layout, its 34 ground textures / atlas, players and teams); terrain, water, textures, blends, passability,
objects, waypoints, scripts, objectives and time of day are all produced by newmap.py.

  python -I -X utf8 experimental/campaign/make_campnew18.py   -> Documents\\Red Alert 3\\Mods\\CampNew18

An island in open sea; the Allies (MCV + Guardian tanks + Riptides) start on its west end, Soviet Hammer tanks
wait on the east end; a caption names the map, one objective. Built through the CampNew7 pipeline (mission slot,
map cache, linked map stream), with the map cache start positions moved to ours.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import make_campnew7 as c7                      # noqa: E402
import mapxml                                   # noqa: E402
import newmap                                   # noqa: E402
import mapscript                                # noqa: E402
import platmap                                  # noqa: E402

c6, c4, c2 = c7.c6, c7.c4, c7.c2
NAME = 'CampNew18'
CENTER, RADIUS = (2500.0, 2500.0), 1800.0
START = platmap.START                            # west end of the island
ENEMY = (3700.0, 2500.0)
CAPTION = 'SCRIPT:CNV02_INTRO'
OBJ = 'Objective01 - CNV Island'
STRINGS = {CAPTION: 'CNV02：这张地图的地形、贴图、水面、单位和脚本全部由代码生成。',
           'MISSIONOBJ:CNV02_1': 'CNV02 目标：消灭岛屿东侧的苏军坦克',
           'MISSIONOBJ:CNV02_1_DESC': '一张完全由我们的工具生成的测试地图。'}

_entry = c4.cache_entry


def cache_entry(b=None):
    e = _entry(b)
    e['starts'] = [('InitialCameraPosition', START[0], START[1], 0.0), ('Player_1_Start', START[0], START[1], 0.0),
                   ('Player_2_Start', START[0] + 60, START[1] + 60, 0.0)]
    return e



def generate(m):
    """CampNew18's map: the blank board, the noise island, demo units, one caption and objective."""
    platmap.blank(m, START)
    PREVIEWS.update(newmap.island(m, CENTER, RADIUS))
    objs = next(n for _, n in m.walk() if n.name == 'ObjectsList')

    def unit(kind, template, x, y, angle, name=''):
        objs.kids.append(mapxml.object_node(m, m.cnv_blank[kind][0], 0, template, x, y, angle=angle, objectName=name,
                                            uniqueID=f'{template} {len(objs.kids)}'))
    unit('p1', 'AlliedMCV', START[0] + 150, START[1], 0.0, 'UNIT - CNV MCV')
    for k in range(4):
        unit('p1', 'AlliedAntiVehicleVehicleTech1', START[0] + 260, START[1] - 150 + 100 * k, 0.0)
    for k in range(3):
        unit('p1', 'AlliedAntiInfantryVehicle', START[0] + 360, START[1] - 100 + 100 * k, 0.0)
    for k in range(5):
        unit('s1', 'SovietAntiVehicleVehicleTech1', ENEMY[0], ENEMY[1] - 200 + 100 * k, 3.14)

    # scripts: only ours (built before clearing: chunk versions are read off existing nodes)
    script = m.new_script('CNV02 - Intro', [m.new_content('Condition', 'CONDITION_TRUE')],
                          [m.new_content('ScriptAction', 'SHOW_MILITARY_CAPTION', CAPTION, 20.0),
                           m.new_content('ScriptAction', 'SET_MISSION_OBJECTIVE_STATUS', OBJ, 0)])
    lists = mapscript.clear_scripts(m)
    lists[2].kids.append(script)
    m.set_objectives([dict(name=OBJ, title='MISSIONOBJ:CNV02_1', desc='MISSIONOBJ:CNV02_1_DESC', bonus=0, flags=1)])


# generate's radar pictures. Map drafts outside the repo (work/mappage: sketch2map) still fill it from their terrain
# (c18.generate(m); c18.PREVIEWS.update(previews)): a package build takes them from here (package._map_part). New
# terrain: return the pictures ({'art', 'small'}) instead.
PREVIEWS = {}
_edited = c7._edited


def edited_with_previews(b=None):
    """The map folder with CampNew18's radar / preview pictures in place of Heidelberg's (a package build hands its
    map's own on by file: package._map_part)."""
    b = b or c2.globals_build()
    files = _edited(b)
    return [(path, PREVIEWS.get({b.stem + '_art.tga': 'art', b.stem + '.tga': 'small'}.get(
        path.split(chr(92))[-1].lower()), data)) for path, data in files]


def install():
    """make_campnew7.install(), then this mod: its name, strings, start positions, generated map and its pictures.
    Importing this module changes nothing (ADR 0016, G7); the probes above call it (package.build_mod does not)."""
    c7.install()
    c4.name_paths(NAME)
    c7.MAP_MOD = NAME + 'Map'
    c4.c3.STRINGS.update(STRINGS)
    c4.cache_entry = cache_entry
    c6.edit = generate
    c7._edited = edited_with_previews


if __name__ == '__main__':
    install()
    c4.main()
