"""Vocal FX chain (run after vocals.py). The DROPS are instrumental: the full lead would steal the drop, so it only
appears there as ear candy baked from itself (bake loop, same spot = same chord = in key):
- pitch playing: one voiced word an octave up (varispeed x2, played twice), answered an octave down in the Final Drop
- glitch: the loudest 2 voiced beats of the phrase's last chord window, stutter-chopped
then the lead's drop clips are removed. Breakdowns/builds keep the full lead with its chain after the Compressor:
Delay-2 (1/16 slap rising through builds) -> Delay+ (dotted-1/8 ping-pong throws) -> Reverb (wash on last words)."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "scripts"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from song import *
from song import _wav_io, _wav_write
import numpy as np

END = 480
BAKE = os.path.join(os.path.dirname(s.projects("save")["saved"]), "samples", "bake")
F = lambda n: os.path.join(BAKE, n + ".wav")
LV = "Lead Vox"
CALM = [(p, p + 32) for a, b in ((64, 128), (128, 160), (288, 352), (352, 384)) for p in range(a, b, 32)]
BUILDS = [(128, 160), (352, 384)]

# ---- the drops' lead clips (vocals.py files) are needed only to bake from ----
DROPS = [(160, 224), (224, 256), (384, 448)]
for a, b in DROPS:
    clear(LV, a, b)
    audio_clip(LV, [(F(f"lead_{a}"), 0, b - a)], a, b - a, name="Lead Vox", keep=True)

# ---- chain order (idempotent): after the Compressor exactly WANT ----
D = f"{T(LV)}.@mTarget.@v33.:device_chain.:devices"
devs = lambda: E(*[f"{D}[{i}].:device_name" for i in range(E(D + ".size()")[0])])
WANT = ["Delay-2", "Delay+", "Reverb"]
c = devs().index("Compressor")
if devs()[c + 1:] != WANT:
    while len(devs()) > c + 1:
        s.delete_device(LV, len(devs()) - 1)
    for d in WANT:
        s.insert_plugin(LV, d)
D2, DP, RV = (c + 1 + i for i in range(3))
s.plugin_params(LV, D2, set={"MIX": 0.0, "LBEATTIME": 1, "RBEATTIME": 2})                 # 1/16 L, 1/8 R slap
s.plugin_params(LV, DP, set={"MIX": 0.0, "STEPS": 3, "FEEDBACK": 0.45, "WIDTH": 1.0})     # 3 x 1/16 = dotted 1/8
s.plugin_params(LV, RV, set={"MIX": 0.0})
for i, prm in ((D2, "MIX"), (DP, "MIX"), (RV, "MIX")):                                    # dry while baking
    s.automation(LV, i, prm, [], clear=True)


def loudest(a, b, size):                           # start of the loudest voiced `size`-beat window in a..b (beat grid)
    raw = F(f"_scan_{a}")
    s.render([LV], a, b, raw, prefader=True)
    x, sr = read_wav(raw)[:2]; m = x.mean(1); spb = int(0.4 * sr)
    e_ = {t: float(np.sqrt((m[int((t - a) * spb):int((t - a + size) * spb)] ** 2).mean())) for t in range(a, b - size + 1)}
    return max(e_, key=e_.get)


_win = {}


def cut(a, b, name):
    """Lead audio a..b (inside one chord window), cut from a bake of the WHOLE chord window: Auto-Tune needs time to
    lock, a 1-2 beat render comes out uncorrected (measured: -47/-37 cent starts)."""
    w = int(a // 8) * 8
    assert b <= w + 8, "cut must stay inside one chord window"
    if w not in _win:
        _win[w] = _wav_io(bake(LV, w, w + 8, F(f"_lead_win_{w}")))
    x, sr = _win[w]; spb = 0.4 * sr
    return _wav_write(F(name), x[int((a - w) * spb):int((b - w) * spb)], sr)


# ---- ear candy in the drops, baked from the lead at the same spot ----
if "Vox FX" not in names():
    new_track("Audio", "Vox FX")
    s.insert_plugin("Vox FX", "Delay+")                     # the candy's own echo tail
clear("Vox FX")
STUT = [0, 1, 2, 3, 0, 1, 2, 3, 4, 5, 4, 5, 6, 6, 6, 6]   # 1/8-beat slices: repeat -> roll -> hold
GL = []
for a, b in DROPS:
    for p in range(a, b, 32):
        q = p + 32
        g = loudest(q - 7, q - 1, 2)                       # glitch: last chord window, 1 beat clear of its edges
        #   (a note held over a chord change keeps the old chord's pitch: Auto-Tune retargets on new notes only)
        raw = cut(g, g + 2, f"glitch_{q}_raw")
        audio_clip("Vox FX", [(warp(raw, F(f"glitch_{q}"), chop=(0.125, STUT)), 0, 2)], g, 2, name="glitch", keep=True)
        GL.append(g)
        w = loudest(q - 23, q - 20, 1)                     # pitch word: chord window q-24..q-16 (an A-major chord;
        #   q-16 is always the borrowed Fmaj7#11, where the F#m acapella clashes most), clear of edges
        raw = cut(w, w + 1, f"word_{q}_raw")
        up = warp(raw, F(f"word_{q}_up"), speed=2.0)       # octave up, half a beat: played twice
        audio_clip("Vox FX", [(up, 0, 0.5), (up, 0.5, 0.5)], w, 1, name="up", keep=True)
        if a == 384:                                       # answered an octave down (first half beat of the word)
            dn = warp(raw, F(f"word_{q}_dn"), speed=0.5, fade_out=0.25)
            audio_clip("Vox FX", [(dn, 0, 1)], w + 4, 1, name="down", keep=True)
for a, b in DROPS:                                         # the drop is instrumental
    clear(LV, a, b)

# ---- automation (breakdowns / builds only: the lead isn't in the drops any more) ----
step = lambda spans, on, off: [[0, off]] + [x for a, b in spans for x in ([a, on], [b, off])] + [[END, off]]
print("ping-pong", s.automation(LV, DP, "MIX", step([(q - 12, q - 10) for p, q in CALM], 0.5, 0.0), step=True, clear=True)["points"])
print("slap", s.automation(LV, D2, "MIX", [[0, 0.0]] + [x for a, b in BUILDS for x in ([a, 0.0, 0.5], [b - 0.5, 0.6], [b, 0.0])]
                           + [[END, 0.0]], clear=True)["points"])
WASH = [(g, g + 2) for p, q in CALM for g in [loudest(q - 8, q, 2)]]     # the last voiced word, not the breath
print("wash", s.automation(LV, RV, "MIX", step(WASH, 0.55, 0.0), step=True, clear=True)["points"])

# ---- group + level: the stutter as loud as the lead it replaces ----
G = f"{T('VOCALS')}.@mTarget.@v33.:main_tracks"
if "Vox FX" not in E(*[f"{G}[{i}].:title" for i in range(E(G + ".size()")[0])]):
    s.group(["Vox FX"], into="VOCALS")
SP = F("_level")                                   # ear candy at -17 LUFS (under MUSIC -14: the drop stays the drop)
for _ in range(2):
    v = s.render(["Vox FX"], GL[0], GL[0] + 2, SP)["rendered"][0]["integrated_lufs"]
    fd = float(str(s.mix("Vox FX")["volume"]).split()[0])
    if v > -60 and abs(v + 17) > 0.5:
        s.mix("Vox FX", volume_db=round(max(-30, min(6, fd - 17 - v)), 1))
print("Vox FX", v, "->", s.mix("Vox FX")["volume"])
print(s.projects("save"))
