"""What a built mod carries, as one fingerprint per kind of content per level (docs/engine/launcher.md section 2): the
build writes it into the mod folder (cnv_build.json); the launcher recomputes it from the missions -- no SDK, no
compile -- and says which kinds of which levels changed since that build.

Computed from the Mission objects (model.Mission), not from source files: an edit that does not change what goes into
the mod does not count, and each field says which kind it is. A function counts by its code and what it closes over; a
module (a map's terrain) by its source file. Difficulty has no field of its own yet: it rides in scripts and units.
"""
import dataclasses
import hashlib
import inspect
import json
import os
import types

STAMP = 'cnv_build.json'
TOOL = 1                                # bump when the fingerprint changes meaning: an old stamp then reads "unknown"
KINDS = {                               # kind -> Mission fields; a field in none of them lands in 'other'
    'map': ('map', 'objects', 'waypoints', 'areas', 'marks', 'views', 'spells'),
    'scripts': ('scripts', 'objectives', 'endings', 'teams', 'templates', 'sides', 'ai_wake', 'countdowns', 'stages',
                'cast', 'later', 'facts', 'spawns'),
    'units': ('units', 'assets', 'replaces'),
    'text': ('strings', 'lines', 'subtitles', 'music', 'voice', 'video', 'statics'),
    'inject': ('ext', 'ext_logs', 'inject'),
}
WORDS = {'map': '地图', 'scripts': '脚本', 'units': '单位数据', 'text': '文字和声音', 'inject': '注入设置', 'other': '其他'}


def _canon(x, seen):
    """A text that is the same whenever `x` would build the same: sets and dicts sorted, no ids, no addresses."""
    if x is None or isinstance(x, (bool, int, float, str)):
        return repr(x)
    if isinstance(x, (bytes, bytearray)):
        return 'b:' + hashlib.sha1(x).hexdigest()
    if isinstance(x, types.ModuleType):
        f = getattr(x, '__file__', None)
        return 'mod:' + x.__name__ + ':' + (hashlib.sha1(open(f, 'rb').read()).hexdigest() if f else '')
    if id(x) in seen:
        return '<cycle>'
    seen = seen | {id(x)}
    if isinstance(x, (list, tuple)):
        return '[' + ','.join(_canon(v, seen) for v in x) + ']'
    if isinstance(x, (set, frozenset)):
        return '{' + ','.join(sorted(_canon(v, seen) for v in x)) + '}'
    if isinstance(x, dict):
        return '{' + ','.join(sorted(_canon(k, seen) + ':' + _canon(v, seen) for k, v in x.items())) + '}'
    if isinstance(x, (types.FunctionType, types.MethodType)):
        fn = getattr(x, '__func__', x)
        cells = [c.cell_contents for c in (fn.__closure__ or ()) if _filled(c)]
        return f'fn:{fn.__module__}.{fn.__qualname__}:{_code(fn.__code__)}:{_canon(cells, seen)}'
    if dataclasses.is_dataclass(x):
        return type(x).__name__ + _canon({f.name: getattr(x, f.name) for f in dataclasses.fields(x)}, seen)
    if hasattr(x, '__dict__'):
        return type(x).__name__ + _canon(vars(x), seen)
    return type(x).__name__ + ':' + repr(x)


def _filled(cell):
    try:
        cell.cell_contents
        return True
    except ValueError:
        return False


def _code(co):
    consts = [_code(c) if inspect.iscode(c) else repr(c) for c in co.co_consts]
    return hashlib.sha1(co.co_code + repr((consts, co.co_names)).encode()).hexdigest()[:12]


def kinds(mission):
    """{kind: fingerprint} of one mission."""
    fields = {f.name: getattr(mission, f.name) for f in dataclasses.fields(mission)}
    out = {}
    for kind, names in KINDS.items():
        out[kind] = _canon({n: fields.pop(n) for n in names if n in fields}, frozenset())
    out['other'] = _canon(fields, frozenset())
    return {k: hashlib.sha1(v.encode()).hexdigest()[:16] for k, v in out.items()}


def stamp(build, levels, dll=None):
    """The stamp of a build of `levels` ({slot: Mission}); `dll`: the ra3ext.dll that goes with it, if any."""
    return {'tool': TOOL, 'build': build, 'levels': {str(slot): kinds(m) for slot, m in sorted(levels.items())},   # str: as JSON reads it back
            'dll': _file_sha(dll)}


def _file_sha(path):
    return hashlib.sha1(open(path, 'rb').read()).hexdigest()[:16] if path and os.path.isfile(path) else None


def write(folder, st):
    with open(os.path.join(folder, STAMP), 'w', encoding='utf-8') as f:
        json.dump(st, f, ensure_ascii=False, indent=1, sort_keys=True)


def read(folder):
    try:
        with open(os.path.join(folder, STAMP), encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def changes(old, new):
    """{slot: [kind ...]} that differ between two stamps (a level added or gone: every kind); None when `old` cannot be
    compared (missing, or another fingerprint version)."""
    if not old or old.get('tool') != new['tool']:
        return None
    out = {}
    for slot in sorted(set(old['levels']) | set(new['levels'])):
        a, b = old['levels'].get(slot, {}), new['levels'].get(slot, {})
        diff = sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))
        if diff:
            out[slot] = diff
    if old.get('dll') != new.get('dll'):
        out['dll'] = ['inject']
    return out
