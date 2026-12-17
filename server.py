"""Bitwig MCP: stdio MCP server bridging to the Bitwig MCP extension (TCP 8417, length-prefixed JSON).

Stdlib only. Run: python -I server.py
"""
import fnmatch, json, os, re, socket, struct, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import platformx as px

HOST, PORT = "127.0.0.1", int(os.environ.get("BITWIG_MCP_PORT", "8417"))
BITWIG_DIR = px.BITWIG_DIR
FILE_ROOTS = [BITWIG_DIR, px.USER_DIR, px.BITWIG_DATA]
# Extra sample/pack folders of THIS user (Bitwig Settings > Locations), set in the MCP config: BITWIG_LIBRARIES="dir1;dir2".
# Bitwig's own folders (FILE_ROOTS) are always searched.
LIBRARIES = [d for d in re.split(r"[;]" if px.WINDOWS else r"[;:]", os.environ.get("BITWIG_LIBRARIES", "")) if d]  # ';' (or ':' on mac/linux)
INDEX = os.path.join(px.MCP_DATA, "file-index.json")
SKIP_DIRS = {"cache", "index", "plugin-states", "plugin-undo", "undo-history", "telemetry-data", "temp-projects", "jre"}
_index = None

_sock = None
_req_id = 0


def _recv(n):
    buf = b""
    while len(buf) < n:
        chunk = _sock.recv(n - len(buf))
        if not chunk:
            raise ConnectionError("Bitwig closed the connection")
        buf += chunk
    return buf


BITWIG_EXE = px.BITWIG_EXE
AUTO_RELAUNCH = os.environ.get("BITWIG_AUTO_RELAUNCH", "1") != "0"
STATE = os.path.join(px.MCP_DATA, "state.json")
bitwig_running = px.bitwig_running


def last_project():
    try:
        p = json.load(open(STATE)).get("last_project")
        return p if p and os.path.isfile(p) else None
    except (OSError, ValueError):
        return None


def remember_project(path):
    os.makedirs(os.path.dirname(STATE), exist_ok=True)
    st = {}
    if os.path.exists(STATE):
        try:
            st = json.load(open(STATE))
        except ValueError:
            pass
    st["last_project"] = path
    json.dump(st, open(STATE, "w"))


def launch_bitwig(project=None, wait_s=180):
    """Start Bitwig (optionally opening a project) and wait until the MCP extension answers."""
    px.launch(project)
    t0 = time.time()
    while time.time() - t0 < wait_s:
        try:
            c = socket.create_connection((HOST, PORT), timeout=2); c.close()
            time.sleep(8)  # let the extension and project finish loading
            global _sock
            _sock = None
            try:
                _activate_engine()
            except Exception:
                pass
            return {"launched": True, "project": project, "took_s": round(time.time() - t0, 1)}
        except OSError:
            time.sleep(2)
    raise TimeoutError(f"Bitwig did not come up within {wait_s} s")


def bitwig(op, exprs, depth=1):
    """Send one request to the extension, reconnecting once if the socket is stale."""
    global _sock, _req_id
    _req_id += 1
    msg = json.dumps({"id": _req_id, "op": op, "exprs": exprs, "depth": depth}).encode()
    for attempt in (0, 1):
        try:
            if _sock is None:
                _sock = socket.create_connection((HOST, PORT), timeout=30)
                time.sleep(0.5)  # Bitwig attaches the receive callback asynchronously; earlier data is dropped
            _sock.sendall(struct.pack(">I", len(msg)) + msg)
            (n,) = struct.unpack(">I", _recv(4))
            res = json.loads(_recv(n))
            if "error" in res:
                raise RuntimeError(res["error"])
            return res["results"]
        except (OSError, ConnectionError) as e:
            _sock = None
            if attempt == 0 and AUTO_RELAUNCH and not bitwig_running():
                launch_bitwig(last_project())  # Bitwig crashed or was closed: start it again and retry once
                continue
            if attempt:
                raise RuntimeError(
                    f"Cannot reach Bitwig on port {PORT} ({e}). Is Bitwig running with the controller "
                    "'LogicCuteGuy > Bitwig MCP' added in Settings > Controllers?") from None


ROOTS_DOC = """Roots: host, app, transport, arranger, mixer, groove, project, detail, tracks (flat bank of 128 incl. groups),
fx (effect/return tracks), master, scenes, cursorTrack, cursorDevice (selected device), remote (its remote-control page),
devices (device bank of cursorTrack), siblings, layers, drumPads, trackDevices[i] (device bank of tracks[i]),
clip / aclip (launcher / arranger cursor clip), browser (popup browser), lastClicked, params (ALL params of cursorDevice:
id -> name/value/display), meters (peak 0-127 per track/fx/master), notes / arrangerNotes (notes of the cursor clips),
track("Name"), fxTrack("Name"), action("id").
Address tracks by name: the flat `tracks` bank also lists return tracks and Master (last), and new tracks are inserted after the selected one, so indices shift.
Syntax: chain of name / name(args) / [index]; args are JSON; {"$":"expr"} passes another expression's result.
Examples:
  transport.play()            transport.tempo().value().setRaw(128)      tracks[0].volume().set(0.7)
  track("Bass").mute().set(true)   track("Bass").sendBank()[0].set(0.5)    trackDevices[2][0].isEnabled().toggle()
  cursorDevice.selectDevice({"$":"trackDevices[3][1]"})   cursorDevice.setDirectParameterValueNormalized("CONTENTS/ROOT_GENERIC_MODULE/PID1", 0.5, 1)
  tracks[0].endOfDeviceChainInsertionPoint().insertFile("C:/.../preset.bwpreset")   action("Save").invoke()
  Plugins with no exposed parameters (e.g. Roland SRX): pick patches with MIDI, sent into the track's instrument:
  track("Piano").sendMidi(0xB0, 0, 0) (bank MSB)  track("Piano").sendMidi(0xC0, 5, 0) (program 6)  sendMidi(0xB0, 74, 90) (any CC)
  or save the patch once as a .bwpreset and load it with insertFile / replaceDeviceInsertionPoint().insertFile(...).
  app.createInstrumentTrack(-1)   clip.setStep(0, 60, 100, 0.25)   tracks[1].clipLauncherSlotBank()[0].launch()
Values are read from Bitwig's cache: after a change, read again (wait_ms) to see the new value.

FULL CONTROL: Bitwig's internal document model (everything the UI can do, by the stable names saved in .bwproject):
  X.::  every member of X (values, child objects, "command")      X.:?  every command with its parameters
  X.:name  read a member        X.:name(args)  run a command, or set a property (one arg); undoable like a UI edit
  Edits run on Bitwig's event thread right after the call; bitwig_eval waits and returns their result.
  X can be an API object (track("Bass"), devices, clips) or a model object. Model args: {"$":"expr"}; null for an
  optional editor_selection.
  Arranger: L = track("Bass").:main_note_clip_lane (audio tracks: same name), TL = L.:arrangement_timeline
    TL.:events  arranger clips (each .:time .:duration .:is_muted .:displayed_title, settable)
    track("Bass").:insert_instrument_clip_on_arranger_command(64, 8)   (audio: insert_audio_clip_on_arranger_command)
    TL.:events[0].:time(32)  move     TL.:events[0].:duration(16)  resize     L.:erase_arranger_clip_time_range(32, 48, null)  delete
    TL.:events[0].:insert_note_command(0, 60, 1.5, 0.25, 0.8)   channel, key, start (beats in clip), length, velocity
    TL.:events[0].:insert_note_pattern_with_additional_params([lens],[vels],[starts],[chans],[keys], null)
    TL.:slice_clips_in_place([16, 24], null)  split    TL.:events[0].:transpose_clip(12)
  Automation: track("Bass").:insert_decimal_automation_point_command({"$":"<value atom>"}, beat, value, null)
  Explore anything with .:: and .:?; raw Java: X.@field X.!method(args) X.@@ X.!! cls("name"), $var = expr."""

TOOLS = [
    {"name": "bitwig_eval",
     "description": "Run expressions against the full Bitwig Studio controller API (read or control anything). " + ROOTS_DOC,
     "inputSchema": {"type": "object", "properties": {
         "exprs": {"type": "array", "items": {"type": "string"}, "description": "Expressions, run in order."},
         "depth": {"type": "integer", "default": 1, "description": "How deep to serialize returned objects (0 = bare value, 2+ includes sub-banks)."},
         "read_after": {"type": "array", "items": {"type": "string"}, "description": "Expressions to read after wait_ms, to see the result of changes."},
         "wait_ms": {"type": "integer", "default": 200}},
         "required": ["exprs"]}},
    {"name": "bitwig_describe",
     "description": "List the interfaces and every method (with argument types) of the object an expression returns. Use it to discover the API, e.g. 'transport', 'tracks[0]', 'cursorDevice', 'browser'.",
     "inputSchema": {"type": "object", "properties": {"expr": {"type": "string"}}, "required": ["expr"]}},
    {"name": "bitwig_actions",
     "description": "List Bitwig's application actions (every menu command and shortcut) as id/name/category, filtered by a case-insensitive substring. Run one with bitwig_eval 'action(\"<id>\").invoke()'.",
     "inputSchema": {"type": "object", "properties": {"filter": {"type": "string", "default": ""}}}},
    {"name": "bitwig_snapshot",
     "description": "Overview of the open project: project name, transport, all tracks with mixer state and devices, return tracks, master, selected device with all its parameters, peak meters.",
     "inputSchema": {"type": "object", "properties": {}}},
    {"name": "bitwig_files",
     "description": "Search the sample/preset library: Bitwig install, the Bitwig user folder, installed Bitwig packs and the "
                    "the user's sample folders (BITWIG_LIBRARIES). Every word must appear in the path ('kick 909', "
                    "'cymatics snare'); words with * or ? glob the file name ('*124*'). ext filters by type (['wav'], ['mid'], "
                    "['bwpreset']). The first call builds a cached index (~20 s); pass refresh=true after adding samples.\n"
                    "Load a result with bitwig_eval:\n"
                    "  MIDI file: use bitwig_import_midi (insertFile on a .mid opens a tempo dialog Bitwig waits on)\n"
                    "  audio clip into a launcher slot: track(\"Drums\").clipLauncherSlotBank()[0].replaceInsertionPoint().insertFile(\"<path>\")\n"
                    "  sample (becomes a Sampler) or preset onto a track: track(\"X\").endOfDeviceChainInsertionPoint().insertFile(\"<path>\")\n"
                    "  sample onto a drum pad: select the Drum Machine as cursorDevice, then drumPads[36].insertionPoint().insertFile(\"<path>\")",
     "inputSchema": {"type": "object", "properties": {
         "query": {"type": "string"}, "ext": {"type": "array", "items": {"type": "string"}},
         "limit": {"type": "integer", "default": 50}, "refresh": {"type": "boolean", "default": False}},
         "required": ["query"]}},
    {"name": "bitwig_analyze_audio",
     "description": "Analyze an audio file (bounce, export, recording, sample): integrated LUFS, loudness range, true peak, sample peak, RMS, crest factor, DC offset, stereo correlation, side/mid ratio, spectral centroid and octave-band spectrum.",
     "inputSchema": {"type": "object", "properties": {
         "path": {"type": "string"}, "start": {"type": "number", "description": "seconds"}, "duration": {"type": "number", "description": "seconds"}},
         "required": ["path"]}},
    {"name": "bitwig_capture",
     "description": "Record N seconds of what Bitwig is playing (speaker loopback) and analyze it like bitwig_analyze_audio. Start playback first (transport.play()); solo a track via bitwig_eval to measure that track alone.",
     "inputSchema": {"type": "object", "properties": {"seconds": {"type": "number", "default": 10},
         "device": {"type": "string", "description": "Part of a device name: a recording input that carries Bitwig's output (e.g. 'VBMatrix Out 4'), or an output device to loopback. Default: Windows default speaker."}}}},
    {"name": "bitwig_place_audio",
     "description": "Put an audio file straight onto an audio track's arranger timeline (instant, undoable, no recording): track (name), file (a path, or a library search like 'cymatics top loop 124'), start and length in beats. The sample fills the length.",
     "inputSchema": {"type": "object", "properties": {
         "track": {"type": "string"}, "file": {"type": "string"},
         "start": {"type": "number"}, "length": {"type": "number"}}, "required": ["track", "file", "start", "length"]}},
    {"name": "bitwig_place_clip",
     "description": "Put a launcher clip onto the arranger timeline: track (name), slot (launcher slot index), start and length in beats (bar 5 in 4/4 = beat 16). Exact independent copy (notes incl. expressions, audio incl. stretch, clip settings), looped over length; instant, undoable, no recording. Make the clip first with createEmptyClip + clip.setStep, or bitwig_import_midi(slot=...).",
     "inputSchema": {"type": "object", "properties": {
         "track": {"type": "string"}, "slot": {"type": "integer", "default": 0},
         "start": {"type": "number"}, "length": {"type": "number"}}, "required": ["track", "start", "length"]}},
    {"name": "bitwig_render",
     "description": "Offline-render the arrangement to WAV in the background (no dialog, no playback, no recording; uses Bitwig's own render engine at project bit depth): tracks (names, 'Master' = the mix; several = stems in one pass), start/end in beats, out = a .wav path (one track) or a folder (several). Returns the files with LUFS/true peak.",
     "inputSchema": {"type": "object", "properties": {
         "tracks": {"type": "array", "items": {"type": "string"}, "default": ["Master"]},
         "start": {"type": "number"}, "end": {"type": "number"}, "out": {"type": "string"},
         "prefader": {"type": "boolean", "default": False, "description": "tap before the fader (tracks routed by PRE sends have -inf faders)"}},
         "required": ["start", "end"]}},
    {"name": "bitwig_load_preset",
     "description": "Load a plugin/device preset onto a track: Serum 2 .SerumPreset (converted to plugin state, works in the background), .vstpreset (any VST3: Serum 2, Kontakt, Diva...), .bwpreset (Bitwig devices). preset = a path or a search (Serum 2 preset library first, then sample libraries), e.g. 'naughty bounce' or 'pluck'. replace=true (default) replaces the track's first device (the instrument); false appends.",
     "inputSchema": {"type": "object", "properties": {"track": {"type": "string"}, "preset": {"type": "string"},
         "replace": {"type": "boolean", "default": True}}, "required": ["track", "preset"]}},
    {"name": "bitwig_plugin_params",
     "description": "Read or set ANY parameter of a device on a track ('Master' ok), by name: plugins (all of Serum 2's ~520 params, any VST3/CLAP; set values are normalized 0..1, returns display text) and Bitwig stock devices (set raw values in the parameter's unit, e.g. Saturator Drive in dB, Filter Frequency as pitch; returns value + unit). device = chain index (0 = first), filter = name substring.",
     "inputSchema": {"type": "object", "properties": {"track": {"type": "string"}, "device": {"type": "integer", "default": 0},
         "filter": {"type": "string", "default": ""}, "set": {"type": "object"}}, "required": ["track"]}},
    {"name": "bitwig_insert_plugin",
     "description": "Insert a device onto a track ('Master' ok) by name. Order: Bitwig STOCK devices (Saturator, EQ+, Compressor, Reverb, Filter, Tool... 150+), then CLAP, then VST3, then VST2 (64-bit, then 32-bit). AU (macOS) is listed only - Bitwig's API can't insert AUs. format = 'stock'|'clap'|'vst3'|'vst2' forces one. Prefer stock; use plugins when stock can't make the sound. Set parameters with bitwig_plugin_params. list=true returns matches with format and bits.",
     "inputSchema": {"type": "object", "properties": {"track": {"type": "string"}, "plugin": {"type": "string"},
         "index": {"type": "integer", "description": "0 = start of chain; default end"}, "list": {"type": "boolean", "default": False},
         "format": {"type": "string", "description": "stock|clap|vst3|vst2 (default: best by the order above)"}},
         "required": ["plugin"]}},
    {"name": "bitwig_mix",
     "description": "Mixer for a track or group ('Master' ok): output (route the track/group into another track, FX bus or group, e.g. 'SideChain', 'LEADS', 'Master' - real routing), volume_db, pan (-1..1), mute, solo, sends = {bus name: {db, mode: 'PRE'|'POST'|'AUTO', enabled}}. Returns the resulting mixer state.",
     "inputSchema": {"type": "object", "properties": {"track": {"type": "string"}, "output": {"type": "string"}, "volume_db": {"type": ["number", "null"]},
         "pan": {"type": "number"}, "mute": {"type": "boolean"}, "solo": {"type": "boolean"}, "sends": {"type": "object"}},
         "required": ["track"]}},
    {"name": "bitwig_automation",
     "description": "Write arranger automation on a track/group mixer ('volume', 'pan', 'send:<bus>' e.g. 'send:Reverb' for throws) or any device parameter: track, device index, param (name or id, e.g. 'Frequency'/'CUTOFF' on a Bitwig Filter, 'Depth' on OTT, any Serum 2 param), points = [[beat, value], ...]. Value is the parameter's raw value for Bitwig devices (see bitwig_plugin_params/describe; Filter cutoff is a pitch: 47 ~ 120 Hz, 84 ~ 1 kHz) and 0..1 for plugins. Ramps with optional curvature per point (or step=true); clear=true replaces old points.",
     "inputSchema": {"type": "object", "properties": {"track": {"type": "string"}, "device": {"type": "integer", "default": 0},
         "param": {"type": "string"}, "points": {"type": "array", "items": {"type": "array", "items": {"type": "number"}},
             "description": "[[beat, value], ...] or [[beat, value, curve], ...]; value in display units (Hz, dB, 0..1); curve -1..1 bends the segment after the point (0 = straight)"},
         "curve": {"type": "number", "default": 0, "description": "default curvature for points without one"},
         "step": {"type": "boolean", "default": False, "description": "hold/step instead of ramps"},
         "clear": {"type": "boolean", "default": False, "description": "delete existing automation of this parameter first"}},
         "required": ["track", "param", "points"]}},
    {"name": "bitwig_groove",
     "description": "Global groove: enabled, shuffle (0..1; 0.35 ~ 58% swing on 16ths), rate ('1/8'|'1/16'), accent (0..1). Applies to clips with shuffle on (default). Returns the state.",
     "inputSchema": {"type": "object", "properties": {"enabled": {"type": "boolean"}, "shuffle": {"type": "number"},
         "rate": {"type": "string"}, "accent": {"type": "number"}}}},
    {"name": "bitwig_projects",
     "description": "Projects & recovery: action = list (open projects, active, modified, engine) | open (path) | switch (name) | save (current; path = save as) | close (name; saves first unless discard) | new | engine (activate audio engine) | recovery (list auto-backups / temp recovery projects, newest first) | recover (path from recovery). Several projects can be open; every other tool works on the ACTIVE one, so switch first. If Bitwig crashed, any tool relaunches it, reopens the last saved project and activates the engine.",
     "inputSchema": {"type": "object", "properties": {"action": {"type": "string"}, "path": {"type": "string"},
         "name": {"type": "string"}, "discard": {"type": "boolean", "default": False}}, "required": ["action"]}},
    {"name": "bitwig_group",
     "description": "Put tracks into a new group track and name it (tracks=['Kick','Clap','Snare'], name='DRUMS'), or move them into an existing group (into='PERC'). ungroup=name dissolves a group. Route the group with bitwig_mix(track=group, output=bus).",
     "inputSchema": {"type": "object", "properties": {"tracks": {"type": "array", "items": {"type": "string"}},
         "name": {"type": "string"}, "into": {"type": "string"}, "ungroup": {"type": "string"}}}},
    {"name": "bitwig_collect",
     "description": "Collect every sample the active project uses (audio clips + Sampler devices) into dest folder (default: '<project folder>/samples'), converting to ogg/flac/wav (ogg = small, for demos) and re-pointing the project's file references to the copies. Then save and reopen the project so the engine loads the new files.",
     "inputSchema": {"type": "object", "properties": {"dest": {"type": "string"}, "format": {"type": "string", "default": "ogg"},
         "quality": {"type": "number", "default": 6}}}},
    {"name": "bitwig_import_midi",
     "description": "Import a MIDI file as a clip without Bitwig's import dialog (insertFile on a .mid pops up 'Import Tempo Automation' and blocks): track (instrument track name), file (path or library search), start (beats, arranger) or slot (launcher slot index). All notes of all MIDI tracks/channels go into one clip, length rounded up to whole bars. tempo=true also sets the project tempo from the file.",
     "inputSchema": {"type": "object", "properties": {"track": {"type": "string"}, "file": {"type": "string"},
         "start": {"type": "number", "default": 0}, "slot": {"type": "integer"}, "tempo": {"type": "boolean", "default": False}},
         "required": ["track", "file"]}},
    {"name": "bitwig_read_project",
     "description": "Read a project file without opening it: .dawproject gives the full structure (tracks, devices, clips, notes, automation); .bwproject gives referenced files, plugins and every text field (track/device names, parameter ids).",
     "inputSchema": {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]}},
]


def snapshot():
    keys = ["project", "transport", "tracks", "fx", "master", "cursorTrack", "cursorDevice", "params", "meters", "devices"]
    exprs = ["app.projectName()", "transport", "tracks", "fx", "master", "cursorTrack.name()", "cursorDevice", "params", "meters"]
    vals = bitwig("eval", exprs, depth=1)
    out = dict(zip(keys, vals))
    # Device names per existing track, cheap to read and the most useful part for analysis.
    n = len(out["tracks"].get("items", [])) if isinstance(out["tracks"], dict) else 0
    idx = [t["index"] for t in out["tracks"]["items"]] if n else []
    devs = bitwig("eval", [f"trackDevices[{i}]" for i in idx], depth=1)
    for t, d in zip(out["tracks"]["items"], devs):
        t["devices"] = [{"name": x.get("name"), "enabled": x.get("isEnabled"), "plugin": x.get("isPlugin"), "type": x.get("deviceType")}
                        for x in (d.get("items", []) if isinstance(d, dict) else []) if isinstance(x, dict)]
    return out


def file_index(refresh=False):
    """All files under FILE_ROOTS + LIBRARIES, cached on disk (a full walk of a big sample library takes ~20 s)."""
    global _index
    if _index is not None and not refresh:
        return _index
    if not refresh and os.path.isfile(INDEX):
        with open(INDEX, encoding="utf-8") as fh:
            _index = json.load(fh)
        return _index
    files = []
    for root in FILE_ROOTS + LIBRARIES:
        for d, dirs, names in os.walk(root):
            dirs[:] = [x for x in dirs if x.lower() not in SKIP_DIRS]
            files += [os.path.join(d, n) for n in names]
    os.makedirs(os.path.dirname(INDEX), exist_ok=True)
    with open(INDEX, "w", encoding="utf-8") as fh:
        json.dump(files, fh)
    _index = files
    return files


def find_files(query, ext=None, limit=50, refresh=False):
    """Every word of query must appear in the path (case-insensitive); words with * or ? glob the file name."""
    words = query.lower().replace("\\", "/").split()
    exts = {"." + e.lower().lstrip(".") for e in (ext or [])}
    out = []
    for f in file_index(refresh):
        low = f.lower().replace("\\", "/")
        if exts and os.path.splitext(low)[1] not in exts:
            continue
        name = low.rsplit("/", 1)[-1]
        if all(fnmatch.fnmatch(name, w) if any(c in w for c in "*?") else w in low for w in words):
            out.append(f)
            if len(out) >= limit:
                break
    return out


def _ffmpeg():
    return px.ffmpeg()
BANDS = [31.5, 63, 125, 250, 500, 1000, 2000, 4000, 8000, 16000]  # octave centres, Hz


def analyze_audio(path, start=None, duration=None):
    """Loudness (EBU R128 via ffmpeg) + level, stereo and octave-band spectrum (numpy) of an audio file."""
    import re, subprocess
    import numpy as np
    if not os.path.isfile(path):
        raise FileNotFoundError(path)
    cut = (["-ss", str(start)] if start else []) + (["-t", str(duration)] if duration else [])
    run = lambda args: subprocess.run([_ffmpeg(), "-hide_banner", "-nostats", *cut, "-i", path, *args],
                                      capture_output=True, check=True)
    log = run(["-af", "ebur128=peak=true", "-f", "null", "-"]).stderr.decode(errors="replace")
    summary = log[log.rfind("Summary:"):]
    num = lambda key: (lambda m: float(m.group(1)) if m and m.group(1) != "-inf" else None)(re.search(key + r":\s+(-?[\d.]+|-inf)", summary))
    sr = 48000
    pcm = np.frombuffer(run(["-f", "f32le", "-ac", "2", "-ar", str(sr), "-"]).stdout, dtype=np.float32).reshape(-1, 2)
    if not len(pcm):
        raise ValueError("no audio decoded")
    db = lambda x: round(float(20 * np.log10(max(x, 1e-12))), 2)
    mono, side = pcm.mean(axis=1), (pcm[:, 0] - pcm[:, 1]) / 2
    peak, rms = float(np.abs(pcm).max()), float(np.sqrt((pcm ** 2).mean()))
    l, r = pcm[:, 0] - pcm[:, 0].mean(), pcm[:, 1] - pcm[:, 1].mean()
    corr = float((l * r).sum() / max(np.sqrt((l ** 2).sum() * (r ** 2).sum()), 1e-12))
    # Average power spectrum over 8192-sample Hann frames (Welch).
    n = 8192
    frames = mono[: len(mono) // n * n].reshape(-1, n) if len(mono) >= n else np.pad(mono, (0, n - len(mono)))[None]
    spec = (np.abs(np.fft.rfft(frames * np.hanning(n), axis=1)) ** 2).mean(axis=0)
    freqs = np.fft.rfftfreq(n, 1 / sr)
    total = spec.sum() or 1e-12
    bands = {f"{c:g}Hz": round(float(10 * np.log10(max(spec[(freqs >= c / 2 ** .5) & (freqs < c * 2 ** .5)].sum() / total, 1e-12))), 1)
             for c in BANDS}
    return {
        "duration_s": round(len(pcm) / sr, 2),
        "integrated_lufs": num("I"), "loudness_range_lu": num("LRA"), "true_peak_dbtp": num("Peak"),
        "sample_peak_dbfs": db(peak), "rms_dbfs": db(rms), "crest_db": round(db(peak) - db(rms), 2),
        "dc_offset": round(float(pcm.mean()), 5), "stereo_correlation": round(corr, 3),
        "side_to_mid_db": round(db(float(np.sqrt((side ** 2).mean()))) - db(float(np.sqrt((mono ** 2).mean()))), 2),
        "spectral_centroid_hz": round(float((freqs * spec).sum() / total)),
        "octave_bands_db_rel_total": bands,
    }


def capture(seconds, device=None):
    """Record what Bitwig plays, then analyze it.

    device: part of a device name. Recording inputs are searched first (e.g. "VBMatrix Out 4" when Bitwig plays
    through VB-Matrix ASIO), then output devices via loopback. Default: loopback of the Windows default speaker.
    """
    import tempfile, wave
    import numpy as np
    try:
        import soundcard as sc
    except ImportError:
        raise RuntimeError("Live capture needs the 'soundcard' package: python -m pip install soundcard") from None
    src = sc.get_microphone(id=str(sc.default_speaker().name), include_loopback=True)
    if device:
        d = device.lower()
        mic = next((x for x in sc.all_microphones() if d in x.name.lower()), None)
        spk = next((x for x in sc.all_speakers() if d in x.name.lower()), None)
        if mic is None and spk is None:
            raise ValueError(f"no device matching {device!r}. inputs: {[x.name for x in sc.all_microphones()]}, "
                             f"outputs: {[x.name for x in sc.all_speakers()]}")
        src = mic or sc.get_microphone(id=str(spk.name), include_loopback=True)
    with src.recorder(samplerate=48000, channels=2) as rec:
        data = rec.record(numframes=int(48000 * seconds))
    path = os.path.join(tempfile.gettempdir(), "bitwig_mcp_capture.wav")
    with wave.open(path, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(48000)
        w.writeframes((np.clip(data, -1, 1) * 32767).astype("<i2").tobytes())
    return {"file": path, **analyze_audio(path)}


def read_project(path):
    """.dawproject: full XML summary. .bwproject: metadata, referenced files and every string value in order."""
    import re, zipfile
    import xml.etree.ElementTree as ET
    if path.lower().endswith(".dawproject"):
        with zipfile.ZipFile(path) as z:
            root = ET.fromstring(z.read("project.xml"))
            meta = ET.fromstring(z.read("metadata.xml")) if "metadata.xml" in z.namelist() else None

        def el(e, depth=0):
            d = {k: v for k, v in e.attrib.items()}
            kids = [el(c, depth + 1) for c in e]
            if kids:
                d["children"] = kids
            return {e.tag: d} if d else e.tag
        return {"metadata": {c.tag: c.text for c in meta} if meta is not None else {}, "project": el(root)}
    d = open(path, "rb").read()
    if not d.startswith(b"BtWg"):
        raise ValueError("not a Bitwig project file")
    # Strings are stored as type 0x08 + big-endian u32 length + UTF-8 bytes.
    strings = []
    for m in re.finditer(rb"\x08\x00\x00([\x00-\x0f].)", d, re.S):
        n = int.from_bytes(m.group(1), "big")
        s = d[m.end(): m.end() + n]
        if 0 < n < 4096 and len(s) == n:
            try:
                t = s.decode("utf-8")
            except UnicodeDecodeError:
                continue
            if t.isprintable():
                strings.append(t)
    files = sorted({s for s in strings if re.search(r"\.(wav|aif+|flac|mp3|ogg|bwpreset|bwimpulse|bwclip|mid|vstpreset|bwsample|multisample)$", s, re.I)})
    plugins = sorted({s for s in strings if re.search(r"\.(vst3|clap|dll)$", s, re.I)})
    return {"file": path, "size": len(d), "referenced_files": files, "plugins": plugins,
            "note": "Bitwig's .bwproject is a private binary format: values below are every text field in file order "
                    "(track, device, parameter ids, names). For a full structured read, export File > Export > DAWproject "
                    "and read the .dawproject, or open the project and use bitwig_snapshot.",
            "strings": strings}


def call_tool(name, a):
    if name == "bitwig_analyze_audio":
        return analyze_audio(a["path"], a.get("start"), a.get("duration"))
    if name == "bitwig_capture":
        return capture(float(a.get("seconds", 10)), a.get("device"))
    if name == "bitwig_read_project":
        return read_project(a["path"])
    if name == "bitwig_eval":
        res = {"results": wait_writes(bitwig("eval", a["exprs"], a.get("depth", 1)))}
        if a.get("read_after"):
            time.sleep(a.get("wait_ms", 200) / 1000)
            res["read_after"] = bitwig("eval", a["read_after"], a.get("depth", 1))
        return res
    if name == "bitwig_describe":
        return bitwig("describe", [a["expr"]])[0]
    if name == "bitwig_actions":
        f = a.get("filter", "").lower()
        acts = bitwig("eval", ["app.getActions()"])[0]
        return [x for x in acts if f in json.dumps(x).lower()]
    if name == "bitwig_snapshot":
        return snapshot()
    if name == "bitwig_files":
        return find_files(a["query"], a.get("ext"), a.get("limit", 50), a.get("refresh", False))
    if name == "bitwig_place_audio":
        return place_audio(a["track"], a["file"], a["start"], a["length"])
    if name == "bitwig_render":
        return render(a.get("tracks") or ["Master"], float(a["start"]), float(a["end"]), a.get("out"), a.get("prefader", False))
    if name == "bitwig_load_preset":
        return load_preset(a["track"], a["preset"], a.get("replace", True))
    if name == "bitwig_plugin_params":
        return plugin_params(a["track"], int(a.get("device", 0)), a.get("filter", ""), a.get("set"))
    if name == "bitwig_insert_plugin":
        return insert_plugin(a.get("track"), a["plugin"], a.get("index"), a.get("list", False),
                             a.get("format") or ("vst3" if a.get("vst3") else None))
    if name == "bitwig_mix":
        return mix(a["track"], a.get("volume_db", "keep"), a.get("pan"), a.get("mute"), a.get("solo"), a.get("sends"), a.get("output"))
    if name == "bitwig_automation":
        return automation(a["track"], int(a.get("device", 0)), a["param"], a["points"], a.get("curve", 0.0), a.get("step", False), a.get("clear", False))
    if name == "bitwig_groove":
        return groove(a.get("enabled"), a.get("shuffle"), a.get("rate"), a.get("accent"))
    if name == "bitwig_projects":
        return projects(a["action"], a.get("path"), a.get("name"), a.get("discard", False))
    if name == "bitwig_group":
        return group(a.get("tracks"), a.get("name"), a.get("ungroup"), a.get("into"))
    if name == "bitwig_collect":
        return collect_samples(a.get("dest"), a.get("format", "ogg"), a.get("quality", 6))
    if name == "bitwig_import_midi":
        return import_midi(a["track"], a["file"], float(a.get("start", 0)), a.get("slot"), a.get("tempo", False))
    if name == "bitwig_place_clip":
        return place_clip(a["track"], int(a.get("slot", 0)), float(a["start"]), float(a["length"]))
    raise ValueError(f"unknown tool {name}")


def record_until(end_beat, timeout_s):
    """Wait until the playhead passes end_beat (playback can start late, e.g. right after engine start)."""
    t0 = time.time()
    while time.time() - t0 < timeout_s:
        pos, playing = bitwig("eval", ["transport.getPosition()", "transport.isPlaying()"], 0)
        if isinstance(pos, (int, float)) and pos >= end_beat and playing:
            break
        time.sleep(0.02)
    time.sleep(0.1)


def disarm_all():
    """Arranger record also records every armed track: disarm all, return a restore list."""
    n = bitwig("eval", ["tracks.itemCount()"], 0)[0]
    armed = [i for i, a in enumerate(bitwig("eval", [f"tracks[{i}].arm()" for i in range(n)], 0)) if a is True]
    if armed:
        bitwig("eval", [f"tracks[{i}].arm().set(false)" for i in armed], 0)
    return [f"tracks[{i}].arm().set(true)" for i in armed]




def wait_writes(results, timeout=5.0):
    """Model edits come back as {"queued": id}; they run right after the call. Replace them with their outcome."""
    want = {r["queued"] for r in results if isinstance(r, dict) and set(r) == {"queued"}}
    done, t0 = {}, time.time()
    while want - set(done) and time.time() - t0 < timeout:
        time.sleep(0.05)
        for w in bitwig("eval", ["writes"], 0)[0]:
            done[w["id"]] = w.get("error") and {"error": w["error"]} or w.get("result")
    return [done.get(r["queued"], r) if isinstance(r, dict) and set(r) == {"queued"} else r for r in results]


def place_clip(track, slot, start, length):
    """Copy a launcher clip onto the arranger at start (beats) for length (beats). The copy is independent and
    exact: same notes/audio events, per-note settings, stretch/fades, loop region and clip settings, so a longer
    length loops like the launcher clip. Uses only Bitwig's own commands; instant; undoable; no recording."""
    t0 = time.time()
    T = f"track({json.dumps(track)})"
    E = lambda *x: wait_writes(bitwig("eval", list(x), 0))

    def ok(rs):
        for r in rs:
            if isinstance(r, dict) and "error" in r:
                raise RuntimeError(r["error"])
        return rs
    LANE = f"{T}.:main_note_clip_lane"
    LC = f"{LANE}.:launcher_slots.:slots[{slot}].:clip"
    TL = f"{LANE}.:arrangement_timeline"
    if E(LC)[0] is None:
        raise ValueError(f"slot {slot} of track {track!r} is empty")
    audio = E(f"{T}.:track_type")[0] == "AUDIO"
    ok(E(f"{T}.:insert_{'audio' if audio else 'instrument'}_clip_on_arranger_command({start}, {length})"))
    n = E(TL + ".:events.size()")[0]
    times = E(*[f"{TL}.:events[{i}].:time" for i in range(n)])
    A = f"{TL}.:events[{max(i for i, x in enumerate(times) if abs(x - start) < 1e-6)}]"
    SRC, DST = LC + ".:content_timeline_reference.:timeline", A + ".:content_timeline_reference.:timeline"
    NT = SRC + ".:note_timeline.:timelines"
    lanes = E(NT + ".size()")[0]
    counts = E(*[f"{NT}[{i}].:events.size()" for i in range(lanes)]) if lanes else []
    evs = [f"{NT}[{i}].:events[{j}]" for i in range(lanes) for j in range(counts[i])]
    if audio:
        for ev in evs:
            path, t, d = ok(E(ev + ".:content_timeline.:sample_reference_handle.:file_item_reference.:file_reference.:local_path",
                              ev + ".:time", ev + ".:duration"))
            ok(E(f"{A}.:insert_audio_command({json.dumps(path)}, {t}, {d})"))
    elif evs:
        heads = E(*[x for i in range(lanes) for x in (f"{NT}[{i}].:key", f"{NT}[{i}].:channel")])
        keyof = {f"{NT}[{i}]": heads[2 * i:2 * i + 2] for i in range(lanes)}
        vals = E(*[x for ev in evs for x in (ev + ".:time", ev + ".:duration", ev + ".:note_on_velocity")])
        cols = [[], [], [], [], []]  # durations, velocities, starts, channels, keys
        for k, ev in enumerate(evs):
            key, ch = keyof[ev.rsplit(".:events", 1)[0]]
            t, d, v = vals[3 * k:3 * k + 3]
            for c, x in zip(cols, (d, v, t, ch, key)):
                c.append(x)
        ok(E(f"{A}.:insert_note_pattern_with_additional_params({', '.join(json.dumps(c) for c in cols)}, null)"))
    # Every setting: clip event (loop, BPM, launch...) and content (per-note chance/repeat/..., stretch, fades).
    q = lambda e: json.dumps({"$": e})
    r = ok(E(f"copy_props({q(LC)}, {q(A)})", f"copy_props({q(SRC)}, {q(DST)})"))
    skipped = [x for c in r for x in (c.get("skipped", []) if isinstance(c, dict) else [])]
    return {"placed": {"track": track, "slot": slot, "start_beat": start, "length_beats": length},
            "events": len(evs), "settings_copied": sum(c.get("copied", 0) for c in r if isinstance(c, dict)),
            **({"not_copied": skipped} if skipped else {}), "took_s": round(time.time() - t0, 2)}


def import_midi(track, file, start=0.0, slot=None, tempo=False):
    """Write a .mid file's notes into a new clip through the model (no import dialog)."""
    import math, midifile
    if not os.path.isfile(file):
        hits = find_files(file, ["mid", "midi"], 1)
        if not hits:
            raise ValueError(f"no file or library match for {file!r}")
        file = hits[0]
    _, notes, meta = midifile.read(file)
    if not notes:
        raise ValueError(f"no notes in {file}")
    length = max(4, 4 * math.ceil(max(st + d for _, _, _, st, d, _ in notes) / 4))
    T = f"track({json.dumps(track)})"
    E = lambda *x: wait_writes(bitwig("eval", list(x), 0))
    LANE = f"{T}.:main_note_clip_lane"
    if slot is None:
        r = E(f"{T}.:insert_instrument_clip_on_arranger_command({float(start)}, {float(length)})")[0]
        if isinstance(r, dict) and "error" in r:
            raise RuntimeError(r["error"])
        TL = f"{LANE}.:arrangement_timeline.:events"
        times = E(*[f"{TL}[{i}].:time" for i in range(E(TL + ".size()")[0])])
        clip = f"{TL}[{max(i for i, x in enumerate(times) if abs(x - start) < 1e-6)}]"
    else:
        E(f"{T}.clipLauncherSlotBank()[{int(slot)}].createEmptyClip({int(length)})")
        clip = f"{LANE}.:launcher_slots.:slots[{int(slot)}].:clip"
        t0 = time.time()
        while E(clip)[0] is None:
            if time.time() - t0 > 10:
                raise TimeoutError("launcher clip was not created")
            time.sleep(0.2)
    cols = [[d for *_, d, _ in notes], [round(v / 127, 4) for *_, v in notes], [st for _, _, _, st, _, _ in notes],
            [ch for _, ch, *_ in notes], [k for _, _, k, *_ in notes]]   # durations, velocities, starts, channels, keys
    r = E(f"{clip}.:insert_note_pattern_with_additional_params({', '.join(json.dumps(c) for c in cols)}, null)",
          f"{clip}.:content_timeline_reference.:timeline.:name({json.dumps(os.path.splitext(os.path.basename(file))[0])})")
    errs = [x["error"] for x in r if isinstance(x, dict) and "error" in x]
    if errs:
        raise RuntimeError(errs[0])
    bpm = next((round(60e6 / int.from_bytes(d, "big"), 3) for _, _, typ, d in meta if typ == 0x51 and len(d) == 3), None)
    if tempo and bpm:
        E(f"transport.tempo().value().setRaw({bpm})")
    return {"track": track, "file": file, "notes": len(notes), "length_beats": length,
            "where": {"slot": slot} if slot is not None else {"start": start}, "file_tempo": bpm, "tempo_applied": bool(tempo and bpm)}


def place_audio(track, file, start, length):
    """Put an audio file onto an audio track's arrangement at start (beats) for length (beats). Instant, undoable.
    file: a path, or a library search query (first match from bitwig_files, .wav/.aif/.flac/.mp3)."""
    if not os.path.isfile(file):
        hits = find_files(file, ["wav", "aif", "aiff", "flac", "mp3", "ogg"], 1)
        if not hits:
            raise ValueError(f"no file or library match for {file!r}")
        file = hits[0]
    T = f"track({json.dumps(track)})"
    E = lambda *x: wait_writes(bitwig("eval", list(x), 0))
    if E(f"{T}.:track_type")[0] != "AUDIO":
        raise ValueError(f"{track!r} is not an audio track")
    TL = f"{T}.:main_note_clip_lane.:arrangement_timeline"
    for r in E(f"{T}.:insert_audio_clip_on_arranger_command({start}, {length})"):
        if isinstance(r, dict) and "error" in r:
            raise RuntimeError(r["error"])
    n = E(TL + ".:events.size()")[0]
    times = E(*[f"{TL}.:events[{i}].:time" for i in range(n)])
    idx = max(i for i, x in enumerate(times) if abs(x - start) < 1e-6)
    r = E(f"{TL}.:events[{idx}].:insert_audio_command({json.dumps(file)}, 0, {length})")[0]
    if isinstance(r, dict) and "error" in r:
        raise RuntimeError(r["error"])
    return {"placed": {"track": track, "file": file, "start_beat": start, "length_beats": length}}


RENDER_DIR = os.path.join(px.USER_DIR, "MCP Renders")


def render(tracks, start, end, out=None, prefader=False):
    """Offline render via Bitwig's own render queue (as its command server does): one request per track
    (post-fader), started together; raw PCM streams into the extension's sink and is wrapped as WAV here."""
    if end <= start:
        raise ValueError("end must be > start (beats)")
    E = lambda *x: wait_writes(bitwig("eval", list(x), 0))
    out = out or RENDER_DIR
    single = len(tracks) == 1 and out.lower().endswith(".wav")
    folder = os.path.dirname(out) if single else out
    os.makedirs(folder, exist_ok=True)
    files = [out] if single else [os.path.join(folder, re.sub(r'[<>:"/\\|?*]', "_", t) + ".wav") for t in tracks]
    src = lambda t: "master" if t.lower() == "master" else f"track({json.dumps(t)})"
    doc = f"{src(tracks[0])}.@mTarget.@v33.:get_document()" if tracks[0].lower() != "master" else 'master.@mTarget.@v33.:get_document()'
    setup = [f"$doc = {doc}", "$rate = $doc.!R3h().@EwU", "$depth = $doc.!e2N()"]
    tag = f".{int(time.time() * 1000)}.raw"
    kinds = bitwig("eval", [f"{src(t)}.@mTarget.@v33.!M_().!toString()" for t in tracks], 0)
    for i, (t, f) in enumerate(zip(tracks, files)):
        model = f"{src(t)}.@mTarget.@v33" + (".:master_track" if "track_group" in str(kinds[i]) else "")
        source = f"{model}.:pre_fader_source" if prefader else f"{model}.!AZY()"
        setup += [f"$src{i} = {source}", f"$rx{i} = sink({json.dumps(f + tag)})"]
    r = E(*setup)
    errs = [x["error"] for x in r if isinstance(x, dict) and "error" in x]
    if errs:
        raise RuntimeError(errs[0])
    rate, depth = r[1], r[2]
    run = [f'$rx{i}.!request({{"$":"$src{i}"}}, {start}, {end})' for i in range(len(tracks))] + ['$rx0.!start({"$":"$doc"})']
    r = E("tx(" + json.dumps(run) + ")")[0]
    if isinstance(r, dict) and "error" in r:
        raise RuntimeError(r["error"])
    t0, states = time.time(), []
    while time.time() - t0 < 600:
        states = E(*[f"$rx{i}.@state" for i in range(len(tracks))])
        err = next((st["error"] for st in states if st.get("error")), None)
        if err:
            raise RuntimeError("render failed: " + err)
        if all(st.get("done") for st in states) and states[0].get("completed"):
            break
        time.sleep(0.25)
    else:
        bitwig("eval", ["$doc.!R3h().!TUp()"], 0)  # cancel
        raise TimeoutError("render did not finish in 600 s (cancelled)")
    width, fmt = {"INT16": (2, 1), "INT24": (3, 1), "FLOAT32": (4, 3)}[depth]
    result = []
    for f in files:
        data = open(f + tag, "rb").read() if os.path.exists(f + tag) else b""
        try:
            os.remove(f + tag)
        except OSError:
            pass
        hdr = struct.pack("<4sI4s4sIHHIIHH4sI", b"RIFF", 36 + len(data), b"WAVE", b"fmt ", 16, fmt, 2, rate,
                          rate * 2 * width, 2 * width, 8 * width, b"data", len(data))
        with open(f, "wb") as w:
            w.write(hdr + data)
        info = analyze_audio(f)
        result.append({"file": f, **{k: info.get(k) for k in ("duration_s", "integrated_lufs", "true_peak_dbtp")}})
    return {"rendered": result, "sample_rate": rate, "bit_depth": depth, "took_s": round(time.time() - t0, 2)}


def _track_expr(track):
    return "master" if track.lower() == "master" else f"track({json.dumps(track)})"


def load_preset(track, preset, replace=True):
    import plugins
    path = preset if os.path.isfile(preset) else None
    if not path:
        hits = plugins.find_serum2(preset, 1) or find_files(preset, ["vstpreset", "bwpreset", "SerumPreset"], 1)
        if not hits:
            raise ValueError(f"no preset found for {preset!r}")
        path = hits[0]
    load = plugins.serum2_vstpreset(path) if path.lower().endswith(".serumpreset") else path
    T = _track_expr(track)
    E = lambda *x: wait_writes(bitwig("eval", list(x), 0))
    devs = f"{T}.@mTarget.@v33.:device_chain.:devices"
    n0 = E(devs + ".size()")[0]
    point = "startOfDeviceChainInsertionPoint" if replace and n0 else "endOfDeviceChainInsertionPoint"
    E(f"{T}.{point}().insertFile({json.dumps(load)})")
    t0 = time.time()
    while E(devs + ".size()")[0] <= n0:
        if time.time() - t0 > 20:
            raise TimeoutError("device did not appear")
        time.sleep(0.25)
    idx = 0 if point.startswith("start") else n0
    c = f"{devs}[{idx}].:device_contents"
    state = None
    while time.time() - t0 < 30:
        st = bitwig("eval", [c + ".:plugin_device_state", c + ".:error_message"], 0)
        if not isinstance(st[0], str):  # not a plugin (Bitwig device)
            state = "BITWIG_DEVICE"; break
        if st[0] in ("LOADED", "COULD_NOT_LOAD_PLUGIN"):
            state = st[0]
            if st[0] != "LOADED":
                raise RuntimeError(st[1])
            break
        time.sleep(0.25)
    if replace and n0:
        E(f"{devs}[1].:delete()")
    return {"track": track, "preset": path, "loaded_as": load, "device": E(f"{devs}[{idx}].:device_name")[0], "state": state}


def plugin_params(track, device=0, filter="", set=None):
    T = _track_expr(track)
    E = lambda *x: wait_writes(bitwig("eval", list(x), 0))
    d = f"{T}.@mTarget.@v33.:device_chain.:devices[{device}]"
    name = E(d + ".:device_name")[0]
    P = d + ".:device_contents.:parameters"
    n = E(P + ".size()")[0]
    if not isinstance(n, int):  # Bitwig stock device: parameter atoms in device_contents.child_components
        C = f"{T}.@mTarget.@v33.:device_chain.:devices[{device}].:device_contents.:child_components"
        k = E(C + ".size()")[0]
        info = bitwig("eval", [x for i in range(k) for x in (f"{C}[{i}].:name", f"{C}[{i}].:preset_identifier", f"{C}[{i}].:value",
                                                             f"{C}[{i}].:value_type.:unit")], 0)
        rows = []
        for i in range(k):
            nm, pid, val, unit = info[4 * i:4 * i + 4]
            if isinstance(nm, str) and not isinstance(val, dict):
                rows.append({"name": nm, "id": pid, "value": val, "unit": unit if isinstance(unit, str) else None, "i": i})
        out = {"device": name, "stock": True, "count": len(rows)}
        if set:
            done = {}
            for pn, v in set.items():
                r = next((x for x in rows if pn.lower() in (x["name"].lower(), str(x["id"]).lower())), None)
                if not r:
                    done[pn] = "no such parameter"; continue
                E(f"{C}[{r['i']}].:value({float(v)})")
                done[pn] = E(f"{C}[{r['i']}].:value")[0]
            out["set"] = done
        if filter is not None and (filter or not set):
            out["params"] = [{k2: v2 for k2, v2 in x.items() if k2 != "i"} for x in rows if filter.lower() in x["name"].lower()][:200]
        return out
    names = E(*[f"{P}[{k}].:name" for k in range(n)])
    out = {"device": name, "count": n}
    if set:
        low = {x.lower(): k for k, x in enumerate(names)}
        done = {}
        for pn, v in set.items():
            k = low.get(pn.lower())
            if k is None:
                done[pn] = "no such parameter"; continue
            E(f"{P}[{k}].:set_normalized_from_controller({float(v)})")
            done[pn] = None
        time.sleep(0.3)
        for pn in done:
            if done[pn] is None:
                k = low[pn.lower()]; done[pn] = E(f"{P}[{k}].:display")[0]
        out["set"] = done
    if filter is not None and (filter or not set):
        ks = [k for k, x in enumerate(names) if filter.lower() in x.lower()][:200]
        vals = E(*[x for k in ks for x in (f"{P}[{k}].:value", f"{P}[{k}].:display")])
        out["params"] = [{"name": names[k], "value": vals[2 * i], "display": vals[2 * i + 1]} for i, k in enumerate(ks)]
    return out


def insert_plugin(track, plugin, index=None, list_only=False, fmt=None):
    """Insert a device by name. Order (user rule): Bitwig stock device, then CLAP, then VST3 (AU v3 on macOS is listed
    but Bitwig's API can't insert AUs), then VST2 64-bit, then VST2 32-bit. fmt = 'stock'|'clap'|'vst3'|'vst2' forces one."""
    import plugins
    q = plugin.lower()
    stock = plugins.bitwig_devices()
    st_hits = [n for n in stock if n.lower() == q] or [n for n in stock if q in n.lower()]
    hits = plugins.pick_plugin(plugin, None if fmt in (None, "stock") else fmt)
    if list_only or not track:
        return {"stock": st_hits[:50], "plugins": [{k: p[k] for k in ("name", "vendor", "format", "bits")} for p in hits[:50]]}
    T = _track_expr(track)
    E = lambda *x: wait_writes(bitwig("eval", list(x), 0))
    devs = f"{T}.@mTarget.@v33.:device_chain.:devices"
    n0 = E(devs + ".size()")[0]
    if index not in (None, 0) and index < n0:
        raise ValueError("index must be 0 (start of chain) or omitted (end)")
    point = "startOfDeviceChainInsertionPoint" if index == 0 and n0 else "endOfDeviceChainInsertionPoint"
    idx = 0 if point.startswith("start") else n0

    def wait_device():
        t0 = time.time()
        while E(devs + ".size()")[0] <= n0:
            if time.time() - t0 > 20:
                raise TimeoutError("device did not appear")
            time.sleep(0.25)

    if st_hits and fmt in (None, "stock"):
        E(f'{T}.{point}().insertBitwigDevice("{stock[st_hits[0]]}")')
        wait_device()
        return {"track": track, "device": st_hits[0], "format": "stock", "device_index": idx}
    hits = [p for p in hits if p["format"] != "au"]
    if not hits:
        raise ValueError(f"no stock device or CLAP/VST3/VST2 plugin named {plugin!r}")
    p = hits[0]
    if p["format"] == "clap":
        call = f"insertCLAPDevice({json.dumps(p['id'])})"
    elif p["format"] == "vst3":
        call = f"insertVST3Device({json.dumps(p['id'])})"
    else:
        call = f"insertVST2Device({int(p['id'])})"
    E(f"{T}.{point}().{call}")
    wait_device()
    c = f"{devs}[{idx}].:device_contents"
    t0, st = time.time(), [None, None]
    while time.time() - t0 < 30:
        st = E(c + ".:plugin_device_state", c + ".:error_message")
        if st[0] in ("LOADED", "COULD_NOT_LOAD_PLUGIN") or not isinstance(st[0], str):
            break
        time.sleep(0.25)
    if st[0] == "COULD_NOT_LOAD_PLUGIN":
        raise RuntimeError(st[1] or st[0])
    return {"track": track, "plugin": p["name"], "vendor": p["vendor"], "format": p["format"], "bits": p["bits"], "device_index": idx}


def _db_raw(db):  # Bitwig volume/send raw value is cubic in gain: raw = 10^(dB/60); +6 dB max
    return 0.0 if db is None else 10 ** (min(float(db), 6.0) / 60)


def _model(track):
    """Model object path for a track; group tracks -> their master track (audio lives there)."""
    T = _track_expr(track)
    kind = bitwig("eval", [f"{T}.@mTarget.@v33.!M_().!toString()"], 0)[0]
    return f"{T}.@mTarget.@v33" + (".:master_track" if "track_group" in str(kind) else "")


def route(track, output):
    """Real output routing (what Bitwig's output chooser does): UWr.EwU(target input) in a transaction, then
    deactivate/activate the track so the audio engine rebuilds (without that the engine keeps the old route)."""
    E = lambda *x: wait_writes(bitwig("eval", list(x), 0))
    src = _model(track)
    dst = "master.@mTarget.@v33" if output.lower() == "master" else _model(output)
    r = E("tx(" + json.dumps([f'{src}.:track_destination.!EwU({json.dumps({"$": dst + ".:input_summation_point"})})']) + ")")[0]
    if isinstance(r, dict) and "error" in r:
        raise RuntimeError(r["error"])
    T = _track_expr(track)
    E(f"{T}.isActivated().set(false)"); time.sleep(0.8); E(f"{T}.isActivated().set(true)"); time.sleep(0.8)
    return {"track": track, "output": E(f"{src}.:track_destination.:engine_destination.!toString()")[0]}


def mix(track, volume_db="keep", pan=None, mute=None, solo=None, sends=None, output=None):
    T = _track_expr(track)
    E = lambda *x: wait_writes(bitwig("eval", list(x), 0))
    routed = route(track, output)["output"] if output else None
    if volume_db != "keep":
        E(f"{T}.volume().setRaw({_db_raw(volume_db)})")
    if pan is not None:
        E(f"{T}.pan().set({(float(pan) + 1) / 2})")
    if mute is not None:
        E(f"{T}.mute().set({str(bool(mute)).lower()})")
    if solo is not None:
        E(f"{T}.solo().set({str(bool(solo)).lower()})")
    sb = f"{T}.sendBank()"
    n = E(sb + ".getSizeOfBank()")[0] if track.lower() != "master" else 0
    names = E(*[f"{sb}.getItemAt({i}).name().get()" for i in range(n)]) if n else []
    for bus, cfg in (sends or {}).items():
        if bus not in names:
            raise ValueError(f"no send to {bus!r}; buses: {[x for x in names if x]}")
        S = f"{sb}.getItemAt({names.index(bus)})"
        cfg = cfg if isinstance(cfg, dict) else {"db": cfg}
        E(S + f".isEnabled().set({str(cfg.get('enabled', True)).lower()})")
        if "mode" in cfg:
            E(S + f'.sendMode().set({json.dumps(cfg["mode"].upper())})')
        if "db" in cfg:
            E(S + f".setRaw({_db_raw(cfg['db'])})")
    time.sleep(0.3)
    out = {"output": routed} if routed else {}
    out.update(zip(["volume", "pan", "mute", "solo"], E(f"{T}.volume().displayedValue().get()", f"{T}.pan().displayedValue().get()",
                                                         f"{T}.mute().get()", f"{T}.solo().get()")))
    if names:
        vals = E(*[x for i in range(n) if names[i] for x in (f"{sb}.getItemAt({i}).displayedValue().get()",
                 f"{sb}.getItemAt({i}).sendMode().get()", f"{sb}.getItemAt({i}).isEnabled().get()")])
        bs = [x for x in names if x]
        out["sends"] = {b: {"level": vals[3 * k], "mode": vals[3 * k + 1], "enabled": vals[3 * k + 2]} for k, b in enumerate(bs)}
    return out


def _param_atom(track, device, param):
    """Model path of a parameter: 'volume' / 'pan' / 'send:<bus>' (track or group mixer), else a device parameter by
    name or id (plugin params, then native device atoms)."""
    T = _track_expr(track)
    E = lambda *x: wait_writes(bitwig("eval", list(x), 0))
    q0 = param.lower()
    if q0 in ("volume", "pan") or q0.startswith("send:"):
        mixer = _model(track) + ".:mixer"
        if q0 in ("volume", "pan"):
            return f"{mixer}.:{q0}"
        bus = param.split(":", 1)[1].strip()
        n = E(mixer + ".:sends.size()")[0]
        names = E(*[f"{T}.sendBank().getItemAt({i}).name().get()" for i in range(n)])  # API order == model order
        for i, nm in enumerate(names):
            if str(nm).lower() == bus.lower():
                return f"{mixer}.:sends[{i}].:send_amount"
        raise ValueError(f"{track} has no send to {bus!r}: {names}")
    d = f"{T}.@mTarget.@v33.:device_chain.:devices[{device}].:device_contents"
    q = param.lower()
    n = bitwig("eval", [d + ".:parameters.size()"], 0)[0]
    if isinstance(n, int):
        names = E(*[f"{d}.:parameters[{k}].:name" for k in range(n)])
        for k, x in enumerate(names):
            if x.lower() == q:
                return f"{d}.:parameters[{k}]"
    n = E(d + ".:child_components.size()")[0]
    ids = E(*[x for k in range(n) for x in (f"{d}.:child_components[{k}].:name", f"{d}.:child_components[{k}].:preset_identifier")])
    for k in range(n):
        if q in (str(ids[2 * k]).lower(), str(ids[2 * k + 1]).lower()):
            return f"{d}.:child_components[{k}]"
    raise ValueError(f"no parameter {param!r} on device {device} of {track}")


def automation(track, device, param, points, curve=0.0, step=False, clear=False):
    T = _track_expr(track)
    E = lambda *x: wait_writes(bitwig("eval", list(x), 0))
    atom = _param_atom(track, device, param)
    ref = json.dumps({"$": atom})
    if clear:
        E(atom + ".:delete_all_automation_lanes()")
    # values are in the parameter's display unit; "NONE" means the engine domain (Hz for cutoff, linear gain for dB params)
    unit = "DECIBEL" if E(atom + ".:value_type.:unit")[0] == "DECIBEL" else "NONE"
    M = _model(track)
    r = E(*[f'{M}.:insert_decimal_automation_point_command({ref}, {float(p[0])}, {float(p[1])}, "{unit}")' for p in points])
    errs = [x["error"] for x in r if isinstance(x, dict) and "error" in x]
    if errs:
        raise RuntimeError(errs[0])
    # shape: Bitwig inserts HOLD (step) points; set LINEAR + curvature (-1..1, 0 = straight) unless step
    lanes = f"{M}.:automation_lanes.:lanes"
    lane = None
    for i in range(E(lanes + ".size()")[0]):
        if E(f"{lanes}[{i}].:value_atom.!equals({ref})")[0] is True:
            lane = f"{lanes}[{i}].:arrangement_timeline.:outside_timeline.:events"
            break
    shaped = 0
    if lane:
        want = {round(float(p[0]), 4): (p[2] if len(p) > 2 else curve) for p in points}
        n = E(lane + ".size()")[0]
        times = E(*[f"{lane}[{k}].:time" for k in range(n)]) if n else []
        ex = []
        for k, t in enumerate(times):
            c = want.get(round(float(t), 4))
            if c is None and round(float(t), 4) not in want:
                continue
            if step:
                ex.append(f'{lane}[{k}].:interpolation_mode("HOLD")')
            else:
                ex += [f'{lane}[{k}].:interpolation_mode("LINEAR")', f"{lane}[{k}].:curvature({max(-0.999, min(0.999, float(c or 0)))})"]
            shaped += 1
        if ex:
            E(*ex)
    return {"track": track, "param": E(atom + ".:name")[0], "points": len(points), "shaped": shaped,
            "mode": "step" if step else "curve", "has_automation": E(atom + ".:has_arranger_automation")[0]}


def groove(enabled=None, shuffle=None, rate=None, accent=None):
    E = lambda *x: wait_writes(bitwig("eval", list(x), 0))
    if enabled is not None:
        E(f"groove.getEnabled().set({1.0 if enabled else 0.0})")
    if shuffle is not None:
        E(f"groove.getShuffleAmount().set({float(shuffle)})")
    if accent is not None:
        E(f"groove.getAccentAmount().set({float(accent)})")
    if rate:
        rates = {"1/8": 0.0, "1/16": 1.0}
        E(f"groove.getShuffleRate().set({rates[rate]})")
    time.sleep(0.4)
    keys = ["enabled", "shuffle", "rate", "accent"]
    return dict(zip(keys, E(*[f"groove.{g}().displayedValue().get()" for g in ("getEnabled", "getShuffleAmount", "getShuffleRate", "getAccentAmount")])))


WFD = 'cls("com.bitwig.flt.app.Wfd").!AuQ()'


def _open_docs():
    v = bitwig("eval", [WFD + ".@vKa.!toString()"], 0)[0]  # SimpleListValue[[a, b]]
    inner = v[v.find("[[") + 2:v.rfind("]]")] if "[[" in v else ""
    return [x.strip() for x in inner.split(", ") if x.strip()]


def _activate_engine():
    for _ in range(20):
        if bitwig("eval", ["app.hasActiveEngine().get()"], 0)[0] is True:
            return True
        bitwig("eval", ["app.activateEngine()"], 0)
        time.sleep(1)
    return False


def projects(action, path=None, name=None, discard=False):
    E = lambda *x: wait_writes(bitwig("eval", list(x), 0))
    active = lambda: E("app.projectName().get()")[0]
    D = "master.@mTarget.@v33.:get_document()"
    if action == "list":
        return {"open": _open_docs(), "active": active(), "modified": E(D + ".:is_modified")[0],
                "location": E(D + ".:location")[0], "engine": E("app.hasActiveEngine().get()")[0]}
    if action in ("open", "recover"):
        path = os.path.abspath(path)
        if not os.path.isfile(path):
            raise FileNotFoundError(path)
        stem = os.path.splitext(os.path.basename(path))[0]
        E('$cb = sink("")', "ui(" + json.dumps([f'{WFD}.!v33({json.dumps(path)}, {json.dumps({"$": "$cb.@proxy"})})']) + ")")
        t0 = time.time()
        while stem not in _open_docs() or active() != stem:
            if time.time() - t0 > 120:
                raise TimeoutError("project did not open")
            time.sleep(1)
        if action == "open":
            remember_project(path)
        return {"opened": path, "engine": _activate_engine(), "open": _open_docs()}
    if action == "switch":
        docs = _open_docs()
        if name not in docs:
            raise ValueError(f"not open: {name!r}; open: {docs}")
        for _ in range(len(docs) + 1):
            if active() == name:
                break
            E("app.nextProject()"); time.sleep(1)
        if active() != name:
            raise RuntimeError("could not switch to " + name)
        return {"active": name, "engine": _activate_engine()}
    if action == "save":
        loc = E(D + ".:location")[0] or ""
        dest = os.path.abspath(path) if path else (loc if loc.endswith(".bwproject") else loc + ".bwproject")
        if not path and not loc:
            raise ValueError("project was never saved: give path")
        if path:  # Bitwig makes <dir>/<name>/<name>.bwproject itself: hand it <dir>/<name>.bwproject
            stem = os.path.splitext(os.path.basename(dest))[0]
            if os.path.basename(os.path.dirname(dest)) == stem:
                dest = os.path.join(os.path.dirname(os.path.dirname(dest)), stem + ".bwproject")
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        E(D + f".:save_as_command({json.dumps(dest)})")
        t0 = time.time()
        while E(D + ".:is_modified")[0] and time.time() - t0 < 30:
            time.sleep(0.5)
        loc = E(D + ".:location")[0]
        real = loc if loc.endswith(".bwproject") else loc + ".bwproject"
        remember_project(real)
        return {"saved": real, "modified": E(D + ".:is_modified")[0]}
    if action == "close":
        if name:
            projects("switch", name=name)
        if E(D + ".:is_modified")[0] and not discard:
            projects("save")
        closing = active()
        E('action("Close").invoke()')
        time.sleep(2)
        docs = _open_docs()
        return {"closed": closing, "open": docs, "active": active() if docs else None,
                "engine": _activate_engine() if docs else False}
    if action == "new":
        before = _open_docs()
        E('action("New").invoke()')
        t0 = time.time()
        while len(_open_docs()) <= len(before) and time.time() - t0 < 30:
            time.sleep(0.5)
        return {"active": active(), "open": _open_docs(), "engine": _activate_engine()}
    if action == "engine":
        return {"engine": _activate_engine()}
    if action == "recovery":
        import glob
        roots = [os.path.join(px.BITWIG_DATA, "temp-projects"), os.path.join(px.USER_DIR, "Projects")]
        files = []
        for r in roots:
            files += glob.glob(os.path.join(r, "**", "auto-backups", "**", "*.bwproject"), recursive=True)
        files.sort(key=os.path.getmtime, reverse=True)
        return [{"path": f, "modified": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(os.path.getmtime(f)))} for f in files[:30]]
    raise ValueError("action: list|open|switch|save|close|new|engine|recovery|recover")


def _track_names():
    return [n for n in bitwig("eval", [f"tracks.getItemAt({i}).name().get()" for i in range(128)], 0) if n]


def group(tracks=None, name=None, ungroup=None, into=None):
    E = lambda *x: wait_writes(bitwig("eval", list(x), 0))
    if ungroup:
        r = E(f"track({json.dumps(ungroup)}).@mTarget.@v33.:ungroup()")
        time.sleep(0.5)
        return {"ungrouped": ungroup, "result": r[0], "tracks": _track_names()}
    before = set(_track_names())
    if into:  # move tracks into an existing group (no copies)
        G = _track_expr(into) + ".@mTarget.@v33"
        n = E(G + ".:main_tracks.size()")[0]
        refs = json.dumps([{"$": f"track({json.dumps(t)}).@mTarget.@v33"} for t in tracks])
        r = E(f"{G}.:insert_main_tracks({refs}, {n}, false, null)")[0]
        if isinstance(r, dict) and "error" in r:
            raise RuntimeError(r["error"])
        time.sleep(0.6)
        return {"group": into, "added": tracks, "tracks": _track_names()}
    missing = [t for t in tracks if t not in before]
    if missing:
        raise ValueError(f"no such tracks: {missing}")
    refs = json.dumps([{"$": f"track({json.dumps(t)}).@mTarget.@v33"} for t in tracks])
    r = E(f"master.@mTarget.@v33.:get_document().:track_group.:group_tracks({refs})")[0]
    if isinstance(r, dict) and "error" in r:
        raise RuntimeError(r["error"])
    time.sleep(0.8)
    new = [n for n in _track_names() if n not in before]
    if name and new:
        names = _track_names()
        E(f"tracks.getItemAt({names.index(new[0])}).name().set({json.dumps(name)})")
        time.sleep(0.4)
    return {"group": name or (new[0] if new else None), "members": tracks, "tracks": _track_names()}


def _file_refs():
    """Model paths of every file_reference used by audio clips and Sampler devices (batched: a few calls per track)."""
    B = lambda xs: bitwig("eval", xs, 0) if xs else []
    ok = lambda v: isinstance(v, int)
    refs = []
    names = _track_names()
    kinds = B([f"track({json.dumps(t)}).@mTarget.@v33.!M_().!toString()" for t in names])
    for t, kind in zip(names, kinds):
        if "track_group" in str(kind) or isinstance(kind, dict):
            continue
        T = f"track({json.dumps(t)})"
        TL = f"{T}.:main_note_clip_lane.:arrangement_timeline.:events"
        D = f"{T}.@mTarget.@v33.:device_chain.:devices"
        n, nd = B([TL + ".size()", D + ".size()"])
        NT = [f"{TL}[{e}].:content_timeline_reference.:timeline.:note_timeline.:timelines" for e in range(n if ok(n) else 0)]
        nts = B([x + ".size()" for x in NT])
        evs = [f"{x}[{j}].:events" for x, c in zip(NT, nts) if ok(c) for j in range(c)]
        nes = B([x + ".size()" for x in evs])
        frs = [f"{x}[{k}].:content_timeline.:sample_reference_handle.:file_item_reference.:file_reference"
               for x, c in zip(evs, nes) if ok(c) for k in range(c)]
        paths = B([x + ".:local_path" for x in frs])
        refs += [x for x, p in zip(frs, paths) if isinstance(p, str)]
        C = [f"{D}[{d}].:device_contents.:child_components" for d in range(nd if ok(nd) else 0)]
        ncs = B([x + ".size()" for x in C])
        for c, k in zip(C, ncs):
            if ok(k):
                ks = B([f"{c}[{i}].!M_().!toString()" for i in range(k)])
                refs += [f"{c}[{i}].:resource.:sample_reference_handle.:file_item_reference.:file_reference"
                         for i, kk in enumerate(ks) if "sampler_resource_component" in str(kk)]
    return refs


def collect_samples(dest=None, fmt="ogg", quality=6):
    import subprocess
    E = lambda *x: wait_writes(bitwig("eval", list(x), 0))
    loc = E("master.@mTarget.@v33.:get_document().:location")[0]
    dest = dest or os.path.join(os.path.dirname(loc), "samples")
    os.makedirs(dest, exist_ok=True)
    codec = {"ogg": ["-c:a", "libvorbis", "-q:a", str(quality)], "flac": ["-c:a", "flac"], "wav": ["-c:a", "pcm_s24le"]}[fmt]
    refs, done, before, after = _file_refs(), {}, 0, 0
    srcs = bitwig("eval", [fr + ".:local_path" for fr in refs], 0)
    writes = []
    for fr, src in zip(refs, srcs):
        if not isinstance(src, str) or not os.path.isfile(src):
            continue
        if os.path.dirname(os.path.abspath(src)) == os.path.abspath(dest):
            done.setdefault(src, src)                                        # already collected: just fix the saved path
        if src not in done:
            out = os.path.join(dest, os.path.splitext(os.path.basename(src))[0] + "." + fmt)
            subprocess.run([px.ffmpeg(), "-v", "error", "-y", "-i", src, *codec, out], check=True)
            done[src] = out; before += os.path.getsize(src); after += os.path.getsize(out)
        out = done[src]
        rel = os.path.relpath(out, os.path.dirname(loc if loc.endswith(".bwproject") else loc + ".bwproject"))
        writes += [fr + f".:initial_file_location.:absolute_path({json.dumps(out)})",   # what gets saved
                   fr + f".:path_in_project({json.dumps(rel)})",                      # portable: relative to the project
                   fr + f".:local_path({json.dumps(out)})", fr + f".:name({json.dumps(os.path.basename(out))})",
                   fr + f".:file_length({os.path.getsize(out)})"]
    for i in range(0, len(writes), 200):
        E(*writes[i:i + 200])
    projects("save")
    path = E("master.@mTarget.@v33.:get_document().:location")[0]
    path = path if path.endswith(".bwproject") else path + ".bwproject"
    name = os.path.splitext(os.path.basename(path))[0]
    projects("close", name=name)
    projects("open", path=path)
    live = bitwig("eval", [fr + ".:local_path" for fr in _file_refs()], 0)    # what the reopened project really uses
    return {"collected": len(done), "references": len(refs), "dest": dest, "MB_before": round(before / 1e6, 1),
            "MB_after": round(after / 1e6, 1),
            "still_outside": sorted({f for f in live if isinstance(f, str) and not os.path.abspath(f).startswith(os.path.abspath(dest))})}



def _version():
    try:
        from importlib.metadata import version
        return version("bitwig-mcp")
    except Exception:
        return "1.2.0"


def main():
    # Windows defaults to cp1252: sample names with emoji/Thai/Japanese would crash the server.
    sys.stdin.reconfigure(encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8")
    for line in sys.stdin:
        if not line.strip():
            continue
        msg = json.loads(line)
        mid, method = msg.get("id"), msg.get("method")
        if mid is None:
            continue  # notification
        try:
            if method == "initialize":
                result = {"protocolVersion": msg["params"].get("protocolVersion", "2025-06-18"),
                          "capabilities": {"tools": {}},
                          "serverInfo": {"name": "bitwig", "version": _version()}}
            elif method == "tools/list":
                result = {"tools": TOOLS}
            elif method == "tools/call":
                p = msg["params"]
                try:
                    data = call_tool(p["name"], p.get("arguments") or {})
                    result = {"content": [{"type": "text", "text": json.dumps(data, ensure_ascii=False)}]}
                except Exception as e:
                    result = {"content": [{"type": "text", "text": f"{type(e).__name__}: {e}"}], "isError": True}
            elif method == "ping":
                result = {}
            else:
                raise ValueError(f"method not found: {method}")
            resp = {"jsonrpc": "2.0", "id": mid, "result": result}
        except Exception as e:
            resp = {"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": str(e)}}
        sys.stdout.write(json.dumps(resp) + "\n")
        sys.stdout.flush()


if __name__ == "__main__":
    main()
