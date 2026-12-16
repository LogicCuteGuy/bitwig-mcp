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
