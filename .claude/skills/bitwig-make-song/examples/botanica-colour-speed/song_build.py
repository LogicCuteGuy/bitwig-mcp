"""Botanica x Colour Bass x Speed House - 150 BPM, A major, 120 bars. "Float up into the sky over a forest with streams."
Tests every device format: stock (Sampler, Poly/FX Grid, Reverb, Delay+, EQ+), CLAP (Diva), VST3 (Serum 2), VST2 (Sylenth1).
Re-runnable: clears and rewrites its parts. Run in an empty LogicTemplate project."""
import sys, os, json, time, random
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "scripts"))
from song import *

random.seed(150)
BPM, END = 150, 480
SECT = [("Intro", 0, 64), ("Breakdown 1", 64, 128), ("Build 1", 128, 160), ("Drop A", 160, 224), ("Drop B", 224, 288),
        ("Breakdown 2", 288, 352), ("Build 2", 352, 384), ("Final Drop", 384, 448), ("Outro", 448, 480)]
S = {n: (a, b) for n, a, b in SECT}

# ---------------- harmony (harmony.py: F#m9 - Dmaj9#11 - Fmaj7#11 - Eadd9, 2 bars each) ----------------
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harmony import *
RHY = [(0, 1), (1, .5), (1.5, .5), (2, 1), (3, .5), (3.5, .5), (4, 2), (6, 1), (7, 1)]

parts = {k: [] for k in ("Diva Pad", "Dream Piano", "Kalimba", "Pluck", "Flute", "Speed Bass", "Colour Bass", "Sub",
                         "Kick", "Clap", "Snare", "Chops")}
add = lambda t, *n: parts[t].extend(n)


def melody(track, a, b, oct_=0, vel=0.85, stacc=False):
    for bar2 in range(a, b, 8):
        for (t, d), k in zip(RHY, MEL[chord_at(bar2)]):
            add(track, (k + oct_, bar2 + t, min(d, 0.3) if stacc else d * 0.95, vel))


def pad(a, b, vel=0.6):
    for bar2 in range(a, b, 8):
        add("Diva Pad", *[(k, bar2, 7.8, vel) for k in PAD[chord_at(bar2)]])


def dream_piano(a, b, vel=0.55):          # botanica: broken chords, a little loose (collage feel)
    for beat in range(a, b):
        c = TRIAD[chord_at(beat)]
        k = c[(beat * 2) % 3] + (12 if beat % 4 == 3 else 0)
        add("Dream Piano", (k, beat + random.choice((0, 0.02, 0.04)), 1.5, vel + random.uniform(-.08, .05)))


# Kalimba: Bitwig's Sampler detects the sample's root, so key = pitch (measured: key 60 resample sounds C).
def kalimba(a, b, vel=0.7, step=0.5):
    for i, t in enumerate([a + x * step for x in range(int((b - a) / step))]):
        c = TRIAD[chord_at(t)] + [TRIAD[chord_at(t)][0] + 12]
        add("Kalimba", (c[i % 4], t, step * 1.6, vel - (0.15 if i % 2 else 0)))   # +12 was thin and quiet


def speed_drop(a, b):                     # speed house: 4/4, bouncy off-beat bass with 16th hops, claps on 2 & 4
    for beat in range(a, b):
        r = ROOT[chord_at(beat)]
        if (beat - a) % 32 != 31:
            add("Kick", (60, beat, 0.4, 1.0))
            add("Sub", (r, beat + 0.5, 0.4, 0.85))
            add("Speed Bass", (r + 12, beat + 0.5, 0.22, 0.95))
            if beat % 2 == 1:
                add("Speed Bass", (r + 24, beat + 0.75, 0.15, 0.8))
            if beat % 8 == 7:
                add("Speed Bass", (r + 19, beat + 0.25, 0.12, 0.7))
        if beat % 4 in (1, 3):
            add("Clap", (60, beat, 0.4, 1.0))


COLOUR = [(0, 1.0, .95), (0.75, .5, .8), (1.5, .5, .85), (2.5, .75, .9), (3.25, .5, .8), (3.5, .5, .85)]
def colour_drop(a, b):                    # colour bass: half-time; the growl plays FULL chords (root + pad voicing) = thick
    for bar in range(a, b, 4):              # (one mono root per hit sounded thin); Sub holds the low end
        c = chord_at(bar)
        add("Kick", (60, bar, 0.4, 1.0), (60, bar + 2.5, 0.4, 0.75))
        add("Snare", (60, bar + 2, 0.5, 1.0))
        add("Sub", (ROOT[c], bar, 1.8, 0.85), (ROOT[c], bar + 2.5, 1.2, 0.75))
        for t, d, v in COLOUR:
            if not (bar % 8 == 4 and t >= 3):
                add("Colour Bass", *[(k, bar + t, d * 0.9, v) for k in sorted({ROOT[c] + 12, *PAD[c]})])
        if bar % 8 == 4:                   # phrase-end dive: chromatic step-down into the next chord
            sc = [k for k in scale_notes(c, ROOT[c], ROOT[c] + 12)][::-1]       # diatonic dive, not chromatic
            add("Colour Bass", *[(sc[i], bar + 3 + i / 4, 0.22, 0.9) for i in range(4)])


def build(a, b):                           # no kick: snare roll 1/4 -> 1/8 -> 1/16 -> 1/32, pad, piano, rising chops
    for i in range(int((b - a) * 4)):
        t = a + i / 4; q = (t - a) / (b - a)
        step = 1 if q < .5 else (.5 if q < .75 else (.25 if q < .94 else .125))
        if abs(((t - a) / step) - round((t - a) / step)) < 1e-6 and t < b - .5:
            add("Snare", (60, t, 0.1, round(0.35 + 0.6 * q, 2)))
    pad(a, b, 0.5); kalimba(a, b, 0.55, 0.25)
    up = scale_notes(chord_at(b - 1), 69, 84)[:8]                          # rise through the scale
    add("Chops", *[(k - 12 - OFFSET.get("Chops", 0), b - 1 + i / 8, 0.1, 0.6 + 0.05 * i) for i, k in enumerate(up)])


def chops(a, b):                           # vocal one-shot (A) chopped into the gaps of the melody, 'pap pap' at phrase ends
    for bar2 in range(a, b, 8):
        root = CHOP[chord_at(bar2)]
        c = chord_at(bar2)
        hi = min(k for k in PAD[c] + [x + 12 for x in PAD[c]] if k > root)      # next chord tone above
        o = 12 + OFFSET.get("Chops", 0)                                       # an octave down: vocal range
        add("Chops", (root - o, bar2 + 5, 0.4, 0.8), (hi - o, bar2 + 5.5, 0.3, 0.7))
        add("Chops", *[((hi if i > 1 else root) - o, bar2 + 7 + i / 4, 0.18, 0.85) for i in range(4)])


I = S["Intro"]; pad(I[0] + 16, I[1], 0.45); dream_piano(I[0] + 32, I[1], 0.45); kalimba(I[0] + 48, I[1], 0.5, 1.0)
B1 = S["Breakdown 1"]; pad(*B1); dream_piano(*B1); kalimba(*B1); chops(B1[0] + 32, B1[1]); melody("Pluck", B1[0] + 32, B1[1], 0, 0.6, True)
build(*S["Build 1"])
A = S["Drop A"]; speed_drop(*A); melody("Pluck", *A, 0, 0.9, True); kalimba(*A, 0.5, 0.5); chops(*A)
BD = S["Drop B"]; colour_drop(*BD); melody("Flute", *BD, 0, 0.7); chops(*BD)
B2 = S["Breakdown 2"]; pad(*B2, 0.6); dream_piano(*B2, 0.5); melody("Flute", B2[0] + 16, B2[1], 0, 0.8); kalimba(B2[0] + 32, B2[1], 0.55, 0.5)
build(*S["Build 2"])
F = S["Final Drop"]
for x in range(F[0], F[1], 16):            # hybrid: 4 bars speed house, 4 bars colour bass
    speed_drop(x, x + 8); colour_drop(x + 8, x + 16)
melody("Pluck", *F, 0, 0.9, True); melody("Flute", *F, 12, 0.55); chops(*F)
O = S["Outro"]; pad(*O, 0.45); kalimba(O[0], O[0] + 16, 0.45, 1.0)


def fills():
    """Drum fills at every phrase turn in the drops. 8-bar end: Drop A (4/4) = 16th snare roll on beats 29-31 into
    its beat-31 dropout; half-time bars (Drop B, Final Drop's colour halves) = 16th-triplet roll over the last 2 beats.
    4-bar turn: a 2-hit snare flick. Velocities ramp up so the fill pushes into the crash."""
    for name, a, b in SECT:
        if "Drop" not in name:
            continue
        for p in range(a, b, 32):
            end = p + 32
            if name == "Drop A":
                add("Snare", *[(60, end - 3 + i / 4, 0.12, round(0.45 + 0.07 * i, 2)) for i in range(8)])
            else:
                add("Snare", *[(60, end - 2 + i / 6, 0.1, round(0.4 + 0.05 * i, 2)) for i in range(12)])
            add("Snare", (60, p + 15.5, 0.1, 0.6), (60, p + 15.75, 0.1, 0.75))
    one = {}                                  # a fill hit on top of a groove hit: keep the louder one, no double trigger
    for n in parts["Snare"]:
        k = round(n[1], 3)
        if k not in one or n[3] > one[k][3]:
            one[k] = n
    parts["Snare"][:] = sorted(one.values(), key=lambda n: n[1])


fills()

# ---------------- tracks, devices (every format) ----------------
def inst(track, kind, what, fmt=None, replace=True):
    new_track("Instrument", track)
    if E(f"{T(track)}.@mTarget.@v33.:device_chain.:devices.size()")[0] == 0:
        if kind == "preset":
            print(track, s.load_preset(track, what, False)["preset"].split(os.sep)[-1])
        elif kind == "plugin":
            print(track, s.insert_plugin(track, what, fmt=fmt))
        else:
            sampler(track, what); print(track, "Sampler", os.path.basename(what))


inst("Diva Pad", "plugin", "Diva", "clap")                                  # CLAP
inst("Pluck", "preset", "PL - Alive")                                        # Sylenth1 (VST2) rendered silent
inst("Dream Piano", "preset", "PN - Underwater Dream Piano")                 # VST3 Serum 2
inst("Flute", "preset", "WIND - Pan Flute")
inst("Speed Bass", "preset", "BS Punch Growl")
inst("Colour Bass", "preset", "BS Punch Growl")                             # growl played as full chords
# the preset is mono/legato, 1 unison voice, osc A 2 octaves down: chords collapsed to one muddy note with off-key
# overtones. Poly + 4 narrow unison voices + osc A -1 octave = thick, in key (measured: 0 off-key pitch classes).
s.plugin_params("Colour Bass", 0, set={"Mono Toggle": 0.0, "Legato": 0.0, "A Unison": 3 / 15, "A Uni Width": 0.4,
                                       "A Uni Detune": 0.3, "A Octave": 0.375})

PROJ_SAMPLES = os.path.join(os.path.dirname(s.projects("save")["saved"]), "samples")
os.makedirs(PROJ_SAMPLES, exist_ok=True)
KAL = os.path.join(PROJ_SAMPLES, "Kalimba A3 (normalized).wav")      # the library file is ~-49 LUFS: inaudible
if not os.path.isfile(KAL):
    import shutil; shutil.copy(sample("SA Kalimba Pitch A3.01"), KAL); normalize(KAL)
inst("Kalimba", "sample", KAL)                                              # stock Sampler
print("Kalimba tuned, cents:", tune_sampler("Kalimba"))                       # the library sample is ~37 cents sharp
inst("Kick", "sample", sample("N-Kick 42-bounce-1"))
inst("Clap", "sample", sample("Proc-Atlas - GoldenHour Clap"))
inst("Snare", "sample", sample("NodeX_Dubstep_Snare_01"))
inst("Chops", "sample", sample("KSHMR Indian Vocal One Shot 04 (A) - Sustain"))
if E(f'{T("Chops")}.@mTarget.@v33.:device_chain.:devices.size()')[0] < 2:
    print("Chops FX Grid:", s.load_preset("Chops", "Glitch Machine", False)["device"])   # stock FX Grid preset
    D_ = f'{T("Chops")}.@mTarget.@v33.:device_chain.:devices'                  # bypassed: random pitch glitches = off-key
    E(f"{D_}[{E(D_ + '.size()')[0] - 1}].:active(false)")
for t in ("Sky Verb", "Echo"):
    new_track("Effect", t)
if E(f'{T("Sky Verb")}.@mTarget.@v33.:device_chain.:devices.size()')[0] == 0:
    print(s.insert_plugin("Sky Verb", "Reverb")); print(s.insert_plugin("Echo", "Delay+"))

check(parts)                               # no off-key note gets written
for t, ns in parts.items():
    print(f"{t:12s} {len(ns):4d} notes", write_sections(t, ns, SECT))

# ---------------- audio: nature, loops, vocals, FX ----------------
F_ = lambda n: sample(n)
beats = lambda f: max(1, round(s.analyze_audio(f)["duration_s"] * BPM / 60))
def tile(track, f, spans, loop=None, name=None):
    clear(track)
    L = loop or beats(f)
    for a, b in spans:
        audio_clip(track, [(f, x - a, min(L, b - x)) for x in range(a, b, L)], a, b - a, name=name or track, keep=True)

new_track("Audio", "Stream"); new_track("Audio", "Birds"); new_track("Audio", "Wind")
tile("Stream", F_("Cymatics - LIFE - Waterfall Stream 1"), [S["Intro"], S["Breakdown 2"], S["Outro"]])
tile("Birds", F_("BIRDSong_Blackbird Close Clean Chirping End 01"), [S["Intro"], (S["Breakdown 1"][0], S["Breakdown 1"][0] + 32), S["Breakdown 2"], S["Outro"]])
tile("Wind", F_("Birds-Wind-Echo"), [S["Build 1"], S["Build 2"], (S["Breakdown 2"][0], S["Breakdown 2"][0] + 16)])
DROPS = [S["Drop A"], S["Drop B"], S["Final Drop"]]
for t, n, spans in (("Hats", "KSHMR Creative Hat Loop 26 - 150BPM", [S["Drop A"], S["Final Drop"]]),
                    ("Shaker", "KSHMR Shaker Loop - Tight - 150BPM - Dry", [S["Breakdown 1"], S["Drop A"], S["Final Drop"]]),
                    ("Top", "RKU HHL 150bpm Top Loop Morning", [S["Drop B"], S["Final Drop"]]),
                    ("Perc", "-LP_Cinematic_Percussion_Loop_01_150", [S["Drop B"], S["Breakdown 2"]]),
                    ("Vox", "SD_VoxChop_Loop_FuturePop_150_F#m", [(S["Breakdown 1"][0] + 32, S["Breakdown 1"][1]), S["Drop B"], S["Final Drop"]])):
    new_track("Audio", t); f = F_(n); tile(t, f, spans, 4 * max(1, round(beats(f) / 4)))
new_track("Audio", "FX Hits")
REVC, UP, IMP, GLT = F_("Cymatics - Reverse FX - Cymbal 1"), F_("WA FX2 Uplifter Feetintheair"), F_("WA FX2 Impact Orbles"), F_("Magnesium Iris Guitar Glitch")
ev, rev = [], []
for name, a, b in SECT:
    if name.startswith("Build"):
        ev.append((UP, b - min(32, beats(UP)), min(32, beats(UP))))
    if "Drop" in name:
        ev += [(IMP, a, beats(IMP))] + [(REVC, a + x - beats(REVC), beats(REVC)) for x in range(16, b - a + 1, 16)]
        rev += [a + x - beats(REVC) for x in range(16, b - a + 1, 16)]
    if name.startswith("Breakdown"):
        ev += [(GLT, a + x, beats(GLT)) for x in (14, 30, 46, 62) if a + x < b]
clear("FX Hits")
audio_clip("FX Hits", [(f, round(t, 3), l) for f, t, l in ev], 0, END, name="FX", reverse=set(rev), keep=True)

# ---------------- groups + routing (groups first) + rough mix ----------------
GROUPS = [("KICK", "SideTigger", ["Kick", "v0 Zap Kick"]), ("BASS", "SideChain", ["Sub", "Speed Bass", "Colour Bass"]),
          ("MUSIC", "LowCutSide", ["Diva Pad", "Dream Piano", "Kalimba", "Pluck", "Flute"]),
          ("VOCALS", "LowCutSide", ["Vox", "Chops"]), ("DRUMS", "Master", ["Clap", "Snare"]),
          ("PERC", "Lowcut", ["Hats", "Shaker", "Top", "Perc"]), ("NATURE", "Master", ["Stream", "Birds", "Wind"]),
          ("FX", "Master", ["FX Hits"])]
tr = names()
for g, bus, ms in GROUPS:
    if g not in tr:
        s.group(ms, g)
    print(g, "->", s.mix(g, output=bus)["output"])
LEVEL = {"Kick": 0, "v0 Zap Kick": -9, "Sub": -3, "Speed Bass": -6, "Colour Bass": -7, "Diva Pad": -14, "Dream Piano": -9,
         "Kalimba": -12, "Pluck": -10, "Flute": -9, "Vox": -12, "Chops": -10, "Clap": -4, "Snare": -3, "Hats": -12,
         "Shaker": -14, "Top": -13, "Perc": -14, "Stream": -16, "Birds": -15, "Wind": -14, "FX Hits": -8}
for t, db in LEVEL.items():
    s.mix(t, volume_db=db)
SENDS = {"Diva Pad": -10, "Dream Piano": -12, "Kalimba": -9, "Flute": -10, "Pluck": -16, "Chops": -12, "Vox": -16}
for t, db in SENDS.items():
    s.mix(t, sends={"Sky Verb": {"db": db, "mode": "POST"}, **({"Echo": {"db": db - 4, "mode": "POST"}} if t in ("Kalimba", "Chops", "Pluck") else {})})
E("transport.tempo().value().setRaw(150.0)")
s.groove(enabled=True, shuffle=0.2, rate="1/16")

# build-ups: high-pass on the music bus rises, slow start fast end
hp = [[0, 123.3]]
for n, a, b in SECT:
    if n.startswith("Build"):
        hp += [[a, 123.3, -0.6], [b - 0.05, 2000], [b, 123.3]]
new_track("Instrument", "Chord Keys")                  # silent: feeds every Chroma via Note Receiver
print(write_sections("Chord Keys", [(k, b, 7.9, 0.8) for b in range(0, END, 8) for k in PAD[chord_at(b)]], [("Song", 0, END)]))
try:
    print(s.automation("LowCutSide", 0, "CUTOFF", hp + [[END, 123.3]], clear=True))
except Exception as e:
    print("build HP automation skipped:", e)
print(s.projects("save"))
