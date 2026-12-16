---
name: bitwig-automation-groove
description: Movement in Bitwig through the MCP - arranger automation with curves on any device/plugin parameter (filter sweeps, lead fall-offs, reverb wet, OTT depth, Serum params), units that actually work, global swing with measured values, auto-pan, mixer volume/pan/sends. Use for automation, curve, cutoff sweep, filter build, fade, swing, shuffle, groove, auto pan, ใส่ movement, ใส่ swing, เส้นโค้ง automation.
---

# Automation, groove, auto-pan (Bitwig MCP)

## Automation - `bitwig_automation(track, device, param, points, curve=0, step=false, clear=false)`
- `points` = `[[beat, value], ...]` or `[[beat, value, curve], ...]`; `clear=true` replaces old points.
- **Values are in display units**: Hz for filter cutoff (template high-pass = 123.3 Hz, open low-pass = 20000),
  dB for gains (Filter `POST_GAIN` -24..+24), 0..1 for percent params (reverb `Mix`) and plugin params.
  The tool picks the right unit itself (`"DECIBEL"` for dB params, `"NONE"` = engine domain otherwise).
  Pitfall that cost a mix: with `"NONE"` a dB param takes LINEAR gain (0 = silence, -40 = huge boost).
- **Shape**: Bitwig inserts points as `HOLD` (step). The tool sets `LINEAR` + `curvature` per point
  (segment after the point). Measured: **+curve = fast start then flattens; -curve = slow start, fast end.**
  Build-ups: `-0.6`. Natural fade-outs: `-0.4..-0.6`. `step=true` keeps steps.
- A jump = two points 0.05 beat apart (`[31.95, 800], [32, 123.3]`).
- Where it lives: `track.:automation_lanes.:lanes[i]` (`value_atom` = the parameter) `.:arrangement_timeline.:outside_timeline.:events`
  (`time`, `value`, `interpolation_mode`, `curvature`); read back with `get_normalized_value_at_time(t, false, value_type)`.
- Remove a parameter's automation: `atom.:delete_all_automation_lanes()` (works; `clear_automation_command` needs a transaction - avoid).

Recipes (future bounce): music-bus high-pass build 123 Hz -> 1.5-2 kHz over the last 2-8 bars (`-0.6`), snap back on the downbeat;
lead **fall-off** = Bitwig Filter at the end of each lead track: cutoff 20 kHz -> 250 Hz and `POST_GAIN` 0 -> -24 dB, staggered
(octave lead first, main lead last) while drums/bass keep going; reverb `Mix` wet in breakdowns (1.0), dry in drops (0.35).

## Mixer automation: volume cuts and reverb throws
`param` can be `"volume"`, `"pan"` or `"send:<bus>"` on any track or group (values in dB).
- **Volume cuts (future bounce drop)**: step automation on the music bus volume (LowCutSide): 0 dB -> -70 dB for an 8th in the
  latest beat-slot of each 2 bars where the lead has no note, plus a 16th stutter every 4 bars. Drums/bass keep playing.
- **Reverb bloom when the lead lets go**: LEADS group `send:Reverb` (POST) closed while notes play; from each note end with
  a gap >= 0.4 beat it rises -18 -> -3 dB (curve -0.5) and closes just before the next note (frequent, ~60 per 2 drops). Script: `bitwig-make-song/examples/future-bounce/drop_fx.py`.

## Swing - `bitwig_groove(enabled, shuffle, rate, accent)`
Measured: shuffle 0.25 -> 56 %, 0.35 -> ~58 %, 0.5 -> 62.5 %, 0.75 -> 69 % swing on 16ths. Only odd 16ths move (kick/clap stay).
Accent defaults to 100 %.

## Auto-pan
`bitwig_load_preset(track, "Auto-Pan", replace=false)` + static `bitwig_mix(track, pan=-0.35)`, alternate sides per layer.

## Mixer - `bitwig_mix(track, volume_db, pan, mute, solo, sends={bus: {db, mode}})`
Raw volume/send = 10^(dB/60); sends top out at 0 dB (asking +5 gives 0). Master fader is after the master chain:
lowering it lowers true peak 1:1 (used for the -1 dBTP ceiling).
