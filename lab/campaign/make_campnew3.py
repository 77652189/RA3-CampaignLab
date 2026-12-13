"""The mod's string table (data\\gamestrings.csf): the game's table + the mod's labels, some retail ones rewritten.

Once the CampNew3 probe (a new mission through the mod map-metadata stream, as Arsenal does); its mission, map and
stream parts were never on the build's path and went in the chain clean-up (C6, 12-09: git history has them). The
csf replaces mod.str (read as Latin-1). package.build_mod passes the build (b.strings / overrides / prefix_overrides /
strings_base); the frozen probes (23 .. 35) still set the globals below.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, ROOT)
from ra3voice import big, csf, refpack                   # noqa: E402
sys.path.insert(0, HERE)
from labpaths import GAME                                # noqa: E402
PREFIX_OVERRIDES = {}   # label prefix -> text for every retail label that starts with it
STRINGS_BASE = 'CNVoice_text.big'   # the game's string table the csf starts from (Data\<this>): the installed CNVoice
                                    # table (Chinese); an English edition starts from retail English (langs.EDITIONS:
                                    # Lang-English11.big) -- on a plain English game a Chinese retail label shows dashes
# Every build replaces the Allied campaign, and the game keeps a campaign's progress in "Saved Games\..\<this text>.RA3Autosave":
# retail's text would have our wins overwrite the player's retail Allied progress (D254, docs/engine/launcher.md R5 E2)
OWN_PROGRESS = {'SAVELOAD:ALLIESAUTOSAVENAME': 'CNV_CampaignLab Autosave'}
OVERRIDES = {}      # retail labels the mod rewrites (the campaign shell: the faction card's text), label -> text
STRINGS = {
    'MissionName:CNV01': 'CNV01 新关卡测试：海德堡',
    'MissionName:CNV01_Short': 'CNV01 新关卡',
    'BriefingSummary:CNV01': 'CNV01：这是由配音 mod 测试生成的新关卡。地图来自新的文件夹，标题和简报来自 mod 自己的字符串表。',
    'MISSIONOBJ:CNV01_1': 'CNV01 目标一：护送基地车',
    'MISSIONOBJ:CNV01_2': 'CNV01 目标二：攻下苏军总部',
}


def strings(b=None):
    name = 'data\\gamestrings.csf'
    data = big.read_files(os.path.join(GAME, 'Data', (b and b.strings_base) or STRINGS_BASE), [name])[name]
    header, entries = csf.parse_full(data)
    have = {e[0] for e in entries}
    new, over, prefixed = ((b.strings, b.overrides, b.prefix_overrides) if b and b.strings is not None
                           else (STRINGS, OVERRIDES, PREFIX_OVERRIDES))      # a probe's build: these globals
    over = {**OWN_PROGRESS, **over}
    entries = [(e[0], over[e[0]], None, 1) if e[0] in over else e for e in entries]
    for prefix, text in prefixed.items():            # every retail label starting so (the commanders' names)
        entries = [(e[0], text, None, 1) if e[0].startswith(prefix) else e for e in entries]
    entries += [(k, v, None, 1) for k, v in new.items() if k not in have]
    return [(name, refpack.compress_literal(csf.write(header, entries)))]
