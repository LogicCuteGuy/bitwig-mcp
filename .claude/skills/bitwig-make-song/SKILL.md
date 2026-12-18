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

## Sampling, granular and colour-bass chroma (any genre)
Example: `examples/botanica-colour-speed/` - harmony.py (shared chords/scales/check) -> song_build.py -> style_layer.py ->
grain_layer.py (resample + grains + Chroma + gain staging + movement) -> elements.py (bake loop). Blueprint: `genres/botanica.md`.
- **Resample, don't just layer.** Render one held key-60 note of a synth after the song end (`render([track], 496, 504, prefader=True)`),
  clear the temp clip, `normalize()` the file, load it with `bitwig_sampler`. Audio tracks: render 2 bars where they play.
  Save into `<project>/samples/resample/` so the project keeps them. Resample PRE-fader (post-fader files came out near silent).
- **Stock Sampler is the granular synth**: `bitwig_sampler(mode=...)` sets `sample_player_atom.playback_mode`.
  TEXTURES = pads/air (pads, nature); REPITCH = stutters, hats/shakers, vocal chops (cleanest pitch);
  FRAGMENTS (+ Sync Grains) = rolls/perc (wobbles pitch +-35 cents - not for tonal parts); SPECTRAL = smeared bass doubles.
  A FRAGMENTS file that reads silence at its start position gives a silent track - measure.
- **Colour bass = Chroma (Xynth Audio, VST3)** after the bass: MIDI Enabled 1, High Quality 1, Color ~0.65, Wet Gain 0.5,
  Expand Range 0 for bass / 1 for chords. Feed it the chords by **MIDI routing**, not 12 note-switch automations:
  a silent "Chord Keys" track holds the chord notes, `bitwig_note_receiver(track, "Chord Keys")` sits before Chroma
  (song.py `chroma_follow`). Keep Chroma LIGHT (Color ~0.35, Wet Gain ~0.3): heavy Chroma sounds fake, and it can't fix
  a source that is itself off-key - fix the source. CPU-heavy: once final, bake to audio, remove.
- **autochroma (imagiro) is a sampling tool**, used by feel on a few elements (not every sound), not a live insert: `bake(..., ac=(preset, scale))` bakes through one of its
  .impreset presets (`%APPDATA%/imagiro/autochroma/Presets`, e.g. "in a dream", "glittering", "watching waterfalls") with
  every stream's pitch scale set to the chord's scale (grains in key), then removes it. Loading = song.py
  `autochroma_preset` -> `plugins.juce_vstpreset` (copies Bitwig's saved plugin state, swaps the XML).
- **Thin colour bass = check the synth, not the notes**: write full chords (root + pad voicing), and make sure the preset
  is POLY (the "BS Punch Growl" preset was mono+legato = chords collapsed to one note), a few narrow unison voices
  (width ~0.4), and the oscillator octave isn't -2 (chords 2 octaves down = mud + off-key overtones). Measure: LUFS,
  stereo width (side/mid ~ -14 dB, side < 150 Hz ~ -19 dB), per-chord pitch classes.
  Chroma only on sources whose pitch you can't write (preset chord memories, fixed-key loops); on parts whose notes you
  write it adds wrong pitches (it re-pitched the Chops by a 4th) - leave it off.
- **Colour / off-key fix - pick the tool by what the sound is** (user's rule):
  - single-note (mono lead, vocal, flute, one-shot): **autotune** - Auto-Tune Pro (Antares), MAutoPitch (Melda),
    Nectar 4 Pitch, reTune (zplane), Melodyne; key/scale = the chord's scale, retune fast for "colour", slow for natural.
  - per-frequency (chords, pads, growls, full loops, noise): **PITCHMAP / PITCHMAP COLORS (Zynaptiq), Chroma (Xynth),
    or re-pitch** (Sampler REPITCH, `tune_sampler`, `warp(tune=True)`). Feed the chords by MIDI (Chord Keys + Note Receiver).
  - Stock fallbacks: Micro-pitch, Pitch Shifter, Freq Shifter. Keep every one of these light - heavy sounds fake.
- **Weird but beautiful chords**: extended voicings with common tones + one borrowed chord, e.g. F#m9 - Dmaj9#11 -
  Fmaj7#11 (bVI) - Eadd9. Keep the harmony in one shared module every script imports.
- **Grid**: `bitwig_grid` lists modules/cables, rewires (`connect`), sets module params. It cannot create modules.
  FX Grid presets like "Glitch Machine" add random pitch jumps = off-key; bypass (`.:active(false)`) on tonal parts.
- Check every resample's loudness: near -70 LUFS = the source rendered silent (Sylenth1 VST2 offline) - swap the source.
- Kick too heavy: lower the kick *track* (and tail: Sampler decay/sustain), not the KICK group (it feeds the sidechain trigger).
- Plugin parameter automation: `bitwig_automation` on a plugin param writes lane events (normalized 0..1).

## Bake loop (botanica elements, "sampling everything")
Find sample/instrument -> FX -> **bake** -> stretch / reverse / fade / chop -> bake again if needed -> place. Don't overthink:
many small elements beat one perfect one. song.py: `bake(track, a, b, out, fx=[stock FX...], source=<file>)` renders
pre-fader through temporary FX (removed after) and normalizes; `warp(src, out, speed, reverse, fade_in, fade_out, chop=(slice_beats, order), gain_db)`
shapes the file in numpy (chop order: slice indexes, -1 = rest; 3 ms edges, no clicks).
- **In key by construction**: bake tonal material one chord window (8 beats) at a time and place each file only on its own
  chord (`elements.py` `per_chord` / `place_tonal` assert this). Speed only x2 / x0.5 (octaves). Atonal nature (water, birds,
  wind) goes anywhere. Reverse + long fade-in = swell into the next chord/drop.
- Typical elements: Piano Bloom (piano+reverb reversed), Piano Dust (x2 chopped sparkles), Pluck Rain (pluck+delay chopped),
  Kalimba Low (x0.5 wooden pad), Water Drops (stream chopped 1/32 with rests), Bird Chops (fwd/rev alternating), Wind Swell
  (reversed wind baked again through reverb before each drop), Pad Clouds / Flute Glitter / Stream Shimmer (autochroma
  bakes). Group them (BOTANICA -> LowCutSide), gain-stage each.
- Bake only where the source actually plays: a grain FX (autochroma) on silence bakes pure noise (spectral flatness
  ~0.56 vs ~0 for a pad). `bake(ac=...)` refuses a silent dry window; check flatness of new bakes.
- `warp(..., tune=True)` measures the bake's median detune and varispeeds it to 0 cents (a Serum pluck sat -20 cents).
- **Movement (floating arrangement)**: elements enter one by one per section (1 bar apart, 2-bar fade-in), pairs trade
  places (opposite-phase 16-beat swells), fade out before a section they're not in (`float_volume` in elements.py).
  Auto-pan = Bitwig's modulation, not pan automation: LFO MOD preset "Simple Auto-Panner" (LFO1 Temposync ids
  8=4 bars, 0=2 bars, 1=1 bar, 2=1/2, 3=1/4; LFO1 Depth), a different rate per element.
- **Call & response**: two elements (Piano Dust left, Pluck Rain right) answer each other inside each chord window and
  swap roles every window; each phrase is its own chord's bake, so it stays in key.

## Percussion, cymbals, transitions, short FX (elements.py section)
- Search the libraries (`bitwig_files`): crash/ride/brushed cymbal, reverse cymbal, conga/bongo/woodblock/tambourine
  one-shots, 150 BPM perc loops, white-noise sweeps, downlifters, whooshes, zaps/glitches/blips.
- Copy one-shots into `<project>/samples/oneshots` and peak-normalize (`loud()` in elements.py). Check crest factor
  (peak/RMS): acoustic cymbals at ~40 dB (Nektar) stay inaudible even normalized - use electronic ones (~20-25 dB,
  e.g. Cymatics Future Bass Crash/Ride, KSHMR Crash). Short files read -70 LUFS (< 0.4 s) - judge them by render.
- Prefer ATONAL transition samples (noise sweeps, cymbals, whooshes, downlifters) - pitched risers/impacts can be off-key.
- Hand perc = one-shots in one 8-beat audio clip pattern (offbeat bongos, conga, woodblock, tambourine), sparse version
  in breakdowns. Crash on drop downbeats + every 8 bars, brushed cymbal at breakdowns, ride in the last drop,
  reverse cymbal ending on every section start, noise sweep into drops, downlifter out of them, whoosh at 8-bar turns,
  zap/glitch on the last 1/2 beat of each 2-bar phrase in drops.
- Sound filter: stock Filter (LP 4-pole) on the MUSIC group: fall-off (close over the last 8 beats of a drop that goes
  into a breakdown), open again over 16 beats. Group the new tracks (PERC FX -> Lowcut); stage sparse tracks in a drop.

## Fills (song_build.py `fills()`, elements.py Hand Perc)
- Every 8-bar phrase end in drops: 4/4 sections = 16th snare roll over 3 beats with a velocity ramp, ending in the
  1-beat dropout before the downbeat crash; half-time sections = 16th-triplet roll over the last 2 beats. Every 4-bar
  turn: 2-hit snare flick. Hand perc gets a fill bar (bongo 16ths + conga accents) in a 32-beat pattern, last beat silent.
- Dedupe hits on the same time (fill on top of a groove snare = double trigger, keep the louder).
- Verify with onset detection on a render of the fill window (quiet ramp-start hits may fall under the threshold).

## Vocals (vocals.py) - main vocal clear, harmony/FX around it
- Source: a real acapella from the user's library at song tempo, key = song key or its relative (F#m for A major).
  Map its notes (YIN f0, not FFT peak = harmonic misreads) and pick per section the phrase start with the fewest
  notes off the chords at that position.
- Autotune (single-note lead): Antares Auto-Tune Pro, Retune Speed 0.9 (normalized is INVERTED: 0 = 400 ms, 0.9 = 4 ms).
  Its Key/Scale/MIDI switches ignore host writes for key: drive it by MIDI ("To Notes" + "All Octaves"): a silent
  "Tune Keys" instrument track holds the chord's scale (C2-B6) per chord window, a Note Receiver at the head of the
  vocal chain feeds it. Verified 0-2/37 off (chord edges), median 5 cents. (Fallback: MAutoPitch with its 12 note
  switches automated per chord.)
- New tracks are ARMED by default: an armed note source makes renders of every track receiving its notes fail
  with "Could not open File" -> song.new_track disarms.
- MAIN vocal must be heard clearly: no volume automation on it, fader set by measurement to the loudest music group's
  level (-14 LUFS in the drop = MUSIC); echo throws only on the phrase's last 2 beats; VOCALS group target -12.5.
- Vocoder harmony (Prismizer/Bon Iver style): stock Vocoder on an instrument track; Modulator slot = Audio Receiver
  <- lead (pre-fader), Carrier slot = Polysynth (delete the default Brown NOISE + Audio Receiver); the track's own notes
  = chord tones -> in key by construction. Sits ~7 dB under the lead, + Chorus, Sky Verb send.
- Nested slots via MCP: `bitwig_insert_plugin(slot="0/Carrier")`, device paths "0/Modulator/0" in plugin_params /
  delete_device / note_receiver (an Audio Receiver there takes the source's pre-fader audio).
- FFT morph = bake loop: bake lead + carrier (stream / pad) over the SAME window, `fft_morph(a, b, out, (x0, x1))`
  (magnitudes |A|^(1-x)|B|^x), warp fades, place back on that window -> voice turns into water / dissolves into the pad.

- DROPS STAY INSTRUMENTAL (user: a full lead in the drop steals the drop): the lead plays breakdowns/builds only;
  in drops just ear candy baked from it at the same spot (vox_fx.py). Lead level measured in a breakdown (-17 LUFS);
  VOCALS group target in the drop -19 (chops). Re-check: breakdown master must stay ~5 dB+ under the drop.
- Use the whole acapella, different lines per section (verse in breakdowns, pre-hook in builds) - one line repeated
  everywhere reads as "too few lyrics".
- Vocal FX chain (vox_fx.py), all dry until their moment: Delay-2 1/16 slap rising through builds, Delay+ dotted-1/8
  ping-pong throws, Reverb wash on the last word of calm phrases, Echo send throws (finish.py). Drop ear candy on
  "Vox FX": glitch = loudest 2 voiced beats of the phrase's last chord window (pick by RMS: phrase ends are often
  breaths) chopped [0,1,2,3,0,1,2,3,4,5,4,5,6,6,6,6] x 1/8 beat; pitch playing = a voiced word x2 varispeed (octave
  up, played twice) answered x0.5 (octave down) - octaves only, same chord window -> in key.
- Baking through Auto-Tune: render the WHOLE 8-beat chord window and cut the piece out (vox_fx `cut`): a 1-2 beat
  render starts before Auto-Tune locks (-47/-37 cent starts, ~50% off). Take candy 1 beat clear of chord edges (a note
  held over a change keeps the old chord's pitch: Auto-Tune retargets on new notes only) and from chords the source
  fits (not the borrowed one). Result: 0/206 off, median 5 cents.

## Creative FX (finish.py) - stock devices, dry except at their moment
- Delay throws: automate `send:Echo` up on the last 2 bars of each phrase (step). Bit-crush throws: Bit-8 Mix (inserts
  at Mix 100% - set 0 first!). Freq-shift riser: Freq Shifter+ Mix/Amount rise through builds, snap to 0 on the drop.
  Stutter gate: 1/16 on/off on a group's Tool Volume. Reverb wash: Tool Gain +6 dB on the reverb return over fall-offs.
- Verify each by render vs a normal moment (echo return LUFS, HF share, RMS per 1/16 slice, centroid).

## Notes must never be off-key (top rule)
- Define the allowed scale **per chord** (borrowed chords get their own mode, e.g. bVI maj7#11 -> lydian) and run a check over
  every generated part **before** writing it (`harmony.check(parts)`). Drums/unpitched grains are skipped.
- No chromatic runs/dives/risers: step through `scale_notes(chord, lo, hi)`. Added intervals (+5, +7) are re-picked from chord tones.
- Writing in key is not enough - **measure what sounds**. Library samples and resamples are often off: kalimba +37 cents,
  pluck resample -40, arp resample -190, vocal resample -300. `tune_sampler(track, key, sounding)` (song.py) renders one note,
  measures f0, sets the fractional Pitch Transpose and re-measures; the build scripts call it on every pitched Sampler.
  It refuses a "fix" near +-5/7 semitones (that's a harmonic misread - check the spectrum instead).
- Bitwig auto-roots many samples (key = pitch, no OFFSET); never guess the root from the file name. A fake offset came
  from an FX Grid pitching the source - measure with effects bypassed.
- Verify per note: render the section, compare f0 of every note with what was written (scratchpad `pitchcheck.py` pattern:
  window = note start .. next onset, ignore octave). Then a chroma check per chord window (top pitch classes must be in the
  chord's scale). Report the numbers, not "should be fine".
