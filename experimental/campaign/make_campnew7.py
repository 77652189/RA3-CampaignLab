"""CampNew6 with a map stream compiled by us (mapxml.py + BinaryAssetBuilder) in place of retail Heidelberg's
map.* / map.10.* / map.11.* (CampNew7).

  python -I -X utf8 experimental/campaign/make_campnew7.py   -> Documents\\Red Alert 3\\Mods\\CampNew7

The stream (mapxml.link): our GameMap, compiled by BAB from the map.xml generated out of the edited .map, plus
every instance it references that the static / global / audio streams lack, copied at their newest (1.12 layout)
layer from the worldbuilder stream and retail Heidelberg's own layers, plus Heidelberg's atlas and campaign
overrides. No GameScriptLists (the scripts come from the .map). A bench run that looks like CampNew6 (textured
terrain, city props, the CNV caption) means our linked stream works.
"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import make_campnew6 as c6                      # noqa: E402
import mapxml                                   # noqa: E402
from mapscript import MapFile                   # noqa: E402

c4, c2 = c6.c4, c6.c4.c2
NAME = 'CampNew7'
MAP_MOD = NAME + 'Map'          # separate SDK mod folder for the map compile
GAME_MAP_ID = 'CAMP_A03_Heidelberg_Smith'      # same id as the retail stream had (atlas lookup unknown yet)

_edited = c6.edited_map_files  # the map this one compiles
SDK_OBJECTS = False             # make_campnew12 sets it
EXTRA_TEMPLATES = {}            # our own GameObjects (make_campnew13)
OWN_ATLAS = os.environ.get('CNV_OWN_ATLAS') == '1'     # compile the terrain atlas ourselves (make_campnew22)
# name prefixes of BAB-built instances to link although nothing references them: the game looks these up by name
# at run time (a GameObject's CommandSet and ButtonImage, a LogicCommandSet's commands), so the reference walk from
# the GameMap never reaches them (make_campnew26: production button, build command, factory command set)
EXTRA_OWN = []
EXTRA_ALL = []                  # our XML files nothing references, included type="all" (make_campnew27 button UI)
SPAWNS = []                     # templates made at run time by name, placed by nobody (mapxml.map_xml made=)
# retail instances we recompile with changes under the same id, linked over the retail ones: a bare name is a
# GameObject id (make_campnew33: 复仇 death module), 'Type:id' any other instance (AIData:AIData, from global.xml)
OVERRIDE = []


def override_names():
    """OVERRIDE as instance names (bytes): a bare id is a GameObject's."""
    return {(n if ':' in n else 'GameObject:' + n).encode() for n in OVERRIDE}


def spawn_names(new, own):
    """The instances of `new` (the link library: the worldbuilder / base map layers + BAB's output) that are a SPAWNS
    template's GameObject the static stream lacks and not in `own` yet: nothing on the map references them -- an OCL
    or a script names them at run time -- so the reference walk from the GameMap leaves them out (bench 11-17, A272:
    map.xml included CAMP_AlliedBomberAircraft_Infantry_1 type="all", BAB built it, the drop still made nothing; the
    worldbuilder layer has it, so it is the library's, not BAB-only)."""
    wanted = {('gameobject:' + t).lower() for t in SPAWNS} - (mapxml.stream_names() if SPAWNS else set())
    have = {(x.entry[0], x.entry[1]) for x in own}
    return [v for v in new if v.name.decode('latin-1').lower() in wanted and (v.entry[0], v.entry[1]) not in have]


def placed_templates(m):
    """The template names of every object on the map (an object node's head: u16 length at 20, the name at 22)."""
    objs = next(n for _, n in m.walk() if n.name == 'ObjectsList')
    return {k.head[22:22 + int.from_bytes(k.head[20:22], 'little')].decode('latin-1') for k in objs.kids}


def compile_map(m):
    import lint                 # the bench pitfalls, from the files alone, before the compile (lint.py)
    # an object linked by name (experimental/cnv parts.assemble links every unit) loads though the map places none
    # (bench 2026-10-22: ice_spawn's OCL made one), so it counts as placed for the spawn rule
    linked = {e.decode('latin-1').split(':', 1)[1] for e in EXTRA_OWN
              if isinstance(e, bytes) and e.startswith(b'GameObject:')}
    lint.run(EXTRA_TEMPLATES, EXTRA_ALL, placed=placed_templates(m) | linked,
             overrides=[n for n in OVERRIDE if ':' not in n])
    text, unknown = mapxml.map_xml(m, GAME_MAP_ID, EXTRA_TEMPLATES, atlas=OWN_ATLAS, also=EXTRA_ALL, refs=c2.EXTRA_STATIC,
                                   made=SPAWNS)
    print('map.xml:', text.count('type="instance"'), 'object files; no definition (roads, waypoints):', unknown)
    rel = os.path.join('data', 'maps', 'official', c2.NEW_STEM)
    src = os.path.join(c2.SDK, 'Mods', MAP_MOD, rel)
    os.makedirs(src, exist_ok=True)
    with open(os.path.join(src, 'map.xml'), 'w', encoding='utf-8', newline='\r\n') as f:
        f.write(text)
    log = os.path.join(c2.SDK, f'_build_{MAP_MOD}.log')
    with open(log, 'w') as f:
        subprocess.run([os.path.join(c2.SDK, 'tools', 'BinaryAssetBuilder.exe'), os.path.join(src, 'map.xml'),
                        f'/od:{c2.SDK}\\BuiltMods', f'/iod:{c2.SDK}\\BuiltMods', '/ls:true', '/gui:false',
                        '/pc:true', '/vf:false', '/el:0'], cwd=c2.SDK, stdout=f, stderr=subprocess.STDOUT, check=True)
    out = os.path.join(c2.SDK, 'BuiltMods', 'mods', MAP_MOD.lower(), rel)
    return lambda name: open(os.path.join(out, name), 'rb').read()


def map_files():
    files = dict(_edited())
    the_map = next(p for p in files if p.lower().endswith('.map'))
    (bh, bE, bC, bB), braw = mapxml.read_stream('map.', compile_map(MapFile(files[the_map])))
    gm = next(k for k, e in enumerate(bE) if mapxml.sa.cstr(bB[2], e[6]).startswith(b'GameMap:'))
    own = [mapxml.Inst(list(bE[gm]), bC[gm], mapxml.sa.refs(bB, bE[gm]), mapxml.sa.cstr(bB[2], bE[gm][6]),
                       mapxml.sa.cstr(bB[3], bE[gm][7]), 'ours')]
    # retail Heidelberg's own layers (as shipped in the mod: map, map.10, map.11) on top of the worldbuilder stream
    get = files.__getitem__
    base = mapxml.layered([(get, c2.NEW_DIR + s) for s in ('map.', 'map.10.', 'map.11.')])
    library = mapxml.layered(mapxml.WB_LAYERS)
    library.update(base)
    # the base map's own instances besides GameMap / script lists come along: its atlas and its campaign
    # overrides of static objects (AlliedMCV ...), which no reference from the GameMap would pull in
    own += [x for x in base.values() if not x.name.startswith((b'GameMap:', b'GameScriptList:'))]
    if OWN_ATLAS:       # our TerrainTextureAtlas (BAB, from SDK v3's ART:Terrain sources) replaces Heidelberg's
        atlas = [mapxml.Inst(list(e), c, mapxml.sa.refs(bB, e), mapxml.sa.cstr(bB[2], e[6]),
                             mapxml.sa.cstr(bB[3], e[7]), 'ours')
                 for e, c in zip(bE, bC) if mapxml.sa.cstr(bB[2], e[6]).startswith(b'TerrainTextureAtlas:')]
        assert len(atlas) == 1, 'BAB built no atlas'
        own = [x for x in own if not x.name.startswith(b'TerrainTextureAtlas:')] + atlas
        library.pop((atlas[0].entry[0], atlas[0].entry[1]), None)
        print('  our atlas:', atlas[0].name.decode(), len(atlas[0].chunks[0]), 'bytes')
    # assets only BAB has (our own templates and what they bring along) come from BAB's output
    new = {(e[0], e[1]): mapxml.Inst(list(e), c, mapxml.sa.refs(bB, e), mapxml.sa.cstr(bB[2], e[6]),
                                     mapxml.sa.cstr(bB[3], e[7]), 'sdk')
           for e, c in zip(bE, bC) if (e[0], e[1]) not in library}
    library.update({k: v for k, v in new.items() if not v.name.startswith(b'GameMap:')})
    if EXTRA_OWN:
        extra = [v for v in new.values() if v.name.startswith(tuple(EXTRA_OWN))]
        own += extra
        print('  linked by name:', sorted(v.name.decode() for v in extra))
    made = spawn_names(library.values(), own)
    if made:            # retail templates made at run time by name (map_xml made=), compiled because the stream lacks them
        own += made
        print('  made at run time, linked by name:', sorted(v.name.decode() for v in made))
    if OVERRIDE:        # retail instances we recompiled (EXTRA_TEMPLATES / EXTRA_ALL under the retail id): ours, linked always
        wanted = override_names()
        ov = {(e[0], e[1]): mapxml.Inst(list(e), c, mapxml.sa.refs(bB, e), mapxml.sa.cstr(bB[2], e[6]),
                                        mapxml.sa.cstr(bB[3], e[7]), 'sdk')
              for e, c in zip(bE, bC) if mapxml.sa.cstr(bB[2], e[6]) in wanted}
        assert len(ov) == len(wanted), ('BAB did not build every override', len(ov), OVERRIDE)
        library.update(ov)
        own = [x for x in own if (x.entry[0], x.entry[1]) not in ov] + list(ov.values())
        print('  retail instances overridden:', sorted(v.name.decode() for v in ov.values()))
    if SDK_OBJECTS:     # test: BAB's own GameObjects (SDK layout) in place of the retail 1.12 ones
        sdk = {(e[0], e[1]): mapxml.Inst(list(e), c, mapxml.sa.refs(bB, e), mapxml.sa.cstr(bB[2], e[6]),
                                         mapxml.sa.cstr(bB[3], e[7]), 'sdk')
               for e, c in zip(bE, bC) if mapxml.sa.cstr(bB[2], e[6]).startswith(b'GameObject:')}
        library.update(sdk)
        own = [sdk.get((x.entry[0], x.entry[1]), x) for x in own]
        print('  SDK-compiled GameObjects used:', len(sdk))
    have = mapxml.table(mapxml.TOP_TABLES)
    type_hash = {k[0]: v for k, v in have.items()}
    (man, b, r, i), missing, stale = mapxml.link(own, library, have, type_hash, bh, (braw[1][:4], braw[2][:4],
                                                 braw[3][:4]), bB[1])
    (h, E, _, bufs), _ = mapxml.read_stream('', {'manifest': man, 'bin': b, 'relo': r, 'imp': i}.__getitem__)
    names = [mapxml.sa.cstr(bufs[2], e[6]).decode() for e in E]
    count = {}
    for n in names:
        count[n.split(':')[0]] = count.get(n.split(':')[0], 0) + 1
    print('linked stream:', len(E), 'instances', count)
    print('  unresolved references:', [f'{t:08x}:{i:08x} (from {", ".join(v.name.decode() for v in own + list(library.values()) if (t, i) in v.refs)})'
                                       for t, i in missing], '; older layout:', stale[:10])
    keep = {p: v for p, v in files.items() if not p.split('\\')[-1].lower().startswith('map.')}
    for x, v in zip(('manifest', 'bin', 'relo', 'imp'), (man, b, r, i)):
        keep[c2.NEW_DIR + 'map.' + x] = v
    return sorted(keep.items())


def install():
    """make_campnew6.install(), then this mod's name and the compiled map in c2 (importing changes nothing)."""
    c6.install()
    c4.NAME = c2.NAME = NAME
    c2.SRC_DIR = os.path.join(c2.SDK, 'Mods', NAME, 'data')
    c2.BUILT = os.path.join(c2.SDK, 'BuiltMods', 'mods', NAME.lower(), 'data')
    c2.OUT = c4.OUT = os.path.join(os.path.expanduser('~'), 'Documents', 'Red Alert 3', 'Mods', NAME)
    c4.c2.map_files = map_files


if __name__ == '__main__':
    install()
    c4.main()
