# Genre reference: future bounce

# Future bounce song (Bitwig MCP)

Worked example in `../examples/future-bounce/` (uses `../scripts/song.py`; all re-runnable). Samples are found by
name with `sample()` - your libraries (BITWIG_LIBRARIES) first, else `demo/Mcp Future Bounce/samples/`. The melody
comes from the Cymatics "Landscape - 136 BPM F# Maj" MIDI (Cymatics PHOENIX pack, not included) - swap in any MIDI:
`song.py` helpers (E/T, midi_clip, **write_sections** = one clip per section, audio_clip with reverse, sampler, new_track),
`midifile.py` (stdlib .mid reader), `full_song.py` (structure + parts + loops + FX + automation),
`full_song_extra.py` (extra instruments + drop transitions), `drop_v7.py` (16-bar drop + falloff only).

## Blueprint (genre)
128 BPM, 16th swing ~58 % (`bitwig_groove(shuffle=0.35)`), kick 4/4, clap+snare+pre-shifted clap on 2 & 4, 16th hats accented
on the off-beat. Drop = minimal, dry (reverb Mix 0.35), mono lows, punchy. Breakdowns = wide, wet (Mix 1.0), piano/pad/vocal.
Form used: Intro 16 | Breakdown 16 | Build 8 | Drop 16 | Breakdown 8 | Build 8 | Drop 16 + Falloff 8 | Outro 8 bars.

## Parts that make it bounce
- **Bass** (Serum `BS Monster Bounce`, mono+legato, Porta Always on ~10 ms): off-beat root every beat, octave hop on the
  16th after every 2nd off-beat, ONE slide (overlapping note) per chord change, one short fill per 8 bars. More than that = mush
  (user feedback: "bassline เละ"). Clean sub (`SubBass`) on the off-beats under it.
- **Call & response**: in each 8-beat phrase the lead stack plays the first half (call); pluck answers in pass 1, vocal chops
  (vocal shot sampler pitched to the melody) answer in pass 2; lead keeps a quiet ghost of the answer.
- **Lead stack**: `LD Future Bounce 01` + octave `LD Future Bounce 03` + detune saw `TSP_S2PNJ_Lead_detune_saw`; pluck `PL - Infinity`.
- **Chords**: `CH Bounce` off-beat stabs; house piano (EARTH Piano) syncopated 0 / .75 / 1.5 / 2.5 / 3.25; pad `PD - Euphoric`.
- **Extra colour**: guitar strum (`GTR - Dawn Strum`), strings, bell melody +24 in drop 2, brass stabs, choir in breakdown.
- **Pap pap**: vocal shot 16th/32nd stutters at every phrase end; kick/bass drop out on the last beat of each 8 bars so it pops.
- **Transitions**: reverse cymbal into every 4-bar line, white-noise sweep into every 8-bar turn, tom fill at the half,
  tape stop out of drop 1, snare roll + clap into every turn, rev-lead swell (render one note, reverse with numpy), crash/impact.
- **Builds**: accelerating snare (1/4 -> 1/8 -> 1/16 -> 1/32), 32-beat uplifter, music-bus high-pass 123 Hz -> 2 kHz (curve -0.6),
  kick out for the last 2 bars, rising pap-pap.
- **Falloff** (after a drop): drop keeps going at full energy while each lead track's Filter closes 20 kHz -> 250 Hz and
  Post Gain -> -24 dB, staggered (octave lead first, main lead last) - see bitwig-automation-groove.

## Mix (LogicCuteGuy style - see logiccuteguy-sidechain-style)
Kick -> SideTigger, bass/sub -> SideChain, leads/chords/keys/vocals -> LowCutSide, loops -> Lowcut, all as PRE sends with the
fader at -inf. RMSC Gain ~0.12 normalized = ~-15 dB duck (0.47 smashed it to -55 dB). OTT depth 0.3 on LowCutSide, 0.4 on bass.
Master: keep his chain; master fader -1.3 dB gave -1.0 dBTP at ~-10 LUFS.

## Verify with renders (bitwig-render-offline)
Section RMS (falloff must stay level with the drop), pre-fader stems of leads (`prefader=true`) to see fades,
SideChain dip after kicks, bass pitch per chord, master TP <= -1 dBTP.

## How the pros write it (analysis of 73 WAProd Future Bounce Flair MIDI files, 128/132 BPM)
Grid = one bar of 16ths, `|` = beat, `x` = note, `X` = chord.
| part | per bar | where (beat / e / and / a) | length | pitch movement | typical bar |
|---|---|---|---|---|---|
| Bass | ~5 hits, mono | 51 / 4 / 36 / 10 % | ~0.4 beat | 67 % repeat, 13 % octave jumps | `x...x...x...x.x.` (sidechain makes the bounce) |
| Lead | ~5 notes, mono | 61 / 4 / 25 / 9 % | 0.2-0.7 | 53 % steps, 23 % 3rds-5ths, rare octaves | `|...x...x...|.x.` - motif with a syncopated end |
| Chords | ~5 stabs of 3-4 notes | 62 / 5 / 26 / 8 % | ~0.43 | voicing barely moves | `|...X...X.X.|...` |
| Pluck | 8 hits of 2-3 notes | 56 / 0 / 44 / 0 % | 0.5 | stepwise | `X.X.X.X.X.X.X.X.` - straight 8th engine |
| Bass pad / pad | 1 held root/chord | downbeat | 2-4 bars | 4ths/5ths | `x...|...|...|...` |
~15 % of notes sit off the straight grid: swing is in the MIDI (we use the global groove instead).
Takeaways: short notes everywhere (< half a beat) except pads; leads move stepwise; one rhythmic motif per instrument
repeated with small end-of-phrase changes; the bounce is rhythm + sidechain, not pitch tricks.

## Build-ups (user feedback: "buildup ยังดูโล้งๆ และ kick ไม่ควรมี")
NO kick. Fill it with: chord/pluck 8th pulses (WAProd pluck style) with velocity crescendo, octave up for the last 2 bars and
16ths in the last bar; held bass pad until the last 2 bars; snare roll 1/4->1/8->1/16->1/32 with a clap roll layered from the
half; hats 8ths -> 16ths with crescendo; lead teasing the hook; vocal-chop chants on every beat rising in pitch; uplifter +
white-noise sweep; high-pass rising on the music bus; silence on the last half beat except the stutter.

## Reference songs (user's picks, analysed 2026-12-16 with reference-track-analysis)
Oriental Bounce (Alicemetix remix, 126, E, -6.8 LUFS), Free Them (RISU remix, 126, A, -4.7), Limbo (Airtones v Brooks, 129, Em, -5.5),
Enough (TOYMATZ, 129, E, -8.9).
- **Form**: intro 8-16 (Oriental: 8 groove + 8-bar mini-drop teaser with kick) -> breakdown+build 16 (no kick, brightness/hats rise)
  -> drop 16-24 -> **post-drop groove 4-8 bars** (kick on, music thinned) -> breakdown+build 8-16 -> drop 2 as long or longer
  (20-32) -> outro 4-12 (DJ-friendly ones keep the kick).
- **Drop sound**: sub -4..-16, bass -3..-7, mid -3..-7, high 2-8k -7..-12, air -12..-21 dB (share); width side/mid -6..-10 dB.
  Loud masters -5..-9 LUFS. Our first try was darker (high -11, air -21) and quieter (-12 LUFS).
- **Pump**: bass band dips 8-12 dB on the kick in Oriental/RISU.
- **Rhythm grids** (clean refs): Oriental lead/music `x.x. X.x. x... X.x.` (8ths, accents on 2 & 4, gap after 3 = room for an
  answer), hats `..x. x.X. ..X. x.X.`; RISU music `..Xx .Xx. x.xx X..x` (syncopated 16th stabs on "and"/"a"), bass `x.X. .x.. x.x. X.x.`.
- **Builds**: hat density climbs (RISU 0 -> 7.5 hits/16 over 8 bars), brightness rises, no kick.
Applied to our song: Teaser (intro bars 9-16), Groove (8 bars after drop 1), Build 2 = 16 bars, Drop 2 = 24 bars + 8 falloff,
lead-stab track playing the Oriental motif in the answer half of each phrase.

## Groove used now (from the reference grids)
- Bass per bar A `x.X. .x.. x.x. X.x.` (octave on accents, hits on the beat too - the sidechain makes it bounce), bar B variation
  sliding into chord changes; sub stays on the off-beats.
- Chords RISU 16th stabs `..Xx .Xx. x.xx X..x`; Stab track plays the Oriental lead motif `x.x. X.x. x... X.x.` in the answer halves.
- Hats Oriental accents `..x. x.X. ..X. x.X.` with quiet 16ths.
- Drop FX: volume cuts on the music bus following melody gaps (not frequent) + reverb throws on lead notes (frequent) - see
  bitwig-automation-groove.
- Project layout: groups first (KICK, BASS, LEADS, KEYS, VOCALS, DRUMS, PERC, FX), each group routed to its bus.

## Everything locks to the bassline (user: "เขียน lead กับ chord + อื่น ให้ตามจังหวะ bassline", "groove percussion ด้วย")
The bass grid (bar A `x.X. .x.. x.x. X.x.`, bar B variation) is the drop's rhythm for every part:
- Lead stack: melody pitches re-timed to the nearest free bass slot in each bar, empty accent slots repeat the last pitch,
  staccato to the next slot; call half = leads, answer half = pluck / vocal chops (`melody_on_grid` in the example).
- Chords stab on every bass hit (accents louder); piano and the Stab track hit only the accents (Stab in answer halves).
- Percussion: a perc one-shot doubles the bass accents; tambourine ghosts fill the off 16ths the bass leaves empty (interlock).
- Reverb throws and volume cuts are computed from the re-timed lead (`parts.json`), not from the raw MIDI.
- Reverb bloom when the lead lets go (user: "พอ lead ปล่อยทำให้มี Reverb lead wet/level ขึ้นมา"; "rev lead" = REVERB lead):
  LEADS `send:Reverb` closed while the lead plays; from each note's end, if the gap is >= 0.4 beat, it rises (curve -0.5)
  from -18 to -3 dB through the gap and closes just before the next lead note (`examples/future-bounce/drop_fx.py`).
- Hype layer (user: "ทำให้เพลง hype กว่านี้"): group "Hey" shout on each drop downbeat + every 8 bars, "Let's go" at the end
  of each build, open hat on every off-beat in drops, crash every 4 bars (strong every 8), last half of drop 2: octave lead
  up another octave + clap pickups (`examples/future-bounce/hype.py`).
