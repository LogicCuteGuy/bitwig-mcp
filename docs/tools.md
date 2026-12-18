# Tool reference

Generated from `server.TOOLS` (regenerate: `python -I docs/gen_tools.py`).

## `bitwig_eval`

Run expressions against the full Bitwig Studio controller API (read or control anything). Roots: host, app, transport, arranger, mixer, groove, project, detail, tracks (flat bank of 128 incl. groups),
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
  Explore anything with .:: and .:?; raw Java: X.@field X.!method(args) X.@@ X.!! cls("name"), $var = expr.

| parameter | type | default | notes |
|---|---|---|---|
| `exprs` *(required)* | array |  | Expressions, run in order. |
| `depth` | integer | 1 | How deep to serialize returned objects (0 = bare value, 2+ includes sub-banks). |
| `read_after` | array |  | Expressions to read after wait_ms, to see the result of changes. |
| `wait_ms` | integer | 200 |  |

## `bitwig_describe`

List the interfaces and every method (with argument types) of the object an expression returns. Use it to discover the API, e.g. 'transport', 'tracks[0]', 'cursorDevice', 'browser'.

| parameter | type | default | notes |
|---|---|---|---|
| `expr` *(required)* | string |  |  |

## `bitwig_plugin_health`

Find crashed / failed plugins on every track (Bitwig's 'Plug-ins crashed' banner: one host crash takes all plugins down) and, with reload=true, reload them (= 'Reload crashed plugins') and wait until they are back. Run it after any 'Plugin host died' error.

| parameter | type | default | notes |
|---|---|---|---|
| `reload` | boolean |  |  |

## `bitwig_actions`

List Bitwig's application actions (every menu command and shortcut) as id/name/category, filtered by a case-insensitive substring. Run one with bitwig_eval 'action("<id>").invoke()'.

| parameter | type | default | notes |
|---|---|---|---|
| `filter` | string |  |  |

## `bitwig_snapshot`

Overview of the open project: project name, transport, all tracks with mixer state and devices, return tracks, master, selected device with all its parameters, peak meters.

## `bitwig_files`

Search the sample/preset library: Bitwig install, the Bitwig user folder, installed Bitwig packs and the the user's sample folders (BITWIG_LIBRARIES). Every word must appear in the path ('kick 909', 'cymatics snare'); words with * or ? glob the file name ('*124*'). ext filters by type (['wav'], ['mid'], ['bwpreset']). The first call builds a cached index (~20 s); pass refresh=true after adding samples.
Load a result with bitwig_eval:
  MIDI file: use bitwig_import_midi (insertFile on a .mid opens a tempo dialog Bitwig waits on)
  audio clip into a launcher slot: track("Drums").clipLauncherSlotBank()[0].replaceInsertionPoint().insertFile("<path>")
  sample (becomes a Sampler) or preset onto a track: track("X").endOfDeviceChainInsertionPoint().insertFile("<path>")
  sample onto a drum pad: select the Drum Machine as cursorDevice, then drumPads[36].insertionPoint().insertFile("<path>")

| parameter | type | default | notes |
|---|---|---|---|
| `query` *(required)* | string |  |  |
| `ext` | array |  |  |
| `limit` | integer | 50 |  |
| `refresh` | boolean | false |  |

## `bitwig_analyze_audio`

Analyze an audio file (bounce, export, recording, sample): integrated LUFS, loudness range, true peak, sample peak, RMS, crest factor, DC offset, stereo correlation, side/mid ratio, spectral centroid and octave-band spectrum.

| parameter | type | default | notes |
|---|---|---|---|
| `path` *(required)* | string |  |  |
| `start` | number |  | seconds |
| `duration` | number |  | seconds |

## `bitwig_capture`

Record N seconds of what Bitwig is playing (speaker loopback) and analyze it like bitwig_analyze_audio. Start playback first (transport.play()); solo a track via bitwig_eval to measure that track alone.

| parameter | type | default | notes |
|---|---|---|---|
| `seconds` | number | 10 |  |
| `device` | string |  | Part of a device name: a recording input that carries Bitwig's output (e.g. 'VBMatrix Out 4'), or an output device to loopback. Default: Windows default speaker. |

## `bitwig_place_audio`

Put an audio file straight onto an audio track's arranger timeline (instant, undoable, no recording): track (name), file (a path, or a library search like 'cymatics top loop 124'), start and length in beats. The sample fills the length.

| parameter | type | default | notes |
|---|---|---|---|
| `track` *(required)* | string |  |  |
| `file` *(required)* | string |  |  |
| `start` *(required)* | number |  |  |
| `length` *(required)* | number |  |  |

## `bitwig_place_clip`

Put a launcher clip onto the arranger timeline: track (name), slot (launcher slot index), start and length in beats (bar 5 in 4/4 = beat 16). Exact independent copy (notes incl. expressions, audio incl. stretch, clip settings), looped over length; instant, undoable, no recording. Make the clip first with createEmptyClip + clip.setStep, or bitwig_import_midi(slot=...).

| parameter | type | default | notes |
|---|---|---|---|
| `track` *(required)* | string |  |  |
| `slot` | integer | 0 |  |
| `start` *(required)* | number |  |  |
| `length` *(required)* | number |  |  |

## `bitwig_render`

Offline-render the arrangement to WAV in the background (no dialog, no playback, no recording; uses Bitwig's own render engine at project bit depth): tracks (names, 'Master' = the mix; several = stems in one pass), start/end in beats, out = a .wav path (one track) or a folder (several). Returns the files with LUFS/true peak.

| parameter | type | default | notes |
|---|---|---|---|
| `tracks` | array | ["Master"] |  |
| `start` *(required)* | number |  |  |
| `end` *(required)* | number |  |  |
| `out` | string |  |  |
| `prefader` | boolean | false | tap before the fader (tracks routed by PRE sends have -inf faders) |

## `bitwig_plugin_state`

Read or write ANY plugin's complete state - what host parameters can't reach (Ozone's module chain, Auto-Tune's scale, presets inside the plugin). Without file: decodes it to an editable text file (JUCE -> XML, iZotope -> JSON) and returns its path. Edit it, call again with file=<path>: the device is replaced in place with the new state - no plugin window, nothing the user sees. Verify by render.

| parameter | type | default | notes |
|---|---|---|---|
| `track` *(required)* | string |  |  |
| `device` | integer/string | 0 |  |
| `file` | string |  |  |

## `bitwig_load_preset`

Load a plugin/device preset onto a track: Serum 2 .SerumPreset (converted to plugin state, works in the background), .vstpreset (any VST3: Serum 2, Kontakt, Diva...), .bwpreset (Bitwig devices). preset = a path or a search (Serum 2 preset library first, then sample libraries), e.g. 'naughty bounce' or 'pluck'. replace=true (default) replaces the track's first device (the instrument); false appends.

| parameter | type | default | notes |
|---|---|---|---|
| `track` *(required)* | string |  |  |
| `preset` *(required)* | string |  |  |
| `replace` | boolean | true |  |

## `bitwig_plugin_params`

Read or set ANY parameter of a device on a track ('Master' ok), by name: plugins (all of Serum 2's ~520 params, any VST3/CLAP; set values are normalized 0..1, returns display text) and Bitwig stock devices (set raw values in the parameter's unit, e.g. Saturator Drive in dB, Filter Frequency as pitch; returns value + unit). device = chain index (0 = first), filter = name substring.

| parameter | type | default | notes |
|---|---|---|---|
| `track` *(required)* | string |  |  |
| `device` | integer/string |  | chain index, or a path into a nested slot: "0/Carrier/1" = device 1 in slot Carrier of device 0 |
| `filter` | string |  |  |
| `set` | object |  |  |

## `bitwig_insert_plugin`

Insert a device onto a track ('Master' ok) by name. Order: Bitwig STOCK devices (Saturator, EQ+, Compressor, Reverb, Filter, Tool... 150+), then CLAP, then VST3, then VST2 (64-bit, then 32-bit). AU (macOS) is listed only - Bitwig's API can't insert AUs. format = 'stock'|'clap'|'vst3'|'vst2' forces one. Prefer stock; use plugins when stock can't make the sound. Set parameters with bitwig_plugin_params. list=true returns matches with format and bits.

| parameter | type | default | notes |
|---|---|---|---|
| `track` | string |  |  |
| `plugin` *(required)* | string |  |  |
| `slot` | string |  | insert into a nested slot instead: "0/Carrier" (device index / slot name, e.g. Vocoder Carrier/Modulator) |
| `index` | integer |  | 0 = start of chain; default end |
| `list` | boolean | false |  |
| `format` | string |  | stock/clap/vst3/vst2 (default: best by the order above) |

## `bitwig_mix`

Mixer for a track or group ('Master' ok): output (route the track/group into another track, FX bus or group, e.g. 'SideChain', 'LEADS', 'Master' - real routing), volume_db, pan (-1..1), mute, solo, sends = {bus name: {db, mode: 'PRE'|'POST'|'AUTO', enabled}}. Returns the resulting mixer state.

| parameter | type | default | notes |
|---|---|---|---|
| `track` *(required)* | string |  |  |
| `output` | string |  |  |
| `volume_db` | number/null |  |  |
| `pan` | number |  |  |
| `mute` | boolean |  |  |
| `solo` | boolean |  |  |
| `sends` | object |  |  |

## `bitwig_automation`

Write arranger automation on a track/group mixer ('volume', 'pan', 'send:<bus>' e.g. 'send:Reverb' for throws) or any device parameter: track, device index, param (name or id, e.g. 'Frequency'/'CUTOFF' on a Bitwig Filter, 'Depth' on OTT, any Serum 2 param), points = [[beat, value], ...]. Value is the parameter's raw value for Bitwig devices (see bitwig_plugin_params/describe; Filter cutoff is a pitch: 47 ~ 120 Hz, 84 ~ 1 kHz) and 0..1 for plugins. Ramps with optional curvature per point (or step=true); clear=true replaces old points.

| parameter | type | default | notes |
|---|---|---|---|
| `track` *(required)* | string |  |  |
| `device` | integer | 0 |  |
| `param` *(required)* | string |  |  |
| `points` *(required)* | array |  | [[beat, value], ...] or [[beat, value, curve], ...]; value in display units (Hz, dB, 0..1); curve -1..1 bends the segment after the point (0 = straight) |
| `curve` | number | 0 | default curvature for points without one |
| `step` | boolean | false | hold/step instead of ramps |
| `clear` | boolean | false | delete existing automation of this parameter first |

## `bitwig_groove`

Global groove: enabled, shuffle (0..1; 0.35 ~ 58% swing on 16ths), rate ('1/8'|'1/16'), accent (0..1). Applies to clips with shuffle on (default). Returns the state.

| parameter | type | default | notes |
|---|---|---|---|
| `enabled` | boolean |  |  |
| `shuffle` | number |  |  |
| `rate` | string |  |  |
| `accent` | number |  |  |

## `bitwig_projects`

Projects & recovery: action = list (open projects, active, modified, engine) | open (path) | switch (name) | save (current; path = save as) | close (name; saves first unless discard) | new | engine (activate audio engine) | recovery (list auto-backups / temp recovery projects, newest first) | recover (path from recovery). Several projects can be open; every other tool works on the ACTIVE one, so switch first. If Bitwig crashed, any tool relaunches it, reopens the last saved project and activates the engine.

| parameter | type | default | notes |
|---|---|---|---|
| `action` *(required)* | string |  |  |
| `path` | string |  |  |
| `name` | string |  |  |
| `discard` | boolean | false |  |

## `bitwig_group`

Put tracks into a new group track and name it (tracks=['Kick','Clap','Snare'], name='DRUMS'), or move them into an existing group (into='PERC'). ungroup=name dissolves a group. Route the group with bitwig_mix(track=group, output=bus).

| parameter | type | default | notes |
|---|---|---|---|
| `tracks` | array |  |  |
| `name` | string |  |  |
| `into` | string |  |  |
| `ungroup` | string |  |  |

## `bitwig_collect`

Collect every sample the active project uses (audio clips + Sampler devices) into dest folder (default: '<project folder>/samples'), converting to ogg/flac/wav (ogg = small, for demos) and re-pointing the project's file references to the copies. Then save and reopen the project so the engine loads the new files.

| parameter | type | default | notes |
|---|---|---|---|
| `dest` | string |  |  |
| `format` | string | "ogg" |  |
| `quality` | number | 6 |  |

## `bitwig_import_midi`

Import a MIDI file as a clip without Bitwig's import dialog (insertFile on a .mid pops up 'Import Tempo Automation' and blocks): track (instrument track name), file (path or library search), start (beats, arranger) or slot (launcher slot index). All notes of all MIDI tracks/channels go into one clip, length rounded up to whole bars. tempo=true also sets the project tempo from the file.

| parameter | type | default | notes |
|---|---|---|---|
| `track` *(required)* | string |  |  |
| `file` *(required)* | string |  |  |
| `start` | number | 0 |  |
| `slot` | integer |  |  |
| `tempo` | boolean | false |  |

## `bitwig_grid`

Bitwig Grid (Poly Grid / FX Grid / Note Grid) on a track: action=list (modules with position, knobs, inputs with their cable source, outputs) | connect (src 'Module:Output port' -> dst 'Module:Input port'; modules by name or #index) | set (module, param, value raw). New modules can't be created through the model (Bitwig needs its UI for that): start from a Grid preset (bitwig_load_preset) and rewire/tune it.

| parameter | type | default | notes |
|---|---|---|---|
| `track` *(required)* | string |  |  |
| `device` | integer | 0 |  |
| `action` | string | "list" |  |
| `src` | string |  |  |
| `dst` | string |  |  |
| `module` | string |  |  |
| `param` | string |  |  |
| `value` | number |  |  |

## `bitwig_sampler`

Stock Sampler as a sampler / granular synth: load a sample file (adds a Sampler at the end of the chain if the track has none, or replaces the sample of the Sampler at `device`), set the playback engine mode=REPITCH|CYCLES|TEXTURES|FRAGMENTS (granular)|SPECTRAL, and set any Sampler parameter by name or id (e.g. {"Grain Size in Time": -0.5, "Playhead Motion": 0.1, "SAMPLE_START": 30}). Returns mode and the parameters it set.

| parameter | type | default | notes |
|---|---|---|---|
| `track` *(required)* | string |  |  |
| `file` | string |  |  |
| `device` | integer |  |  |
| `mode` | string |  |  |
| `params` | object |  |  |

## `bitwig_delete_device`

Delete the device at index `device` (0-based, as bitwig_plugin_params / insert_plugin report it) from a track's chain.

| parameter | type | default | notes |
|---|---|---|---|
| `track` *(required)* | string |  |  |
| `device` *(required)* | integer/string |  | chain index, or a path into a nested slot: "0/Carrier/1" = device 1 in slot Carrier of device 0 |

## `bitwig_delete_track`

Delete tracks by exact name, one at a time: each delete waits until the track list no longer has that name before the next (deleting several in one burst hits shifted tracks).

| parameter | type | default | notes |
|---|---|---|---|
| `tracks` *(required)* | array |  |  |

## `bitwig_note_receiver`

MIDI routing inside a chain: add a stock Note Receiver at the end of `track`'s chain (or use the one at `device`) and set its source to `source` track's note output. Downstream devices (e.g. Chroma, vocoders, Note FX) then get that track's notes instead of the chain's own. With `device` pointing at an Audio Receiver (e.g. "0/Modulator/0") it sets the audio source instead: `source` track's pre-fader audio.

| parameter | type | default | notes |
|---|---|---|---|
| `track` *(required)* | string |  |  |
| `source` *(required)* | string |  |  |
| `device` | integer/string |  | chain index, or a path into a nested slot: "0/Carrier/1" = device 1 in slot Carrier of device 0 |

## `bitwig_read_project`

Read a project file without opening it: .dawproject gives the full structure (tracks, devices, clips, notes, automation); .bwproject gives referenced files, plugins and every text field (track/device names, parameter ids).

| parameter | type | default | notes |
|---|---|---|---|
| `path` *(required)* | string |  |  |
