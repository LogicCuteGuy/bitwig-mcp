"""Botanica elements by the bake loop: source -> FX -> bake -> stretch / reverse / fade / chop -> (bake again).
Lots of small elements: soft piano, soft pluck, kalimba, water, birds, wind.
IN KEY BY CONSTRUCTION: tonal material is baked one chord window (8 beats) at a time and placed only on the same
chord; speed changes are octaves only (x2 / x0.5). Atonal nature material can go anywhere."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "scripts"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from song import *
from harmony import PROG, SCALE, chord_at

SECT = [("Intro", 0, 64), ("Breakdown 1", 64, 128), ("Build 1", 128, 160), ("Drop A", 160, 224), ("Drop B", 224, 288),
        ("Breakdown 2", 288, 352), ("Build 2", 352, 384), ("Final Drop", 384, 448), ("Outro", 448, 480)]
S = {n: (a, b) for n, a, b in SECT}
BAKE = os.path.join(os.path.dirname(s.projects("save")["saved"]), "samples", "bake")
os.makedirs(BAKE, exist_ok=True)
SCRATCH = 512                                              # free area for audio-source bakes (song ends at 480)
F = lambda n: os.path.join(BAKE, n + ".wav")


def chord_windows(spans, every=1, offset=0):
    """Start beats of the 8-beat chord windows inside spans (every n-th one)."""
    return [w for a, b in spans for w in range(a, b, 8)][offset::every]


def per_chord(src_track, start, name, fx, ac=None, **shape):
    """Bake src_track over the 4 chord windows starting at `start` (must be a cycle start), shape each, return
    {chord: file}. Each file holds exactly one chord, so it can only be placed on that chord."""
    assert chord_at(start) == PROG[0], "start must be the first chord of a cycle"
    out = {}
    for i in range(4):
        w = start + 8 * i; c = chord_at(w)
        raw = F(f"{name}_{i}_raw")
        if not os.path.isfile(raw):
            bake(src_track, w, w + 8, raw, fx=fx, ac=(ac, SCALE[c]) if ac else None)   # autochroma locked to the chord
        out[c] = warp(raw, F(f"{name}_{i}"), tune=True, **shape)
    return out


def place_tonal(track, files, windows, at=0.0, length=8.0, slots=None):
    """One clip per window; the file is the one baked on that window's chord (refuses anything else).
    slots=[(window, at, length), ...] for irregular placement (call & response)."""
    clear(track)
    for w, at, length in slots or [(w, at, length) for w in windows]:
        c = chord_at(w)
        assert chord_at(w + at) == c and chord_at(w + at + length - 0.01) == c, f"{track}: would cross a chord change"
        audio_clip(track, [(files[c], 0, length)], w + at, length, name=f"{track} {c}", keep=True)


def place_free(track, file, starts, length):
    clear(track)
    for st in starts:
        audio_clip(track, [(file, 0, length)], st, length, name=track, keep=True)


new_track("Audio", "Bake")                                 # scratch track for audio-file sources
made = []

# 1 Piano Bloom: soft piano + big reverb, reversed -> swells that breathe into each chord
bloom = per_chord("Dream Piano", 64, "piano_bloom", ["Reverb"], reverse=True, fade_in=5, fade_out=0.25)
new_track("Audio", "Piano Bloom"); made.append("Piano Bloom")
place_tonal("Piano Bloom", bloom, chord_windows([S["Intro"], S["Breakdown 1"], S["Breakdown 2"], S["Outro"]], 2, 1))

# 2 Piano Dust: same bake, octave up (x2 = 4 beats), chopped into a sparkle rhythm
dust = {c: warp(F(f"piano_bloom_{i}_raw"), F(f"piano_dust_{i}"), speed=2.0, tune=True,
                chop=(0.25, [0, -1, 2, 1, -1, 4, -1, 3, 0, -1, -1, 6, 5, -1, 7, -1]), fade_out=0.5)
        for i, c in enumerate(PROG)}
new_track("Audio", "Piano Dust"); made.append("Piano Dust")

# 3 Pluck Rain: soft pluck through Delay+, chopped 1/16 with rests, into the gaps at each chord's end
rain = per_chord("Pluck", 160, "pluck_rain", ["Delay+"], chop=(0.25, [0, 2, -1, 1, 3, -1, 5, 4]), fade_out=0.5)
new_track("Audio", "Pluck Rain"); made.append("Pluck Rain")

# Call & response: Piano Dust (left) and Pluck Rain (right) answer each other inside every chord window and swap
# roles each window - call on beats 0-4, answer after it. Each phrase is its own chord's bake, so it stays in key.
CR = chord_windows([(96, 128), S["Drop A"], S["Drop B"], S["Breakdown 2"], S["Final Drop"]])
dust_slots, rain_slots = [], []
for i, w in enumerate(CR):
    if i % 2 == 0:
        dust_slots.append((w, 0, 4)); rain_slots.append((w, 5, 2))       # piano asks, pluck answers
    else:
        rain_slots.append((w, 0, 2)); dust_slots.append((w, 4, 4))       # pluck asks, piano answers
place_tonal("Piano Dust", dust, None, slots=dust_slots)
place_tonal("Pluck Rain", rain, None, slots=rain_slots)

# 4 Kalimba Low: 4 beats of kalimba + reverb at half speed (octave down, 8 beats) = soft wooden pad
klow = {}
for i in range(4):
    w = 64 + 8 * i; c = chord_at(w); raw = F(f"kal_low_{i}_raw")
    if not os.path.isfile(raw):
        bake("Kalimba", w, w + 4, raw, fx=["Reverb"])
    klow[c] = warp(raw, F(f"kal_low_{i}"), speed=0.5, tune=True, fade_in=1, fade_out=2)
new_track("Audio", "Kalimba Low"); made.append("Kalimba Low")
place_tonal("Kalimba Low", klow, chord_windows([S["Intro"], S["Breakdown 2"], S["Outro"]]))

# 5 Water Drops: stream through a filter, chopped into tiny drops with rests (atonal: free placement)
raw = F("water_raw")
if not os.path.isfile(raw):
    bake("Bake", SCRATCH, SCRATCH + 4, raw, fx=["Filter"], source=sample("Cymatics - LIFE - Waterfall Stream 2"))
drops = warp(raw, F("water_drops"), chop=(0.125, [0, -1, -1, 3, -1, 5, -1, -1, 8, -1, 10, -1, -1, -1, 14, -1] * 2))
new_track("Audio", "Water Drops"); made.append("Water Drops")
place_free("Water Drops", drops, [x for a, b in (S["Intro"], S["Breakdown 1"], S["Breakdown 2"], S["Outro"]) for x in range(a, b, 4)], 4)

# 6 Bird Chops: birdsong + reverb, chopped and half reversed (atonal)
raw = F("birds_raw")
if not os.path.isfile(raw):
    bake("Bake", SCRATCH, SCRATCH + 8, raw, fx=["Reverb"], source=sample("BIRDSong_Blackbird Close Clean Chirping End 01"))
fwd = warp(raw, F("birds_fwd"), chop=(0.5, [0, 1, -1, 3, 4, -1, 6, -1]))
bwd = warp(raw, F("birds_bwd"), reverse=True, chop=(0.5, [1, -1, 2, 3, -1, -1, 6, 7]), fade_in=0.5)
new_track("Audio", "Bird Chops"); made.append("Bird Chops")
clear("Bird Chops")
for i, st in enumerate(x for a, b in (S["Intro"], (64, 96), S["Outro"]) for x in range(a, b, 8)):
    audio_clip("Bird Chops", [(bwd if i % 2 else fwd, 0, 4)], st + 2, 4, name="Bird Chops", keep=True)

# 7 Wind Swell: wind reversed + long fade-in, 8 beats into every drop (pass 2: bake the swell again through reverb)
raw = F("wind_raw")
if not os.path.isfile(raw):
    bake("Bake", SCRATCH, SCRATCH + 8, raw, source=sample("Birds-Wind-Echo"))
sw1 = warp(raw, F("wind_swell_1"), reverse=True, fade_in=6)
raw2 = F("wind_swell_2_raw")
if not os.path.isfile(raw2):
    bake("Bake", SCRATCH, SCRATCH + 8, raw2, fx=["Reverb"], source=sw1)
sw2 = warp(raw2, F("wind_swell_2"), fade_in=4, fade_out=0.1)
new_track("Audio", "Wind Swell"); made.append("Wind Swell")
place_free("Wind Swell", sw2, [S["Drop A"][0] - 8, S["Drop B"][0] - 8, S["Final Drop"][0] - 8, S["Breakdown 2"][0] - 8], 8)

# 8-10 autochroma as a SAMPLING tool (imagiro presets, scale = the chord's scale -> grains in key), baked, then removed
clouds = per_chord("Diva Pad", 64, "pad_clouds", [], ac="in a dream", fade_in=2, fade_out=2)
new_track("Audio", "Pad Clouds"); made.append("Pad Clouds")
place_tonal("Pad Clouds", clouds, chord_windows([S["Breakdown 1"], S["Breakdown 2"], S["Outro"]], 2, 1))

glit = per_chord("Flute", 224, "flute_glitter", [], ac="glittering", chop=(0.5, [0, -1, 2, -1, 4, 5, -1, 7, 8, -1, 10, -1, 12, 13, -1, 15]))
new_track("Audio", "Flute Glitter"); made.append("Flute Glitter")
place_tonal("Flute Glitter", glit, chord_windows([S["Drop B"], S["Final Drop"]], 2, 1))

COMMON = set.intersection(*[set(SCALE[c]) for c in PROG])     # notes in every chord's scale: fits anywhere
raw = F("stream_shimmer_raw")
if not os.path.isfile(raw):
    bake("Bake", SCRATCH, SCRATCH + 8, raw, source=sample("Cymatics - LIFE - Waterfall Stream 2"), ac=("watching waterfalls", COMMON))
shim = warp(raw, F("stream_shimmer"), fade_in=2, fade_out=2)
new_track("Audio", "Stream Shimmer"); made.append("Stream Shimmer")
place_free("Stream Shimmer", shim, [x for a, b in (S["Intro"], S["Breakdown 2"]) for x in range(a + 8, b, 16)], 8)

# ---------------- percussion, cymbals, transitions, short FX (atonal samples only: no off-key risk) ----------------
BPM = 150
beats = lambda f, cap=64: max(0.25, min(cap, round(s.analyze_audio(f)["duration_s"] * BPM / 60 * 4) / 4))
SECTS = SECT
DROPS = [(a, b) for n, a, b in SECTS if "Drop" in n]

ONE = os.path.join(os.path.dirname(BAKE), "oneshots"); os.makedirs(ONE, exist_ok=True)

def loud(name):
    """Library one-shot -> normalized copy in <project>/samples/oneshots (Nektar cymbals sit at -43..-55 LUFS)."""
    import shutil
    src = sample(name); dst = os.path.join(ONE, os.path.basename(src))
    if not os.path.isfile(dst):
        shutil.copy(src, dst); normalize(dst)
    return dst

def oneshots(track, hits, spans, clip=8):
    """hits = [(file, time_in_clip, length)] for one `clip`-beat pattern; repeated across spans, one clip per span."""
    new_track("Audio", track); clear(track)
    for a, b in spans:
        audio_clip(track, [(f, x - a + t, l) for x in range(a, b, clip) for f, t, l in hits if x + t < b], a, b - a,
                   name=track, keep=True)

def events(track, ev, name=None):
    """ev = [(file, start_beat, length)] anywhere in the song: one clip per section that has events."""
    new_track("Audio", track); clear(track)
    for n, a, b in SECTS:
        mine = [(f, t - a, l) for f, t, l in ev if a <= t < b]
        if mine:
            audio_clip(track, mine, a, b - a, name=name or track, keep=True)

BONGO, CONGA, WOOD, TAMB = (loud(n) for n in ("Bongo Hi 01", "Conga Flam 01", "Woodblock Big 01", "Tambourine 1 01"))
full = [(BONGO, t, 0.5) for t in (0.75, 1.75, 2.5, 3.75, 4.75, 5.25, 6.75, 7.5)] + [(CONGA, t, 0.75) for t in (1.5, 3.0, 5.5, 7.0)] \
     + [(WOOD, t, 0.5) for t in (2.75, 6.25)] + [(TAMB, t + 0.5, 0.5) for t in range(8)]
light = [(BONGO, t, 0.5) for t in (0.75, 2.5, 4.75, 6.75)] + [(WOOD, 6.25, 0.5)]
# 32-beat pattern: 3 bars-pairs of groove + a fill bar-pair (bongo 16th roll + conga accents, silent last beat = breath
# before the crash on the next downbeat)
fill = [(f, t, l) for f, t, l in full if t < 4] + [(BONGO, 4 + i / 4, 0.25) for i in range(12)] + [(CONGA, 4, 0.5), (CONGA, 5.5, 0.5), (CONGA, 6.5, 0.5)]
full32 = [(f, t + 8 * k, l) for k in range(3) for f, t, l in full] + [(f, t + 24, l) for f, t, l in fill]
oneshots("Hand Perc", full32, DROPS + [(320, 352)], clip=32)
TL = f'{T("Hand Perc")}.:main_note_clip_lane.:arrangement_timeline.:events'
for a, b in [(96, 128)]:                                     # breakdown: sparse version
    audio_clip("Hand Perc", [(f, x - a + t, l) for x in range(a, b, 8) for f, t, l in light], a, b - a, name="Hand Perc", keep=True)
made.append("Hand Perc")

PL3, PL57 = sample("-LP_Cinematic_Percussion_Loop_03_150"), sample("KSHMR Percussion Loop 57 - 150BPM")
new_track("Audio", "Perc Loop 2"); clear("Perc Loop 2")
for f, (a, b) in ((PL3, S["Drop A"]), (PL57, S["Drop B"]), (PL3, S["Final Drop"])):
    L = beats(f, 32)
    audio_clip("Perc Loop 2", [(f, x - a, min(L, b - x)) for x in range(a, b, int(L))], a, b - a, name="Perc Loop 2", keep=True)
made.append("Perc Loop 2")

# electronic cymbals (~22 dB crest); acoustic Nektar ones were a 40 dB spike + near-silent body, inaudible in the mix
CRASH, BRUSH, RIDE = loud("Cymatics - Future Bass Crash 1"), loud("KSHMR Crash 15 - Long and Verby"), loud("Cymatics - Future Bass Ride 2")
REV = loud("Cymatics - Reverse FX - Cymbal 2"); rl = beats(REV, 8)
cym = [(CRASH, x, beats(CRASH, 8)) for a, b in DROPS for x in range(a, b, 32)]
cym += [(BRUSH, a, beats(BRUSH, 8)) for n, a, b in SECTS if n.startswith(("Breakdown", "Outro"))]
cym += [(RIDE, x + 0.5, 0.5) for x in range(*S["Final Drop"])]
cym += [(REV, a - rl, rl) for n, a, b in SECTS[1:]]          # reverse cymbal swells into every section
events("Cymbals", cym); made.append("Cymbals")

NOISE, DOWN = sample("KSHMR Sweep Up Long - Simple White Noise - East"), sample("ALP_Downlifter_01")
WH = [sample(f"KSHMR Whoosh 0{i}") for i in (1, 2, 3)]
nl, dl = beats(NOISE, 16), beats(DOWN, 8)
tr = [(NOISE, a - nl, nl) for a, b in DROPS if a - nl >= 0 and (a, b) != S["Drop B"]]
tr += [(DOWN, a, dl) for n, a, b in SECTS if n.startswith("Breakdown") or n == "Outro"]
tr += [(WH[i % 3], x - 1, beats(WH[i % 3], 2)) for i, x in enumerate(x for a, b in DROPS for x in range(a + 32, b, 32))]
events("Transitions", tr); made.append("Transitions")

SFX = [loud(n) for n in ("perc ♥ zap1", "Mangler777 Glitch 01", "perc ♥ zap2", "Percussion Echoblip SM BLN", "perc ♥ zap3", "Mangler777 Glitch 02")]
sfx = [(SFX[i % 6], x + 7.5, 0.5) for i, x in enumerate(x for a, b in DROPS for x in range(a, b, 8))]
sfx += [(SFX[i % 6], x + 15, 1) for i, x in enumerate(x for n, a, b in SECTS if n.startswith("Breakdown") for x in range(a, b, 16))]
events("Short FX", sfx); made.append("Short FX")

PERC_FX = ["Hand Perc", "Perc Loop 2", "Cymbals", "Transitions", "Short FX"]
if "BOTANICA" not in names():
    print(s.group([t for t in made if t not in PERC_FX], "BOTANICA")["group"], s.mix("BOTANICA", output="LowCutSide")["output"])
if "PERC FX" not in names():                                   # percussion + cymbals + transitions: their own group
    print(s.group(PERC_FX, "PERC FX")["group"], s.mix("PERC FX", output="Lowcut")["output"])

# gain stage: each element measured pre-fader where it plays -> fader = target - measured
LVL = {}
TARGET = {"Hand Perc": -31, "Perc Loop 2": -31, "Cymbals": -30, "Transitions": -28, "Short FX": -31, "Pad Clouds": -31, "Flute Glitter": -31, "Stream Shimmer": -33, "Piano Bloom": -30, "Piano Dust": -31, "Pluck Rain": -30, "Kalimba Low": -31, "Water Drops": -33,
          "Bird Chops": -33, "Wind Swell": -30}
for t, tgt in TARGET.items():
    TL = f"{T(t)}.:main_note_clip_lane.:arrangement_timeline.:events"
    st = 128 if t in PERC_FX else E(f"{TL}[0].:time")[0]       # sparse hits: build + drop A, 64 beats
    pre = s.render([t], st, st + (64 if t in PERC_FX else 16), F(f"_stage_{t}"), prefader=True)["rendered"][0]["integrated_lufs"]
    lv = max(-24.0, min(6.0, round(tgt - pre, 1))) if pre > -69 else 0.0
    s.mix(t, volume_db=lv, sends={"Sky Verb": -14}); LVL[t] = lv
    print(f"stage {t:12s} pre {pre:6} -> {lv:+.1f} dB", flush=True)

# ---------------- movement: floating arrangement ----------------
# Elements enter one by one (ORDER = entry order inside every section), fade up over 2 bars, pairs trade places
# (one swells while its partner dips, 16-beat cycles), and fade out before a section they don't play in.
# Slow auto-pan at a different rate per element so the stereo picture keeps drifting.
OFF = -60.0
ORDER = ["Water Drops", "Bird Chops", "Stream Shimmer", "Kalimba Low", "Pad Clouds", "Piano Bloom", "Piano Dust", "Pluck Rain",
         "Flute Glitter", "Wind Swell"]
PHASE = {"Stream Shimmer": 1, "Pad Clouds": 0, "Flute Glitter": 1, "Water Drops": 0, "Bird Chops": 1, "Kalimba Low": 0, "Piano Bloom": 1, "Piano Dust": 0, "Pluck Rain": 0}
DIP = {"Piano Dust": 0, "Pluck Rain": 0}                         # call & response pair: keep both up, no trading
# Auto-pan = Bitwig's LFO MOD preset "Simple Auto-Panner" (LFO1 -> track pan). Rate ids: 8=4 bars, 0=2 bars, 1=1 bar,
# 2=1/2. Call & response pair gets fixed sides instead.
AUTOPAN = {"Stream Shimmer": (0, 0.6), "Pad Clouds": (8, 0.35), "Flute Glitter": (2, 0.5), "Water Drops": (1, 0.7), "Bird Chops": (0, 0.8), "Kalimba Low": (8, 0.3), "Piano Bloom": (8, 0.4)}
SIDE = {"Piano Dust": -0.45, "Pluck Rain": 0.45}


def spans(track):
    """Sections (a, b) where the track has a clip."""
    TL = f"{T(track)}.:main_note_clip_lane.:arrangement_timeline.:events"
    n = E(TL + ".size()")[0]
    st = E(*[f"{TL}[{i}].:time" for i in range(n)]) if n else []
    st = st if isinstance(st, list) else [st]
    return [(a, b) for _, a, b in SECT if any(a <= x < b for x in st)]


def float_volume(track):
    lv, ph, sp = LVL[track], PHASE.get(track), spans(track)
    if ph is None:                                            # one-shot swell (Wind Swell): its fades are baked in
        return
    k = ORDER.index(track); pts = [[0, OFF]]
    starts, ends = {a for a, _ in sp}, {b for _, b in sp}
    for a, b in sp:
        enter = a if a in ends else a + min(4 * k, (b - a) // 4)   # staggered entry, unless it carries on from before
        if a not in ends:
            pts += [[enter, OFF, -0.5], [enter + 8, lv]]
        for x in range(enter + 8, b - 16, 16):                # trade places with the opposite-phase partner
            d = DIP.get(track, 6); lo, hi = (lv - d, lv) if (x // 16 + ph) % 2 else (lv, lv - d)
            pts += [[x + 8, lo, 0.4], [x + 16, hi, -0.4]]
        if b not in starts:                                   # next section without it: fade out over 4 beats
            pts += [[b - 4, lv, 0.5], [b - 0.05, OFF], [b, OFF]]
    pts = sorted({round(p[0], 3): p for p in pts}.values())
    s.automation(track, None, "volume", pts, clear=True)


def autopan(track, rate_id, depth):
    """Stock modulation, not automation: LFO MOD 'Simple Auto-Panner' on the track, LFO1 rate/depth set."""
    D = f"{T(track)}.@mTarget.@v33.:device_chain.:devices"
    n = E(D + ".size()")[0]; devs = E(*[f"{D}[{i}].:device_name" for i in range(n)]) if n else []
    devs = devs if isinstance(devs, list) else [devs]
    if "LFO MOD" not in devs:
        s.load_preset(track, "Simple Auto-Panner", False); devs.append("LFO MOD")
    s.plugin_params(track, devs.index("LFO MOD"), set={"LFO1 Temposync": rate_id, "LFO1 Depth": depth})


for t in ORDER:
    float_volume(t)
    s.automation(t, None, "pan", [[0, SIDE.get(t, 0.0)]], clear=True)   # base pan (old pan automation replaced)
    if t in AUTOPAN:
        autopan(t, *AUTOPAN[t])
    print("movement", t, spans(t), flush=True)

# ---------------- sound filter: low-pass fall-off out of every drop, opening into the next section ----------------
# (the build-up high-pass on LowCutSide stays as it is)
OPEN, SHUT = 18000.0, 350.0                                     # Hz (automation takes display units)
MD = s._model("MUSIC") + ".:device_chain.:devices"           # group -> its master track's chain
if E(MD + ".size()")[0] == 0:
    s.insert_plugin("MUSIC", "Filter")
s.plugin_params("MUSIC", 0, set={"Filter Mode": 8, "Resonance": 0.3})      # 8 = Low-pass (4-pole)
lp = [[0, OPEN]]
for i, (n, a, b) in enumerate(SECTS[:-1]):
    nxt = SECTS[i + 1][0]
    if "Drop" in n and not nxt.startswith(("Drop", "Final")):  # drop ends into a breakdown/outro: fall-off
        lp += [[b - 8, OPEN, 0.6], [b - 0.05, SHUT], [b, SHUT, -0.5], [b + 16, OPEN]]
print(s.automation("MUSIC", 0, "CUTOFF", lp + [[SECTS[-1][2], OPEN]], clear=True))
print(s.projects("save"))
