"""Resample EVERY sound of the song into the stock Sampler's granular engines (botanica = sampling + granular).
Synths: render one held C3 (key 60, so the Sampler plays in tune with no root setting) after the song end.
Audio tracks: render 2 bars where they play. Drums: one hit. Each lands on '<name> Grain' with an engine by role."""
import sys, os, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "scripts"))
from song import *

SECT = [("Intro", 0, 64), ("Breakdown 1", 64, 128), ("Build 1", 128, 160), ("Drop A", 160, 224), ("Drop B", 224, 288),
        ("Breakdown 2", 288, 352), ("Build 2", 352, 384), ("Final Drop", 384, 448), ("Outro", 448, 480)]
S = {n: (a, b) for n, a, b in SECT}
PROG = ["F#m", "D", "A", "E"]
chord_at = lambda b: PROG[int(b // 8) % 4]
PAD = {"F#m": [54, 61, 66, 69, 73], "D": [50, 57, 62, 66, 69], "A": [45, 57, 61, 64, 69], "E": [52, 59, 64, 68, 71]}
ROOT = {"F#m": 42, "D": 38, "A": 45, "E": 40}
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harmony import *
SCRATCH = 496                                       # free area after the song (END = 480)

proj = s.projects("list")
OUT = os.path.join(os.path.dirname(s.projects("save")["saved"]), "samples", "resample")
os.makedirs(OUT, exist_ok=True)

TEX = {"Grain Size in Time": -0.4, "Playhead Motion": 0.08, "Gated Attack Time": -1.0, "Gated Release Time": -0.3}
FRAG = {"Sync Grains": True, "Grain Size in Beats": 4, "Fragments Grain Rate in Beats": 16}
SPEC = {"Spectral Harmonic Bend": 0.0}
# sound -> (how to resample, engine, params, role)
SYNTH = {"Diva Pad": ("TEXTURES", TEX, "pad"), "Dream Piano": ("TEXTURES", TEX, "pad"), "Flute": ("TEXTURES", TEX, "pad"),
         "Colour Chords": ("TEXTURES", TEX, "pad"), "Pluck": ("REPITCH", {}, "stutter"), "Kalimba": ("REPITCH", {}, "stutter"),
         "Sky Arp": ("REPITCH", {}, "stutter"), "Speed Bass": ("SPECTRAL", SPEC, "bass"), "Colour Bass": ("SPECTRAL", SPEC, "bass"),
         "Chops": ("REPITCH", {}, "vocal")}   # Fragments wobbled the vocal pitch ±35 cents
AUDIO = {"Vox": ("FRAGMENTS", FRAG, "vocal", S["Drop B"][0]), "Stream": ("TEXTURES", TEX, "pad", 8),
         "Birds": ("TEXTURES", TEX, "pad", 8), "Wind": ("TEXTURES", TEX, "pad", S["Build 1"][0] + 8),
         "Hats": ("REPITCH", {}, "roll", S["Drop A"][0]), "Shaker": ("REPITCH", {}, "roll", S["Drop A"][0]),
         "Top": ("REPITCH", {}, "roll", S["Drop B"][0]), "Perc": ("FRAGMENTS", FRAG, "roll", S["Drop B"][0])}
DRUM = {"Kick": "roll", "Clap": "roll", "Snare": "roll"}


def resample(src):
    f = os.path.join(OUT, src.replace(" ", "_") + ".wav")
    if os.path.isfile(f):
        return f
    if src in SYNTH or src in DRUM:
        midi_clip(src, SCRATCH, 8, [(60, 0, 4 if src in SYNTH else 0.5, 0.9)], name="resample")
        r = s.render([src], SCRATCH, SCRATCH + 8, f, prefader=True)    # pre-fader: the sound, not the mix level
        clear(src, SCRATCH, SCRATCH + 8)
    else:
        a = AUDIO[src][3]
        r = s.render([src], a, a + 8, f, prefader=True)
    normalize(r["rendered"][0]["file"])
    return r["rendered"][0]["file"]


# notes per role
def pad_notes():
    out = []
    for a, b in (S["Intro"], S["Breakdown 1"], S["Breakdown 2"], S["Outro"]):
        for bar2 in range(a, b, 8):
            out += [(k + 12, bar2, 7.9, 0.55) for k in PAD[chord_at(bar2)][1:4]]
    return out


def stutter_notes():                                # 1/16 grain stutters on chord tones, last beat of each 2 bars
    out = []
    for a, b in (S["Drop A"], S["Drop B"], S["Final Drop"]):
        for bar2 in range(a, b, 8):
            c = PAD[chord_at(bar2)]
            out += [(c[2 + i % 3] + 12, bar2 + 6 + i / 4, 0.24, 0.6 + 0.04 * i) for i in range(8)]
    return out


def bass_notes():
    out = []
    for a, b in (S["Drop B"], S["Final Drop"]):
        for bar in range(a, b, 4):
            out += [(ROOT[chord_at(bar)] + 24, bar, 1.5, 0.6), (ROOT[chord_at(bar)] + 24, bar + 2.5, 1.0, 0.5)]
    return out


def vocal_notes():
    mel = VOC
    out = []
    for a, b in (S["Breakdown 2"], S["Final Drop"]):
        for bar2 in range(a, b, 8):
            out += [(k - 12, bar2 + t, 0.9, 0.7) for t, k in zip((0, 1.5, 3), mel[chord_at(bar2)])]
    return out


def roll_notes():                                   # granular roll speeding into every drop
    out = []
    for a, b in (S["Build 1"], S["Build 2"]):
        out += [(60, b - 8 + i / 4, 0.24, 0.5 + i / 64) for i in range(32)]   # unpitched: same key, rising velocity
    return out


ROLE = {"pad": pad_notes(), "stutter": stutter_notes(), "bass": bass_notes(), "vocal": vocal_notes(), "roll": roll_notes()}
made = []
todo = [(n, m, p, r) for n, (m, p, r) in SYNTH.items()] + [(n, m, p, r) for n, (m, p, r, _) in AUDIO.items()] + \
       [(n, "FRAGMENTS", FRAG, r) for n, r in DRUM.items()]
for src, mode, params, role in todo:
    if src not in names():
        print("skip (no track)", src); continue
    f = resample(src)
    g = f"{src} Grain"
    new_track("Instrument", g)
    has = E(f'{T(g)}.@mTarget.@v33.:device_chain.:devices.size()')[0] > 0
    print(g, s.sampler(g, file=None if has else f, mode=mode, params=params)["mode"], os.path.basename(f))
    if role != "roll" and src not in ("Stream", "Birds", "Wind", "Vox"):    # pitched source: verify + fix tuning
        print("   tuned, cents:", tune_sampler(g, 69, 69 + OFFSET.get(g, 0), attack_only=role == "stutter"))
    ns = [(k - OFFSET.get(g, 0), st, d, v) for k, st, d, v in ROLE[role]]   # sample root != C3 -> shift keys
    check({g: ns})
    print("  ", write_sections(g, ns, SECT))
    made.append(g)

print(s.group(made, "GRAINS"))
print(s.mix("GRAINS", output="LowCutSide", volume_db=-6))
for g in made:
    s.mix(g, volume_db=-14 if "Bass" not in g else -18, sends={"Sky Verb": -12})
print(s.projects("save"))

# Chroma on every part whose source can't be written in key (preset chords, fixed-key loops): MIDI-routed from Chord Keys
for t, bass in (("Colour Bass", True), ("Colour Chords", False), ("Vox", False), ("Vox Grain", False)):   # notes we write need no Chroma
    D = f"{T(t)}.@mTarget.@v33.:device_chain.:devices"
    if "Chroma" not in E(*[f"{D}[{i}].:device_name" for i in range(E(D + '.size()')[0])]):
        chroma_follow(t, bass=bass)
    if t == "Colour Bass" and "autochroma" not in E(*[f"{D}[{i}].:device_name" for i in range(E(D + '.size()')[0])]):
        a = s.insert_plugin(t, "autochroma", fmt="vst3")["device_index"]
        s.plugin_params(t, a, set={"mix": 0.15, "stream 1 filter on": 1.0, "stream 1 highpass": 0.45, "stream 1 spread": 0.6})

# ---------------- movement: elements fade in/out, trade places, pan around; punchy gaps + pumps ----------------
# Volume automation overrides the fader, so every point is relative to the track's mix level (LVL).
OFF = -60.0
SPAN = {n: (a, b) for n, a, b in SECT}


def where(track):
    """(start, end) of every section the track has a clip in."""
    TLn = f"{T(track)}.:main_note_clip_lane.:arrangement_timeline.:events"
    n = E(TLn + ".size()")[0] if track in names() else 0
    starts = E(*[f"{TLn}[{i}].:time" for i in range(n)]) if n else []
    return [(a, b) for _, a, b in SECT if any(a <= st < b for st in starts)]


def breathe(track, phase=0):
    """Fade in over 4 bars at each section start, then per 16 bars swell (phase 0) or dip (phase 1); fade out the
    last 2 bars. Two tracks with opposite phase trade places."""
    lv, pts = LVL.get(track, -12), [[0, OFF]]
    for a, b in where(track):
        pts += [[a, OFF, -0.5], [a + 16, lv]]
        for x in range(a + 16, b - 8, 64):
            lo, hi = (lv - 7, lv) if (x // 64 + phase) % 2 else (lv, lv - 7)
            pts += [[x + 24, lo, 0.4], [x + 48, hi, -0.4]]
        pts += [[b - 8, lv, 0.5], [b - 0.05, OFF], [b, OFF]]
    pts = sorted({round(p[0], 3): p for p in pts}.values())
    return s.automation(track, None, "volume", pts, clear=True)


def autopan(track, rate=2.0, depth=0.6):
    pts = [[0, 0.0]]
    for a, b in where(track):
        pts += [[a + i * rate, depth * (1 if i % 2 else -1), 0.5 if i % 2 else -0.5] for i in range(int((b - a) / rate))]
    return s.automation(track, None, "pan", pts, clear=True)


def pump(track, spans, lv):                 # 1/8 volume cut bumps: down on the 8th, back on the beat
    pts = []
    for a, b in spans:
        for i in range(int((b - a) * 2)):
            t = a + i / 2
            pts += [[t, lv], [t + 0.3, lv - 9, -0.6]] if i % 2 else [[t, lv - 3]]
    return s.automation(track, None, "volume", pts, clear=True)


# ---- gain staging: measure each source pre-fader where it plays; fader = target - measured (LVL feeds the fades)
DRUMSRC = ("Kick", "Clap", "Snare", "Hats", "Shaker", "Top", "Perc")
TARGET = {"Pluck": -24, "Flute": -24, "Kalimba": -25, "Sky Arp": -27, "Colour Chords": -26, "Chops": -25, "Vox": -26,
          "Dream Piano": -26, "Diva Pad": -30, "Stream": -32, "Birds": -32, "Wind": -32, "Hats": -30, "Shaker": -31,
          "Top": -29, "Perc": -29}
TARGET.update({t: (-36 if "Bass" in t else -30 if t[:-6] in DRUMSRC else -32) for t in names() if t.endswith(" Grain")})
TARGET["Colour Bass Grain"] = -30                     # spectral double = the colour bass's body (was thin at -36)
STAGE_DIR = os.path.join(os.path.dirname(OUT), "staging")
os.makedirs(STAGE_DIR, exist_ok=True)
LVL = {}
for t, tgt in TARGET.items():
    w = where(t)
    if not w:
        continue
    a, b = w[0]
    pre = s.render([t], max(a, b - 16), b, os.path.join(STAGE_DIR, t + ".wav"), prefader=True)["rendered"][0]["integrated_lufs"]
    LVL[t] = max(-24.0, min(6.0, round(tgt - pre, 1))) if pre > -69 else 0.0
    s.mix(t, volume_db=LVL[t])
    print(f"stage {t:20s} pre {pre:6} -> fader {LVL[t]:+.1f} dB", flush=True)
s.mix("GRAINS", volume_db=0)

for x, y in (("Kalimba", "Flute"), ("Pluck", "Colour Chords"), ("Birds", "Stream"), ("Diva Pad Grain", "Dream Piano Grain"),
             ("Flute Grain", "Colour Chords Grain"), ("Stream Grain", "Birds Grain")):
    for t, ph in ((x, 0), (y, 1)):
        if t in names() and t not in ("Colour Chords",):
            print("breathe", t, breathe(t, ph)["points"])
for t, r in (("Sky Arp", 1.0), ("Kalimba", 2.0), ("Chops", 4.0), ("Kalimba Grain", 0.5), ("Hats Grain", 1.0), ("Shaker Grain", 1.5),
             ("Sky Arp Grain", 0.75), ("Pluck Grain", 1.0)):
    if t in names():
        print("autopan", t, autopan(t, r)["points"])
DROPS = [SPAN["Drop A"], SPAN["Drop B"], SPAN["Final Drop"]]
for t in ("Colour Chords", "Chops", "Vox"):
    print("pump", t, pump(t, DROPS, LVL.get(t, -12))["points"])
# punch gaps before the drops: finish.py (on a Tool per group, so group faders stay free for the mix)
print(s.projects("save"))
