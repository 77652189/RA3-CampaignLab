"""呈现 (a_sim_split_plan cluster 1): the camera's start, captions and subtitles, sounds and clips played, the ending."""
import os
import struct

from plans.ctx import FUNC_LATE, PANEL_CLEAR
from engine.world.handle import GAP_ACTION
from simparts.common import AUDIO_GUESS, AUDIO_LEAD, SOUND_PLAYS, VIDEO_GUESS


class ShowPart:
    def start_camera(self):
        """Where the camera looks before a script moves it: the map's start site (contract K5), else the middle."""
        start = (getattr(self.m.map, 'SITES', None) or {}).get('start')
        return (start.x, start.y) if start is not None else (2500.0, 2500.0)

    def show_caption(self, text, secs):
        """The military caption box (E6): one line, replaced by the next, gone after its own seconds."""
        if self.box_log and self.box_log[-1][1] > self.t:
            self.box_log[-1][1] = self.t
        self.box_log.append([self.t, self.t + float(secs), text])

    def show_subtitle(self, text):
        """The dialogue panel (E6): a dubbed line's subtitle joins the stack; PANEL_CLEAR after the last the stack goes."""
        if not self.panel_log or self.t >= self.panel_log[-1][-1][0] + PANEL_CLEAR:
            self.panel_log.append([])
        self.panel_log[-1].append((self.t, text))

    def late_captions(self):
        """The 功能 captions that came up more than FUNC_LATE after their event (K1: none may), and the ones still waiting
        (the run ended, or a scene held them) as (flag, asked, None)."""
        def wait(a, b):                         # the seconds from a to b the player could see (no scene running)
            return (b - a) - sum(max(0.0, min(b, e if e is not None else b) - max(a, s)) for s, e in self.scenes)
        return [x for x in self.up if wait(x[1], x[2]) > FUNC_LATE + 1e-6] + \
            [(f, t, None) for f, t in self.asked.items() if wait(t, self.t) > FUNC_LATE]

    def box_at(self, t):
        """The caption up at t, or None."""
        return next((x for a, b, x in self.box_log if a <= t < b), None)

    def panel_at(self, t):
        """The subtitles stacked in the panel at t."""
        return [x for g in self.panel_log if g[0][0] <= t < g[-1][0] + PANEL_CLEAR for a, x in g if a <= t]

    def played(self, name, a):
        """A sound or a movie started: when HAS_FINISHED_AUDIO / _VIDEO will hold (AUDIO_LEAD ...)."""
        if name in SOUND_PLAYS:
            n = self.audio_len(a[0])
            if n is None:
                self.gap(GAP_ACTION, name, f'{a[0]} 时长读不到：按 {AUDIO_GUESS} 秒算播完')
                n = AUDIO_GUESS
            self.audio_end[a[0]] = self.t + AUDIO_LEAD + n
        elif name == 'MOVIE_PLAY_RADAR':
            n = self.video_len(a[0])
            if n is None:
                self.gap(GAP_ACTION, name, f'{a[0]} 时长读不到：按 {VIDEO_GUESS} 秒算播完')
                n = VIDEO_GUESS
            self.video_end[a[0]] = self.t + n
        elif name == 'MOVIE_PLAY_FULLSCREEN':
            self.video_end[a[0]] = None

    def audio_len(self, event):
        """Seconds one of our dubbed lines plays (its recording in the mission's voice pack), else None (a retail
        line, a unit's voice)."""
        items = getattr(getattr(self.m, 'voice', None), 'items', None) or ()
        wav = next((it[1] for it in items if it[0] == event and not it[3]), None)
        if not wav:
            return None
        import wave
        try:
            with wave.open(wav) as w:
                return w.getnframes() / w.getframerate()
        except (wave.Error, OSError, EOFError):
            return None

    def video_len(self, clip):
        """Seconds a radar clip plays: its VP6 header (frames, rate) -- ours from the mission's clips, a retail one
        from the game's loose <GAME>/Data/Movies/<clip>.vp6 -- else None. Bench 11-09 (checks/movie.py retail at x1):
        A02TH06 291 frames (header 18.9 s), J01TH05 169 (10.8 s): a retail clip reads finished after its own length
        (at x8 the shim's clock hook does not reach the clip: it plays in real time, 100+ mission s)."""
        path = (getattr(getattr(self.m, 'video', None), 'clips', None) or {}).get(clip)
        if not path:
            import labpaths
            path = os.path.join(labpaths.GAME, 'Data', 'Movies', f'{clip}.vp6')
        try:
            with open(path, 'rb') as f:
                head = f.read(32)
        except (OSError, TypeError):
            return None
        if head[:4] != b'MVhd':
            return None
        frames, _, den, num = struct.unpack('<IIII', head[16:32])
        return frames * num / den if den else None

    def end(self, how, script):
        """The rest of the frame's scripts still run (Generals' VICTORY: the scripts stop from the next frame; RA3's
        flag, unknown): a second ending in the same frame is a warning -- the game may take either."""
        if self.ending is None:
            self.ending = (how, self.t, script.name)
            self.note('结局', f'{how}（{script.name}）')
        elif self.ending[1] == self.t and self.ending[0] != how:
            self.both = (self.ending, (how, self.t, script.name))
            self.note('警告', f'同一帧里又{how}了（{script.name}）：赢和输都满足，游戏里算哪个要实测')
            self.used.add('both endings')
