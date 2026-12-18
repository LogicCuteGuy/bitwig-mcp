"""MASTERING only (run after finish.py = the mix): Ozone 12 alone on the master, fader 0 dB. Width, balance and
per-instrument decisions belong to the mix, never here."""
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


# ---------------- master: Ozone 12 only, master fader 0 dB (user rules). iZotope's genre preset -> plugin state
# (plugins.ozone_vstpreset, no GUI); Maximizer Gain iterated by render to the loudness, Margin = ceiling, intersample on.
# Ozone's One-Click AI is GUI-only; this replaces it unseen (genre preset + render loop) - never ask the user to click.
import plugins
OUT = os.path.join(os.path.dirname(s.projects("save")["saved"]), "mix"); os.makedirs(OUT, exist_ok=True)
LOUD, CEIL = -6.0, -1.0                       # user: this song lives at -8..-2 LUFS; drops at -6, true peak -1 dBTP
PRESET = os.path.join(os.environ.get("ProgramFiles", r"C:\Program Files"), "iZotope", "Ozone 12", "Presets",
                      "Global Presets", "Genre-Specific Mastering", "EDM.xml")
MD = "master.@mTarget.@v33.:device_chain.:devices"
s.mix("master", volume_db=0.0)
if E(MD + ".size()")[0] == 0 or E(f"{MD}[0].:device_name")[0] != "Ozone 12":
    s.insert_plugin("master", "Ozone 12", index=0, fmt="vst3")
TPL = s.plugin_state("master", 0)["file"].replace(".json", "_template.vstpreset")   # real state = template
gain = 8.0
for rnd in range(1, 7):                       # bitwig_plugin_state swaps Ozone in place: no window, nothing shown
    v = plugins.ozone_vstpreset(TPL, PRESET, os.path.join(OUT, "ozone_master.vstpreset"),
                                {("Maximizer", "Gain"): gain, ("Maximizer", "Margin"): CEIL,
                                 ("Maximizer", "Prevent Intersample Clipping"): 1})["file"]
    js = os.path.join(OUT, "ozone_master.json")
    open(js, "w", encoding="utf-8").write(plugins.decode_state(v)[1])
    s.plugin_state("master", 0, js)
    r = [s.render(["master"], a, a + 16, os.path.join(OUT, f"master_{a}.wav"))["rendered"][0] for a in (176, 400)]
    lufs = max(x["integrated_lufs"] for x in r); tp = max(x.get("true_peak_dbtp", x.get("true_peak", 0)) for x in r)
    print(f"master round {rnd}: {lufs} LUFS, TP {tp} dBTP, Ozone Maximizer gain {gain:+.1f} dB", flush=True)
    if abs(lufs - LOUD) <= 0.4:
        break
    gain = round(max(0.0, min(20.0, gain + (LOUD - lufs) * 1.3)), 1)     # a limiter gives < 1 dB per dB of gain
bd = s.render(["master"], 304, 320, os.path.join(OUT, "master_bd2.wav"))["rendered"][0]["integrated_lufs"]
print("breakdown 2 master:", bd, "LUFS (should sit ~5-8 dB under the drops)", "| master fader", s.mix("master")["volume"])
print(s.projects("save"))
import json                                   # Ozone's saved Maximizer once came back as Gain 2.7 / Margin 0 (cause unknown): re-read
m = json.load(open(s.plugin_state("master", 0)["file"], encoding="utf-8"))["DSP State"]["Value"]["DSP Elements"]["Value"]["Maximizer"]["Value"]
print("saved Maximizer:", m["Gain"]["Value"], m["Margin"]["Value"])
assert abs(m["Margin"]["Value"] - CEIL) < 0.01, "Ozone's saved state lost the ceiling - re-apply and save again"
