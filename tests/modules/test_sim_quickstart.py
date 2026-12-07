"""docs/engine/sim-quickstart.md's example runs as written and gives the outcome the page states."""
import contextlib
import io
import pathlib
import re

DOC = pathlib.Path(__file__).resolve().parents[2] / 'docs' / 'engine' / 'sim-quickstart.md'


def test_the_quickstart_example_runs_and_prints_what_the_page_says():
    text = DOC.read_text(encoding='utf-8')
    code = re.search(r'```python\n(.*?)```', text, re.S).group(1)
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        exec(compile(code, str(DOC), 'exec'), {'__name__': 'quickstart'})
    printed = out.getvalue().strip()
    assert f'现在的输出：`{printed}`' in text, printed
