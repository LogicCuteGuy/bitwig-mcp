# Bitwig internals learned the hard way (Bitwig Studio 6.1)

Obfuscated Java names (`v33`, `TUp`, `M_`, `qKA`, `VKP`, `AZY`, `EwU`, `Wfd.AuQ`, ...) change between Bitwig versions -
re-derive them with `javap` against `bin/bitwig.jar` after an update. Stable model member names do not change.

## Never do (crashed Bitwig or lost work)
- Start render jobs from the internal test harness (`Zv` + `TQb.Iz2()`) - crashed the GUI thread, unsaved project lost.
- `modulator_grid.:add_empty_device()` - "Undo Add auxiliary device" change left open, GUI thread crash.
- Set `clip_reference.:timeline(otherTimeline)` - moves and disposes the source content.
- `insertFile` on a `.mid` (slot or device chain) opens the modal "Import Tempo Automation" dialog and blocks;
  use `bitwig_import_midi` (parses the file, writes notes through the model).
- Post keyboard input to Bitwig's window - lands as single-key shortcuts (Commander doesn't open).
- `select_projectN` actions don't switch projects (use `app.nextProject()`); `action("Close")` closes the active project
  without asking.

## Does nothing / misleading
- `document.:export_arranger_time(...)` accepts and writes nothing; `render_on_engine_for_test` writes 0 bytes.
- Setting `track_destination.:destination` / `engine_destination` fields only changes the model - the engine keeps the old
  route until the track is reactivated (or the engine restarts).
- Plugin display text can lag after a parameter write (kHs, Valhalla, lamb) - trust the stored `value`.
- `file_reference.:local_path` is runtime only; the saved location is `initial_file_location.absolute_path`
  (and `path_in_project` for project-relative files).

## Units
- Automation (`insert_decimal_automation_point_command`, unit `"NONE"`) takes the engine domain: Hz for filter cutoff,
  **linear gain for dB params** - use unit `"DECIBEL"` for dB values. Points are inserted as `HOLD`; shape them with
  `interpolation_mode("LINEAR")` + `curvature(-1..1)` (+ = fast start, - = slow start).
- Volume / send raw values are cubic: raw = 10^(dB/60); sends top out at 0 dB.
- Filter cutoff value is a pitch (47 ~ 123 Hz), display unit Hz.

## Useful anchors
| what | where |
|---|---|
| App singleton | `cls("com.bitwig.flt.app.Wfd").!AuQ()` (`.@vKa` open documents, `.!v33(path, callback)` open project) |
| Document | `track(...).:get_document()` (`location`, `is_modified`, `save_as_command`, `track_group`) |
| Groups | `document.:track_group.:group_tracks([...])`, `group.:insert_main_tracks([...], i, false, null)`, `group.:ungroup()` |
| Track mixer | `model.:mixer` (`volume`, `pan`, `sends[i].:send_amount`) |
| Plugin params | `device.:device_contents.:parameters[k]` (`name`, `value`, `display`, `set_normalized_from_controller`) |
| Stock device params | `device.:device_contents.:child_components[k]` (`name`, `preset_identifier`, raw `value`) |
| Sampler sample | `child_components[i]` of type `sampler_resource_component` `.:resource.:sample_reference_handle...` |
| Automation points | `model.:automation_lanes.:lanes[i].:arrangement_timeline.:outside_timeline.:events` |
| VST3 ids | `<BITWIG_DATA_DIR>/cache/vst3-metadata-*` |
| Stock device UUIDs | `<BITWIG_DATA_DIR>/index/*-bitwig-devices.index` |
| Serum 2 state | `.SerumPreset` = XferJson + `[u32 size][u32 2][zstd(CBOR)]`; processor state = same CBOR + `"component":"processor"` |
