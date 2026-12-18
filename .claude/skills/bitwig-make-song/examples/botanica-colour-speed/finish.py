"""Finishing pass: creative FX (automation on stock devices, dry everywhere else) -> mix -> master.
Run after song_build -> style_layer -> grain_layer -> elements. Re-runnable: devices are reused, lanes cleared."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "scripts"))
from song import *

SECT = [("Intro", 0, 64), ("Breakdown 1", 64, 128), ("Build 1", 128, 160), ("Drop A", 160, 224), ("Drop B", 224, 288),
        ("Breakdown 2", 288, 352), ("Build 2", 352, 384), ("Final Drop", 384, 448), ("Outro", 448, 480)]
S = {n: (a, b) for n, a, b in SECT}
END = SECT[-1][2]


def device(track, name):
    """Index of a stock device on the track/group chain, inserted at the end if missing."""
    D = s._model(track) + ".:device_chain.:devices"
    names_ = lambda: [E(f"{D}[{i}].:device_name")[0] for i in range(E(D + ".size()")[0])]
    if name not in names_():
        s.insert_plugin(track, name)
    return names_().index(name)


def phrases(*names):
    """(start, end) of every 8-bar phrase in the named sections."""
    return [(p, p + 32) for n in names for p in range(S[n][0], S[n][1], 32)]


# 1 delay throws: Echo send jumps up on the last 2 bars of every 8-bar phrase (the chop echoes into the next phrase)
for t, base in (("Chops", -8.0), ("Vox", -40.0)):
    s.mix(t, sends={"Echo": {"db": base, "mode": "POST"}})
    pts = [[0, base]]
    for p, q in phrases("Drop A", "Drop B", "Final Drop", "Breakdown 2"):
        pts += [[q - 8, base], [q - 7.9, -2.0], [q, -2.0], [q + 0.1, base]]
    print("throw", t, s.automation(t, None, "send:Echo", pts + [[END, base]], step=True, clear=True)["points"])
# main vocal: only the phrase's last word is thrown (last 2 beats), so the lead stays clear and dry-ish
pts = [[0, -20.0]] + [x for p, q in phrases("Breakdown 1", "Breakdown 2", "Build 2", "Final Drop")
                      for x in ([q - 2, -20.0], [q - 1.95, -4.0], [q, -4.0], [q + 0.05, -20.0])]
print("throw Lead Vox", s.automation("Lead Vox", None, "send:Echo", pts + [[END, -20.0]], step=True, clear=True)["points"])

# 2 bit-crush throws on the chops: last 2 beats of every Final Drop phrase
i = device("Chops", "Bit-8")
pts = [[0, 0.0]]
for p, q in phrases("Final Drop"):
    pts += [[q - 2, 0.0], [q - 1.95, 0.75], [q, 0.75], [q + 0.05, 0.0]]
print("crush", s.automation("Chops", i, "MIX", pts + [[END, 0.0]], step=True, clear=True)["points"])

# 3 freq-shift riser on the botanica layer: Mix + shift amount rise through each build, snap back on the drop
i = device("BOTANICA", "Freq Shifter+")
for prm, top in (("MIX", 0.6), ("CENTER", 0.35)):
    pts = [[0, 0.0]]
    for n in ("Build 1", "Build 2"):
        a, b = S[n]
        pts += [[a, 0.0, 0.6], [b - 0.05, top], [b, 0.0]]
    print("shift", prm, s.automation("BOTANICA", i, prm, pts + [[END, 0.0]], clear=True)["points"])

# 4 punch gaps (1/2-beat hole before each drop, every group) + stutter gate on MUSIC (1/16 on/off over the beat
#   before each Drop A dropout). On a Tool's Volume per group: group volume automation would override the mix faders.
DROPS = [S["Drop A"], S["Drop B"], S["Final Drop"]]
for g in ("MUSIC", "BASS", "PERC", "DRUMS", "VOCALS", "NATURE", "GRAINS"):
    s.automation(g, None, "volume", [], clear=True)                            # old gaps lived on the fader
    i = device(g, "Tool")
    pts = [[0, 0.0]] + [x for a, _ in DROPS for x in ([a - 0.5, -60.0], [a, 0.0])]
    if g == "MUSIC":
        pts += [x for p, q in phrases("Drop A") for x in [[q - 2 + k / 4, 0.0 if k % 2 == 0 else -60.0] for k in range(4)] + [[q - 1, 0.0]]]
    if g in ("MUSIC", "GRAINS"):            # drop/breakdown contrast: 3 dB down outside drops and builds
        calm = lambda t: -3.0 if not any(a <= t < b for n, a, b in SECT if "Drop" in n or "Build" in n) else 0.0
        pts += [[a, 0.0] for _, a, _ in SECT]
        pts = [[t, calm(t) if v == 0.0 else v] for t, v in pts]
    pts = sorted({p[0]: p for p in pts}.values())
    print("gaps", g, s.automation(g, i, "VOLUME", pts + [[END, pts[-1][1]]], step=True, clear=True)["points"])

# 5 reverb wash: Sky Verb return +6 dB through each drop's fall-off into the breakdown (Tool gain)
i = device("Sky Verb", "Tool")
pts = [[0, 0.0]]
for n in ("Drop B", "Final Drop"):
    b = S[n][1]
    pts += [[b - 8, 0.0, 0.5], [b, 6.0], [b + 8, 6.0, -0.5], [b + 24, 0.0]]
print("wash", s.automation("Sky Verb", i, "AMPLITUDE", pts + [[END, 0.0]], clear=True)["points"])
print(s.projects("save"))

# ---------------- mix: group stems measured in short slices, faders = target - measured ----------------
TGT = {"KICK": -11, "BASS": -13, "MUSIC": -14, "DRUMS": -15.5, "VOCALS": -19, "PERC": -21, "GRAINS": -22,
       "BOTANICA": -23, "PERC FX": -22, "NATURE": -26, "FX": -21}        # LUFS of the group stem (drops; breakdown for
SLICES = [176, 400, 304]                                                  # NATURE/FX): Drop A, Final Drop, Breakdown 2
OUT = os.path.join(os.path.dirname(s.projects("save")["saved"]), "mix")
os.makedirs(OUT, exist_ok=True)
G = list(TGT)
fader = lambda g: float(str(s.mix(g)["volume"]).split()[0].replace("-Inf", "-120"))


def level(g):                                  # fader + Tool Gain (Bitwig faders stop at +6 dB)
    return fader(g) + s.plugin_params(g, device(g, "Tool"), filter="Gain")["params"][0]["value"]


def set_level(g, db):
    f = min(6.0, db)
    s.mix(g, volume_db=round(f, 1)); s.plugin_params(g, device(g, "Tool"), set={"Gain": round(db - f, 1)})


def measure(tracks):
    m = {t: [] for t in tracks}
    for a in SLICES:
        r = s.render(tracks, a, a + 16, os.path.join(OUT, f"slice_{a}.wav"))["rendered"]
        for t, x in zip(tracks, r):
            if x["integrated_lufs"] > -60:                                # only where the group plays
                m[t].append(x["integrated_lufs"])
    return {t: round(sum(v) / len(v), 1) for t, v in m.items() if v}


# width (user: "wider"): Tool Stereo Width per group (1 = as is). Low end stays centred: KICK/BASS untouched,
# wide stuff = pads, botanica, grains, nature, fx. Checked on the master by correlation (> 0.2 = mono-safe).
# measured (master L/R corr, side vs mid): drops 0.87 / -11.5 dB (mono low end rules), Breakdown 2 0.50 / -4.8 dB
WIDTH = {"MUSIC": 1.55, "BOTANICA": 1.7, "GRAINS": 1.8, "NATURE": 1.7, "FX": 1.8, "PERC FX": 1.6, "PERC": 1.35,
         "DRUMS": 1.15, "VOCALS": 1.15}
for g, w in WIDTH.items():
    s.plugin_params(g, device(g, "Tool"), set={"Stereo Width": w})

for rnd in (1, 2, 3):                                                     # rounds: buses/sidechain aren't linear
    m = measure(G)
    for g in G:
        if g in m and abs(TGT[g] - m[g]) > 0.5:
            set_level(g, max(-24, min(18, level(g) + TGT[g] - m[g])))
    print(f"mix round {rnd}:", {g: (m.get(g), round(level(g), 1)) for g in G}, flush=True)
print(s.projects("save"))   # mastering: master.py
