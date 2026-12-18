# Demos

## Mcp Future Bounce

A full future bounce track (128 BPM, 128 bars) built entirely through the Bitwig MCP from the Cymatics "Landscape" MIDI.
Open `Mcp Future Bounce/Mcp Future Bounce.bwproject` in Bitwig Studio 6.

- All samples are collected in `Mcp Future Bounce/samples/` as OGG Vorbis (q6) and linked **relative to the project**,
  so the folder works on any machine (32 files, 27.9 MB WAV -> 2.6 MB OGG). Made with `bitwig_collect`.
- Plugins needed: Serum 2, OTT, RMSC, FabFilter Pro-Q 4, Lowtility 2, v0 Zap Kick, EARTH Piano, lamb (the LogicTemplate master/sidechain style).
  Serum 2 patches are stored inside the project.
- How it was made: `.claude/skills/bitwig-make-song/` (genre notes, scripts in `examples/future-bounce/`).

## Botanica Colour Speed House

A 3:12 botanica + colour bass + speed house track (150 BPM, A major, 120 bars): floating up into the sky over a forest
with streams. Built through the Bitwig MCP: granular / sampled nature textures (birds, wind, water, kalimba, flute),
sampler-based colour bass, a real acapella retuned to the chords with Auto-Tune Pro driven by MIDI, a vocoder harmony
and an FFT-morphed vocal, a vocal FX chain (glitch, echoes, pitch up/down words), group-based mix with width, and a
master of Ozone 12 alone (master fader 0 dB, drops about -6 LUFS, true peak -1 dBTP) built from plugin state, no GUI.
Open `Botanica Colour Speed House/Botanica Colour Speed House.bwproject` in Bitwig Studio 6.

- All 1009 audio references use 100 files in `samples/` as OGG Vorbis (q6, 8.7 MB), linked **relative to the project**:
  the folder can be moved or copied anywhere (checked by opening a copy from another directory).
- Third-party plugins: Serum 2, Chroma, EARTH Piano, Diva, Auto-Tune Pro, RMSC, Ozone 12. Everything else is stock Bitwig.
  Without a plugin the track opens but that part is silent.
- Some samples are snippets from commercial packs (file names show the pack). They are lossy OGG copies for this demo -
  check the pack licenses before redistributing.
- Lossy OGG shifts loudness a little against the WAV master (drops read about -5.6 LUFS here).
- How it was made: `.claude/skills/bitwig-make-song/` (`genres/botanica.md`, scripts in `examples/botanica-colour-speed/`:
  `harmony.py` (shared chords) -> `song_build.py` -> `style_layer.py` -> `grain_layer.py` -> `elements.py` -> `vocals.py` / `vox_fx.py` -> `finish.py` (mix) ->
  `master.py` (mastering)). Shipped with `.claude/skills/bitwig-release-demo/`.
