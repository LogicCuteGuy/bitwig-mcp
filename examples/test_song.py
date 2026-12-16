"""Build a short original test song in a NEW Bitwig project through Bitwig MCP, then arrange it.

C minor, 124 BPM. Scene 0 "Intro" (kick, hat, chords), scene 1 "Drop" (everything + lead).
Arrangement: Intro bars 1-4, Drop bars 5-12 (Drop played twice).
Run: python -I examples/test_song.py
"""
import json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from wigcompat import E, call, bitwig_device_uuid
from server import record_until, disarm_all

BPM, BAR = 124, 4.0
CHORDS = [[60, 63, 67], [56, 60, 63], [55, 58, 63], [58, 62, 65]]  # Cm Ab Eb/G Bb
BASS_ROOTS = [36, 32, 39, 34]
LEAD = [(0, 72, 2), (2, 75, 2), (4, 79, 4), (8, 77, 2), (10, 75, 2), (12, 72, 4),          # bar 1 (16ths: start, key, len)
        (16, 72, 2), (18, 75, 2), (20, 80, 4), (24, 79, 4), (28, 75, 4),
        (32, 74, 2), (34, 75, 2), (36, 79, 4), (40, 82, 4), (44, 79, 4),
        (48, 77, 4), (52, 75, 4), (56, 74, 4), (60, 74, 4)]


def track_names():
    return [t["name"] for t in call("get_levels")["tracks"]]


def new_track(name, device, kind="instrument"):
    before = track_names()
    E(f"app.create{'Instrument' if kind == 'instrument' else 'Effect'}Track(-1)")
    for _ in range(30):
        time.sleep(0.15)
        new = [n for n in track_names() if n not in before]
        if new:
            break
    E(f'track({json.dumps(new[0])}).name().set({json.dumps(name)})')
    time.sleep(0.3)
    if device:
        call("insert_device", track_name=name, bitwig_device=device, position="end")
    return name


def clip(track, slot, notes, length_beats=16):
    """notes: list of (step16, key, velocity, length_in_16ths)."""
    s = f"track({json.dumps(track)}).clipLauncherSlotBank()[{slot}]"
    E(f"{s}.createEmptyClip({int(length_beats)})")
    time.sleep(0.4)
    E(f"{s}.select()")
    time.sleep(0.4)
    assert E("clip.getTrack().name()")[0] == track, "cursor clip did not follow the slot"
    E("clip.setStepSize(0.25)")
    time.sleep(0.1)
    E(*[f"clip.setStep({x}, {k}, {v}, {d * 0.25})" for x, k, v, d in notes])
    time.sleep(0.3)


def bars(n, fn):
    return [note for b in range(n) for note in fn(b)]


def main():
    E('action("New").invoke()')
    time.sleep(3)
    ensure_engine()
    E(f"transport.tempo().value().setRaw({BPM})")
    default_tracks = track_names()
    print("new project, default tracks:", default_tracks)

    for name, dev in [("Kick", "v9 Kick"), ("Snare", "v9 Snare"), ("Hat", "v9 Hat Closed"), ("Clap", "v8 Clap"),
                      ("Bass", "Polysynth"), ("Chords", "Polysynth"), ("Lead", "FM-4")]:
        new_track(name, dev)
        print("track", name, "->", [d["name"] for d in call("list_devices_on_track", track_name=name)])
    call("insert_device", track_name="Chords", bitwig_device="Reverb", position="end")
    call("insert_device", track_name="Lead", bitwig_device="Delay-2", position="end")
    E('master.endOfDeviceChainInsertionPoint().insertBitwigDevice("%s")' % bitwig_device_uuid("Peak Limiter"))

    kick = bars(4, lambda b: [(b * 16 + i * 4, 36, 115, 1) for i in range(4)])
    hat = bars(4, lambda b: [(b * 16 + i * 4 + 2, 42, 90, 1) for i in range(4)])
    snare = bars(4, lambda b: [(b * 16 + 4, 38, 110, 1), (b * 16 + 12, 38, 110, 1)])
    clap = bars(4, lambda b: [(b * 16 + 12, 39, 100, 1)])
    chords = bars(4, lambda b: [(b * 16, k, 85, 15) for k in CHORDS[b]])
    bass = bars(4, lambda b: [(b * 16 + i * 2 + 1, BASS_ROOTS[b] + (12 if i % 4 == 3 else 0), 105, 1) for i in range(8)])
    lead = [(x, k, 100, d) for x, k, d in LEAD]

    for t, n in [("Kick", kick), ("Hat", hat), ("Chords", chords)]:   # scene 0: Intro
        clip(t, 0, n)
    for t, n in [("Kick", kick), ("Hat", hat), ("Snare", snare), ("Clap", clap),
                 ("Bass", bass), ("Chords", chords), ("Lead", lead)]:  # scene 1: Drop
        clip(t, 1, n)
    E('scenes[0].name().set("Intro")', 'scenes[1].name().set("Drop")')
    print("clips written")

    mix = {"Kick": (0, 0), "Snare": (-5, 0), "Hat": (-12, 0.25), "Clap": (-8, -0.15),
           "Bass": (-6, 0), "Chords": (-11, 0), "Lead": (-10, 0.1)}
    for t, (db, pan) in mix.items():
        call("set_track", track_name=t, volume_db=db, pan=pan)
    print("mixed")
    arrange()


SONG = {0: ["Kick", "Hat", "Chords"], 1: ["Kick", "Hat", "Snare", "Clap", "Bass", "Chords", "Lead"]}


def ensure_engine():
    """Only one open project has the audio engine; without it the transport does not run."""
    if not E("app.hasActiveEngine()")[0]:
        E("app.activateEngine()")
        for _ in range(60):
            time.sleep(0.5)
            if E("app.hasActiveEngine()")[0]:
                break
        time.sleep(3)  # plugins finish loading


def arrange():
    """Record each section into the arranger over its exact range (punch in/out), master muted.
    Launches only this song's slots, not whole scenes (other tracks may have clips in the same row)."""
    ensure_engine()
    rearm = disarm_all()
    sections = [(0, 0 * BAR, 4 * BAR), (1, 4 * BAR, 4 * BAR), (1, 8 * BAR, 4 * BAR)]
    E("master.mute().set(true)", 'transport.defaultLaunchQuantization().set("none")',
      "transport.isPunchInEnabled().set(true)", "transport.isPunchOutEnabled().set(true)")
    for scene, start, length in sections:
        E(f"transport.arrangerLoopStart().set({start})", f"transport.arrangerLoopDuration().set({length})",
          f"transport.playStartPosition().set({start})", "transport.isArrangerRecordEnabled().set(true)",
          *[f"track({json.dumps(t)}).clipLauncherSlotBank()[{scene}].launch()" for t in SONG[scene]], "transport.play()")
        record_until(start + length, length * 60 / BPM + 10)
        E("transport.stop()", "transport.isArrangerRecordEnabled().set(false)")
        time.sleep(0.4)
        print(f"recorded scene {scene} at bar {int(start / BAR) + 1}")
    E('action("switch_playback_to_arranger_for_all_tracks").invoke()', "transport.isPunchInEnabled().set(false)",
      "transport.isPunchOutEnabled().set(false)", 'transport.defaultLaunchQuantization().set("1")', "master.mute().set(false)",
      "transport.arrangerLoopStart().set(0)", f"transport.arrangerLoopDuration().set({12 * BAR})",
      "transport.playStartPosition().set(0)", *rearm)
    print("arranged: Intro 1-4, Drop 5-12")


if __name__ == "__main__":
    arrange() if sys.argv[1:] == ["arrange"] else main()
