"""Minimal complete new mission, built from the parts that work (CampNew4).

  python -I -X utf8 experimental/campaign/make_campnew4.py   -> Documents\\Red Alert 3\\Mods\\CampNew4

  - campaign: static-stream splice (make_campnew2: Allies_New + Allies campaign of 10, all LOD top streams)
  - map: renamed bare .map + pictures in data\\maps\\official\\camp_cnv01_probe\\
  - map cache: the retail data\\mapmetadata stream with an entry for that map appended (mapcache.py; the crash on
    load in CampNew2 was the map missing from the cache). Not official (flags 0), so the game reads the .map at
    run time like a user map instead of looking for precompiled map streams.
  - strings: gamestrings.csf = installed CNVoice table + the new labels (mod.str shows Chinese as Latin-1)
"""
import os
import sys
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import make_campnew2 as c2                          # noqa: E402
import make_campnew3 as c3                          # noqa: E402
import mapcache                                     # noqa: E402
import splice_assets                                # noqa: E402
from ra3voice import big                            # noqa: E402

NAME = 'CampNew4'
OUT = os.path.join(os.path.expanduser('~'), 'Documents', 'Red Alert 3', 'Mods', NAME)
NEW_MAP = c2.NEW_DIR + c2.NEW_STEM + '.map'
assert c3.STRINGS and NEW_MAP == c3.NEW_DIR + c3.NEW_STEM + '.map'
EXTRA_FILES = []        # more (big path, bytes) for the mod's big (a music pack's .mus: experimental/music/pack.py)
CHECKS = []             # f(files) run on the finished file list before it is written (pack.check)
CACHE_ENTRIES = []      # the map cache's entries of a mod with several maps (package.build_mod levels); [] = cache_entry()


def install():
    """Point make_campnew2 at this mod (importing this module changes nothing: ADR 0016, G7). Each probe up the chain
    (c6, c7, c18) has its own install() that calls this one first, as their imports used to run in that order."""
    name_paths(NAME, OUT)
    # bare .map (first run, 2026-10-16 03:20): loads and plays, but the terrain is black and the city props are gone,
    # they live in the map's compiled streams; so ship those too (CampNew2 crashed with them because the cache entry
    # was missing, not because of the streams). CNV_MAP_STREAMS=0 goes back to the bare map.
    c2.SHIP_STREAMS = os.environ.get('CNV_MAP_STREAMS', '1') != '0'


def name_paths(name, out=None):
    """The mod's name and what follows from it, in c2 and here: NAME, the SDK's SRC_DIR / BUILT, OUT (`out`, else the
    installed Mods folder)."""
    global NAME, OUT
    NAME = c2.NAME = name
    c2.SRC_DIR = os.path.join(c2.SDK, 'Mods', name, 'data')
    c2.BUILT = os.path.join(c2.SDK, 'BuiltMods', 'mods', name.lower(), 'data')
    OUT = c2.OUT = out or os.path.join(os.path.expanduser('~'), 'Documents', 'Red Alert 3', 'Mods', name)


def cache_entry(b=None):
    path = (b or c2.globals_build()).map
    base = next(m for m in mapcache.decode(mapcache.retail()[1][1][4:]) if 'camp_a03_heidelberg' in m['file'].lower())
    m = dict(base)
    m.update(file=path, id=zlib.crc32(path.lower().encode()), flags=0)
    return m


def main(b=None):
    """Build the mod `b` describes (package.Build); without one, the one the globals describe (the probes)."""
    b = b or c2.globals_build()
    more, checks, entries = ((b.extra_files, b.checks, b.cache_entries) if b.extra_files is not None
                             else (EXTRA_FILES, CHECKS, CACHE_ENTRIES))      # a probe's build: these globals
    c2.sources(b)
    c2.compile_mod(b)
    files = splice_assets.spliced_files(b.built)
    entries = list(entries) or [cache_entry(b)]
    for entry in entries:
        print('map cache entry:', {k: v for k, v in entry.items() if k != 'starts'}, len(entry['starts']), 'starts')
    # `more` after map_files, whose map edit adds to it (package._map_part: what it draws from the map)
    files += mapcache.with_maps(entries) + (b.map_files or c2.map_files)(b) + c3.strings(b) + more
    files = list({n.lower(): (n, v) for n, v in files}.values())      # a file named twice: the last one (EXTRA_FILES over the copied map folder)
    for check in checks:
        check(files)
    os.makedirs(b.out, exist_ok=True)
    big.write(os.path.join(b.out, f'{b.name}.big'), files)
    with open(os.path.join(b.out, f'{b.name}_1.0.skudef'), 'w', encoding='ascii', newline='') as f:
        f.write(f'mod-game 1.12\r\nadd-big {b.name}.big\r\n')
    write_launcher(b.out, b.name)
    print('->', b.out, [n.split('\\')[-1] for n, _ in files if 'static' not in n])


def write_launcher(out, name):
    """Play_<name>.bat next to the skudef: double-click starts RA3 1.13 with this mod (what the Steam launch option
    '-runver 1.13 -modConfig <skudef>' did; the same RA3.exe -modConfig route as launch_arsenal.bat). Extra
    arguments pass through (e.g. -win for a windowed test)."""
    import labpaths
    bat = os.path.join(out, f'Play_{name}.bat')
    with open(bat, 'w', encoding='ascii', newline='') as f:
        f.write(f'@echo off\r\nstart "" "{os.path.join(labpaths.GAME, "RA3.exe")}" -runver 1.13 '
                f'-modConfig "%~dp0{name}_1.0.skudef" %*\r\n')
    return bat


if __name__ == '__main__':
    install()
    main()
