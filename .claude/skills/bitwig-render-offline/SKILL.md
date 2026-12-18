---
name: bitwig-render-offline
description: Render (bounce/export) any time range of a Bitwig project to WAV in the background with the Bitwig MCP - full mix or several track stems in one pass, no Export dialog, no playback - then analyze LUFS/true peak/pitch. Use for render, bounce, export audio, stems, ฟังผล, วัด LUFS, ตรวจ mix, เช็คโน้ต.
---

# Offline render in Bitwig (MCP)

Tool: `bitwig_render(tracks=["Master", "Bass", ...], start, end, out)` (beats). `out` = a `.wav` for one track or a
folder for several (default `Documents\Bitwig Studio\MCP Renders`). Returns files + LUFS + true peak.
Python: `server.render(tracks, start, end, out)`; analysis `server.analyze_audio(path)`.

## When to render (LogicCuteGuy's rule: renders are slow)
While producing: rough-mix from known targets and DON'T render test mixes on your own - offer it. Render/export only on
request, and only the range/stems asked for (8 bars, one stem, `prefader=true` for a single lead). Full song ~2-4 min.

## How it works (don't change without reason)
- Uses Bitwig's own render queue the way its internal command server does: per track
  `track.@mTarget.@v33.!AZY()` (post-fader source) -> `Sink.request(src, from, to)` -> `Sink.start(document)`.
  Raw PCM streams into the extension's `Sink`; server.py adds the WAV header.
- Format = `document.!R3h().@EwU` sample rate (44.1 kHz) and `document.!e2N()` bit depth (project, usually INT24).
- 8 beats take ~5 s; a 16-bar drop with 12 stems ~26 s. Needs an active audio engine (`app.activateEngine()`).

## NEVER (each crashed Bitwig or did nothing)
- `Zv`/`TQb` test-harness render jobs - crashed Bitwig, lost an unsaved project.
- `document.:export_arranger_time(...)` (accepts, writes nothing), `render_on_engine_for_test` (0-byte file).

## Checks worth doing after a render
- Stem LUFS table -> set faders/sends toward targets (raw volume = 10^(dB/60)).
- Pitch check of bass/sub per chord (FFT peak in a 0.4-beat window after the note) to confirm octave and harmony.
- Ducking check: RMS 30 ms after each kick vs on the off-beat on a sidechain bus (expect -6 to -13 dB).
- Master true peak must be <= -0.5 dBTP; if not, lower the limiter output (see bitwig-plugin-control).

## More facts (2026-12-16)
- Groups render through their internal master track (`render` detects `track_group` automatically).
- `prefader=true` taps `pre_fader_source` (before the fader, after devices).
- "Only one rendering task can be started at a time" = the previous job hasn't released yet: wait a few seconds, retry.
- A render started while the engine reloads a plugin (state swap / preset load: log "Asking engine to load plug-in
  preset" then "Starting rendering" with no "doStartAfterRealtime") hangs forever, and every later render says
  "Only one rendering task". render now waits for `document.:is_engine_ready` and not `:is_engine_loading_plugins`.
  If it happens anyway: cancel, engine restart and deleting the plugin do NOT clear it - save, close, reopen the
  same project (`bitwig_projects` save/close/open; not a clone).
- A sink opens its file only on the first audio chunk and raw names are unique per run (no locked leftovers).
- Live alternative to rendering: play + read the `meters` root (rms/peak per track in tracks-bank order).

## Pitch checks (from the botanica song)
- Single note: song.py `tune_sampler` / `pitch(seg, sr)` on a held test note rendered after the song end (clear it after).
- Per note in a section: f0 between each note's start and the next onset vs the written key (ignore octave, > 40 cents = off).
- Per chord: top pitch classes of each 8-beat window must be in that chord's scale. Distorted/inharmonic sounds read badly
  on chroma - confirm with a single-note test before "fixing" them.
