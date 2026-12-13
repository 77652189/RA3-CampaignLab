"""teamlog.events: a player's run as spawns, losses and loads off ra3ext's unit log (docs/engine/launcher.md step 5)."""
import importlib.util
from pathlib import Path

_spec = importlib.util.spec_from_file_location(
    'gameside.teamlog', Path(__file__).resolve().parents[2] / 'lab' / 'core' / 'gameside' / 'teamlog.py')
teamlog = importlib.util.module_from_spec(_spec)     # by its path: no sys.path edit
_spec.loader.exec_module(teamlog)


def unit(f, i, own, x=1.0):
    return f'unit: frame={f} id={i} own={own} tp=abc x={x} y=2.0 z=0.0 hd=0.000 st=0 goal=0 gp=0.0:0.0:0.0 cmd=0 in=0 ' \
           's=0.0.0.0'


def run(tmp_path, *lines):
    log = tmp_path / 'ra3ext.log'
    log.write_text('\n'.join(('cap: name=units state=ok new',) + lines) + '\n', encoding='utf-8')
    return [(e['kind'], e['f'], e.get('id'), e.get('start')) for e in teamlog.events(str(log), 2)]


def test_a_later_first_sight_is_a_spawn_and_a_moved_unit_is_not(tmp_path):
    got = run(tmp_path, unit(15, 1, 2), unit(30, 1, 2, x=9.0), unit(30, 7, 3))
    assert got == [('spawn', 15, 1, True), ('spawn', 30, 7, False), ('end', 30, None, None)]


def test_only_the_players_gone_units_are_losses(tmp_path):
    got = run(tmp_path, unit(15, 1, 2), unit(15, 2, 3), 'unitgone: frame=45 id=1', 'unitgone: frame=45 id=2',
              'unitgone: frame=60 id=9')
    assert got[2:4] == [('unit_lost', 45, 1, None), ('gone', 45, 2, None)]


def test_a_script_line_is_a_script_event_with_its_whole_name(tmp_path):
    (tmp_path / 'ra3ext.log').write_text('scr: frame=30 tf=T n=1 name=Wave 2 go\nscr: frame=45 tf=F n=3 name=007\n',
                                         encoding='utf-8')
    got = [(e['kind'], e['f'], e.get('name'), e.get('tf')) for e in teamlog.events(str(tmp_path / 'ra3ext.log'), 2)]
    assert got == [('script', 30, 'Wave 2 go', 'T'), ('script', 45, '007', 'F'), ('end', 45, None, None)]


def test_a_frame_going_back_starts_a_segment_where_ids_spawn_again(tmp_path):
    got = run(tmp_path, unit(15, 1, 2), 'unitn: frame=900 n=1', unit(15, 1, 2), 'unitgone: frame=30 id=1',
              'unitn: frame=60 n=0')
    assert got == [('spawn', 15, 1, True), ('end', 900, None, None), ('load', 15, None, None), ('spawn', 15, 1, True),
                   ('unit_lost', 30, 1, None), ('end', 60, None, None)]


def test_ai_plan_lines_are_events_with_the_whole_team_name_and_points(tmp_path):
    (tmp_path / 'ra3ext.log').write_text(
        'aip: frame=15 pl=3 team=0A1 n=4 st=8 c=10:20 tgt=-1 dest=- name=Attack Team 2\n'
        'aib: frame=15 pl=3 id=7 tmpl=x1 nk=xab st=wait fl=2\n'
        'aip: frame=30 pl=3 team=0A1 n=4 st=6 c=11:20 tgt=88 dest=500:600 name=Attack Team 2\n'
        'aip: frame=45 pl=3 team=0A1 gone=1\n', encoding='utf-8')
    got = [(e['kind'], e['f'], e.get('name'), e.get('st'), e.get('dest'), e.get('pl'), e.get('nk'), e.get('gone'))
           for e in teamlog.events(str(tmp_path / 'ra3ext.log'), 2)]
    assert got[:4] == [('ai_team', 15, 'Attack Team 2', 8, '-', 3, None, None),
                       ('ai_order', 15, None, 'wait', None, 3, 'xab', None),
                       ('ai_team', 30, 'Attack Team 2', 6, (500.0, 600.0), 3, None, None),
                       ('ai_team', 45, None, None, None, 3, None, 1)]


def test_the_ai_plan_summary_has_each_team_change_the_orders_sent_and_the_asks(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location('gameside.play', Path(teamlog.__file__).parent / 'gameside/play.py')
    play = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(play)
    monkeypatch.setattr(play, 'template_names', lambda: {'xab': 'Tank', 'xcd': 'Dog', 'xef': 'ScoutAircraft'})
    (tmp_path / 'ra3ext.log').write_text(
        'aip: frame=15 pl=3 team=0A1 n=4 st=8 c=10:20 tgt=-1 dest=- name=Attack Team 2\n'
        'aiw: frame=15 pl=3 n=2 nk=xcd,xab\n'
        'aib: frame=15 pl=3 id=7 tmpl=x1 nk=xab st=sent fl=4\n'
        'ait: frame=15 pl=3 sid=xef tk=3 tgt=978 pt=1320:1282\n'
        "aiss: frame=16 bad 'x 1' (or aiplan off)\n"
        'aiss: frame=16 pl=3 sid=xef mul=20.000 tgt=978 asks=1\n'
        'aitg: frame=20 pl=3 sid=xef tgt=978 was=978\n'
        'aitg: frame=25 pl=3 sid=xef tgt=978 was=979\n'
        'aip: frame=30 pl=3 team=0A1 n=4 st=6 c=300:20 tgt=88 dest=500:600 name=Attack Team 2\n'
        'aiw: frame=30 pl=3 n=2 nk=xcd,xcd\n'
        'aip: frame=45 pl=3 team=0A1 n=3 st=6 c=600:20 tgt=88 dest=500:600 name=Attack Team 2\n', encoding='utf-8')
    got = play.ai_plan(teamlog.events(str(tmp_path / 'ra3ext.log'), 2))
    assert got[-7:] == ['| 1.0 | 15 | 3 | Attack Team 2 | 4 | 待命 | - |',
                        '| 1.0 | 15 | 3 | 策略 ScoutAircraft | - | 目标 978 | 1320,1282 |',
                        '| 1.1 | 16 | 3 | 要求 ScoutAircraft | - | 权重×20 钉目标 978 | - |',
                        '| 1.7 | 25 | 3 | 改写 ScoutAircraft | - | 目标 979→978 | - |',
                        '| 2.0 | 30 | 3 | Attack Team 2 | 4 | 交战 | 500,600 |',
                        'AI 发出的造兵订单：玩家 3：Tank×1', 'AI 队伍点名要的兵：玩家 3：Dog×2、Tank×1']


def test_beats_cut_where_a_script_first_fires_and_count_what_happened_in_each(tmp_path):
    spec = importlib.util.spec_from_file_location('gameside.play', Path(teamlog.__file__).parent / 'gameside/play.py')
    play = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(play)
    log = tmp_path / 'ra3ext.log'
    log.write_text('\n'.join([unit(1, 1, 2), 'scr: frame=1 tf=T n=1 name=Setup', 'scr: frame=30 tf=T n=1 name=Wave 1',
                              'scr: frame=30 tf=F n=1 name=Gate', unit(45, 7, 3), 'scr: frame=60 tf=T n=2 name=Wave 1',
                              'unitgone: frame=75 id=1', 'scr: frame=90 tf=S n=1 name=Wave 2', unit(150, 7, 3)]) + '\n',
                   encoding='utf-8')
    got = play.beats(teamlog.events(str(log), 2))
    assert got[-3:] == ['| 0.1 | 1 | Setup | 1.9 | 0 | 0 | 0 |',
                        '| 2.0 | 30 | Wave 1、Gate（F） | 4.0 | 1 | 0 | 1 |',
                        '| 6.0 | 90 | Wave 2（S） | 4.1 | 0 | 0 | 0 |']
