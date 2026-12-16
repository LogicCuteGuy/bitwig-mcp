"""More instruments + drop transitions on top of full_song.py (same timeline)."""
import sys, json, os, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'scripts'))
from song import *
import midifile

MID = sample("Cymatics - Landscape - 136 BPM F# Maj", ("mid",))
INTRO, BRK1, BUILD1, DROP1, GROOVE, BRK2, BUILD2, DROP2, FALL, OUTRO, END = 0, 64, 128, 160, 224, 256, 288, 352, 448, 480, 512
_, notes, _ = midifile.read(MID)
melody = [(k, st, d, v) for _, _, k, st, d, v in notes if k >= 55]
HARM = [(0, 8, "Bbm"), (8, 16, "F#"), (16, 24, "Bbm"), (24, 28, "D#m"), (28, 32, "F#")]
chord_at = lambda b: next(c for a, e, c in HARM if a <= b % 32 < e)
GTR = {"Bbm": [46, 53, 58, 61, 65], "F#": [42, 49, 54, 58, 61], "D#m": [51, 58, 63, 66, 70]}
STR = {"Bbm": [58, 61, 65], "F#": [54, 58, 61], "D#m": [58, 63, 66]}
BRASS = {"Bbm": [58, 61, 65], "F#": [58, 61, 66], "D#m": [58, 63, 66]}

INST = {"Guitar": "GTR - Dawn Strum", "Strings": "STR - Strings", "Bell": "BL - Kinderjoy",
        "Brass": "BR - Tight and Punchy", "Choir": "VOX - Synth Pop Choir"}
SEND = {"Guitar": -16, "Strings": -15, "Bell": -18, "Brass": -14, "Choir": -14}
for t, preset in INST.items():
    new_track("Instrument", t)
    if E(f'{T(t)}.@mTarget.@v33.:device_chain.:devices.size()')[0] == 0:
        print(s.load_preset(t, preset, False)["preset"])
    # routing/levels live in the KEYS / VOCALS groups (groups-first rule); new tracks start at SEND[t] dB

parts = {t: [] for t in INST}
add = lambda t, *n: parts[t].extend(n)
# guitar: strum (staggered notes) on beats 1 and 3 in breakdowns, off-beat upstrokes in drop 2
for a, b, drop in ((BRK1, BUILD1, False), (BRK2, BUILD2, False), (DROP2, FALL + 32, True)):
    for beat in range(a, b):
        c = chord_at(beat)
        hits = [0.5] if drop else ([0, 2.0] if beat % 4 == 0 else [])
        for h in hits:
            add("Guitar", *[(k, beat + h + i * 0.012, 0.3 if drop else 1.8, 0.55 if drop else 0.6) for i, k in enumerate(GTR[c])])
# strings: long chords under breakdowns and the falloff
for a, b in ((BRK1, BUILD1), (BRK2, BUILD2), (FALL, OUTRO)):
    for bar in range(a, b, 4):
        add("Strings", *[(k, bar, 3.9, 0.6) for k in STR[chord_at(bar)]])
# bell: melody +24 in drop 2 (energy lift), sparse call notes in breakdown 2
for k, st, d, v in melody:
    add("Bell", (k + 24, DROP2 + st, min(d, 0.5), 0.55), (k + 24, DROP2 + 32 + st, min(d, 0.5), 0.6), (k + 24, DROP2 + 64 + st, min(d, 0.5), 0.65))
    if (st % 8) < 2:
        add("Bell", (k + 12, BRK2 + st, 1.0, 0.5))
# brass: accent stabs at the start of each 2 bars in drop 2 (and the push before)
for bar in range(DROP2, FALL, 8):
    c = chord_at(bar)
    add("Brass", *[(k, bar, 0.35, 0.85) for k in BRASS[c]], *[(k, bar + 0.75, 0.2, 0.7) for k in BRASS[c]])
    add("Brass", *[(k, bar + 7.5, 0.4, 0.75) for k in BRASS[chord_at(bar + 8)]])
# choir: sings the melody (slow notes) in the second half of breakdown 1
for k, st, d, v in melody:
    if (st % 8) < 4:
        add("Choir", (k, BRK1 + 32 + st, max(d, 0.5), 0.6))
for t, ns in parts.items():
    print(f"{t:8s} {len(ns)} notes", write_sections(t, ns))

# ---------------- transitions ----------------
F = sample                                  # library by name, else the demo samples
beats = lambda f: round(s.analyze_audio(f)["duration_s"] * 128 / 60, 2)
REVCYM, SWEEP = F("Cymatics - Reverse FX - Cymbal 1"), F("SSE3 Sweep Up 01 128BPM")
TOM, TAPE, DOWNUP = F("KSHMR Tom Fill 18 - 128BPM"), F("KSHMR Tape Stop 01 - FX"), F("KSHMR Friends - AUDIOMiLF - Noise Sweep Down Up")
L = {f: beats(f) for f in (REVCYM, SWEEP, TOM, TAPE, DOWNUP)}
print({os.path.basename(k): v for k, v in L.items()})
new_track("Audio", "Transitions")
ev = []
for d0, d1 in ((DROP1, DROP1 + 64), (DROP2, FALL + 32)):
    for line in range(d0 + 16, d1 + 1, 16):                      # into every 4-bar line: reverse cymbal
        if (line - d0) % 32:
            ev.append((REVCYM, line - L[REVCYM], L[REVCYM]))
    for turn in range(d0 + 32, d1 + 1, 32):                      # into every 8-bar turn: noise sweep up
        sl = L[SWEEP]
        ev.append((SWEEP, turn - sl, sl))
    ev.append((TOM, d0 + 32 - min(L[TOM], 4), min(L[TOM], 4)))   # tom fill at the half
    ev.append((DOWNUP, d0, min(L[DOWNUP], 8)))                   # down-sweep after the impact
ev.append((TAPE, GROOVE + 31, min(L[TAPE], 1.0)))                # tape stop out of the groove into breakdown 2
ev = [(f, round(t, 3), l) for f, t, l in ev if t >= 0]
clear("Transitions")
audio_clip("Transitions", ev, 0, END, name="Transitions", keep=True)
pass  # Transitions: in the FX group
print(len(ev), "transition hits")

tr = names()
pass  # grouping: KEYS / VOCALS / FX groups already hold these tracks
print(s.projects("save"))
