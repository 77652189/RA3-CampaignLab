"""Third-party patches the launcher puts into the game's Data on the player's click, and takes out again
(docs/engine/launcher.md section 9; the user's exception to ADR 0028 rule 2).

Each patch is pinned: its author's release page, the file we fetch from there and its sha256, the files it puts into
Data. Install refuses while any RA3 runs, on a wrong sha256, or when any of its files is already there (a player's own
install is never overwritten); it writes them one by one, takes back what it wrote if one fails, and records
{file: sha1} in Data\\CNV_patches.json (no paths). Uninstall deletes only recorded files whose sha1 is unchanged; a
changed or locked one stays and is reported; files the plugin writes itself while running are listed, never deleted.
"""
import hashlib
import importlib.util
import io
import json
import os
import shutil
import subprocess
import tempfile
import urllib.request
import zipfile
from dataclasses import dataclass

RECORD = 'CNV_patches.json'


@dataclass(frozen=True)
class Patch:
    label: str
    version: str
    page: str                   # the author's release page, shown before install
    url: str
    sha256: str
    licence: str
    members: dict               # file in Data -> its name inside the download
    runtime: tuple = ()         # what the plugin writes itself in Data (listed on uninstall, kept)
    warn: str = ''              # one line in the install box (launcher.md section 9)


PATCHES = {
    'fps': Patch('帧率补丁 SAGE-Unlocked', '1.9.6', 'https://github.com/TheeHorse/SAGE-Unlocked/releases/tag/v1.9.6',
                 'https://github.com/TheeHorse/SAGE-Unlocked/releases/download/v1.9.6/SAGE-Unlocked.zip',
                 '72e54ba9ab93f98d3ac60b0d9ab589eb29766d8c036092f362ed039ddb0af720', 'GPL-3.0',
                 {f: 'SAGE-Unlocked/Red Alert 3/' + f for f in ('d3d9.dll', 'CnCFpsUnlocker.dll', 'SAGEUnlocked.ini')},
                 ('SAGEUnlocked.log',), '和联机补丁同时装可能偶发崩溃'),
    # Not its installer: it wants admin, finds the game by the registry (not the folder we name) and adds firewall rules
    'online': Patch('联机补丁 Tacitus（C&C:Online）', '1.1.1.0', 'https://cnc-online.net/en/download/',
                    'https://server.cnc-online.net/cnconline/Tacitus/TacitusSetup_v1.1.1.exe',
                    'aed13709427ee24626310441db18b2e481d96aee972751430a2e1273c76edb7e', '免费发布（C&C:Online）',
                    {'dsound.dll': '$0\\Data\\dsound.dll'}, ('Tacitus.ini', 'Tacitus.log', 'Tacitus'),
                    '和帧率补丁同时装可能偶发崩溃'),
}


def sha1(path):
    with open(path, 'rb') as f:
        return hashlib.sha1(f.read()).hexdigest()


def _record(data):
    try:
        with open(os.path.join(data, RECORD), encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def _save(data, rec):
    path = os.path.join(data, RECORD)
    if rec:
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(rec, f, ensure_ascii=False, indent=1)
    elif os.path.isfile(path):
        os.remove(path)


def _game_running():
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), '..', 'testbench', 'slots.py')
    spec = importlib.util.spec_from_file_location('slots', path)
    slots = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(slots)
    out = ' '.join(slots._tasks().values()).lower()
    return 'ra3_1.' in out or 'ra3.exe' in out or 'ra3ep1' in out


def status(game, name):
    """{'state': none|ours|foreign|changed|partial, 'version', 'note'} by the files as they are now."""
    p, data = PATCHES[name], os.path.join(game, 'Data')
    mine = _record(data).get(name)
    if not mine:
        there = [f for f in p.members if os.path.exists(os.path.join(data, f))]
        return {'state': 'foreign' if there else 'none', 'version': None,
                'note': '已装（非启动器安装）' if there else '未装'}
    files = mine['files']
    gone = [f for f in files if not os.path.isfile(os.path.join(data, f))]
    changed = [f for f in files if f not in gone and sha1(os.path.join(data, f)) != files[f]]
    if changed:
        return {'state': 'changed', 'version': mine['version'], 'note': '文件被改过：' + '、'.join(changed)}
    if gone:
        return {'state': 'partial', 'version': mine['version'], 'note': '少了：' + '、'.join(gone)}
    return {'state': 'ours', 'version': mine['version'], 'note': f"已装（启动器装的，{mine['version']}）"}


def download(p):
    """The pinned file's bytes from the author's release page."""
    with urllib.request.urlopen(urllib.request.Request(p.url, headers={'User-Agent': 'ra3-launcher'}), timeout=60) as r:
        return r.read()


def seven_zip():
    for c in (shutil.which('7z'), r'C:\Program Files\7-Zip\7z.exe', r'C:\Program Files (x86)\7-Zip\7z.exe'):
        if c and os.path.isfile(c):
            return c
    return None


def unpack(p, blob):
    """{file in Data: bytes} out of the download: a zip by zipfile, an installer by 7-Zip."""
    if blob[:2] == b'PK':
        with zipfile.ZipFile(io.BytesIO(blob)) as z:
            return {f: z.read(m) for f, m in p.members.items()}
    exe = seven_zip()
    if not exe:
        raise RuntimeError('需要 7-Zip；或到来源页用官方安装程序自己装')
    with tempfile.TemporaryDirectory() as tmp:
        src = os.path.join(tmp, 'download.bin')
        with open(src, 'wb') as f:
            f.write(blob)
        return {f: subprocess.run([exe, 'e', '-so', src, m], capture_output=True, check=True).stdout
                for f, m in p.members.items()}


def install(game, name, fetch=download, running=_game_running):
    """{'ok', 'why', 'files'}; nothing is left half written."""
    p, data = PATCHES[name], os.path.join(game, 'Data')
    if running():
        return {'ok': False, 'why': '游戏在运行，关掉再装', 'files': []}
    st = status(game, name)
    if st['state'] != 'none':
        return {'ok': False, 'why': st['note'], 'files': []}
    try:
        blob = fetch(p)
    except OSError as e:                        # urllib's errors are OSErrors
        return {'ok': False, 'why': f'下载失败：{e}', 'files': []}
    if hashlib.sha256(blob).hexdigest() != p.sha256:
        return {'ok': False, 'why': '下载的文件和钉的校验和不符，没装', 'files': []}
    try:
        got = unpack(p, blob)
    except (RuntimeError, OSError, KeyError, subprocess.CalledProcessError, zipfile.BadZipFile) as e:
        return {'ok': False, 'why': f'解包失败：{e}', 'files': []}
    wrote = {}
    try:
        for f, b in got.items():
            with open(os.path.join(data, f), 'xb') as out:       # x: never over a file that turned up meanwhile
                out.write(b)
            wrote[f] = hashlib.sha1(b).hexdigest()
    except OSError as e:
        for f in wrote:
            os.remove(os.path.join(data, f))
        return {'ok': False, 'why': f'写入失败（{e.__class__.__name__}），已撤回', 'files': []}
    rec = _record(data)
    rec[name] = {'version': p.version, 'files': wrote}
    _save(data, rec)
    return {'ok': True, 'why': '', 'files': sorted(wrote)}


def uninstall(game, name, running=_game_running):
    """{'ok', 'why', 'removed', 'kept': {file: why}, 'left': the plugin's own files still there}."""
    p, data = PATCHES[name], os.path.join(game, 'Data')
    if running():
        return {'ok': False, 'why': '游戏在运行，关掉再卸', 'removed': [], 'kept': {}, 'left': []}
    rec = _record(data)
    mine = rec.get(name)
    if not mine:
        return {'ok': False, 'why': status(game, name)['note'] + '，不是启动器装的，不动', 'removed': [], 'kept': {},
                'left': []}
    removed, kept = [], {}
    for f, h in mine['files'].items():
        path = os.path.join(data, f)
        if not os.path.isfile(path):
            continue
        if sha1(path) != h:
            kept[f] = '被改过，没删'
            continue
        try:
            os.remove(path)
            removed.append(f)
        except PermissionError:
            kept[f] = '被占用，没删'
    locked = [f for f, w in kept.items() if '占用' in w]
    if locked:                                  # stays recorded (as partial) till a retry deletes the locked ones
        mine['files'] = {f: h for f, h in mine['files'].items() if f not in kept or f in locked}
    else:
        rec.pop(name)
    _save(data, rec)
    left = [f for f in p.runtime if os.path.exists(os.path.join(data, f))]
    return {'ok': not kept, 'why': '', 'removed': removed, 'kept': kept, 'left': left}
