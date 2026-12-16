---
name: reference-track-analysis
description: Learn from reference songs or reference MIDI (any genre) - measure tempo, key, loudness, tonal balance, width, sidechain pump, the bar-by-bar arrangement (intro/breakdown/build/drop lengths, where the kick is, hat density, risers) and the 16th-note rhythm of kick/bass/lead/hats; analyze pack MIDI to see how parts are written; compare with the current song and turn the differences into concrete changes. Use for ฟังเพลงนี้เป็น ref, reference track, วิเคราะห์เพลง, ดู midi เขาเขียนยังไง, เทียบกับเพลงเรา.
---

# Reference analysis (audio + MIDI)

Scripts (in `../bitwig-make-song/scripts/`, need ffmpeg; run with `python -I`):
- `refanalyze.py file...` -> JSON: duration, BPM, key, energy map per bar (`D` drop-level, `b` mid, `.` quiet), sections,
  drop vs quiet tonal balance (sub/bass/mid/high/air dB), side-vs-mid width, sidechain pump curve over the beat.
- `refarrange.py file...` -> table per 4 bars (energy, kick on beats, bass, music level, hat density /16, rise/fall of brightness)
  + drop rhythm grids for kick / bass / music / hats on 16ths.
- MIDI packs: parse with `midifile.py`, group by role from file names (bass, lead, pluck, chord, pad...) and measure onsets/bar,
  16th-position share (beat/e/and/a), note length, interval mix (repeat/step/3rd-5th/octave), notes per onset; print grids.

## Workflow
1. Find the files (`bitwig_files` for libraries; user folders with a name filter - big folders are slow to list).
2. Run both scripts on every reference **and on our own render** (same method = fair comparison).
3. Read it as a table: BPM/key/LUFS, section lengths in bars, what each section contains, drop balance/width, rhythm grids.
4. Pull out patterns shared by most references; ignore one-offs. Write them into `../bitwig-make-song/genres/<genre>.md`.
5. Propose concrete changes (bars, parts, levels) and ask before applying big structure changes; apply on "yes".

## Reading the numbers (caveats)
- Heavily limited masters (very loud) give saturated rhythm grids (onsets everywhere) - use the less crushed references for rhythm.
- The "bass" band (120-300 Hz) contains kick body: bass-on-beat in the grid may be the kick. Cross-check with MIDI.
- Lossy files (ogg/mp3) read true peak above 0 dBTP - compare LUFS, not TP.
- Our tempo estimate can be off by ~1 BPM; key is a chroma guess (relative major/minor can swap).

## Findings so far
Future bounce: see `../bitwig-make-song/genres/future-bounce.md` ("Reference songs" and "How the pros write it").
