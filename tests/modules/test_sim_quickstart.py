"""docs/engine/sim-quickstart.md's examples run as written; the first gives the outcome the page states, the A1 one
places its troops at the named point of the map A1's plan names, on that map's ground (ADR 0046 2)."""
import contextlib
import io
import pathlib
import re

import pytest

DOC = pathlib.Path(__file__).resolve().parents[2] / 'docs' / 'engine' / 'sim-quickstart.md'
BLOCKS = re.findall(r'```python\n(.*?)```', DOC.read_text(encoding='utf-8'), re.S)


def run(code):
    out, env = io.StringIO(), {'__name__': 'quickstart'}
    with contextlib.redirect_stdout(out):
        exec(compile(code, str(DOC), 'exec'), env)
    return out.getvalue().strip(), env


def test_the_quickstart_example_runs_and_prints_what_the_page_says():
    printed, _ = run(BLOCKS[0])
    assert f'现在的输出：`{printed}`' in DOC.read_text(encoding='utf-8'), printed


def test_the_a1_example_stands_on_a1s_named_point_and_ground():
    _, env = run(BLOCKS[1])
    from engine.testing.small import level_map, small_world
    a1 = level_map('a1')
    p = a1.SITES['st_p4']
    s = small_world([('pk', env['PK'], 'Player_1', 'a1:st_p4', 30, -20)], model=False)
    pk = s.bodies['pk']
    assert (pk.x, pk.y) == (p.x + 30, p.y - 20)
    assert s.m.map is not level_map('island') and s.m.map.SITES['st_p4'] == p
    with pytest.raises(ValueError):
        small_world([('a', env['PK'], 'Player_1', 'a1:st_p4'), ('b', env['PK'], 'Player_1', 'island:start')])
