r"""The playable simulator's back end (ADR 0024): a level's simulated run that a player drives from the browser.

It changes no rule. A run is sim.Sim with the presentation records (simshow.Show) and the page's own (`Play`) hung on
the observation port's taps -- the dubbed lines' sound keys, and every script event as it happens (the replay
record) -- and the player's
orders go through the command port (engine/ports/command.py): a click becomes a Command (走 / 派 / 攻击 / 放 / 占领 /
生产 -> move / attack_move / attack / power / capture / build; a click on the ground is the place '@x,y', model.coord;
the objects clicked pinned by serial, `unit_serials` / `target_serial`) posted at the current tick -- the script event of its play script line, so Sim.happen carries it out exactly as it
carries out plays/<level>.txt; a typed line is posted as it is (Commands.post_line). `Session.tick` is Sim.run's loop body (step, the
whole second's sample, t + DT) without the quiet stop: a level the player is still playing does not end because
nothing moved for two minutes.

  Session(level)          a fresh run; .command(dict) gives an order, .tick() one DT, .state() what the page draws
                          (a Picture: it reads the run only through the observation port, engine/ports/observe.py)
  Session.jump(stage)     the level's own play script (plays/<level>.txt) plays to that stage's flag, then the script
                          events still to come are dropped and the player has it
  Session.skip_scene()    as fast as the computer goes until the input is handed back

What a run met and does not model (Sim.unmodeled) and the level's coverage list (simcoverage.census) go to the page.
"""
import math
import os
import re
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
CNV = os.path.join(os.path.dirname(HERE), 'core')
sys.path[:0] = [p for p in (CNV, os.path.join(os.path.dirname(HERE), 'campaign')) if p not in sys.path]

import maprender  # noqa: E402  (lab/campaign: the map pictures' orientation, SCREEN_Y)
from simhost import sim  # noqa: E402
from analysis import simshow  # noqa: E402
from engine.ports.observe import Observe  # noqa: E402  (key_times reads a finished run through it)
from engine.ports import command as command_port  # noqa: E402  (the page's orders go through it)
from engine.ports.command import Command  # noqa: E402
sys.path.insert(0, os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'campaign')))
import labpaths  # noqa: E402

PLAYS = os.path.join(CNV, 'plays')
REPO = os.path.dirname(os.path.dirname(HERE))
VOICE_DIRS = [os.path.join(HERE, 'voice'), os.path.join(labpaths.WORK, 'voice')]   # <key>.wav / .mp3 / .ogg, if any
AUDIO_EXT = ('.wav', '.mp3', '.ogg')
SPEEDS = (0.0, 1.0, 2.0, 4.0, 8.0, -1.0)      # 0 paused, -1 as fast as it goes
TICK_BUDGET = 0.25                             # seconds of wall time one worker turn may spend ticking (as fast)


def at(x, y):
    """The name of a clicked ground point, as a script line can carry it (no spaces, no '#')."""
    return f'@{float(x):.0f},{float(y):.0f}'


class Play:
    """What the page needs beside the presentation records (simshow.Show): the sound key of each dubbed line, every
    script event as it happened (the replay). Read through the observation port and hung on its taps (on_act, before
    the Show's; on_happen). No rule changes: each action still goes to Sim.act."""

    def __init__(self, obs):
        self.obs = obs
        self.voices = []            # Voice, in the order they are heard: PLAY_SOUND_EFFECT / the announcer's
        self.voice_free = 0.0       # when the voice channel is free again (sim seconds)
        self.happened = []          # every script event as Sim.happen carried it out, time as scheduled
        obs.on_act(self.act)
        obs.on_happen(self.happen)

    def act(self, name, a, script):
        obs = self.obs
        if name in ('PLAY_SOUND_EFFECT', 'PLAY_SOUND_AS_IF_IT_WAS_AN_EVA_EVENT') and a:
            key = a[0] if isinstance(a[0], str) else str(a[0])
            subs = getattr(obs.model(), 'subtitles', {})
            sub = obs.text(subs[key]) if key in subs else ''
            text = sub or obs.text(key)
            kind = '配音' if name == 'PLAY_SOUND_EFFECT' else '播报'
            # the engine queues dialogue events (voice_link.Later.length: ten lines at one moment "are heard one after
            # another"; source: docs/story/handoff.md 4、7 叠播的真根因 ②, seen in the game on CampShell, r3_fine* frames --
            # not a bench counter measurement; the level line re-checks it in the game): a line starts when the one
            # before it has played out, in game time; the page plays a line
            # when the run reaches its start and cuts the one before, so at most one is heard at a time
            start = max(obs.t, self.voice_free)
            secs = voice_seconds(key, text, kind)
            self.voice_free = start + secs
            self.voices.append(Voice(start, kind, key, text, secs, obs.t))

    def happen(self, e):
        self.happened.append(tuple(e))


def play_sim(m, t, difficulty, script):
    """A run with the page's records: (the world, its simshow.Show, its Play)."""
    world = sim.Sim(m, t, difficulty, script)
    show = simshow.attach(world)
    return world, show, Play(show.obs)


class Picture:
    """What the page draws of a run, read through the observation port and the Show's / Play's records: the fixed
    picture (the ground, areas, sites, borders, the objectives' texts), the units, and the run's state now. The Session
    puts its own (speed, busy, the refused orders, ...) beside it. mmss: the simulator's m:ss (the harness hands it in;
    a reader does not reach into the simulator)."""

    def __init__(self, obs, show, rec, mmss):
        self.obs, self.show, self.rec, self.mmss = obs, show, rec, mmss

    def fixed(self):
        import base64
        import numpy as np
        obs = self.obs
        walk, water, z, (x0, y0), step = obs.ground_map()
        z = z[:walk.shape[0], :walk.shape[1]]
        lo, hi = float(z.min()), float(z.max())
        shade = ((z - lo) / max(hi - lo, 1.0) * 255).astype(np.uint8)
        kind = np.where(walk, 1, np.where(water, 2, 0)).astype(np.uint8)
        mission = obs.mission()
        sites = getattr(mission.map, 'SITES', {}) or {}
        return dict(
            grid=dict(w=int(walk.shape[1]), h=int(walk.shape[0]), x0=x0, y0=y0, step=step,
                      kind=base64.b64encode(kind.tobytes()).decode(), shade=base64.b64encode(shade.tobytes()).decode()),
            areas=[dict(name=k, pts=[[float(p[0]), float(p[1])] for p in v]) for k, v in obs.areas().items()],
            sites=[dict(name=k, x=float(v.x), y=float(v.y), r=float(v.r or 0)) for k, v in sites.items()],
            borders=[[k] + [float(x) for x in v] for k, v in (getattr(mission.map, 'BORDERS', None) or {}).items()],
            objectives=[dict(name=o.name, title=obs.text(o.title), bonus=bool(o.bonus)) for o in mission.objectives],
            human=obs.human, players=dict(obs.players()),
        )

    def unit(self, b, sees):
        obs = self.obs
        rel = 'me' if b.owner == obs.human else ('foe' if obs.enemy(obs.human, b.owner) else 'other')
        shape = obs.blocks(b)
        u = dict(id=b.name, x=round(b.x, 1), y=round(b.y, 1), o=b.owner, rel=rel, tp=b.template, lb=obs.label(b),
                 hp=round(b.health, 1), r=round(b.radius or (30.0 if 'STRUCTURE' in b.kinds else 8.0), 1),
                 k=''.join(c for c, w in (('S', 'STRUCTURE'), ('A', 'AIRCRAFT'), ('I', 'INFANTRY')) if w in b.kinds),
                 mv=b.speed > 0, a=round(b.angle or 0.0, 3))
        if b.scenery:
            u['sc'] = 1
        if shape and len(shape) == 5:
            u['bar'] = [round(shape[3], 1), round(shape[4], 1), round(shape[2], 3)]
        if rel == 'foe' and not sees(b):
            u['fog'] = 1
        if b.status:
            u['st'] = sorted(b.status)
        if rel == 'me':
            own = next((x for x in obs.model().units if x.id == b.template), None)
            if own and own.abilities:
                f = obs.frame()                 # a power's reload ends at a frame of the frame clock, either executor
                u['ab'] = {k: max(0.0, (obs.ready_at(b, v) - f) / obs.fps) for k, v in own.abilities.items()}
            if (to := obs.destination(b)):
                u['to'] = [round(to[0]), round(to[1])]
        return u

    def now(self, since, stages):
        """The run now: the units, the shown counters, captions, the camera, the production menu, the lines heard from
        the `since`-th on, the `stages` flags reached."""
        import engine.data.units as simunits
        obs, show, mmss = self.obs, self.show, self.mmss
        t = obs.t
        seen_cache = {}

        def sees(b):
            k = id(b)
            if k not in seen_cache:
                seen_cache[k] = obs.sees(b.x, b.y, b.surface == 'air')
            return seen_cache[k]
        units = [self.unit(b, sees) for b in obs.living()]
        ui = []
        ex, _ = obs.scripts()
        readings = ex.readings()
        timers = obs.timers()
        for label in sorted(show.up):
            key = next((k for k in readings if obs.text(str(k)) == label), None)
            counter = ex.displayed.get(key) if key else None
            left = None
            if counter is not None and counter in timers:
                left = max(0.0, timers[counter] - t)
            ui.append(dict(label=label, value=readings.get(key), left=left))
        unmod = [dict(kind=k[0], name=k[1], n=v['n'], t=v['t'], what=v['what']) for k, v in obs.unmodeled().items()]
        human, own = obs.human, obs.own()
        offers = [dict(tp=o[0], cost=o[1], secs=o[2]) for o in obs.offers(human)]
        factories, sold = [], set()
        for f in obs.factories(human):
            menu = set(simunits.menu(f.template, own, f.upgrades))
            can = [o for o in offers if o['tp'] in menu]
            sold |= {o['tp'] for o in can}
            factories.append(dict(id=f.name, lb=obs.label(f), can=can,
                                  queue=[dict(tp=tp, p=round(round(p * 100, 6), 1))   # the port's /100: 28.75 back as 28.7499..
                                         for tp, p in obs.queue(f)]))
        if factories:                               # upgrades: bought at whichever structure sells them
            factories[0]['can'] += [o for o in offers if o['tp'] not in sold]
        ending, flags = obs.ending(), obs.flags()
        return dict(
            t=t, clock=mmss(t), input=bool(obs.input()), letterbox=bool(show.state_at(show.bars, t)),
            border=show.state_at(show.borders, t),
            camera=show.camera_at(t), ending=(dict(how=ending[0], t=ending[1], clock=mmss(ending[1]), by=ending[2])
                                              if ending else None),
            units=units, caption=obs.box_at(t), panel=obs.panel_at(t),
            objectives=[dict(name=k, status=v) for k, v in obs.objectives().items() if v],
            counters=ui, money=obs.money().get(human, 0), unmodeled=unmod,
            voices=[dict(i=i, t=v.t, kind=v.kind, key=v.key, text=v.text, secs=round(v.secs, 2),
                         file=bool(find_voice(v.key)), speak=spoken(v.key, v.text))
                    for i, v in enumerate(self.rec.voices) if i >= since and v.t <= t],
            stages=[dict(flag=f, reached=flags.get(f) == 1) for f in stages],
            factories=factories, offers=offers,
            log=[dict(t=a, k=b, x=c) for a, b, c in
                 [x for x in obs.report('log')[-400:] if x[1] in ('目标', '剧本', '技能', '生产', '卡住', '够不着', '结局')][-12:]],
        )


class Voice(tuple):
    """One line on the voice channel: `t` when it starts being heard (the queue's), `asked` when the script played it,
    `secs` how long it is heard (the recording's length; EVA_TURN for an announcer line; a guess for one read aloud)."""
    __slots__ = ()

    def __new__(cls, t, kind, key, text, secs, asked):
        return super().__new__(cls, (t, kind, key, text, secs, asked))

    t = property(lambda s: s[0])
    kind = property(lambda s: s[1])
    key = property(lambda s: s[2])
    text = property(lambda s: s[3])
    secs = property(lambda s: s[4])
    asked = property(lambda s: s[5])


EVA_TURN = 2.5          # plan.EVA_TURN: a retail announcer line's floor (its length is not known)
READ_RATE = 4.5         # characters a second the browser reads a line nobody recorded (a guess; the page cuts it off)
_lengths = {}


def recording_seconds(path):
    """Seconds a recording plays, or None (not a wav it can read)."""
    if path not in _lengths:
        import wave
        try:
            with wave.open(path) as w:
                _lengths[path] = w.getnframes() / w.getframerate()
        except (wave.Error, OSError, EOFError):
            _lengths[path] = None
    return _lengths[path]


def spoken(key, text):
    """Whether a line with no recording has words to read aloud (an untranslated key such as Aeva_... has none)."""
    return bool(text) and text != key


def voice_seconds(key, text, kind):
    p = find_voice(key)
    n = recording_seconds(p) if p else None
    if n:
        return n
    if kind == '播报' or not spoken(key, text):
        return EVA_TURN
    return 0.5 + len(text) / READ_RATE


def voice_waits(voices, slack=0.05):
    """The lines the queue held back: (asked, start, key, the line still being heard when it was asked). The game
    queues dialogue the same way, so there too the line is heard that late: each one is the level's to look at."""
    return [(b.asked, b.t, b.key, a.key) for a, b in zip(voices, voices[1:]) if b.t - b.asked > slack]


def level_play(level):
    path = os.path.join(PLAYS, f'{level}.txt')
    return path if os.path.isfile(path) else ''


def phase_flags(model):
    """The level's stage flags, in order: CNV_<L>_Phase_<n> as its scripts (the compiled mission's, Observe.model)
    set them."""
    got = set()
    for sc in model.scripts:
        for a in sc.do or []:
            if a and a[0] == 'SET_FLAG' and re.fullmatch(r'CNV_\w+_Phase_\d+', str(a[1])):
                got.add(str(a[1]))
    return sorted(got, key=lambda f: int(f.rsplit('_', 1)[1]))


def coverage(level):
    """The level's coverage list (simcoverage.census): [{category, name, text, known}], and how many are not
    registered. Nothing is run (the levels are compiled and a probe Sim poked)."""
    from audit import simcoverage
    items = simcoverage.census([level])
    out = [dict(category=i.category, name=i.name, text=i.text, known=simcoverage.match(i) is not None) for i in items]
    return out, sum(1 for i in out if not i['known'])


VOICE_LINE = os.path.join(os.path.dirname(REPO), 'RA3-ChineseVoice', 'work', 'campaign')   # the voice line's takes


def voice_dirs(key):
    """Where a line's recording may be: ours first, then the voice line's takes (zh before en, ADR 0013: the
    dialogue is dubbed once in its side's language; the level's folder, then the language's)."""
    m = re.match(r'CNV_([A-Za-z]+\d+)_', key)
    lv = m.group(1).upper() if m else ''
    out = list(VOICE_DIRS)
    for lang in ('zh', 'en'):
        if lv:
            out.append(os.path.join(VOICE_LINE, lang, lv))
        out.append(os.path.join(VOICE_LINE, lang))
    return out


def find_voice(key):
    if not key or '/' in key or '\\' in key or '..' in key:
        return None
    for d in voice_dirs(key):
        for ext in AUDIO_EXT:
            p = os.path.join(d, key + ext)
            if os.path.isfile(p):
                return p
    return None


class Session:
    """One level being played: the run, the orders, the clock. Thread-safe: every touch of the run holds .lock."""

    def __init__(self, level, difficulty='normal', play=None):
        """play: the script stage jumps play (default plays/<level>.txt; '' none). A run starts with no script."""
        from modkit import build
        self.level, self.difficulty = level, difficulty
        self.play = level_play(level) if play is None else play
        self.mission, self.test, _ = build.resolve(level, '')
        self.lock = threading.RLock()
        self.speed = 1.0
        self.busy = ''              # '' or what the worker is doing as fast as it goes (跳过场 / 跳阶段 n)
        self.target = None          # (kind, value) the busy run goes to
        self.orders = []            # (t, event tuple, from the page)
        self.refused = []           # (t, why)
        self.coverage, self.unregistered = None, 0
        self.stage_times = {}       # flag -> t its play script reached it (filled as runs reach them)
        self.new(script='')

    # ---- the run -----------------------------------------------------------------------------------------------
    def new(self, script=''):
        with self.lock:
            self.s, self.show, self.rec = play_sim(self.mission, self.test, self.difficulty, script)
            self.obs = self.show.obs
            self.commands = self.s.commands             # the player's orders go through the run's command port
            self.picture = Picture(self.obs, self.show, self.rec, sim.mmss)
            self.run = getattr(self, 'run', 0) + 1      # a new run (restart, stage jump): the page drops its voice
            self.stages = phase_flags(self.obs.model())
            self.orders, self.refused = [], []
            self.wall0 = time.time()

    def tick(self):
        """One DT, as Sim.run does it (no quiet stop)."""
        with self.lock:
            obs, t = self.obs, self.obs.t
            if obs.ending() is not None:
                return False
            self.s.advance(1)                       # one DT tick
            for f in self.stages:
                if f not in self.stage_times and obs.flags().get(f) == 1:
                    self.stage_times[f] = t
            return True

    def run_to(self, until):
        while self.obs.t <= until and self.obs.ending() is None:
            self.tick()
        return self.s

    # ---- the player's orders: script events --------------------------------------------------------------------
    def command(self, c):
        """An order from the page, as a script event at the current tick. c: {'verb': ..., ...}:
          走   units [names], to [x, y] or a point name             (a plain move)
          派   units, to                                             (attack-move)
          攻击 units, target name
          放   units, ability, to [x, y] or a name                    (a ground power: order_power)
          占领 units, target name
          生产 template, factory name
          line text                                                 (a play script's line, its time or 'now')
        Returns (ok, why)."""
        with self.lock:
            obs = self.obs
            if obs.ending() is not None:
                return False, '已经结束'
            verb = c.get('verb')
            if verb == 'line':
                return self._line(c.get('text', ''))
            if not obs.input() and not c.get('force'):
                return self._refuse('过场中，操作锁住')
            # the objects clicked, given by serial beside their names (`unit_serials` / `target_serial`): by name
            # alone the port reads a role keyed so first, and another unit took the order (review 1119z P2 #1)
            picked = [b for b in map(obs.thing, c.get('units', [])) if b is not None and b.alive
                      and b.owner == obs.human]
            where = c.get('to')
            if isinstance(where, (list, tuple)):
                where = at(*where)

            def pin(b, *more):
                return (('unit_serials', (b.serial,)),) + more
            cmds = []
            if verb in ('派', '走'):
                kind = 'attack_move' if verb == '派' else 'move'
                cmds = [Command(kind, units=(b.name,), place=where, args=pin(b)) for b in picked if b.speed > 0]
            elif verb in ('攻击', '占领'):
                kind = 'attack' if verb == '攻击' else 'capture'
                t = obs.thing(c.get('target', ''))
                cmds = [Command(kind, units=(b.name,), target=t.name, args=pin(b, ('target_serial', t.serial)))
                        for b in picked] if t is not None else []
            elif verb == '放':
                cmds = [Command('power', units=(b.name,), power=c['ability'], place=where, args=pin(b))
                        for b in picked]
            elif verb == '生产':
                f = obs.thing(c.get('factory', ''))
                if f is None or f.owner != obs.human:
                    return self._refuse('没有这个工厂')
                cmds = [Command('build', template=c['template'], target=f.name, args=(('target_serial', f.serial),))]
            else:
                return self._refuse(f'不认识的命令 {verb}')
            if not cmds:
                return self._refuse('没有能执行这个命令的单位')
            for cmd in cmds:                        # queued at this tick: run by the events cell as its script line
                self.commands.post(cmd, obs.t)
                self.orders.append((obs.t, command_port.queued(cmd, obs.t)))
            return True, ''

    def _refuse(self, why):
        self.refused.append((self.obs.t, why))
        return False, why

    def _line(self, text):
        """A play script's line: 't verb ...' (t: seconds, m:ss, '<flag>+<delta>' or 'now')."""
        text = text.strip()
        if text.startswith('now '):
            text = f'{self.obs.t} {text[4:]}'
        try:
            got = self.commands.post_line(text)
        except command_port.RunSwitch:
            return self._refuse('全局开关（自动打掉、不打、高地不挡）只能在开局给')
        except ValueError as err:
            return self._refuse(str(err))
        self.orders += [(self.obs.t, e) for e in got if not isinstance(e[0], tuple)]
        return True, ''

    # ---- saving time ------------------------------------------------------------------------------------------
    def skip_scene(self):
        """As fast as it goes until the player has the input (and no letterbox)."""
        with self.lock:
            if self.obs.input() and not self.show.state_at(self.show.bars, self.obs.t):
                return False, '现在不在过场里'
            self.busy, self.target = '跳过场', ('input', None)
            return True, ''

    def jump(self, stage):
        """The level's play script plays up to `stage` (index into self.stages) as fast as it goes; then the script's
        events still to come are dropped and the player plays on."""
        with self.lock:
            if not self.play:
                return False, f'{self.level} 没有全程脚本（plays/{self.level}.txt），不能按阶段跳'
            if not 0 <= stage < len(self.stages):
                return False, '没有这个阶段'
            self.new(self.play)
            self.busy, self.target = f'跳到第 {stage + 1} 阶段', ('flag', self.stages[stage])
            return True, ''

    def restart(self):
        with self.lock:
            self.new('')
            self.busy, self.target = '', None
            return True, ''

    def busy_done(self):
        obs = self.obs
        kind, v = self.target
        if obs.ending() is not None:
            return True
        if kind == 'input':
            return obs.input() and not self.show.state_at(self.show.bars, obs.t)
        if kind == 'flag':
            if obs.flags().get(v) == 1:
                self.commands.drop_pending()        # the play script hands over: its orders still to come are dropped
                return True
            if not self.commands.pending() and obs.stalled(sim.QUIET):
                self.refused.append((obs.t, f'全程脚本没打到 {v}，停在这里交给玩家'))
                return True
        return False

    def work(self, budget=TICK_BUDGET):
        """One turn of the worker: ticks as the speed asks (or as fast as it goes while busy). Returns the sim
        seconds it ran."""
        t0 = self.obs.t
        if self.busy:
            end = time.time() + budget
            with self.lock:
                while time.time() < end:
                    if self.busy_done():
                        self.busy, self.target = '', None
                        break
                    self.tick()
            return self.obs.t - t0
        if self.speed == 0 or self.obs.ending() is not None:
            return 0.0
        if self.speed < 0:
            end = time.time() + budget
            while time.time() < end and self.tick():
                pass
            return self.obs.t - t0
        self.tick()
        return self.obs.t - t0

    def loop(self, stop):
        """The worker thread: real time x speed (a tick is DT sim seconds)."""
        while not stop.is_set():
            w0 = time.time()
            ran = self.work()
            if ran and self.speed > 0 and not self.busy:
                rest = ran / self.speed - (time.time() - w0)
                if rest > 0:
                    stop.wait(rest)
            elif not ran:
                stop.wait(0.03)

    # ---- what the page draws (the Picture's, with the session's own beside it) -------------------------------
    def static(self):
        """What does not change in a run: the ground, the areas, sites, borders, the objectives' texts."""
        return dict(self.picture.fixed(), level=self.level, difficulty=self.difficulty, play=bool(self.play),
                    dt=sim.DT, stages=self.stages,
                    screen_y=maprender.SCREEN_Y,    # world y on the screen: north up, as the map pictures (one definition)
                    letterbox=dict(VIEW_HALF=list(simshow.model.VIEW_HALF)))

    def state(self, since=0):
        with self.lock:
            return dict(self.picture.now(since, self.stages), speed=self.speed, busy=self.busy, run=self.run,
                        refused=[dict(t=a, why=b) for a, b in self.refused[-5:]],
                        wall=round(time.time() - self.wall0, 1))

    # ---- the replay ---------------------------------------------------------------------------------------------
    def replay_events(self):
        """Every script event this run carried out, as scheduled (Sim.events tuples): fed to a fresh run's events
        they make the same run (tests/test_simui.py)."""
        with self.lock:
            return list(self.rec.happened)


def replay(level, events, difficulty='normal', until=sim.UNTIL):
    """A fresh run fed `events` (Sim.events tuples), run the way Sim.run runs (the quiet stop included), with the
    page's records on it. Returns the world."""
    from modkit import build
    m, t, _ = build.resolve(level, '')
    s, _, _ = play_sim(m, t, difficulty, '')
    for e in sorted(events, key=lambda e: e[0]):
        s.commands.queue(e)
    return s.run(until)


def key_times(obs):
    """The run's ending and the moments that matter, to compare two runs (each read through its Observe): the ending,
    the stage flags, the objectives' changes."""
    ending = obs.ending()
    out = {'ending': (ending[0], round(ending[1], 3)) if ending else None}
    for t, k, x in obs.report('log'):
        if k in ('目标', '结局'):
            out.setdefault(f'{k}:{x}', round(t, 3))
    return out
