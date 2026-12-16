"""Drop FX from the reference songs: reverb blooms whenever the lead lets go (frequent) and volume cuts that follow the
melody gaps (one per 2 bars + a stutter per 4 bars). Step automation on the LEADS reverb send and the
LowCutSide (music bus) volume. Re-runnable (clears both lanes)."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'scripts'))
from song import *
import midifile

MID = sample("Cymatics - Landscape - 136 BPM F# Maj", ("mid",))
DROPS = [(160, 64), (352, 96)]          # (start, length) of Drop 1 / Drop 2 (falloff not included)
OFF, ON = -70.0, 0.0                    # music-bus volume cut / normal (dB)
THROW, SHUT, BLOOM_START = -3.0, -70.0, -18.0   # reverb send peak / closed / where the bloom starts (dB)

_, notes, _ = midifile.read(MID)
melody = sorted((st, d) for _, _, k, st, d, v in notes if k >= 55)

import json
lead = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "parts.json")))["Bounce"]
throws, cuts = [], []
for d0, length in DROPS:
    calls = sorted((t, d) for k, t, d, v in lead if d0 <= t < d0 + length and v >= 0.5)   # lead stack notes (ghosts are < 0.5)
    times = [t for t, _ in calls]
    for i, (t, d) in enumerate(calls):                      # bloom: lead lets go -> reverb rises through the gap
        nxt = times[i + 1] if i + 1 < len(times) else t + 4
        end = t + d
        if nxt - end >= 0.4:
            throws.append((end, nxt))
    for w in range(d0, d0 + length, 8):                     # cuts: latest free 8th in the 2nd bar of each 2-bar window
        for slot in (w + 7.5, w + 7.0, w + 6.5, w + 6.0):
            if (slot - d0) % 32 >= 31:
                continue
            if not any(slot <= t < slot + 0.5 for t in times):
                cuts.append((slot, 0.5)); break
        if (w - d0) % 16 == 8:
            for slot in (w + 7.25, w + 7.75):
                if not any(slot <= t < slot + 0.25 for t in times) and (slot - d0) % 32 < 31:
                    cuts.append((slot, 0.125))

pts = [[0, SHUT, 0]]
for end, nxt in sorted(set(throws)):                         # curved rise after the note, hard close before the next one
    peak = min(nxt - 0.06, end + max(0.5, (nxt - end) * 0.6))
    pts += [[end, SHUT, 0], [end + 0.02, BLOOM_START, -0.5], [peak, THROW, 0], [nxt - 0.04, THROW, 0], [nxt - 0.02, SHUT, 0]]
s.mix("LEADS", sends={"Reverb": {"enabled": True, "mode": "POST", "db": SHUT}})
print("blooms:", len(throws), s.automation("LEADS", 0, "send:Reverb", pts, clear=True))

vp = [[0, ON]]
for t, l in sorted(set(cuts)):
    vp += [[t, OFF], [t + l, ON]]
print("cuts:", len(cuts), s.automation("LowCutSide", 0, "volume", vp, step=True, clear=True))
print(s.projects("save"))
