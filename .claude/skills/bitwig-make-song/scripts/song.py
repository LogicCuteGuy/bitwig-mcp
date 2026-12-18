"""Helpers for building the test song through the Bitwig MCP extension."""
import sys, json, os, wave
import numpy as np
REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", ".."))
sys.path.insert(0, REPO)
import server as s

SP = os.path.dirname(os.path.abspath(__file__))


def E(*x):
    r = s.wait_writes(s.bitwig("eval", list(x), 0))
    for v in r:
        if isinstance(v, dict) and "error" in v:
            raise RuntimeError(v["error"])
    return r


def T(name):
    return "master" if name == "Master" else f"track({json.dumps(name)})"


def TL(name):
    return T(name) + ".:main_note_clip_lane.:arrangement_timeline"


def event_at(track, start):
    n = E(TL(track) + ".:events.size()")[0]
    times = E(*[f"{TL(track)}.:events[{i}].:time" for i in range(n)]) if n else []
    hits = [i for i, t in enumerate(times) if abs(t - start) < 1e-6]
    if not hits:
        raise RuntimeError(f"no clip at {start} on {track}")
    return f"{TL(track)}.:events[{hits[-1]}]"


def midi_clip(track, start, length, notes, name=None):
    """notes: (key, start_in_clip, dur, vel)."""
    E(f"{T(track)}.:insert_instrument_clip_on_arranger_command({start}, {length})")
    ev = event_at(track, start)
    exprs = [f"{ev}.:insert_note_command(0, {k}, {st}, {d}, {v})" for k, st, d, v in notes]
    for i in range(0, len(exprs), 200):
        E(*exprs[i:i + 200])
    if name:
        E(f"{ev}.:content_timeline_reference.:timeline.:name({json.dumps(name)})")
    return ev


def clear(track, a=0.0, b=1024.0):
    E(f"{T(track)}.:main_note_clip_lane.:erase_arranger_clip_time_range({a}, {b}, null)")


def read_wav(path):
    w = wave.open(path)
    sw, n, ch, sr = w.getsampwidth(), w.getnframes(), w.getnchannels(), w.getframerate()
    b = w.readframes(n)
    if sw == 3:
        a = np.frombuffer(b, np.uint8).reshape(-1, 3).astype(np.int32)
        x = a[:, 0] | a[:, 1] << 8 | a[:, 2] << 16
        x = np.where(x >= 1 << 23, x - (1 << 24), x) / float(1 << 23)
    else:
        x = np.frombuffer(b, np.int16) / 32768.0
    return x.reshape(-1, ch), sr


NAMES = "C C# D D# E F F# G G# A A# B".split()


def pitch(seg, sr, lo=25, hi=2000):
    seg = seg.mean(1) if seg.ndim == 2 else seg
    if len(seg) < 512 or np.abs(seg).max() < 1e-4:
        return None
    f = np.abs(np.fft.rfft(seg * np.hanning(len(seg)), n=1 << 16))
    fr = np.fft.rfftfreq(1 << 16, 1 / sr)
    m = (fr > lo) & (fr < hi)
    p = fr[m][np.argmax(f[m])]
    midi = 12 * np.log2(p / 440) + 69
    return round(p, 1), NAMES[int(round(midi)) % 12] + str(int(round(midi)) // 12 - 1)


def render(tracks, a, b, out):
    return s.render(tracks, a, b, out)


import time as _time


def names():
    return s._track_names()


def new_track(kind, name):
    """kind: Instrument | Audio | Effect. No-op if a track with that name exists. Names only the track that is NEW
    (diff of the track list) - never match by default-name prefix (renamed 'FX Hits' once)."""
    before = names()
    if name in before:
        return
    E(f"app.create{kind}Track(-1)")
    for _ in range(40):
        _time.sleep(0.3)
        now = names()
        new = [i for i, n in enumerate(now) if n not in before]
        if len(now) > len(before) and len(new) == 1:
            E(f'tracks.getItemAt({new[0]}).name().set({json.dumps(name)})',
              f'tracks.getItemAt({new[0]}).arm().set(false)'); _time.sleep(0.3)   # armed by default: an armed
            # note source makes renders of tracks that receive its notes fail ("Could not open File")
            if name in names():
                return
    raise RuntimeError("track not created/named: " + name)


def wait_devices(track, n=1):
    devs = f"{T(track)}.@mTarget.@v33.:device_chain.:devices"
    for _ in range(80):
        if E(devs + ".size()")[0] >= n:
            return
        _time.sleep(0.25)
    raise TimeoutError(track)


def sampler(track, wav):
    new_track("Instrument", track)
    if E(f"{T(track)}.@mTarget.@v33.:device_chain.:devices.size()")[0] == 0:
        E(f"{T(track)}.endOfDeviceChainInsertionPoint().insertFile({json.dumps(wav)})")
        wait_devices(track)


def audio_clip(track, files_at, start, length, name=None, reverse=(), keep=False):
    """files_at: (file, time_in_clip, length_beats). reverse: set of in-clip times to reverse."""
    if not keep:
        clear(track, start, start + length)
    E(f"{T(track)}.:insert_audio_clip_on_arranger_command({float(start)}, {float(length)})")
    ev = event_at(track, start)
    E(*[f"{ev}.:insert_audio_command({json.dumps(f)}, {t}, {l})" for f, t, l in files_at])
    if name:
        E(f"{ev}.:content_timeline_reference.:timeline.:name({json.dumps(name)})")
    if reverse:
        nt = ev + ".:content_timeline_reference.:timeline.:note_timeline"
        for ti in range(E(nt + ".:timelines.size()")[0]):
            evs = f"{nt}.:timelines[{ti}].:events"
            for j in range(E(evs + ".size()")[0]):
                if round(E(f"{evs}[{j}].:time")[0], 3) in {round(x, 3) for x in reverse}:
                    E(f"{evs}[{j}].:content_timeline.:reverse(true)")
    return ev


SECTIONS = [("Intro", 0, 32), ("Teaser", 32, 64), ("Breakdown 1", 64, 128), ("Build 1", 128, 160), ("Drop 1", 160, 224),
            ("Groove", 224, 256), ("Breakdown 2", 256, 288), ("Build 2", 288, 352), ("Drop 2", 352, 448),
            ("Falloff", 448, 480), ("Outro", 480, 512)]


def write_sections(track, notes, sections=SECTIONS):
    """One clip per section (only where the track plays), named '<section>'. Notes keep absolute beats."""
    clear(track)
    made = []
    for name, a, b in sections:
        ns = [(k, st - a, d, v) for k, st, d, v in notes if a <= st < b]
        if ns:
            midi_clip(track, a, b - a, ns, name=name)
            made.append(name)
    return made


DEMO_SAMPLES = os.path.join(REPO, "demo", "Mcp Future Bounce", "samples")


def sample(name, exts=("wav", "ogg", "flac", "aif", "aiff", "mp3")):
    """A file by its name (without extension): the user's libraries first (bitwig_files / BITWIG_LIBRARIES),
    then the repo demo's collected OGG samples. No machine-specific paths in scripts."""
    hits = s.find_files(name, list(exts), 20)
    stem = lambda f: os.path.splitext(os.path.basename(f))[0].lower()
    exact = [h for h in hits if stem(h) == name.lower()]
    if exact or hits:
        return (exact or hits)[0]
    for e in exts:
        cand = os.path.join(DEMO_SAMPLES, name + "." + e)
        if os.path.isfile(cand):
            return cand
    raise FileNotFoundError(f"{name!r}: not in your libraries (set BITWIG_LIBRARIES) nor in {DEMO_SAMPLES}")



def chroma_follow(track, keys="Chord Keys", bass=False):
    """Xynth Chroma as in-key fixer / colour-bass chorder via MIDI routing: chain becomes
    <sound> -> Note Receiver(keys track) -> Chroma (MIDI mode). Anything after an old Chroma is dropped (re-add it)."""
    D = f"{T(track)}.@mTarget.@v33.:device_chain.:devices"
    names_ = lambda: E(*[f"{D}[{i}].:device_name" for i in range(E(D + '.size()')[0])]) if E(D + '.size()')[0] else []
    while "Chroma" in names_() or "Note Receiver" in names_():
        n = names_(); s.delete_device(track, min(i for i, x in enumerate(n) if x in ("Chroma", "Note Receiver", "autochroma")))
        while len(names_()) > min(i for i, x in enumerate(n) if x in ("Chroma", "Note Receiver", "autochroma")):
            s.delete_device(track, len(names_()) - 1)
    s.note_receiver(track, keys)
    dev = s.insert_plugin(track, "Chroma", fmt="vst3")["device_index"]
    s.plugin_params(track, dev, set={"MIDI Enabled": 1.0, "High Quality": 1.0, "Color": 0.35, "Wet Gain": 0.3,   # light: heavy Chroma sounds fake
                                     "Expand Range": 0.0 if bass else 1.0})
    return dev


def normalize(f, peak_db=-1.0):
    """Peak-normalize a 16/24-bit PCM wav in place, so every grain source starts at the same level."""
    import wave, numpy as np
    w = wave.open(f); p = w.getparams(); raw = w.readframes(p.nframes); w.close()
    if p.sampwidth == 3:
        a = np.frombuffer(raw, np.uint8).reshape(-1, 3).astype(np.int32)
        x = a[:, 0] | a[:, 1] << 8 | a[:, 2] << 16; x = np.where(x >= 1 << 23, x - (1 << 24), x); full = 1 << 23
    else:
        x = np.frombuffer(raw, np.int16).astype(np.int32); full = 1 << 15
    pk = np.abs(x).max()
    if pk == 0:
        raise ValueError(f"{f} is silent")
    y = np.clip(np.round(x * (full * 10 ** (peak_db / 20) / pk)), -full, full - 1).astype(np.int32)
    if p.sampwidth == 3:
        y = y & 0xFFFFFF; out = np.stack([y & 255, y >> 8 & 255, y >> 16 & 255], 1).astype(np.uint8).tobytes()
    else:
        out = y.astype(np.int16).tobytes()
    w = wave.open(f, "wb"); w.setparams(p); w.writeframes(out); w.close()


def tune_sampler(track, key=69, sounding=None, scratch=496, attack_only=False):
    """Measure a Sampler track's real pitch on one test note and cancel the error with Pitch Transpose (fractional
    semitones), then re-measure. sounding = the pitch class the key should sound (default = key). Returns cents after."""
    import math, tempfile
    def measure():
        midi_clip(track, scratch, 8, [(key, 0, 4, 0.9)], name="tune test")
        f = os.path.join(tempfile.gettempdir(), f"tune_{track}.wav")
        s.render([track], scratch, scratch + 8, f, prefader=True); clear(track, scratch, scratch + 8)
        x, sr = read_wav(f)[:2]
        seg = x[:int(0.12 * sr)] if attack_only else x[int(0.15 * sr):int(1.4 * sr)]
        r = pitch(seg, sr)
        if not r:
            return None
        got = 69 + 12 * math.log2(r[0] / 440)
        return ((got - (sounding if sounding is not None else key)) * 100 + 600) % 1200 - 600
    cur = next((p["value"] for p in s.plugin_params(track, 0)["params"] if p["id"] == "TRANSPOSE"), 0.0)
    c = measure()
    if c is None:
        return None
    if any(abs(abs(c) - h) < 40 for h in (498, 702)):   # a 4th/5th = the detector caught a harmonic: don't "fix" it
        print(f"   {track}: {c:+.0f} cents looks like a harmonic misread - left unchanged, check by ear/spectrum")
        return round(c)
    if 10 < abs(c) <= 450:
        s.sampler(track, params={"Pitch Transpose": round(cur - c / 100, 2)})
        c = measure()
    return round(c)


# ---------------- botanica bake loop: source -> FX -> bake -> stretch/fade/chop -> (repeat) ----------------
def bake(track, a, b, out, fx=(), source=None, ac=None):
    """Render `track` beats a..b pre-fader through extra stock FX (inserted at the chain end, removed after) to `out`
    and peak-normalize it. source=<audio file>: put that file on the track at a first (use a free scratch area).
    ac=(autochroma preset, scale pitch classes): bake through autochroma with that preset (removed after)."""
    if source:
        audio_clip(track, [(source, 0, b - a)], a, b - a, name="bake src")
    D = f"{T(track)}.@mTarget.@v33.:device_chain.:devices"
    n0 = E(D + ".size()")[0]
    for d in fx:
        s.insert_plugin(track, d)
    if ac:                                                 # a grain FX on silence bakes its own noise: refuse
        dry = s.render([track], a, b, out, prefader=True)["rendered"][0]["integrated_lufs"]
        if dry < -60:
            raise ValueError(f"bake: {track} is silent at {a}-{b} ({dry} LUFS) - pick a window where it plays")
        autochroma_preset(track, ac[0], scale=ac[1])       # appended after n0 -> removed below
    try:
        s.render([track], a, b, out, prefader=True)
    finally:
        while E(D + ".size()")[0] > n0:
            s.delete_device(track, E(D + ".size()")[0] - 1)
        if source:
            clear(track, a, b)
    normalize(out)
    return out


def _wav_io(f):
    import wave
    w = wave.open(f); p = w.getparams(); raw = w.readframes(p.nframes); w.close()
    if p.sampwidth == 3:
        a = np.frombuffer(raw, np.uint8).reshape(-1, 3).astype(np.int32)
        x = a[:, 0] | a[:, 1] << 8 | a[:, 2] << 16; x = np.where(x >= 1 << 23, x - (1 << 24), x) / float(1 << 23)
    else:
        x = np.frombuffer(raw, np.int16) / 32768.0
    return x.reshape(-1, p.nchannels), p.framerate


def _wav_write(f, x, sr):
    import wave
    y = (np.clip(x, -1, 1) * 32767).astype(np.int16)
    w = wave.open(f, "wb"); w.setnchannels(y.shape[1]); w.setsampwidth(2); w.setframerate(sr); w.writeframes(y.tobytes()); w.close()
    return f


def file_cents(x, sr, win=0.25):
    """Median detune (cents from the nearest semitone) of a tonal file, over loud 1/4 s windows; None if unpitched."""
    import math
    m = x.mean(1) if x.ndim > 1 else x; w = int(win * sr); c = []
    for k in range(0, len(m) - w, w):
        if np.abs(m[k:k + w]).max() > 0.05:
            r = pitch(m[k:k + w], sr)
            if r:
                v = 69 + 12 * math.log2(r[0] / 440); c.append((v - round(v)) * 100)
    return float(np.median(c)) if len(c) >= 3 else None


def warp(src, out, speed=1.0, reverse=False, fade_in=0.0, fade_out=0.0, chop=None, bpm=150, gain_db=0.0, tune=False):
    """Shape a baked file: speed (varispeed: 2 = octave up + half length, 0.5 = octave down; tonal material only
    in powers of 2 so it stays in key; tune=True also cancels the source's detune), reverse, fades (beats), chop=(slice_beats, order) e.g. (0.25, [0,0,2,1,-1,3])
    where -1 is a rest - each slice gets 3 ms edges. Writes 16-bit wav."""
    x, sr = _wav_io(src)
    if tune:                                              # tonal source: varispeed its median detune back to 0 cents
        c = file_cents(x, sr)
        if c is not None and abs(c) > 8:
            speed *= 2 ** (-c / 1200)
    if speed != 1.0:
        n = int(len(x) / speed); idx = np.linspace(0, len(x) - 1, n)
        x = np.stack([np.interp(idx, np.arange(len(x)), x[:, c]) for c in range(x.shape[1])], 1)
    if reverse:
        x = x[::-1]
    spb = 60 / bpm * sr
    if chop:
        L = int(chop[0] * spb); e = max(1, int(0.003 * sr)); ramp = np.linspace(0, 1, e)[:, None]
        parts = []
        for k in chop[1]:
            seg = np.zeros((L, x.shape[1])) if k < 0 else x[k * L:(k + 1) * L].copy()
            if len(seg) < L:
                seg = np.vstack([seg, np.zeros((L - len(seg), x.shape[1]))])
            seg[:e] *= ramp; seg[-e:] *= ramp[::-1]
            parts.append(seg)
        x = np.vstack(parts)
    for beats, head in ((fade_in, True), (fade_out, False)):
        m = min(len(x), int(beats * spb))
        if m:
            r = np.linspace(0, 1, m)[:, None] ** 2
            if head: x[:m] *= r
            else: x[-m:] *= r[::-1]
    x *= 10 ** (gain_db / 20)
    return _wav_write(out, x, sr)


def fft_morph(a_file, b_file, out, alpha=(0.0, 1.0), n=2048):
    """FFT morph (spectral cross-fade): STFT magnitudes |A|^(1-x) * |B|^x with x ramping alpha[0] -> alpha[1] over
    the file, phase from whichever side weighs more. Render A and B from the SAME song window so both follow the same
    chords (in key). Vocal -> pad = the voice dissolves into the chord; vocal -> water = singing stream."""
    from scipy.signal import stft, istft
    (A, sr), (B, _) = _wav_io(a_file), _wav_io(b_file)
    L = min(len(A), len(B)); A, B = A[:L], B[:L]
    if A.shape[1] != B.shape[1]:
        A, B = (np.repeat(z, 2, 1) if z.shape[1] == 1 else z for z in (A, B))
    y = []
    for c in range(A.shape[1]):
        _, _, SA = stft(A[:, c], sr, nperseg=n, noverlap=3 * n // 4)
        _, _, SB = stft(B[:, c], sr, nperseg=n, noverlap=3 * n // 4)
        x = np.linspace(alpha[0], alpha[1], SA.shape[1])[None, :]
        mag = np.abs(SA) ** (1 - x) * np.abs(SB) ** x
        ph = np.where(x < 0.5, np.angle(SA), np.angle(SB))
        y.append(istft(mag * np.exp(1j * ph), sr, nperseg=n, noverlap=3 * n // 4)[1][:L])
    _wav_write(out, np.stack(y, 1), sr)
    normalize(out)
    return out


def autochroma_preset(track, preset, scale=None, device=None):
    """Load an autochroma (imagiro) .impreset onto `track`'s autochroma (inserted at the end if missing).
    scale = pitch classes (e.g. harmony.SCALE[chord]): every stream's pitch scale is set to it, so grains stay in key.
    Built from a real saved state (plugins.juce_vstpreset); a bad state crashes the plugin host -> s.plugin_health(True)."""
    import glob, re, plugins, tempfile
    root = os.path.join(os.environ["APPDATA"], "imagiro", "autochroma", "Presets")
    src = preset if os.path.isfile(preset) else next(iter(sorted(glob.glob(os.path.join(root, "**", f"*{preset}*.impreset"), recursive=True), key=len)), None)
    if not src:
        raise FileNotFoundError(preset)
    x = open(src, encoding="utf-8").read()
    if scale is not None:
        mask = "".join("1" if i in scale else "0" for i in range(12))
        x = re.sub(r'<scale notes="[01]*"', f'<scale notes="{mask}"', x)
    D = f"{T(track)}.@mTarget.@v33.:device_chain.:devices"
    n = E(D + ".size()")[0]; devs = E(*[f"{D}[{i}].:device_name" for i in range(n)]) if n else []
    devs = devs if isinstance(devs, list) else [devs]
    if device is None:
        if "autochroma" not in devs:
            s.insert_plugin(track, "autochroma", fmt="vst3"); devs.append("autochroma")
        device = devs.index("autochroma")
    s.projects("save")                                     # makes Bitwig write the plugin's current state file
    st = E(f"{D}[{device}].:device_contents.:last_saved_plugin_state_file_name")[0]
    tpl = os.path.join(os.environ["LOCALAPPDATA"], "Bitwig Studio", "plugin-states", st)
    dst = plugins.juce_vstpreset(tpl, x, os.path.join(tempfile.gettempdir(), "ac " + os.path.basename(src).replace(".impreset", ".vstpreset")))
    s.delete_device(track, device)
    return s.load_preset(track, dst, False)
