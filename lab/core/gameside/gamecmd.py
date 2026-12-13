"""How a game is started, and what ra3ext says it installed: one copy for the bench (testbench/harness.py) and the
player's launcher (play.py) -- docs/engine/launcher.md R1, ADR 0028. No heavy imports.

  game_args(root, skudef, win)  the game's command line: <root>\\Data\\RA3_1.13.game, the 1.13 config, the mod
  launch_command(args, log, cwd) ra3ext_launch around it (it injects only a mod whose folder holds ra3ext.allow)
  parse_launch(text) / caps(text) the launcher's one line / the dll's `cap: name= state=` lines
"""
import hashlib
import importlib.util
import json
import os
import re
import sys

if 'labpaths' not in sys.modules:                                # by its path (G4)
    _s = importlib.util.spec_from_file_location('labpaths', os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                                                         '..', 'campaign', 'labpaths.py'))
    sys.modules['labpaths'] = importlib.util.module_from_spec(_s)
    _s.loader.exec_module(sys.modules['labpaths'])
import labpaths                                                  # noqa: E402

EXT = os.path.join(labpaths.WORK, 're', 'ext', 'ra3ext', 'bin')
EXT_LAUNCH = os.environ.get('RA3EXT_LAUNCH') or os.path.join(EXT, 'ra3ext_launch.exe')
DLL = os.path.join(EXT, 'ra3ext.dll')
ENTRIES = os.path.join(labpaths.WORK, 're', 'inject_entries.json')   # private: entry set name -> RA3EXT_ENTRY spec
EXT_LOGS = {'dock': 'RA3EXT_DOCK',      # ra3ext.allow word -> the variable the dll turns that log on by (D173)
            'target': 'RA3EXT_TARGET',  # D174: the tgt: hooks cut aiexpb50 from f2078 to ~f830; Mission.ext_logs
            'scripts': 'RA3EXT_SCRIPTS',  # D200: scr: a script's actions starting (launcher step 6)
            'spawn': 'RA3EXT_SPAWN'}  # D209: spawn lines in ra3ext_cmd.txt (play.py cmd)
GAME_SHA = ('d9b6b37d09e4',)            # the .game we inject into: 1.13 with the large-memory patch (user 12-07)


def game_file(root):
    return os.path.join(root, 'Data', 'RA3_1.13.game')


def game_sha(root):
    """The .game's sha1 (16 hex), or None when it is not there."""
    path = game_file(root)
    return hashlib.sha1(open(path, 'rb').read()).hexdigest()[:16] if os.path.isfile(path) else None


def game_known(sha):
    return bool(sha) and sha.startswith(GAME_SHA)


def game_args(root, skudef=None, win=None):
    """The game's command line, started directly (not through RA3.exe: the dll must go into the .game's process).
    `win` (w, h) for a window; the mod's skudef chooses voice and subtitles, the config is always the 1.13 one."""
    args = [game_file(root), '-config', os.path.join(root, 'RA3_chinese_t_1.13.SkuDef'), '-runver', '1.13']
    if win:
        args += ['-win', '-xres', str(win[0]), '-yres', str(win[1])]
    return args + (['-modConfig', skudef] if skudef else [])


def _allow(args, name):
    return os.path.join(os.path.dirname(args[args.index('-modConfig') + 1]), name)


def ext_wanted(args):
    """True when the game args carry -modConfig <skudef> and that skudef's folder holds ra3ext.allow (engine line D,
    ADR 0028: the same rule ra3ext_launch injects by). Off for every mod that does not write the file."""
    if '-modConfig' not in args or args.index('-modConfig') + 1 >= len(args):
        return False
    return os.path.isfile(_allow(args, 'ra3ext.allow'))


def entry_spec(name, path=None):
    """The RA3EXT_ENTRY spec of the entry set `name` (D179: ra3ext logs each hit of those program entries, `ent:`
    lines, inject.py kind 'entry'), from the private table; None without it (the addresses stay out of public files)."""
    path = path or ENTRIES
    if not os.path.isfile(path):
        return None
    with open(path, encoding='utf-8') as f:
        spec = json.load(f).get(name)
    return spec if isinstance(spec, str) and spec else None


def ext_logs(args):
    """{variable: value} for each costly ra3ext log the mod's ra3ext.allow names (package.mark_ext), else {}. A word
    entry<name> (Mission.ext_logs) turns the entry-hit log on for the private entry set <name> (entry_spec)."""
    with open(_allow(args, 'ra3ext.allow'), encoding='ascii', errors='replace') as f:
        words = f.read().split()
    out = {EXT_LOGS[w]: '1' for w in words if w in EXT_LOGS}
    units = [re.fullmatch(r'units(?:(\d+)to(\d+))?', w) for w in words]
    units = [u for u in units if u]
    ovl = [re.fullmatch(r'overlay(\w*)', w) for w in words]
    ovl = [o for o in ovl if o]
    if ovl:     # D201: the debug overlay; overlayall = every armed unit's range (checks the projection), +probe lines
        out['RA3EXT_OVERLAY'] = ovl[0].group(1) or '1'
    save = [w[len('save'):] for w in words if re.fullmatch(r'save\d+', w)]
    if save:    # D205: save<S> = a CNV_f<frame> save every S mission seconds (never the player's checkpoint ring)
        out['RA3EXT_SAVE'] = 'every' + save[0]
    speed = [w[len('speed'):] for w in words if re.fullmatch(r'speed(ffwd|\d+)', w)]
    if speed:   # D205: speed<n> = the mission's clock n times as fast (words are alphanumeric: whole n); speedffwd = the game's fast-forward (no limit)
        out['RA3EXT_SPEED'] = speed[0]
    aip = [w[len('aiplan'):] for w in words if re.fullmatch(r'aiplan\d*', w)]
    if aip:     # D211: aip:/aib: lines, every AI player's teams and build orders every N frames (default 15)
        out['RA3EXT_AIPLAN'] = aip[0] or '15'
    uic = [w[len('uicell'):] for w in words if re.fullmatch(r'uicell\d*', w)]
    if uic:     # D222: a cell in the unit panel showing the dll's text (S1: CNV f<frame>), refreshed every N frames (default 15)
        out['RA3EXT_UICELL'] = uic[0] or '15'
    if units:   # A496: the per-frame unit log (unit: / ucmd: / money: lines, teamlog.units); units<F>to<T> = frames
        out['RA3EXT_UNITS'] = '-'.join(units[0].groups()) if units[0].group(1) else '1'
    specs = [entry_spec(w[len('entry'):]) for w in words if w.startswith('entry') and len(w) > len('entry')]
    if any(specs):
        out['RA3EXT_ENTRY'] = ','.join(x for x in specs if x)
    return out


def launch_command(args, log, cwd, exe=None, wait=False):
    """ra3ext_launch [opts] -- <game> <args...>; `wait`: the launcher stays until the game exits, prints exit=<code>."""
    return [exe or EXT_LAUNCH, '--log', log, '--cwd', cwd, '--verify-ms', '15000'] + (['--wait'] if wait else []) + \
        ['--'] + list(args)


def parse_launch(text):
    """{pid, inject, reason, dll_loaded[, exit]} from the launcher's lines 'pid=<n> inject=<yes|no> reason=<...> ...'."""
    out = {}
    for line in text.splitlines():
        if line.startswith(('pid=', 'exit=')):
            out.update(m.groups() for m in re.finditer(r'(\w+)=(.*?)(?= \w+=|$)', line))
    return out


def caps(text):
    """{capability: (state, detail)} from the dll's `cap: name=<n> state=<ok|skip|fail|off> <detail>` lines."""
    return {m[1]: (m[2], m[3]) for m in re.finditer(r'^cap: name=(\S+) state=(\S+) ?(.*?)\r?$', text, re.M)}
