"""Future bounce full song (128 BPM, 128 bars) built from the Cymatics 'Landscape' MIDI.
Intro 0-64 | Breakdown 64-128 | Build 128-160 | Drop 160-224 | Breakdown 2 224-256 | Build 2 256-288 |
Drop 2 288-352 + falloff 352-384 | Outro 384-416. Re-runnable: clears and rewrites every part."""
import sys, json, os, time, random
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'scripts'))
from song import *
import midifile

random.seed(21)
MID = sample("Cymatics - Landscape - 136 BPM F# Maj", ("mid",))
CRASH = sample('AUFB19_Crash_Hit01')
IMPACT = sample('MusiCore - Elevation Impact - 1')
DOWN = sample('MusiCore - Elevation Downlifter - 1')
UP = sample('MusiCore - Elevation Uplifter - 16 (128 BPM)')
VSHOT = sample('MusiCore - Elevation Vocal Shot -1')
VOX = sample('MusiCore - Elevation Vocal Loop -1 (A#m)')
REV = os.path.join(DEMO_SAMPLES, "rev_lead_F#.ogg")
FILTER_UUID = "4ccfc70e-59bd-4e97-a8a7-d8cdce88bf42"

INTRO, BRK1, BUILD1, DROP1, GROOVE, BRK2, BUILD2, DROP2, FALL, OUTRO, END = 0, 64, 128, 160, 224, 256, 288, 352, 448, 480, 512

_, notes, _ = midifile.read(MID)
melody = [(k, st, d, v) for _, _, k, st, d, v in notes if k >= 55]
HARM = [(0, 8, "Bbm"), (8, 16, "F#"), (16, 24, "Bbm"), (24, 28, "D#m"), (28, 32, "F#")]
ROOT = {"Bbm": 46, "F#": 42, "D#m": 51}
STAB = {"Bbm": [61, 65, 70], "F#": [61, 66, 70], "D#m": [63, 66, 70]}
PIANO = {"Bbm": [53, 58, 61, 65], "F#": [54, 58, 61, 66], "D#m": [51, 58, 63, 66]}
PAD = {"Bbm": [58, 61, 65, 70], "F#": [54, 61, 66, 70], "D#m": [58, 63, 66, 70]}
chord_at = lambda b: next(c for a, e, c in HARM if a <= b % 32 < e)

TRACKS = ("Bounce", "Lead 2", "Lead 3", "Pluck", "Pad", "Bass", "Sub", "Chords", "E Piano", "Kick", "v0 Zap Kick",
          "Clap", "Clap 2", "Snare", "Hats", "Chops", "Stab", "Perc Hit", "Tamb")
parts = {k: [] for k in TRACKS}
add = lambda t, *n: parts[t].extend(n)


def melody_pass(off, call=("Bounce", "Lead 2", "Lead 3"), response="Pluck", ghost=True, vel=1.0):
    for k, st, d, v in melody:
        t = off + st
        if (st % 8) < 4:
            if "Bounce" in call: add("Bounce", (k, t, d, min(1.0, v / 110) * vel))
            if "Lead 2" in call: add("Lead 2", (k + 12, t, d, 0.7 * vel))
            if "Lead 3" in call: add("Lead 3", (k, t, d, 0.6 * vel))
        else:
            if ghost and "Bounce" in call: add("Bounce", (k, t, d, 0.45 * vel))
            if response == "Chops":
                add("Chops", (60 + (k - 61), t, min(d, 0.3), 0.85 * vel))
            elif response:
                add(response, (k + 12, t, max(d, 0.2), 0.85 * vel))


# reference grids (bar position, octave, velocity, length) - RISU bass x.X. .x.. x.x. X.x. with a B-bar variation
BASS_A = [(0.0, 0, .6, .15), (0.5, 12, .95, .22), (1.25, 0, .7, .15), (2.0, 0, .65, .15), (2.5, 12, .95, .22),
          (3.0, 12, .9, .2), (3.5, 0, .75, .2)]
BASS_B = [(0.5, 12, .95, .22), (1.0, 0, .6, .15), (1.5, 12, .9, .22), (2.25, 0, .7, .15), (2.5, 12, .95, .22),
          (3.0, 0, .7, .15), (3.5, 12, .85, .2)]
CHORD_GROOVE = [(0.5, .95), (0.75, .7), (1.25, .95), (1.5, .7), (2.0, .65), (2.5, .7), (2.75, .65), (3.0, .95), (3.75, .7)]  # RISU
HAT_ACCENT = {0.5: .75, 1.0: .6, 1.5: .95, 2.5: .95, 3.0: .6, 3.5: .95}                                        # Oriental


def bass_grid(off, bar):
    """Bass-rhythm slots of the bar starting at `bar` (drop starting at `off`): [(pos, velocity)]."""
    g = BASS_B if (bar - off) % 8 >= 4 else BASS_A
    return [(t, v) for t, _, v, _ in g]


def melody_on_grid(off, total, dropout):
    """Melody pitches re-timed onto the bass rhythm: each note goes to the nearest free grid slot of its bar;
    empty accent slots repeat the last pitch; staccato lengths up to the next slot. Call half -> lead stack,
    answer half -> pluck (pass 1) / vocal chops (pass 2)."""
    for rep in range(0, total, 32):
        base = off + rep
        last = melody[0][0]
        for bar in range(base, base + 32, 4):
            slots = bass_grid(off, bar)
            pos = [bar + t for t, _ in slots]
            notes_in = [(k, base + st) for k, st, d, v in melody if bar <= base + st < bar + 4]
            taken = {}
            for k, t in notes_in:
                free = [p for p in pos if p not in taken]
                if free:
                    taken[min(free, key=lambda p: abs(p - t))] = k
            for i, (p, (t, v)) in enumerate(zip(pos, slots)):
                if int(p) in dropout:
                    continue
                if p in taken:
                    last = taken[p]; vel = v
                elif v >= 0.9:
                    vel = v * 0.75                              # fill accent slots with the last pitch
                else:
                    continue
                nxt = pos[i + 1] if i + 1 < len(pos) else bar + 4
                d = min(0.3, nxt - p - 0.05)
                call = (p - base) % 8 < 4
                if call:
                    lift = 12 if DROP2 + 48 <= p < FALL else 0             # hype: last half of drop 2 goes up an octave
                    add("Bounce", (last, p, d, vel)); add("Lead 2", (last + 12 + lift, p, d, 0.7 * vel)); add("Lead 3", (last, p, d, 0.6 * vel))
                elif rep % 64 == 32:
                    add("Chops", (60 + (last - 61), p, min(d, 0.25), 0.85 * vel))
                else:
                    add("Pluck", (last + 12, p, max(d, 0.2), 0.85 * vel))
                    add("Bounce", (last, p, d, 0.4 * vel))       # quiet ghost of the answer


def drop(off, length, falloff=0):
    """Minimal bouncy drop (dry), optional falloff tail. Lead, chords, stab and piano all follow the bass rhythm."""
    total = length + falloff
    melody_on_grid(off, total, {off + 31, off + 63, off + 95})
    dropout = {off + 31, off + 63, off + 95}
    for beat in range(off, off + total):
        if beat in dropout:
            continue
        r = ROOT[chord_at(beat)]
        add("Kick", (60, beat, 0.5, 1.0)); add("v0 Zap Kick", (60, beat, 0.5, 0.9))
        add("Sub", (r, beat + 0.5, 0.42, 0.9))
        if beat % 4 == 0:                                    # bass + chords written per bar from the reference grids
            bar_b = (beat - off) % 8 >= 4
            for t, oct_, v, d in (BASS_B if bar_b else BASS_A):
                bt = beat + t
                if int(bt) in dropout:
                    continue
                rr = ROOT[chord_at(bt)]
                nxt = ROOT[chord_at(beat + 4)]
                if bar_b and t == 3.5 and nxt != rr:          # slide into the next chord (overlap -> legato glide)
                    add("Bass", (rr + 12, bt, 0.32, v), (nxt + 12, bt + 0.25, 0.18, 0.8)); continue
                add("Bass", (rr + oct_, bt, d, v))
            used = {t for t, _ in bass_grid(off, beat)}
            for x in range(16):                                # percussion grooves with the bass:
                t = x / 4
                if int(beat + t) in dropout:
                    continue
                if t in used and dict(bass_grid(off, beat))[t] >= 0.9:
                    add("Perc Hit", (60, beat + t, 0.2, 0.75))        # doubles the bass accents
                elif t not in used and x % 2 == 1:
                    add("Tamb", (60, beat + t, 0.1, 0.4 + 0.15 * (x % 4 == 3)))   # ghosts fill the 16ths the bass leaves
            for t, v in bass_grid(off, beat):                  # chords stab with every bass hit, accents louder
                if int(beat + t) not in dropout:
                    add("Chords", *[(k, beat + t, 0.16, v * 0.8) for k in STAB[chord_at(beat + t)]])
                    if v >= 0.9:
                        add("E Piano", *[(k, beat + t, 0.3, 0.6) for k in PIANO[chord_at(beat + t)]])
                        if (beat - off) % 8 >= 4 and beat < off + length:     # stab answers on the accents
                            add("Stab", *[(k + 12, beat + t, 0.2, v) for k in STAB[chord_at(beat + t)]])
        if beat % 4 in (1, 3) and (beat - off) % 32 < 30:
            add("Clap", (60, beat, 0.5, 1.0)); add("Clap 2", (60, beat, 0.5, 0.8)); add("Snare", (60, beat, 0.5, 0.85))
            if off == DROP2 and DROP2 + 48 <= beat < FALL:                  # hype: clap pickup 16th before 2 and 4
                add("Clap 2", (60, beat - 0.25, 0.2, 0.6))
        for i, sx in enumerate((0, 0.25, 0.5, 0.75)):          # Oriental hats: ..x. x.X. ..X. x.X. + quiet 16ths
            acc = HAT_ACCENT.get(((beat - off) % 4) + sx)
            v = acc if acc else 0.28
            add("Hats", (60, beat + sx, 0.1, round(max(0.2, min(1.0, v + random.uniform(-.05, .05))), 2)))
    for end in range(off + 32, off + total + 1, 32):  # snare/clap turn into every 8 bars
        for i, t in enumerate([end - 2, end - 1.5, end - 1, end - 0.75, end - 0.5, end - 0.25]):
            add("Snare", (60, t, 0.2, 0.5 + 0.08 * i))
        add("Clap", (60, end - 2, 0.5, 1.0), (60, end - 0.5, 0.3, 0.8), (60, end - 0.25, 0.3, 0.9))
    for b in range(off + 15, off + total, 16):        # pap pap at every phrase end
        hits = [(i / 8, 65 if i < 4 else (67 if i < 6 else 70)) for i in range(8)] if (b - off) % 32 == 31 else \
               [(0, 60), (0.25, 60), (0.5, 65), (0.75, 65)]
        add("Chops", *[(k, b + t, 0.11 if len(hits) == 8 else 0.2, 0.9) for t, k in hits])


STAB_MOTIF = [(0, .7), (0.5, .7), (1.0, .95), (1.5, .7), (2.0, .7), (3.0, .95), (3.5, .7)]


def stab(off, length, response_only=True, vel=1.0):
    """Lead-stab motif from the reference (8ths, accents on 2 and 4, gap after 3). response_only = only in the answer
    half of each 8-beat phrase, so it alternates with the melody call."""
    for bar in range(off, off + length, 4):
        if response_only and (bar - off) % 8 < 4:
            continue
        for t, v in STAB_MOTIF:
            add("Stab", *[(k + 12, bar + t, 0.2, v * vel) for k in STAB[chord_at(bar + t)]])


def groove(off, length):
    """Post-drop groove (reference: Oriental Bounce 49-56): kick + bass + hats + claps, music thinned, no lead."""
    for beat in range(off, off + length):
        r = ROOT[chord_at(beat)]
        add("Kick", (60, beat, 0.5, 1.0)); add("v0 Zap Kick", (60, beat, 0.5, 0.85))
        add("Sub", (r, beat + 0.5, 0.42, 0.85)); add("Bass", (r + 12, beat + 0.5, 0.2, 0.85))
        if beat % 2 == 1:
            add("Bass", (r + 24, beat + 0.75, 0.15, 0.75))
        if beat % 4 in (1, 3):
            add("Clap", (60, beat, 0.5, 0.9))
        for sx, v in ((0.5, 0.85), (0.25, 0.45), (0.75, 0.5)):
            add("Hats", (60, beat + sx, 0.1, v))
    stab(off, length, response_only=False, vel=0.6)
    for bar in range(off, off + length, 4):
        add("E Piano", *[(k, bar, 3.8, 0.45) for k in PIANO[chord_at(bar)]])


def breakdown(off, length, pluck=True, sub=False):
    for bar in range(off, off + length, 4):
        c = chord_at(bar)
        add("Pad", *[(k, bar, 3.9, 0.7) for k in PAD[c]])
        for o, d, v in ((0, 1.4, 0.6), (1.5, 1.0, 0.45), (2.5, 1.4, 0.5)):        # soft, spacious piano
            add("E Piano", *[(k, bar + o, d, v) for k in PIANO[chord_at(bar + o)]])
        if sub:
            add("Sub", (ROOT[c], bar, 3.8, 0.6))
    if pluck:
        for rep in range(0, length, 32):
            melody_pass(off + rep, call=(), response="Pluck", ghost=False, vel=0.8)
            for k, st, d, v in melody:                                            # pluck takes the whole melody
                if (st % 8) < 4:
                    add("Pluck", (k + 12, off + rep + st, max(d, 0.2), 0.7))
    for b in range(off + 6, off + length, 8):                                    # chops answer
        add("Chops", (60, b + 0.5, 0.2, 0.7), (60, b + 0.75, 0.2, 0.6))


def build(off, length):
    """No kick. Energy from 8th chord pulses (WAProd pluck style), rolls, rising hats, chants, risers."""
    full_off, full_len = off, length
    off, length = off + length - 32, 32                                          # roll/pulses/chants: last 8 bars
    for beat in range(full_off, off):                                            # long build: first part = pad, piano 8ths, hats 8ths
        q = (beat - full_off) / full_len
        add("E Piano", *[(k, beat + 0.5, 0.4, 0.4 + 0.2 * q) for k in PIANO[chord_at(beat)]])
        add("Hats", (60, beat + 0.5, 0.1, round(0.35 + 0.3 * q, 2)))
        if beat % 4 == 0:
            add("Pad", *[(k, beat, 3.9, 0.55) for k in PAD[chord_at(beat)]]); add("Sub", (ROOT[chord_at(beat)], beat, 3.9, 0.5))
    if full_len > 32:
        melody_pass(full_off, call=(), response="Pluck", ghost=False, vel=0.6)
    for i in range(length * 4):                                                  # accelerating snare + clap roll
        t = off + i * 0.25
        q = i / (length * 4)
        step = 1.0 if q < 0.5 else (0.5 if q < 0.75 else (0.25 if q < 0.94 else 0.125))
        if abs((t - off) / step - round((t - off) / step)) < 1e-6 and t < off + length - 0.5:
            add("Snare", (60, t, 0.1, round(0.35 + 0.6 * q, 2)))
            if q >= 0.5:
                add("Clap 2", (60, t, 0.1, round(0.3 + 0.6 * q, 2)))
    for j in range(4):
        add("Snare", (60, off + length - 1.0 + j * 0.125, 0.06, 0.95))
    for beat in range(off, off + length):                                        # hats: 8ths -> 16ths, crescendo
        q = (beat - off) / length
        for sx in ((0.5,) if q < 0.25 else (0, 0.5) if q < 0.5 else (0, 0.25, 0.5, 0.75)):
            add("Hats", (60, beat + sx, 0.1, round(0.4 + 0.5 * q, 2)))
    for beat in range(off, off + length):                                        # chord pulses: 8ths, octave up last 2 bars, 16ths last bar
        q = (beat - off) / length
        up = 12 if beat >= off + length - 8 else 0
        steps = (0, 0.25, 0.5, 0.75) if beat >= off + length - 4 else (0, 0.5)
        for sx in steps:
            vel = round(0.45 + 0.5 * q, 2)
            add("Pluck", *[(k + up, beat + sx, 0.2, vel) for k in STAB[chord_at(beat)]])
            add("Chords", *[(k + up, beat + sx, 0.18, vel * 0.8) for k in STAB[chord_at(beat)]])
        if beat < off + length - 8:
            add("E Piano", *[(k, beat + 0.5, 0.4, 0.45 + 0.3 * q) for k in PIANO[chord_at(beat)]])
    for bar in range(off, off + length - 8, 4):                                  # bass pad (held root) until the last 2 bars
        add("Sub", (ROOT[chord_at(bar)], bar, 3.9, 0.55))
    for bar in range(off, off + length, 4):
        add("Pad", *[(k, bar, 3.9, 0.6) for k in PAD[chord_at(bar)]])
    melody_pass(off, call=("Bounce",), response=None, ghost=False, vel=0.55)     # lead teases the hook
    for i, beat in enumerate(range(off + length - 8, off + length - 1)):         # chants on every beat, rising
        add("Chops", (60 + i, beat, 0.2, 0.6 + 0.04 * i), (60 + i, beat + 0.5, 0.15, 0.5 + 0.04 * i))
    b = off + length - 1
    add("Chops", *[(60 + 2 * i, b + i * 0.125, 0.1, 0.6 + 0.05 * i) for i in range(8)])


def intro(off, length):
    for bar in range(off, off + length, 4):
        c = chord_at(bar)
        add("Pad", *[(k, bar, 3.9, 0.55) for k in PAD[c]])
        add("E Piano", *[(k, bar, 3.8, 0.5) for k in PIANO[c]])
    for beat in range(off + 32, off + length):
        add("Kick", (60, beat, 0.5, 0.9)); add("v0 Zap Kick", (60, beat, 0.5, 0.8))
        add("Sub", (ROOT[chord_at(beat)], beat + 0.5, 0.42, 0.75)) if beat >= off + 48 else None
    for beat in range(off + 16, off + length):
        add("Hats", (60, beat + 0.5, 0.1, 0.7))
    for beat in range(off + 48, off + length):
        if beat % 4 in (1, 3):
            add("Clap", (60, beat, 0.5, 0.85))
    for i, t in enumerate([off + length - 2 + x * 0.25 for x in range(8)]):
        add("Snare", (60, t, 0.15, 0.4 + 0.07 * i))


def teaser(off, length):
    """Intro mini-drop: groove + chord stabs + stab motif, no lead (reference: Oriental Bounce bars 9-16)."""
    for beat in range(off, off + length):
        r = ROOT[chord_at(beat)]
        add("Bass", (r + 12, beat + 0.5, 0.2, 0.8)); add("Chords", *[(k, beat + 0.5, 0.25, 0.6) for k in STAB[chord_at(beat)]])
    stab(off, length, response_only=False, vel=0.7)


def outro(off, length):
    for beat in range(off, off + length):
        if beat < off + 24:
            add("Kick", (60, beat, 0.5, 1.0 - (beat - off) * 0.015)); add("v0 Zap Kick", (60, beat, 0.5, 0.8))
            add("Hats", (60, beat + 0.5, 0.1, 0.7))
        if beat < off + 16:
            r = ROOT[chord_at(beat)]
            add("Sub", (r, beat + 0.5, 0.42, 0.8)); add("Bass", (r + 12, beat + 0.5, 0.2, 0.8 - (beat - off) * 0.03))
        if beat % 4 in (1, 3) and beat < off + 16:
            add("Clap", (60, beat, 0.5, 0.9))
    for bar in range(off, off + length, 4):
        add("Pad", *[(k, bar, 3.9, 0.5) for k in PAD[chord_at(bar)]])
    add("E Piano", *[(k, off + length - 8, 7.9, 0.55) for k in PIANO["Bbm"]])


intro(INTRO, 64)
teaser(INTRO + 32, 32)
breakdown(BRK1, 64)
build(BUILD1, 32)
drop(DROP1, 64)
groove(GROOVE, 32)
breakdown(BRK2, 32, sub=True)
build(BUILD2, 64)
drop(DROP2, 96, falloff=32)
outro(OUTRO, 32)

# ---------------- tracks ----------------
new_track("Instrument", "Pad")
if E(f'{T("Pad")}.@mTarget.@v33.:device_chain.:devices.size()')[0] == 0:
    s.load_preset("Pad", "PD - Euphoric", False)
pass  # Pad: routed by its group (KEYS -> LowCutSide)
new_track("Instrument", "Stab")
if E(f'{T("Stab")}.@mTarget.@v33.:device_chain.:devices.size()')[0] == 0:
    s.load_preset("Stab", "CH - Band Stabber", False)
pass  # Stab: routed by its group (LEADS -> LowCutSide)
new_track("Audio", "Riser")
s.mix("Riser", volume_db=-8)

json.dump({t: parts[t] for t in ("Bounce", "Bass")}, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "parts.json"), "w"))
ONLY = [x.strip() for x in os.environ.get("ONLY", "").split(",") if x.strip()]
for t, ns in parts.items():
    if ONLY and t not in ONLY:
        continue
    print(f"{t:12s} {len(ns)} notes", write_sections(t, ns))
if ONLY:                                        # ONLY=Bass,Chords: rewrite just those tracks' MIDI, nothing else
    print(s.projects("save")); sys.exit(0)

# ---------------- audio ----------------
F = sample                                  # library by name, else the demo samples
loops = lambda f, spans, L=16: [(f, x, min(L, b - x)) for a, b in spans for x in range(a, b, L)]
def place(track, f, spans, L=16):
    clear(track)
    for a, b in spans:
        audio_clip(track, [(f, x - a, min(L, b - x)) for x in range(a, b, L)], a, b - a, name=track, keep=True)

DROPS = [(DROP1, DROP1 + 64), (DROP2, FALL + 32)]
place("Vox", VOX, [(32, 64), (BRK1, BUILD1), (DROP1, DROP1 + 64), (BRK2, BUILD2), (DROP2, OUTRO)])
place("Cymbals", sample('AUFB19_Cymbal_Loop03_128_F#m'), [(48, 64)] + DROPS)
place("Perc", sample('AUFB19_Percussion_Loop04_128_F#m'), [(32, 64)] + DROPS + [(GROOVE, BRK2), (OUTRO, OUTRO + 16)])
place("Perc 2", F("KSHMR Percussion Loop 51 - 128BPM"), [(DROP1 + 32, DROP1 + 64), (DROP2, FALL + 32)])
place("Bongo", F("KSHMR Bongo Loop - 128BPM - Bongo Beatdown"), [(DROP1 + 32, DROP1 + 64), (DROP2 + 32, FALL + 32)])
place("Conga", F("Cymatics - Lisbon Drum Loop - 128 BPM Conga"), [(BRK1 + 32, BRK1 + 64), (DROP1, DROP1 + 32), (DROP2, DROP2 + 32)], L=32)
place("Shaker", F("SSE Shaker Loop 02 128BPM"), [(BRK1, BUILD1), (DROP1, DROP1 + 32), (BRK2, BUILD2), (DROP2, DROP2 + 32)], L=8)
place("Shaker 3", F("KSHMR Dance 13 - 128BPM - Triplet - Shaker"), [(DROP1 + 32, DROP1 + 62), (DROP2 + 32, DROP2 + 62)], L=8)
clear("Riser")
SWEEP = F("SSE3 Sweep Up 01 128BPM")
for e in (DROP1, DROP2):                                  # risers end on the drop
    audio_clip("Riser", [(UP, 0, 32), (SWEEP, 16, 16)], e - 32, 32, name="Uplifter + Sweep", keep=True)
clear("Rev Lead")
for t in (DROP1 - 4, DROP2 - 4, DROP1 + 28, DROP1 + 60, DROP2 + 28, DROP2 + 60, DROP2 + 92, FALL + 28):
    audio_clip("Rev Lead", [(REV, 0, 4)], t, 4, name="Rev Lead", keep=True)
VR = 3.05
fx = [(CRASH, 0, 2.01), (CRASH, 32, 2.01), (CRASH, BRK1, 2.01), (DOWN, BRK1, 8), (CRASH, DROP1, 2.01), (IMPACT, DROP1, 11.99),
      (CRASH, GROOVE, 2.01), (CRASH, BRK2, 2.01), (DOWN, BRK2, 8), (CRASH, DROP2, 2.01), (IMPACT, DROP2, 11.99), (CRASH, OUTRO, 2.01), (DOWN, OUTRO + 24, 8)]
rev = []
for t in (DROP1 + 16, DROP1 + 48, DROP2 + 16, DROP2 + 48, DROP2 + 80, FALL + 16):
    fx.append((VSHOT, t - VR, VR)); rev.append(t - VR)
for t in (DROP1 - 2, DROP1 + 30, DROP1 + 62, GROOVE + 30, DROP2 - 2, DROP2 + 30, DROP2 + 62, DROP2 + 94, FALL + 30):
    fx.append((CRASH, t, 2.0)); rev.append(t)
clear("FX Hits")
audio_clip("FX Hits", fx, 0, END, name="FX", reverse=set(rev), keep=True)
FILL = sample('MusiCore - Elevation Fill - 14 (128 BPM)')
clear("Fill")
audio_clip("Fill", [(FILL, t, 2.01) for t in (62, DROP1 + 30, GROOVE + 30, DROP2 + 30, DROP2 + 62, FALL + 30)] +
           [(sample('MusiCore - Elevation Fill - 1 (128 BPM)'), t, 4.01) for t in (DROP1 + 60, DROP2 + 60)],
           0, END, name="Fills", keep=True)

# ---------------- automation (curves) ----------------
A = s.automation
hp = [[0, 1500, 0.5], [32, 123.3]]                                      # intro: high-pass opens (fast start)
for b, e in ((BUILD1, DROP1), (BUILD2, DROP2)):                         # builds: high-pass rises, slow start fast end
    hp += [[b, 123.3, -0.6], [e - 0.05, 2000], [e, 123.3]]
for d in (DROP1, DROP2):                                                # small lifts inside each drop
    hp += [[d + 24, 123.3, -0.6], [d + 31.95, 800], [d + 32, 123.3], [d + 56, 123.3, -0.6], [d + 63.95, 1500], [d + 64, 123.3]]
    if d == DROP2:
        hp += [[d + 88, 123.3, -0.6], [d + 95.95, 800], [d + 96, 123.3]]
hp += [[FALL + 24, 123.3, -0.6], [FALL + 31.95, 1500], [FALL + 32, 123.3], [END, 123.3]]
print(A("LowCutSide", 0, "CUTOFF", hp, clear=True))
FALLOFF = {"Lead 2": (FALL, FALL + 12), "Lead 3": (FALL + 4, FALL + 18), "Pluck": (FALL + 8, FALL + 26), "Bounce": (FALL + 8, FALL + 31)}
for t, (a, b) in FALLOFF.items():
    devs = f"{T(t)}.@mTarget.@v33.:device_chain.:devices"
    n = E(devs + ".size()")[0]
    if E(f"{devs}[{n-1}].:device_name")[0] != "Filter":
        E(f'{T(t)}.endOfDeviceChainInsertionPoint().insertBitwigDevice("{FILTER_UUID}")'); wait_devices(t, n + 1); n += 1
    A(t, n - 1, "CUTOFF", [[0, 20000], [a, 20000, -0.6], [b, 250], [OUTRO - 0.05, 250], [OUTRO, 20000]], clear=True)
    A(t, n - 1, "POST_GAIN", [[0, 0], [a, 0, -0.4], [b, -24], [OUTRO - 0.05, -24], [OUTRO, 0]], clear=True)
wet = {INTRO: 0.7, INTRO + 32: 0.45, BRK1: 1.0, BUILD1: 0.8, DROP1: 0.35, GROOVE: 0.45, BRK2: 1.0, BUILD2: 0.8, DROP2: 0.35, FALL: 0.6, OUTRO: 0.9}
pts = []
for t, v in sorted(wet.items()):
    pts += [[max(0, t - 0.05), pts[-1][1] if pts else v], [t, v]]
pts += [[FALL + 31, 0.9], [END, 0.9]]
print(A("Reverb", 0, "Mix", pts, clear=True))
print(s.projects("save"))
print("done")
