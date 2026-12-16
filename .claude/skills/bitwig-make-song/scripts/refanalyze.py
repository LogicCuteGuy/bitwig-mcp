"""Analyze reference tracks: tempo, key, bar energy map (sections), per-section tonal balance & width, sidechain pump.
Usage: python -I refanalyze.py file1 [file2 ...]   (needs ffmpeg on PATH)"""
import subprocess, sys, json, os, shutil
import numpy as np
try:
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", ".."))
    from platformx import ffmpeg as _ffmpeg
except ImportError:
    _ffmpeg = lambda: shutil.which("ffmpeg") or "ffmpeg"

SR = 22050
KEYS = "C C# D D# E F F# G G# A A# B".split()
MAJ = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88])
MIN = np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17])


def load(path):
    raw = subprocess.run([_ffmpeg(), "-v", "quiet", "-i", path, "-ac", "2", "-ar", str(SR), "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).reshape(-1, 2)


def band_env(m, lo, hi, hop):
    n = 2048
    frames = np.lib.stride_tricks.sliding_window_view(m, n)[::hop] * np.hanning(n)
    spec = np.abs(np.fft.rfft(frames, axis=1)) ** 2
    fr = np.fft.rfftfreq(n, 1 / SR)
    return spec[:, (fr >= lo) & (fr < hi)].sum(1)


def tempo(m):
    hop = 256
    e = band_env(m, 30, 11000, hop)
    onset = np.maximum(0, np.diff(np.log(e + 1e-9)))
    onset -= onset.mean()
    ac = np.correlate(onset, onset, "full")[len(onset) - 1:]
    fps = SR / hop
    best = max(range(110, 181), key=lambda b: ac[int(round(60 / b * fps))] + 0.5 * ac[int(round(120 / b * fps))])
    # refine to 0.1 BPM
    cand = np.arange(best - 1, best + 1.01, 0.1)
    return float(max(cand, key=lambda b: np.interp(60 / b * fps, np.arange(len(ac)), ac))), onset, fps


def key(m):
    n = 8192
    frames = np.lib.stride_tricks.sliding_window_view(m, n)[::n // 2] * np.hanning(n)
    spec = np.abs(np.fft.rfft(frames, axis=1)).mean(0)
    fr = np.fft.rfftfreq(n, 1 / SR)
    chroma = np.zeros(12)
    ok = (fr > 60) & (fr < 4000)
    for f, a in zip(fr[ok], spec[ok]):
        chroma[int(round(12 * np.log2(f / 440) + 69)) % 12] += a
    sc = [(np.corrcoef(np.roll(prof, k), chroma)[0, 1], KEYS[k] + mode) for k in range(12) for prof, mode in ((MAJ, ""), (MIN, "m"))]
    return max(sc)[1]


def analyze(path):
    x = load(path)
    m = x.mean(1)
    bpm, onset, fps = tempo(m)
    beat = 60 / bpm
    # first strong downbeat: phase of the onset comb
    phases = np.arange(0, beat, 0.01)
    comb = [onset[(np.arange(0, len(onset) / fps - beat, beat) + p).astype(float).__mul__(fps).astype(int)].sum() for p in phases]
    t0 = phases[int(np.argmax(comb))]
    bar = 4 * beat
    nb = int((len(m) / SR - t0) // bar)
    rms = []
    bands = {"sub <60": (20, 60), "bass 60-250": (60, 250), "mid 250-2k": (250, 2000), "high 2-8k": (2000, 8000), "air >8k": (8000, 11000)}
    for b in range(nb):
        s = m[int((t0 + b * bar) * SR):int((t0 + (b + 1) * bar) * SR)]
        rms.append(20 * np.log10(np.sqrt(np.mean(s ** 2)) + 1e-9))
    rms = np.array(rms)
    hi = np.percentile(rms, 90)
    level = ["D" if r > hi - 3 else ("b" if r > hi - 7 else ".") for r in rms]   # D = drop-level, b = mid, . = quiet
    # sections = runs of the same level (min 2 bars)
    secs, cur, start = [], level[0], 0
    for i, l in enumerate(level + ["#"]):
        if l != cur:
            secs.append((cur, start, i - start)); cur, start = l, i
    secs = [s for s in secs if s[2] >= 2] or secs
    drop_bars = [i for i, l in enumerate(level) if l == "D"]
    def seg_stats(bars):
        if not bars:
            return {}
        idx = np.concatenate([np.arange(int((t0 + b * bar) * SR), int((t0 + (b + 1) * bar) * SR)) for b in bars])
        idx = idx[idx < len(m)]
        seg, st = m[idx], x[idx]
        f = np.abs(np.fft.rfft(seg[:SR * 30] * np.hanning(min(len(seg), SR * 30)))) ** 2
        fr = np.fft.rfftfreq(min(len(seg), SR * 30), 1 / SR)
        tot = f.sum()
        bal = {k: round(10 * np.log10(f[(fr >= a) & (fr < b)].sum() / tot + 1e-12), 1) for k, (a, b) in bands.items()}
        side = 20 * np.log10(np.sqrt(np.mean(((st[:, 0] - st[:, 1]) / 2) ** 2)) / (np.sqrt(np.mean(seg ** 2)) + 1e-12) + 1e-12)
        return {"balance_dB": bal, "side_vs_mid_dB": round(float(side), 1)}
    # sidechain pump: bass-band (60-250) and full-band level across the beat in drop bars
    pump = {}
    if drop_bars:
        hop = 128
        for name, (lo, hi_) in (("bass", (60, 250)), ("music 250-8k", (250, 8000))):
            e = band_env(m, lo, hi_, hop); fpsb = SR / hop
            prof = np.zeros(16); cnt = np.zeros(16)
            for b in drop_bars:
                for k in range(4):
                    bt = t0 + b * bar + k * beat
                    for j in range(16):
                        i = int((bt + j * beat / 16) * fpsb)
                        if i < len(e):
                            prof[j] += e[i]; cnt[j] += 1
            prof = 10 * np.log10(prof / np.maximum(cnt, 1) + 1e-12)
            pump[name] = {"depth_dB": round(float(prof.max() - prof.min()), 1),
                          "curve_dB": [round(float(v - prof.max()), 1) for v in prof]}
    return {"file": path.split("\\")[-1], "duration_s": round(len(m) / SR, 1), "bpm": round(bpm, 1), "key": key(m),
            "bars": nb, "energy_map": "".join(level),
            "sections": [{"level": l, "start_bar": s + 1, "bars": n} for l, s, n in secs],
            "drop": seg_stats(drop_bars), "quiet": seg_stats([i for i, l in enumerate(level) if l == "."]),
            "pump_in_drops": pump}


if __name__ == "__main__":
    for p in sys.argv[1:]:
        print(json.dumps(analyze(p), ensure_ascii=False))
