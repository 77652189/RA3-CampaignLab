"""Old import path of the map read/write layer, now in experimental/mapio/ (D S9, 12-09).

`import mapscript` with only experimental/campaign on sys.path still works: experimental/campaign/mapscript.py is a
two-line stub calling forward(__name__), which loads experimental/mapio/mapscript.py under the same name and puts
it in sys.modules, so every importer gets the one real module (monkeypatching it reaches everyone). Run as a script,
the stub runs the real file as __main__.
"""
import importlib.util
import os
import runpy
import sys

MAPIO = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'mapio')


def forward(name, stub):
    path = os.path.join(MAPIO, os.path.basename(stub))
    if name == '__main__':
        runpy.run_path(path, run_name='__main__')
        return
    spec = importlib.util.spec_from_file_location(name, path)
    sys.modules[name] = module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
