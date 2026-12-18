# Botanica + colour bass + speed house (blueprint)
Refs: Virtual Riot, Porter Robinson (Worlds/Nurture), Skybreak, Keerthin, Phritz. Feel: floating up, flying over a forest with
streams. Worked example: `examples/botanica-colour-speed/`.

- **Tempo/key**: 150 BPM, F#m area. Shuffle 0.2 on drums.
- **Form (beats)**: Intro 0-64, Breakdown 1 64-128, Build 1 128-160, Drop A 160-224, Drop B 224-288, Breakdown 2 288-352,
  Build 2 352-384, Final Drop 384-448, Outro 448-480.
- **Harmony**: weird-but-beautiful extended chords, 2 bars each: F#m9 - Dmaj9#11 - Fmaj7#11 (bVI, lydian) - Eadd9. Shared
  `harmony.py`: PROG, ROOT, voicings, per-chord SCALE, `check()`.
- **Sounds (sampling-first)**: nature beds (stream, birds, wind), soft piano (Serum "Underwater Dream Piano"), soft pluck,
  kalimba (Sampler), pan flute, pad (Diva), Serum colour chords, Poly Grid arp, vocal chops (Sampler), vox loop.
  Every source is resampled into a Sampler grain twin (TEXTURES / REPITCH / FRAGMENTS / SPECTRAL by role) and baked into
  extra elements (bake loop in SKILL.md). Lots of elements, each quiet.
- **Colour bass**: mono growl roots + Chroma (MIDI-routed chords) + autochroma; speed-house bass on the offbeats.
  Growl presets with strong inharmonic partials can read as off-key over m9 chords - filter them or pick a cleaner patch.
- **Drops vs breakdowns**: breakdowns wet/wide/nature-heavy, drops dry and punchy. Elements fade in/out constantly
  (`breathe`, `autopan`, `pump` in grain_layer.py), 1/2-beat group gaps before drops.
- **Kick**: light (lower the track, shorter tail) - botanica wants air, not weight.
- **Levels (pre-master LUFS, last 16 beats of a section)**: leads -24..-27, pads -30, nature -32, grains -32, drum grains -30,
  bass grains -36, baked elements -30..-33.
