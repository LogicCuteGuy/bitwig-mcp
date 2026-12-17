---
name: bitwig-make-song
description: Make, arrange and mix a complete song of ANY genre in Bitwig with the Bitwig MCP - research the genre blueprint, pick sounds (Serum 2 / plugin presets, sample libraries), write parts from a MIDI idea, arrange sections as separate clips, add transitions, movement, layering and tricks (call and response, fall-offs, chops, reverses, fills), mix in LogicCuteGuy's bus style, render and verify by measurement. Use for แต่งเพลง, ทำเพลงเต็ม, arrange, drop, breakdown, build-up, any genre (house, future bounce, future bass, trap, pop, lo-fi, orchestral...).
---

# Make a song in Bitwig (any genre)

Helpers: `scripts/song.py` (E/T, `midi_clip`, `write_sections` = one named clip per section, `audio_clip` with reverses,
`sampler`, `new_track`, `render`, `read_wav`, `pitch`), `midifile.py` in the repo root (stdlib .mid reader, also used by `bitwig_import_midi`).
Genre references: `genres/*.md`. Worked example: `examples/future-bounce/` (full 104-bar song).
Related skills: bitwig-mix-workflow, reference-track-analysis, bitwig-plugin-control, bitwig-automation-groove, bitwig-render-offline, logiccuteguy-sidechain-style,
bitwig-projects-recovery, orchestral-mix-bitwig.

## Workflow
1. **Blueprint first.** Read `genres/<genre>.md` if it exists; otherwise research (web search / a guide the user gives) and
   write one: tempo, swing, drums, bass style, chord/lead sounds, section form + bar counts, drop vs breakdown contrast, mix
   targets. Save it as `genres/<genre>.md` so the next song starts from it.
2. **Save, then work** (`bitwig_projects(action="save")`; new song = save-as a new name). Save after every big step.
3. **Sounds.** Search before inventing: `bitwig_files` (sample libraries: loops at the song's BPM/key, one-shots, FX),
   Serum 2 presets (`bitwig_load_preset`), any VST3 (`bitwig_insert_plugin`). Probe unknown instruments: render one note per
   key and check pitch/octave before writing parts.
4. **Parts from the idea.** Split a MIDI idea into melody (upper notes) and harmony (roots / chords per beat range). Generate
   parts in Python per section, then `write_sections` (separate clips per section - the user wants them split, not one long clip).
5. **Arrangement.** Sections as data `(name, start, end)`; each section function adds notes. Energy map: what enters, what
   leaves, where the contrast is (wet/wide breakdowns vs dry/punchy drops, etc.).
6. **Transitions & tricks** (pick what fits the genre): fills/rolls into every 4/8-bar turn, risers & uplifters, reverse cymbal /
   reverse vocal / rendered-and-reversed lead swells, crash + impact on downbeats, drop-outs (silence the last beat so a stutter
   pops), vocal-shot stutters, call & response between instruments, fall-off (groove continues while the lead filters/fades out),
   tape stop, curved filter sweeps.
7. **Movement:** swing (`bitwig_groove`), velocity accents + humanize, auto-pan, curved automation (`bitwig_automation`).
8. **Layering:** stack leads (main + octave + detune/supersaw + pluck), claps (+ pre-shifted), kicks (sample + synth body);
   each layer quieter and band-limited so it adds width/character, not mud. If the user says a part is messy, simplify it first.
9. **Mix:** groups first - members -> family group, group -> bus (`bitwig_group`, `bitwig_mix(output=...)`, see
   logiccuteguy-sidechain-style); odd per-track routing only if needed; stock devices first, plugins
   where they earn it (OTT, saturation, transient shaper, reverb/delay returns), master ceiling.
10. **Mix** with bitwig-mix-workflow (measure group stems in short slices, group faders, master Tool/fader).
11. **Verify by render, not by assumption** (bitwig-render-offline): section RMS/LUFS, pre-fader stems for fades, sidechain dip,
    bass pitch per chord, master true peak <= -1 dBTP. Fix what the numbers say, re-render.

## Rules that came from mistakes
- Import MIDI files with `bitwig_import_midi` - `insertFile` on a .mid opens Bitwig's modal "Import Tempo Automation" dialog, which the MCP can't answer.
- Write every part to the drop's bass grid (lead re-timed, chords on every bass hit, perc interlocking) - see genres/future-bounce.md.
- "rev lead" can mean REVERB lead, not reverse: ask/confirm ambiguous effect names before building tracks.
- Before blaming routing for a silent group, look for devices/automation on the group itself.
- Name new tracks by diffing the track list (song.py `new_track`) - a default-name prefix match once renamed 'FX Hits'.
- Automation values are display units (Hz / dB / 0..1); points default to steps unless shaped (bitwig-automation-groove).
- Track routing: use `bitwig_mix(output=...)` (UI setter + engine rebuild). Setting model fields alone doesn't reach the engine.
- Name lookups: track names are case-sensitive-first ("Bass" vs "BASS" group).
- Busy parts (bass with ghosts + hops + slides + fills all at once) turn to mush; one idea per bar, variation every 4-8 bars.
- Keep the user's template/style (their buses, master chain) - add to it, don't replace it.
