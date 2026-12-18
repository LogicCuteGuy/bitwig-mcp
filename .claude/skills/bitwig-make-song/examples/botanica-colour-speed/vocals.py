"""Vocals: a lead acapella, autotuned per chord (MAutoPitch note switches automated on every chord change), a vocoder
harmony (stock Vocoder: Modulator = Audio Receiver <- Lead Vox, Carrier = Polysynth playing chord tones; Prismizer /
Bon Iver-style stacked voice, in key by construction) and FFT morphs baked from the tuned lead (voice -> water,
voice -> pad). Re-runnable. Run after song_build.py / elements.py; then finish.py re-mixes."""
import sys, os
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "scripts"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from song import *
from song import _wav_io, _wav_write
from harmony import PROG, SCALE, VOC, ROOT, chord_at, check

S = {"Breakdown 1": (64, 128), "Breakdown 2": (288, 352), "Build 2": (352, 384), "Final Drop": (384, 448), "Outro": (448, 480)}
END = 480
BAKE = os.path.join(os.path.dirname(s.projects("save")["saved"]), "samples", "bake")
os.makedirs(BAKE, exist_ok=True)
F = lambda n: os.path.join(BAKE, n + ".wav")
SPB = 0.4                                                  # seconds per beat at 150 BPM
RETUNE = 0.9                                               # Auto-Tune Retune Speed, normalized & inverted: 0.9 = 4 ms, 0 = 400 ms

# ---------------- lead: Euphoria acapella (150 BPM, F#m = A major's relative minor) ----------------
SRC = sample("Cymatics - Euphoria Acapella Dry - Leave This Place - 150 BPM F# Min")
x, sr = _wav_io(SRC)


def f0(seg):                                               # YIN-lite (an FFT peak reads harmonics as the note)
    seg = seg - seg.mean(); W = len(seg) // 2; lo, hi = int(sr / 1000), int(sr / 80)
    d = np.array([np.sum((seg[:W] - seg[t:t + W]) ** 2) for t in range(hi)])
    c = np.r_[1, d[1:] * np.arange(1, hi) / np.maximum(np.cumsum(d[1:]), 1e-12)]
    return next((sr / t for t in range(lo, hi - 1) if c[t] < 0.15 and c[t] <= c[t + 1]), None)


def notes_of(y, step=0.5):                                 # [(beat, midi)] of voiced half-beats
    m = y.mean(1); out = []
    for i in range(int(len(m) / sr / SPB / step)):
        seg = m[int(i * step * SPB * sr):][:2048]
        p = f0(seg) if len(seg) == 2048 and np.sqrt((seg ** 2).mean()) > 0.01 else None
        if p:
            out.append((i * step, 12 * np.log2(p / 440) + 69))
    return out


SRC_NOTES = notes_of(x)
# (song beat, length, acapella beat): the whole acapella, different lines per section (verse in the breakdowns,
# pre-hook in the builds, hook in the drops); Auto-Tune (MIDI targets below) keeps every line on the chords.
LEAD = [(64, 64, 0), (128, 32, 96), (160, 64, 64), (224, 32, 64), (288, 64, 0), (352, 32, 96), (384, 64, 64)]
clear("Lead Vox") if "Lead Vox" in names() else new_track("Audio", "Lead Vox")
for P, L, s0 in LEAD:
    f = _wav_write(F(f"lead_{P}"), x[int(s0 * SPB * sr):int((s0 + L) * SPB * sr)], sr)
    audio_clip("Lead Vox", [(f, 0, L)], P, L, name="Lead Vox", keep=True)
    off = sum(round(k) % 12 not in SCALE[chord_at(P + t - s0)] for t, k in SRC_NOTES if s0 <= t < s0 + L)
    print(f"lead {P}-{P + L}: acapella beat {s0}, {off} raw notes off the chords (Auto-Tune fixes)", flush=True)

# autotune (single-note lead): Antares Auto-Tune Pro, MIDI "To Notes" (Target Notes via MIDI) + All Octaves.
# Its Key/Scale params ignore host writes; the target notes come as MIDI instead: a silent "Tune Keys" track holds the
# chord's scale (every octave) for each chord window, a Note Receiver at the head of Lead Vox feeds Auto-Tune.
if "Tune Keys" not in names():
    new_track("Instrument", "Tune Keys")
E('track("Tune Keys").arm().set(false)')
write_sections("Tune Keys", [(k, b, 7.95, 0.8) for b in range(0, END, 8) for k in range(36, 96)
                             if k % 12 in SCALE[chord_at(b)]], [("Song", 0, END)])
s.mix("Tune Keys", volume_db=-70)
D = f"{T('Lead Vox')}.@mTarget.@v33.:device_chain.:devices"
devs = lambda: E(*[f"{D}[{i}].:device_name" for i in range(E(D + ".size()")[0])])
while "MAutoPitch" in devs():
    s.delete_device("Lead Vox", devs().index("MAutoPitch"))
if "Auto-Tune Pro" not in devs():
    s.insert_plugin("Lead Vox", "Auto-Tune Pro", index=0)
if devs()[0] != "Note Receiver":
    s.insert_plugin("Lead Vox", "Note Receiver", index=0)
print(s.note_receiver("Lead Vox", "Tune Keys", 0))
s.plugin_params("Lead Vox", 1, set={"Target Notes via MIDI": 1.0, "MIDI Octaves": 1.0, "Retune Speed": RETUNE,
                                    "Scale": 1 / 14, "Transpose": 0.5, "Flex-Tune": 0.0, "Humanize": 0.0,
                                    "Formant Correction": 1.0, "Wet-Dry Mix": 1.0})
for dev in ("De-Esser", "Compressor"):
    if dev not in devs():
        s.insert_plugin("Lead Vox", dev)
# MAIN vocal: the dry lead is heard clearly wherever it plays (Final Drop too; the vocoder only doubles it).
# Its level = the fader, set by measurement below (no volume automation on it).
s.automation("Lead Vox", None, "volume", [], clear=True)

# ---------------- vocoder harmony: stock Vocoder, carrier = Polysynth on chord tones ----------------
HARM = [(112, 16), (320, 32), (352, 32)]                  # not in the drops: they stay instrumental
notes = [(k, b, 7.9, 0.8) for a, L in HARM for b in range(a, a + L, 8)
         for k in sorted({*VOC[chord_at(b)], ROOT[chord_at(b)] + 24})]
check({"Vox Harmony": notes})
if "Vox Harmony" not in names():
    new_track("Instrument", "Vox Harmony")
    s.insert_plugin("Vox Harmony", "Vocoder")
HD = f"{T('Vox Harmony')}.@mTarget.@v33.:device_chain.:devices"
car, mod = s._dev("Vox Harmony", "0/Carrier"), s._dev("Vox Harmony", "0/Modulator")
while E(car + ".size()")[0] and E(car + "[0].:device_name")[0] != "Polysynth":      # default carrier: noise + receiver
    s.delete_device("Vox Harmony", "0/Carrier/0")
if E(car + ".size()")[0] == 0:
    s.insert_plugin("Vox Harmony", "Polysynth", slot="0/Carrier")
if E(mod + ".size()")[0] == 0:
    s.insert_plugin("Vox Harmony", "Audio Receiver", slot="0/Modulator")
print("modulator <-", s.note_receiver("Vox Harmony", "Lead Vox", "0/Modulator/0"))
s.plugin_params("Vox Harmony", 0, set={"BANDS": 6, "MIX": 1.0, "BRIGHTNESS": 0.3})   # 6 x8 = 48 bands
if "Chorus" not in E(*[f"{HD}[{i}].:device_name" for i in range(E(HD + ".size()")[0])]):
    s.insert_plugin("Vox Harmony", "Chorus")                 # stacked-voice width
print("harmony", write_sections("Vox Harmony", notes, [("Song", 0, END)]))

# ---------------- FFT morphs (bake loop): tuned lead x the song at the SAME window -> in key ----------------
def morph(name, a, b, carrier, alpha):
    va, cb = F(f"{name}_vox"), F(f"{name}_car")
    bake("Lead Vox", a, b, va)
    bake(carrier, a, b, cb)
    return warp(fft_morph(va, cb, F(name), alpha), F(name + "_s"), fade_in=1, fade_out=4)


M = [(288, 320, "Stream", (0.25, 0.75), "morph_water"),          # the voice turns into the stream
     (352, 384, "Diva Pad", (0.0, 1.0), "morph_pad")]            # the voice dissolves into the chord (Build 2)
if "Vox Morph" not in names():
    new_track("Audio", "Vox Morph")
clear("Vox Morph")
for a, b, car, al, nm in M:
    audio_clip("Vox Morph", [(morph(nm, a, b, car, al), 0, b - a)], a, b - a, name=nm, keep=True)

# ---------------- group + sends ----------------
G = f"{T('VOCALS')}.@mTarget.@v33.:main_tracks"
inside = E(*[f"{G}[{i}].:title" for i in range(E(G + ".size()")[0])])
new = [t for t in ("Lead Vox", "Vox Harmony", "Vox Morph") if t not in inside]
if new:
    print(s.group(new, into="VOCALS")["added"])
s.mix("Lead Vox", sends={"Sky Verb": {"db": -12, "mode": "POST"}, "Echo": {"db": -20, "mode": "POST"}})
s.mix("Vox Harmony", sends={"Sky Verb": {"db": -8, "mode": "POST"}})
s.mix("Vox Morph", sends={"Sky Verb": {"db": -10, "mode": "POST"}})

# ---------------- level inside VOCALS: measured, faders set (Lead Vox's own level is its automation above) ----
TARGET = {"Lead Vox": (304, -17.0), "Vox Harmony": (336, -21.0), "Vox Morph": (360, -24.0)}   # lead on top of MUSIC (-14)
SP = F("_level")
for t, (a, tgt) in TARGET.items():
    for _ in range(2):
        v = s.render([t], a, a + 16, SP)["rendered"][0]["integrated_lufs"]
        fd = float(str(s.mix(t)["volume"]).split()[0])
        if v > -60 and abs(v - tgt) > 0.5:
            s.mix(t, volume_db=round(max(-30, min(6, fd + tgt - v)), 1))
    print("level", t, v, "->", s.mix(t)["volume"], flush=True)
print(s.projects("save"))
