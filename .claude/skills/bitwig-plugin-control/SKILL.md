---
name: bitwig-plugin-control
description: Use any plugin in Bitwig through the Bitwig MCP - load Serum 2 .SerumPreset presets (converted to plugin state, no UI), .vstpreset/.bwpreset presets, insert any installed VST3 by name (OTT, Pro-Q 4, Valhalla, Vital, Diva...), read/set every plugin parameter by name, automate them. Use for Serum 2, preset, ใส่ปลั๊กอิน, OTT, ปรับ parameter, sound design via MCP.
---

# Plugins in Bitwig via MCP

**Format order (LogicCuteGuy's rule):** Bitwig stock device -> **CLAP** -> **VST3** (AU v3 on macOS) -> **VST2** 64-bit -> VST2 32-bit
(AU v2). `bitwig_insert_plugin(track, "Diva")` picks the CLAP build automatically; `format="vst2"` etc. forces one;
`list=true` shows every match with format and bits. Bitwig's API inserts CLAP (`insertCLAPDevice(id)`), VST3
(`insertVST3Device(cid)`), VST2 (`insertVST2Device(int unique id)`) - not AU. Plugin lists come from Bitwig's scan caches
(`clap-metadata-*` id tag `2ec4`, `vst3-metadata-*` tag `03e2` string, `vst-metadata-*` tag `03e2` int32 4-char code;
bitness from the DLL's PE header). Parameters of every format: `bitwig_plugin_params` (checked: Diva CLAP 281, Rift VST2 41).

**Stock first:** use Bitwig devices (Saturator, Distortion, Transient Control, EQ+, Compressor,
Reverb, Delay+, Filter, Tool, Chorus+... 152 in his install) for processing; use third-party plugins (Serum 2, OTT,
Valhalla, kHs, FabFilter) only when stock can't make the sound - and say why.
`bitwig_insert_plugin(track, "Saturator")` picks the stock device automatically (`vst3=true` forces a plugin).
Stock UUIDs come from `%LOCALAPPDATA%\Bitwig Studio\index\*-bitwig-devices.index` (`plugins.bitwig_devices()`:
name, marker `c0 76 a9 37 a0 01`, +11 bytes, 16-byte UUID as two little-endian longs, low half first).
Stock params via `bitwig_plugin_params`: raw values in the parameter's unit (Saturator Drive dB, Transient Control
gains -1..1, Filter cutoff pitch) - e.g. bass grit = Saturator Drive 6 dB; snappier clap = Transient Control Attack Gain 0.4.
Plugin param display text can lag (kHs, Valhalla, lamb showed stale text) - trust the stored `value` or verify by render.

| need | tool |
|---|---|
| find/insert a VST3 by name | `bitwig_insert_plugin(track, plugin)`; `list=true` to search the 500+ scanned plugins |
| load a preset onto a track | `bitwig_load_preset(track, preset, replace=true)` - path or search ("LD Future Bounce 01", "Auto-Pan") |
| read / set parameters | `bitwig_plugin_params(track, device, filter, set={"Depth": 0.3})` (0..1 normalized) |
| automate a parameter | `bitwig_automation(track, device, param, [[beat, value], ...])` |
| load/replace a sample, granular mode | `bitwig_sampler(track, file, device, mode=TEXTURES/REPITCH/FRAGMENTS/SPECTRAL, params={"Pitch Transpose": -0.37})` |
| read/rewire/set a Grid patch | `bitwig_grid(track, device, action=list/connect/set, ...)` (no module creation) |
| feed a device another track's notes | `bitwig_note_receiver(track, source)` (MIDI routing, e.g. chords into Chroma) |
| remove a device / tracks | `bitwig_delete_device(track, i)`, `bitwig_delete_track([names])` (one at a time, verified) |
| device inside a nested slot | `bitwig_insert_plugin(track, "Polysynth", slot="0/Carrier")`; paths `"0/Modulator/0"` work in plugin_params / delete_device / note_receiver / automation |
| another track's AUDIO inside a chain | Audio Receiver (e.g. Vocoder Modulator slot) + `bitwig_note_receiver(track, source, device="0/Modulator/0")` -> source's pre-fader audio |

## Nested slots, receivers (vocoder build)
- Stock Vocoder has slots Carrier / Modulator / Wet FX; default Carrier = Brown NOISE + Audio Receiver (delete them).
  Vocoder harmony: Modulator = Audio Receiver <- vocal, Carrier = Polysynth on the track's chord notes.
- Slot insert = API cursor device: select the track in the editor, climb out of nested chains (`isNested` ->
  `selectParent`), `selectFirst/selectNext` to the parent, `getCursorSlot().selectSlot(name)`, insert there. Model path of
  slot devices: `child_components[k].:nested_device_chain.:device_chain.:devices[j]` (k = slot with that displayed_title).
- New tracks start ARMED: an armed note source makes every render of a track receiving its notes fail
  ("Could not open File") - disarm (`track(..).arm().set(false)`; song.new_track does it).

## Plugins that ignore host writes (value stored, display + sound unchanged - always verify by render)
- Antares Auto-Tune Pro: Key / Scale / Target Notes via MIDI / Learn Scale. Transpose and Retune Speed work (Retune
  normalized is INVERTED: 0 = 400 ms, 0.9 = 4 ms, 1 = 0). Follow chords by MIDI instead: "To Notes" + "All Octaves" on,
  a silent disarmed note track with the chord's scale per window, Note Receiver at the head of the chain.
  Tune state lives in the JUCE-style XML chunk (VC2!) of its .vstpreset (`ScaleGivenKey`, `AutoKeyDetectPref_ID`).
- iZotope Ozone 12: 872 params, but a fresh Ozone has NO modules in its chain - every MAX:/EQ: write is a no-op.
  The modules live in the state: use `bitwig_plugin_state` (below). The AI Master Assistant / One-Click is GUI-only;
  never ask the user to click it - do it from state (genre preset + render loop), unseen.

## Any plugin's state, unseen (`bitwig_plugin_state` / `plugins.decode_state` / `encode_state`)
Read: project save -> `plugin-states/<last_saved_plugin_state_file_name>` -> text. JUCE (`VC2!` + u32 len + XML)
-> .xml; iZotope (`u32 0x00688ADE, u32 4, u32 4+len(zlib), u32 len(json), zlib(JSON)` - the 3rd field counts the
4th, get it wrong and Bitwig silently drops the file) -> .json of {"Type","Value"} nodes; anything else opaque.
Write: edit the text, call again with file= -> packed into the real state and swapped in place via the API
`cursorDevice.replaceDeviceInsertionPoint().insertFile(...)` (cursor walked with `_cursor_to`, no window).
Swapping fails while the plugin's window is open - keep windows closed. Verify every state edit by render.
Ozone 12 specifics (`plugins.ozone_vstpreset(template, preset_xml, dst, params, chain)`):
- Presets: `%ProgramFiles%/iZotope/Ozone 12/Presets/**.xml` (685: Global/Genre-Specific Mastering/EDM.xml ...):
  `<Param ElementID ParamID Value>` maps 1:1 to `DSP State/DSP Elements/<ElementID>/<ParamID>` (display units).
  Old `Maximizer/Threshold` = state `Maximizer/Gain` with the sign flipped. Decimal commas occur in some presets.
- Chain = `DSP Elements/ElementChain/Extra Bytes` base64 of per module `b"\0" + u32 len + name`; names: Equalizer,
  Dynamics, Stereo Imager, Exciter, Low End Focus, Stabilizer, Maximizer, Vintage Limiter, Dynamic EQ, Impact, Clarity...
- Maximizer: Gain (dB drive), Margin (ceiling dBTP), Mode (IRC), Character, Prevent Intersample Clipping.
- Stereo Imager: Band 1..4 Width Percent (-100..100), Crossover Cutoff 1..3 (Hz), Prevent Antiphase.


## Serum 2 presets (how it works)
`.SerumPreset` = `XferJson` + JSON header + `[u32 size][u32 2][zstd(CBOR)]`. Serum 2's VST3 processor state is the
same CBOR plus `"component": "processor"`; header `{"component":"processor","hash":md5(compressed),"version":10.0}`.
`plugins.serum2_vstpreset()` writes that as a `.vstpreset` (class id `56534558667350736572756D20320000`) into
`%LOCALAPPDATA%\bitwig-mcp\presets`, Bitwig loads it with `insertFile`. Needs `pip install zstandard`.
Search order: `Documents\Xfer\Serum 2 Presets\Presets` (1300+), then sample libraries.
Good future-bounce patches there: `LD Future Bounce 01-04`, `BS Monster Bounce`, `BASS - Naughty Bounce`, `CH Bounce`.

## Facts
- VST3 ids come from Bitwig's scan cache `%LOCALAPPDATA%\Bitwig Studio\cache\vst3-metadata-*` (`plugins.vst3_plugins()`).
- Plugin params live at `track.@mTarget.@v33.:device_chain.:devices[i].:device_contents.:parameters[k]`
  (`name`, `value`, `display`, command `set_normalized_from_controller(v)`); a write reaches the audio (verified by render).
- Native Bitwig device params are `device_contents.:child_components[k]` atoms (`name`, `preset_identifier`, raw `value`),
  e.g. Filter `CUTOFF` is a pitch value (47 ~ 120 Hz, 84 ~ 1 kHz).
- Replace = insert at chain start, then `devices[1].:delete()`.
- Bitwig modulators: only through device presets that contain them. NEVER call `modulator_grid.:add_empty_device()`
  (crashed Bitwig: "Undo Add auxiliary device").
- OTT on a mix: Depth 0.3 on a music bus, 0.4 on bass (100% default is too much).
- Plugin automation: `bitwig_automation` on a plugin param adds a lane (`atom.:add_automation_lane()` in a tx) and writes
  events on `arrangement_timeline.:outside_timeline` (normalized values; HOLD or curvature).
- Devices insert only at chain start or end: to put one after the instrument, delete what follows and re-append.
- Sampler: `child_components[0]` = `sample_player_atom` (`playback_mode`); Pitch Transpose takes fractional semitones
  (fine tuning; in FRAGMENTS/TEXTURES the response isn't linear - re-measure after setting).
- `track(name).deleteObject()` in a burst deletes the wrong tracks (stale bank) - use `bitwig_delete_track`.
- `createDeviceBank` only works at driver init - never at runtime.
- Chroma (Xynth, VST3): Enable, Start/End Range, Color, Wet Gain, Pre/Post-Shift, High Quality, Mute Low/High Band,
  MIDI Enabled, Expand Range, Full Range MIDI, Note C..B. autochroma (imagiro): mix, stream N enabled/filter/spread.
- Sylenth1 (VST2) renders silent in offline render - use another synth for anything that gets rendered.
- **Plug-ins crashed** (banner "Reload crashed plugins", errors "Plugin host died"): one host crash takes ALL plugins down.
  `bitwig_plugin_health` lists devices whose `device_contents.plugin_device_state` isn't LOADED (CRASHED /
  COULD_NOT_LOAD_PLUGIN, with `error_message`); `reload=true` calls each `reload_plugin()` and waits. Delete the device that
  caused it first, or it crashes again. The first render after a reload can come out silent - render again.
- JUCE plugin state (autochroma, many others): b"VC2!" + u32 len + XML + JUCE private-data tail, plus a Cont chunk.
  A bare XML state crashed the host. Get a real state from `%LOCALAPPDATA%/Bitwig Studio/plugin-states/<device
  last_saved_plugin_state_file_name>` (written on project save) and swap the XML (`plugins.juce_vstpreset`).
- Group tracks keep devices on their inner master track (`.@mTarget.@v33.:master_track.:device_chain`); server.py
  `_model(track)` resolves it - every device tool goes through it (insert/params/delete/health/sampler).
- Stock Filter: Filter Mode ids 0 LP2, 8 LP4, 2 BP2, 12 BP4, 1 HP2, 11 HP4, 4 Notch, 13 Bypass; CUTOFF automation in Hz.
- Enum params (indexed_value_atom): items at `.:value_type.:items[i]` (`id`, `name`); the value you set is the `id`.
- Serum 2 voice params: Mono Toggle, Legato, A/B/C Unison (count: (n-1)/15), A Uni Width/Detune, A Octave (0.125 per octave, 0.5 = 0).
