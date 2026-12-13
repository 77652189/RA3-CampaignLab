"""What the skirmish AI's files share (B 12-07, center_split_plan.md 二): the frame rate, the engine model's loader and
the weapon reach test. A leaf: it imports no file of engine/ai, so Brain's parts (and core.py, their facade) import it."""
import importlib
import os

from simhost import modelpin
import engine.combat.range as simrange
from engine.data.source import labpaths

FPS = 15
MODULES = ('data','player', 'opening', 'states', 'teams', 'targets', 'tactics', 'defense', 'micro', 'specials')
_AI = {}


def model():
    """The engine model's ra3model.ai modules as a dict, or None (modelpin.package loads the package by file)."""
    if 'got' not in _AI:
        root = labpaths.ENGINE_MODEL
        got = None
        if os.path.isfile(os.path.join(root, 'ra3model', 'ai', 'player.py')):
            try:
                modelpin.package(os.path.join(root, 'ra3model'))
                got = {k: importlib.import_module(f'ra3model.ai.{k}') for k in MODULES}
                got['xmldata'] = importlib.import_module('ra3model.objects.xmldata')
            except ImportError:
                got = None
        _AI['got'] = got
    return _AI['got']


def reaches(observe, a, t):
    """Whether one of `a`'s weapons that can hit `t` reaches it (Sim.can_hit, then the range): a Bullfrog's flak does
    not reach a Peacekeeper however near (review 134 P2)."""
    return any(observe.can_hit(w, t) and simrange.in_range(a, t, w) for w in a.weapons)
