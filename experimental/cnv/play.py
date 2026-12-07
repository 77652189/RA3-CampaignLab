"""The launcher's front (docs/engine/launcher.md; ADR 0028). Step 1: is the installed campaign the newest build?

  python -I -X utf8 experimental/cnv/play.py status [--lang zh|intl] [--json]

Recomputes the campaign's fingerprints from the missions (buildstamp.py: no SDK, no compile, a few seconds) and
compares them with the cnv_build.json the build wrote into the mod folder. Exit 0 fresh, 1 stale, 2 unknown (no stamp,
or one from another fingerprint version). Checks once when asked: nothing polls, nothing stays running.
"""
import argparse
import contextlib
import importlib.util
import io
import json
import os
import sys

_spec = importlib.util.spec_from_file_location('build', os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                                                     'build.py'))
build = importlib.util.module_from_spec(_spec)  # by its path (G4); it puts this folder and experimental/campaign on
sys.modules['build'] = build                    # the path for its own imports, which these two ride on
_spec.loader.exec_module(build)
import buildstamp                               # noqa: E402
import langs                                    # noqa: E402

MODS = os.path.join(os.path.expanduser('~'), 'Documents', 'Red Alert 3', 'Mods')


def update_command(lang):
    return 'python -I -X utf8 experimental/cnv/build.py campaign --shell' + ('' if lang == 'zh' else f' --lang {lang}')


def status(lang='zh'):
    """{'state': fresh|stale|unknown, 'mod', 'changes': {slot: [kind]}, 'update'}"""
    import shell
    mod = shell.NAME + langs.edition(lang)['suffix']
    with contextlib.redirect_stdout(io.StringIO()):         # the levels' MISSING lines: the build's business
        levels, _ = build.campaign_levels(lang)
    now = buildstamp.stamp(mod, levels, build.DLL)
    diff = buildstamp.changes(buildstamp.read(os.path.join(MODS, mod)), now)
    state = 'unknown' if diff is None else 'stale' if diff else 'fresh'
    return {'state': state, 'mod': mod, 'changes': diff or {}, 'update': update_command(lang)}


def text(st):
    if st['state'] == 'fresh':
        return f"{st['mod']}：已是最新构建"
    head = (f"{st['mod']}：不知道是不是最新（装着的构建没有指纹记录，或是旧版指纹）" if st['state'] == 'unknown'
            else f"{st['mod']}：该更新了，变了的内容：")
    rows = [f"  {slot}：" + '、'.join(buildstamp.WORDS.get(k, k) for k in kinds) for slot, kinds in st['changes'].items()]
    return '\n'.join([head] + rows + ['交给 agent 的更新命令：', '  ' + st['update']])


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('what', choices=['status'])
    ap.add_argument('--lang', default='zh', choices=sorted(langs.EDITIONS))
    ap.add_argument('--json', action='store_true')
    a = ap.parse_args(argv)
    st = status(a.lang)
    print(json.dumps(st, ensure_ascii=False) if a.json else text(st))
    return {'fresh': 0, 'stale': 1, 'unknown': 2}[st['state']]


if __name__ == '__main__':
    sys.exit(main())
