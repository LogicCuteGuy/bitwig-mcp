"""Shared harmony for the botanica-colour-speed scripts: 'weird but beautiful' - extended chords + a borrowed bVI.
F#m9 -> Dmaj9#11 -> Fmaj7#11 (borrowed, chromatic mediant) -> Eadd9, 2 bars each. C#/E/G# are common tones,
F -> E is a half-step slide back home. Every voicing is rootless-ish and clustered (2nds) for the colour-bass shimmer."""
PROG = ["F#m9", "Dmaj9#11", "Fmaj7#11", "Eadd9"]
chord_at = lambda b: PROG[int(b // 8) % 4]
ROOT = {"F#m9": 42, "Dmaj9#11": 38, "Fmaj7#11": 41, "Eadd9": 40}            # bass, octave 2
TRIAD = {"F#m9": [61, 64, 68], "Dmaj9#11": [66, 68, 73], "Fmaj7#11": [64, 69, 71], "Eadd9": [64, 66, 71]}
PAD = {"F#m9": [54, 57, 61, 64, 68], "Dmaj9#11": [50, 57, 61, 64, 68],
       "Fmaj7#11": [53, 57, 64, 69, 71], "Eadd9": [52, 59, 64, 66, 68]}
ARP = {"F#m9": [68, 69, 73, 76], "Dmaj9#11": [66, 68, 73, 76], "Fmaj7#11": [69, 71, 72, 76], "Eadd9": [66, 68, 71, 76]}
MEL = {"F#m9": [76, 80, 76, 73, 71, 73, 69, 71, 73], "Dmaj9#11": [76, 78, 80, 78, 76, 73, 74, 76, 78],
       "Fmaj7#11": [76, 77, 76, 72, 71, 72, 69, 71, 72], "Eadd9": [80, 78, 76, 71, 68, 71, 73, 76, 78]}
CHOP = {"F#m9": 66, "Dmaj9#11": 62, "Fmaj7#11": 65, "Eadd9": 64}               # vocal one-shot target pitch
VOC = {"F#m9": [73, 76, 80], "Dmaj9#11": [73, 76, 80], "Fmaj7#11": [72, 76, 71], "Eadd9": [71, 76, 80]}
# Chroma (Xynth) note switches per chord: the bass is re-pitched onto these pitch classes
CHROMA = {"F#m9": ["F#", "A", "C#", "G#"], "Dmaj9#11": ["D", "F#", "C#", "G#"],
          "Fmaj7#11": ["F", "A", "E", "B"], "Eadd9": ["E", "F#", "G#", "B"]}

# allowed pitch classes per chord: A major everywhere except the borrowed Fmaj7#11 (F lydian: F G A B C D E)
A_MAJOR = {9, 11, 1, 2, 4, 6, 8}
SCALE = {"F#m9": A_MAJOR, "Dmaj9#11": A_MAJOR, "Eadd9": A_MAJOR, "Fmaj7#11": {5, 7, 9, 11, 0, 2, 4}}
# sounding pitch = key + offset (Sampler tracks whose sample is not rooted at C3; measured from a key-60 resample)
OFFSET = {}    # measured: Bitwig auto-roots these samples (key = pitch); an FX Grid had faked a +9


def scale_notes(chord, lo, hi):
    return [k for k in range(lo, hi + 1) if k % 12 in SCALE[chord]]


def offkey(track, notes):
    """Notes (key, start, dur, vel) whose sounding pitch is outside the chord's scale at their start."""
    o = OFFSET.get(track, 0)
    return [(k, st) for k, st, _, _ in notes if (k + o) % 12 not in SCALE[chord_at(st)]]


DRUMS = ("Kick", "Clap", "Snare", "Hats", "Shaker", "Top", "Perc")


def check(parts):
    """Raise if any tonal part has an off-key note (drums and their grains are unpitched: skipped)."""
    bad = {t: offkey(t, ns)[:6] for t, ns in parts.items() if t.replace(" Grain", "") not in DRUMS}
    bad = {t: b for t, b in bad.items() if b}
    if bad:
        raise AssertionError(f"off-key notes: {bad}")


if __name__ == "__main__":       # self-check
    assert not offkey("x", [(k, b, 1, 1) for b in range(0, 32, 8) for k in PAD[chord_at(b)]])
    assert not offkey("x", [(k, b, 1, 1) for b in range(0, 32, 8) for k in MEL[chord_at(b)]])
    assert offkey("x", [(68, 16, 1, 1)])            # G# over Fmaj7#11 is off
    print("harmony ok")
