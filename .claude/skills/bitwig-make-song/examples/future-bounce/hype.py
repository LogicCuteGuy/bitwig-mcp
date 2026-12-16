"""Hype layer: vocal shouts on drop downbeats / every 8 bars and 'let's go' at the end of builds, open hats on every
off-beat in the drops, crashes every 4 bars (strong every 8). Tracks go into their family groups. Re-runnable."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'scripts'))
from song import *

DROPS = [(160, 64), (352, 128)]          # drop 1, drop 2 + falloff
F = sample                                  # library by name, else the demo samples
beats = lambda f: round(s.analyze_audio(f)["duration_s"] * 128 / 60, 2)
HEY, LETSGO = F("KSHMR Group Vocal Shout - Hey 1"), F("KSHMR Phrase Female - Lets Go Hype")
hats = []
for i in range(1, 7):                                                         # whichever hat hits exist
    try:
        hats.append(F(f"AUFB19_Hat_Hit0{i}"))
    except FileNotFoundError:
        pass
OPEN = max(hats, key=lambda f: s.analyze_audio(f)["duration_s"])              # the longest hat hit = open hat
CRASH = F("AUFB19_Crash_Hit02")
print("open hat:", os.path.basename(OPEN))


def into(track, group):
    s.group([track], into=group)        # moving a member into its own group is harmless


# shouts (audio)
new_track("Audio", "Shouts")
into("Shouts", "VOCALS")
hl, ll = beats(HEY), beats(LETSGO)
ev = []
for d0, length in DROPS:
    for t in range(d0, d0 + min(length, 96), 32):
        ev.append((HEY, t, hl))
    ev.append((LETSGO, d0 - ll - 0.5, ll))                                   # end of the build, before the drop
clear("Shouts")
audio_clip("Shouts", [(f, round(t, 3), l) for f, t, l in ev], 0, 512, name="Shouts", keep=True)
s.mix("Shouts", volume_db=-8)

# open hats + crashes (MIDI samplers)
sampler("Open Hat", OPEN); into("Open Hat", "DRUMS"); s.mix("Open Hat", volume_db=-13)
sampler("Crash", CRASH); into("Crash", "DRUMS"); s.mix("Crash", volume_db=-12)
oh, cr = [], []
for d0, length in DROPS:
    for beat in range(d0, d0 + length):
        if (beat - d0) % 32 != 31:
            oh.append((60, beat + 0.5, 0.25, 0.8))
    for t in range(d0, d0 + length, 16):
        cr.append((60, t, 2.0, 1.0 if (t - d0) % 32 == 0 else 0.7))
print("open hat", write_sections("Open Hat", oh), "crash", write_sections("Crash", cr))
print(s.projects("save"))
