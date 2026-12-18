"""Colour-bass style layer (Virtual Riot / Skybreak / Keerthin / Phritz; Porter Robinson air) on top of song_build.py:
wide colour-chord stack (Serum 2), Poly Grid sky arp patched through bitwig_grid."""
import sys, os, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "scripts"))
from song import *

SECT = [("Intro", 0, 64), ("Breakdown 1", 64, 128), ("Build 1", 128, 160), ("Drop A", 160, 224), ("Drop B", 224, 288),
        ("Breakdown 2", 288, 352), ("Build 2", 352, 384), ("Final Drop", 384, 448), ("Outro", 448, 480)]
S = {n: (a, b) for n, a, b in SECT}
PROG = ["F#m", "D", "A", "E"]
chord_at = lambda b: PROG[int(b // 8) % 4]
PAD = {"F#m": [54, 61, 66, 69, 73], "D": [50, 57, 62, 66, 69], "A": [45, 57, 61, 64, 69], "E": [52, 59, 64, 68, 71]}
ARP = {"F#m": [66, 69, 73, 76], "D": [62, 66, 69, 74], "A": [64, 69, 73, 76], "E": [64, 68, 71, 76]}
COLOUR = [(0, 1.0, .95), (0.75, .5, .8), (1.5, .5, .85), (2.5, .75, .9), (3.25, .5, .8), (3.5, .5, .85)]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harmony import *

chords, arp = [], []
colour_spans = [S["Drop B"]] + [(x + 8, x + 16) for x in range(*S["Final Drop"], 16)]
for a, b in colour_spans:                          # stabs locked to the colour bass rhythm, voiced high and wide
    for bar in range(a, b, 4):
        chords += [(k + 12, bar + t, d * 0.9, v * 0.9) for t, d, v in COLOUR for k in PAD[chord_at(bar)][1:]]
for a, b in [S["Drop A"]] + [(x, x + 8) for x in range(*S["Final Drop"], 16)]:   # speed sections: held, sidechained
    for bar2 in range(a, b, 8):
        chords += [(k + 12, bar2, 7.8, 0.6) for k in PAD[chord_at(bar2)][1:]]
for a, b in (S["Drop A"], S["Drop B"], S["Final Drop"], S["Breakdown 2"]):       # 1/16 sky arp, up-down
    for i in range(int((b - a) * 4)):
        t = a + i / 4; c = ARP[chord_at(t)]; pat = c + c[-2:0:-1]
        arp.append((pat[i % len(pat)] + 12, t, 0.2, 0.75 if i % 4 == 0 else 0.55))

new_track("Instrument", "Colour Chords")
if E(f'{T("Colour Chords")}.@mTarget.@v33.:device_chain.:devices.size()')[0] == 0:
    print(s.load_preset("Colour Chords", "KY - Color Chords", False)["device"])
new_track("Instrument", "Sky Arp")
if E(f'{T("Sky Arp")}.@mTarget.@v33.:device_chain.:devices.size()')[0] == 0:
    s.insert_plugin("Sky Arp", "Poly Grid"); time.sleep(1)
for p, v in (("Attack", 0.0), ("Decay", 0.18), ("Sustain", 0.0), ("Release", 0.25)):
    print(s.grid("Sky Arp", action="set", module="ADSR", param=p, value=v))
print([(m["module"], m["inputs"]) for m in s.grid("Sky Arp")])
check({"Colour Chords": chords, "Sky Arp": arp})
print("Colour Chords", write_sections("Colour Chords", chords, SECT))
print("Sky Arp", write_sections("Sky Arp", arp, SECT))
print(s.group(["Colour Chords", "Sky Arp"], into="MUSIC"))
s.mix("Colour Chords", volume_db=-11, sends={"Sky Verb": -14})
s.mix("Sky Arp", volume_db=-15, sends={"Sky Verb": -10, "Echo": {"db": -14, "mode": "POST"}})
print(s.projects("save"))
