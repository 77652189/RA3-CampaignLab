"""Module-level names the Sim's parts share with sim.py (a leaf: imports nothing of sim). sim.py imports them back
under the same names (tests read sim.X)."""

# HAS_FINISHED_AUDIO / _VIDEO (work/re/l/l2_scripts1.md 2.3 / 2.4): the game waits for the clients' end-of-play report,
# not a time; we place it. A dubbed line, x1 as a player hears it (bench 11-04 benches/ui/presentation/checks.py#engine_dialog): heard
# AUDIO_LEAD s after the play, done at its length after that (4.34 s line -> 5.3 s). A radar clip (bench movie.py
# play): done its own length after the play (CNVTEST01, 95 frames at 23.976 = 3.96 s: 63 game frames, 4.2 s);
# a full-screen one never reads done. Lengths we cannot read (a retail line, a retail clip) take the guesses below.
AUDIO_LEAD, AUDIO_GUESS, VIDEO_GUESS = 0.9, 2.5, 4.0
SOUND_PLAYS = ('PLAY_SOUND_EFFECT', 'PLAY_SOUND_AS_IF_IT_WAS_AN_EVA_EVENT')
