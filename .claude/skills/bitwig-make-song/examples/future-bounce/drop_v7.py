"""Future bounce v6: detailed bouncy bass, call & response, extra layers, falloff (64-96), reverse lead,
low-pass + reverb-wet automation, groups, master ceiling. Re-runnable: every part is cleared and rewritten."""
import sys, json, os, time, random
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'scripts'))
from song import *
import midifile
import numpy as np, wave

random.seed(11)
MID = sample("Cymatics - Landscape - 136 BPM F# Maj", ("mid",))
CRASH = sample('AUFB19_Crash_Hit01')
DROP, END = 64, 96                      # drop 0-64, falloff 64-96
FILTER_UUID = "4ccfc70e-59bd-4e97-a8a7-d8cdce88bf42"

# ---------------- harmony / melody ----------------
_, notes, _ = midifile.read(MID)
melody = [(k, st, d, v) for _, _, k, st, d, v in notes if k >= 55]
HARM = [(0, 8, "Bbm"), (8, 16, "F#"), (16, 24, "Bbm"), (24, 28, "D#m"), (28, 32, "F#")]
ROOT = {"Bbm": 46, "F#": 42, "D#m": 51}
FIFTH = {"Bbm": 53, "F#": 49, "D#m": 58}
STAB = {"Bbm": [61, 65, 70], "F#": [61, 66, 70], "D#m": [63, 66, 70]}
PIANO = {"Bbm": [53, 58, 61, 65], "F#": [54, 58, 61, 66], "D#m": [51, 58, 63, 66]}
chord_at = lambda b: next(c for a, e, c in HARM if a <= b % 32 < e)
DROPOUT = {31, 63}


DROPOUT = {31, 63}
parts = {k: [] for k in ("Bounce", "Lead 2", "Lead 3", "Pluck", "Bass", "Sub", "Chords", "E Piano", "Kick",
                         "v0 Zap Kick", "Clap", "Clap 2", "Snare", "Hats", "Chops")}
add = lambda t, *n: parts[t].extend(n)

# call & response over three passes of the 8-bar phrase (0, 32, 64): call = lead stack, response = pluck / chops
for rep in (0, 32, 64):
    for k, st, d, v in melody:
        t, vel = st + rep, min(1.0, v / 110)
        if (st % 8) < 4:
            add("Bounce", (k, t, d, vel)); add("Lead 2", (k + 12, t, d, 0.7)); add("Lead 3", (k, t, d, 0.6))
        else:
            add("Bounce", (k, t, d, 0.45))
            if rep == 32:
                add("Chops", (60 + (k - 61), t, min(d, 0.3), 0.85))
            else:
                add("Pluck", (k + 12, t, max(d, 0.2), 0.85))

# clean bounce bass: off-beat root every beat, octave hop on every 2nd beat, ONE slide per chord change, short fill per 8 bars
for beat in range(END):
    if beat in DROPOUT:
        continue
    c, r = chord_at(beat), ROOT[chord_at(beat)]
    add("Sub", (r, beat + 0.5, 0.42, 0.9))
    add("Bass", (r + 12, beat + 0.5, 0.22, 0.95))
    nxt = ROOT[chord_at(beat + 1)]
    if beat % 4 == 3 and nxt != r:
        add("Bass", (r + 24, beat + 0.75, 0.3, 0.8))                 # overlaps the next note -> glide into the new chord
    elif beat % 2 == 1:
        add("Bass", (r + 24, beat + 0.75, 0.15, 0.8))
    if beat % 32 == 30:
        add("Bass", (r + 24, beat + 0.25, 0.12, 0.75))

for beat in range(END):
    add("Chords", *[(k, beat + 0.5, 0.25, 0.7) for k in STAB[chord_at(beat)]])
for bar in range(0, END, 4):
    for off, d, v in ((0, 0.5, 0.75), (0.75, 0.4, 0.6), (1.5, 0.5, 0.7), (2.5, 0.4, 0.62), (3.25, 0.5, 0.68)):
        add("E Piano", *[(k, bar + off, d, v) for k in PIANO[chord_at(bar + off)]])

for beat in range(END):
    if beat in DROPOUT:
        continue
    add("Kick", (60, beat, 0.5, 1.0)); add("v0 Zap Kick", (60, beat, 0.5, 0.9))
    if beat % 4 in (1, 3) and beat % 32 < 30:
        add("Clap", (60, beat, 0.5, 1.0)); add("Clap 2", (60, beat, 0.5, 0.8)); add("Snare", (60, beat, 0.5, 0.85))
    for i, sx in enumerate((0, 0.25, 0.5, 0.75)):
        vel = {0: 0.35, 1: 0.5, 2: 0.95, 3: 0.55}[i] + random.uniform(-0.06, 0.06)
        add("Hats", (60, beat + sx, 0.1, round(max(0.2, min(1.0, vel)), 2)))
for end in (32, 64, 96):                                      # snare roll + clap into every 8-bar turn
    for i, t in enumerate([end - 2, end - 1.5, end - 1, end - 0.75, end - 0.5, end - 0.25]):
        add("Snare", (60, t, 0.2, 0.5 + 0.08 * i))
    add("Clap", (60, end - 2, 0.5, 1.0), (60, end - 0.5, 0.3, 0.8), (60, end - 0.25, 0.3, 0.9))

PAP = {15: [(0, 60), (0.25, 60), (0.5, 65), (0.75, 65)], 31: [(0, 57), (0.25, 60), (0.5, 62), (0.75, 65)],
       47: [(0, 60), (0.25, 60), (0.5, 65), (0.75, 65)], 63: [(i / 8, 65 if i < 4 else (67 if i < 6 else 70)) for i in range(8)],
       79: [(0, 60), (0.25, 60), (0.5, 65), (0.75, 65)], 95: [(i / 8, 65 if i < 4 else (67 if i < 6 else 70)) for i in range(8)]}
for b, hits in PAP.items():
    add("Chops", *[(k, b + t, 0.11 if b in (63, 95) else 0.2, 0.9) for t, k in hits])

# ---------------- tracks & sounds ----------------
new_track("Instrument", "Lead 3")
if E(f'{T("Lead 3")}.@mTarget.@v33.:device_chain.:devices.size()')[0] == 0:
    s.load_preset("Lead 3", "TSP_S2PNJ_Lead_detune_saw", False)
new_track("Instrument", "Pluck")
if E(f'{T("Pluck")}.@mTarget.@v33.:device_chain.:devices.size()')[0] == 0:
    s.load_preset("Pluck", "PL - Infinity", False)
sampler("Clap 2", sample('MusiCore - Elevation Pre-Shifted Clap - 1'))
new_track("Audio", "Rev Lead")
s.plugin_params("Bass", 0, None, {"Porta Always": 1.0, "Porta Time": 0.12})   # preset-like tight glide

for t, ns in parts.items():
    clear(t)
    midi_clip(t, 0, END, ns, name=t)
    print(f"{t:12s} {len(ns)} notes")


# ---------------- audio: falloff = full drop continues ----------------
loop16 = lambda f, a, b: [(f, x - a, min(16, b - x)) for x in range(a, b, 16)]
F = sample                                  # library by name, else the demo samples
VOX = sample('MusiCore - Elevation Vocal Loop -1 (A#m)')
audio_clip("Vox", loop16(VOX, 0, END), 0, END, name="Vocal A#m")
for t, f, a, b in [("Cymbals", sample('AUFB19_Cymbal_Loop03_128_F#m'), 0, END),
                   ("Perc", sample('AUFB19_Percussion_Loop04_128_F#m'), 0, END),
                   ("Perc 2", F("KSHMR Percussion Loop 51 - 128BPM"), 32, END),
                   ("Bongo", F("KSHMR Bongo Loop - 128BPM - Bongo Beatdown"), 32, END)]:
    audio_clip(t, loop16(f, a, b), a, b - a, name=t)
SHK3 = F("KSHMR Dance 13 - 128BPM - Triplet - Shaker")
audio_clip("Shaker 3", [(SHK3, x, 8) for x in range(0, 62, 8)], 32, 62, name="Shaker 3")
VSHOT = sample('MusiCore - Elevation Vocal Shot -1')
IMPACT = sample('MusiCore - Elevation Impact - 1')
DOWN = sample('MusiCore - Elevation Downlifter - 1')
VR = 3.05
audio_clip("FX", [(CRASH, 0, 2.01), (IMPACT, 0, 11.99), (VSHOT, 16 - VR, VR), (CRASH, 30, 2.0), (CRASH, 32, 2.01),
                  (VSHOT, 48 - VR, VR), (CRASH, 62, 2.0), (CRASH, 64, 2.01), (VSHOT, 80 - VR, VR), (DOWN, 88, 8),
                  (CRASH, 94, 2.0)], 0, END, name="FX", reverse={16 - VR, 30, 48 - VR, 62, 80 - VR, 94})
FILL = sample('MusiCore - Elevation Fill - 14 (128 BPM)')
audio_clip("Fill", [(FILL, 30, 2.01), (sample('MusiCore - Elevation Fill - 1 (128 BPM)'), 60, 4.01), (FILL, 94, 2.01)], 0, END, name="Fills")

# ---------------- remove the bus-wide low-pass from v6 ----------------
lcs = 'track("LowCutSide").@mTarget.@v33.:device_chain.:devices'
n = E(lcs + ".size()")[0]
if n >= 3 and E(f"{lcs}[{n-1}].:device_name")[0] == "Filter":
    E(f"{lcs}[{n-1}].:delete()")
# high-pass build into the last turn as well
s.automation("LowCutSide", 0, "CUTOFF", [[88, 123.3], [95.95, 1500], [96, 123.3]])

# ---------------- leads fall off: low-pass + fade on each lead track, staggered ----------------
FILTER_UUID = "4ccfc70e-59bd-4e97-a8a7-d8cdce88bf42"
FALL = {"Lead 2": (64, 76), "Lead 3": (68, 82), "Pluck": (72, 90), "Bounce": (72, 95)}   # (start, gone)
for t, (a, b) in FALL.items():
    devs = f"{T(t)}.@mTarget.@v33.:device_chain.:devices"
    n = E(devs + ".size()")[0]
    if E(f"{devs}[{n-1}].:device_name")[0] != "Filter":
        E(f"{T(t)}.endOfDeviceChainInsertionPoint().insertBitwigDevice(\"{FILTER_UUID}\")")
        wait_devices(t, n + 1); n += 1
    mid = (a + b) / 2
    s.automation(t, n - 1, "CUTOFF", [[0, 20000], [a, 20000], [mid, 2500], [b, 250], [95.95, 250], [96, 20000]])
    s.automation(t, n - 1, "POST_GAIN", [[0, 0], [a, 0], [mid, -6], [b, -40], [95.95, -40], [96, 0]])
    print(t, "falls off", a, "->", b)

# reverb wet: fills drop-outs, swells as the leads leave
s.automation("Reverb", 0, "Mix", [[0, 0.6], [30.9, 0.6], [31.2, 1.0], [32, 0.6], [62.9, 0.6], [63.2, 1.0], [64, 0.6], [80, 0.85], [94.9, 0.85], [95.2, 1.0], [96, 0.6]])
print(s.projects("save"))
print("done")
