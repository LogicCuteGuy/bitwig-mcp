"""Reference arrangement + writing analysis from audio.
Per 4 bars: energy, kick on beats, bass, hat density, music level, brightness trend (risers/filters).
Per drop: 16th-grid onset patterns of kick/bass, lead/music and hats (how the parts are written rhythmically).
Usage: python -I refarrange.py file ...   (uses refanalyze.py next to it; needs ffmpeg)"""
import sys, os
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import refanalyze as ra

SR, HOP = ra.SR, 128


def spec_env(m, lo, hi):
    return ra.band_env(m, lo, hi, HOP)


def onset(e):
    o = np.maximum(0, np.diff(np.log(e + 1e-9), prepend=np.log(e[0] + 1e-9)))
    return o


def analyze(path):
    x = ra.load(path); m = x.mean(1)
    bpm, on_all, fps0 = ra.tempo(m)
    beat = 60 / bpm; bar = 4 * beat
    phases = np.arange(0, beat, 0.005)
    comb = [on_all[((np.arange(0, len(on_all) / fps0 - beat, beat) + p) * fps0).astype(int)].sum() for p in phases]
    t0 = phases[int(np.argmax(comb))]
    fps = SR / HOP
    bands = {"kick": (40, 120), "bass": (120, 300), "music": (500, 4000), "hats": (6000, 11000)}
    env = {k: spec_env(m, *v) for k, v in bands.items()}
    ons = {k: onset(v) for k, v in env.items()}
    full = spec_env(m, 30, 11000)
    nb = int((len(m) / SR - t0) // bar)
    idx = lambda t: min(int(t * fps), len(full) - 1)
    rows, level = [], []
    for b in range(nb):
        ts = t0 + b * bar
        e = 10 * np.log10(full[idx(ts):idx(ts + bar)].mean() + 1e-12)
        level.append(e)
        kick_on = np.mean([ons["kick"][idx(ts + k * beat)] for k in range(4)])
        kick_off = np.mean([ons["kick"][idx(ts + (k + 0.5) * beat)] for k in range(4)])
        hats = sum(ons["hats"][idx(ts + j * beat / 4)] > 0.35 for j in range(16))
        bass = 10 * np.log10(env["bass"][idx(ts):idx(ts + bar)].mean() + 1e-12)
        mus = 10 * np.log10(env["music"][idx(ts):idx(ts + bar)].mean() + 1e-12)
        # brightness trend: hats-band share at bar end minus start (filter/riser)
        sh = lambda t: 10 * np.log10(env["hats"][idx(t):idx(t + beat)].mean() / (full[idx(t):idx(t + beat)].mean() + 1e-12) + 1e-12)
        rows.append((b, e, kick_on > 0.25 and kick_on > 2 * kick_off, bass, mus, hats, sh(ts + 3 * beat) - sh(ts)))
    top = np.percentile(level, 90)
    print(f"\n### {os.path.basename(path)}  {bpm:.0f} BPM  {nb} bars")
    print(" bars     energy  kick  bass  music  hats/16  bright-trend")
    for g in range(0, nb, 4):
        rs = rows[g:g + 4]
        e = np.mean([r[1] for r in rs]) - top
        k = sum(r[2] for r in rs)
        print(f" {g + 1:3d}-{g + len(rs):3d}  {e:6.1f}  {'K' * k:4s}  {np.mean([r[3] for r in rs]) - top:5.1f} {np.mean([r[4] for r in rs]) - top:6.1f}"
              f"   {np.mean([r[5] for r in rs]):4.1f}    {'rise' if np.mean([r[6] for r in rs]) > 2 else ('fall' if np.mean([r[6] for r in rs]) < -2 else '')}")
    drop = [r[0] for r in rows if r[1] > top - 3]
    print(" drop rhythm (16th grid, X strong x medium . none, | = beat):")
    for k in ("kick", "bass", "music", "hats"):
        prof = np.zeros(16)
        for b in drop:
            for j in range(16):
                prof[j] += ons[k][idx(t0 + b * bar + j * beat / 4)]
        prof /= max(prof.max(), 1e-9)
        s = "".join("X" if v > 0.6 else ("x" if v > 0.3 else ".") for v in prof)
        print(f"   {k:6s} " + " ".join(s[i:i + 4] for i in range(0, 16, 4)))


if __name__ == "__main__":
    for p in sys.argv[1:]:
        analyze(p)
