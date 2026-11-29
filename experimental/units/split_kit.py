"""Vehicles cut into hull + turret (tripo_unit.py kind='split', the Hunyuan redos the Tripo line split on 11-17)
written into the SDK's Art, graded to their faction's retail vehicles (faction_grade, as grade_look.py's):

  CNFalcon   游隼 (A2): tripo_unit.py falcon

  python -I -X utf8 experimental/units/split_kit.py [CNFalcon ...]   (default all; from a worktree set CNV_SDK as a
  backslash path and CNV_WORK; run the Blender tripo_unit.py step first)

The barrel is part of the turret and its elevation fixed: Bone_Turret_Pitch sits on the yaw axis, the muzzle bones
at the barrel's tip (tripo_unit.split_main), so a unit with the Guardian's bones turns it and fires from it.
"""
import importlib.util
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location('to_w3x', os.path.join(HERE, 'to_w3x.py'))
to_w3x = importlib.util.module_from_spec(spec)
spec.loader.exec_module(to_w3x)
import labpaths                                # noqa: E402  (to_w3x put experimental/campaign on the path)

# model -> (tripo_unit name, faction)
MODELS = {'CNFalcon': ('falcon', 'allied')}
PARTS = {'HULL': 'BODY', 'TURRET': 'Bone_Turret'}


def write(model):
    unit, faction = MODELS[model]
    src = os.path.join(labpaths.WORK, 'units', unit, 'game')
    with open(os.path.join(src, 'parts.json'), encoding='utf-8') as f:
        pivots = [(n, p, tuple(at)) for n, p, at in json.load(f)['_pivots']]
    return to_w3x.convert(src, model, pivots, PARTS, src_name=model, level=None, grade=False, retail_maps=True,
                          faction=faction)


if __name__ == '__main__':
    for m in sys.argv[1:] or MODELS:
        print(m, write(m), 'triangles')
