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
            E(f'tracks.getItemAt({new[0]}).name().set({json.dumps(name)})'); _time.sleep(0.3)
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
