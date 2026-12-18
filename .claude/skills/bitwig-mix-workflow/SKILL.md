---
name: bitwig-mix-workflow
description: Mix a Bitwig project with the MCP by measurement - render short slices of group/bus stems, compare with family loudness targets (per genre), set group faders, set master loudness/true peak through the user's master chain, and debug silent or odd groups (stray devices/automation, stale engine routes, solo test, live meters). Use for mix, มิกซ์, balance, ทำให้ดังขึ้น, LUFS, true peak, group ไม่มีเสียง, routing แปลก.
---

# Mix workflow (Bitwig MCP)

Rules from the user: groups first (members -> family group -> bus), stock devices first, no test renders while building -
but "can you do mix" = measuring is allowed: render **short slices** (8 bars) of **group/bus stems** in one pass.

## Steps
1. `bitwig_projects(action="save")`.
2. Render one 8-bar slice of the main drop/chorus and one of a quiet section, stems = Master + every family group + buses
   (`bitwig_render(["Master","KICK","BASS","LEADS","KEYS","VOCALS","DRUMS","PERC","FX","SideChain","LowCutSide","Lowcut","Reverb","Delay"], a, b)`).
   ~17 s per slice. If a render is refused ("Only one rendering task..."), wait a few seconds and retry.
3. Compare each group's LUFS with the family targets (genre file, e.g. future bounce drop below) and move **group faders**
   by the difference (`bitwig_mix(group, volume_db=current+delta)`). Track faders stay as the inner balance.
   **Width is MIX work** (user: keep mix and mastering separate): stock Tool "Stereo Width" per group (1 = as is):
   KICK/BASS untouched (centred low end), pads/botanica/grains/nature/fx 1.55-1.8, perc 1.35, drums/vocals 1.15.
   Check on the master: L/R correlation and side-vs-mid level of 8-beat renders (24-bit WAV!). Seen: drops
   0.87 / -11.5 dB (fine, mono low end), breakdown 0.50 / -4.8 dB (wide, floating).
4. MASTERING = a separate script/stage run after the mix (examples/botanica-colour-speed/master.py), master only:
   Ozone 12 alone (old chains deleted when the user says so). **Master fader stays at 0 dB** (user rule).
   Ozone built from state, unseen (bitwig-plugin-control "Any plugin's state"): genre preset (EDM.xml), Maximizer
   Margin = ceiling (-1 dBTP, intersample on), Maximizer Gain iterated by render of two drop slices until LUFS hits
   the song target (step = 1.3 x the miss; seen 8.0 -> 4.8 -> 3.6 dB gain = -3.5 -> -5.1 -> -6.0 LUFS).
   Loudness target comes from the user per song (e.g. -8..-2 LUFS -> drops -6). No per-instrument fixes here:
   if the master shows a mix problem (breakdown too loud vs drop), go back to the mix stage.
5. Save; report the table (before/after) and anything odd you didn't change.

## Future bounce drop targets (LUFS of the group stem in the drop) - worked on "Mcp Future Bounce - Full Song"
KICK -11, BASS -13, LEADS -13.5, DRUMS (clap/snare/hats) -15, KEYS -18, VOCALS -18, PERC -19; master ~-7.5 LUFS, TP <= -1 dBTP.
First measurement had DRUMS louder than KICK (-12.4 vs -15.2): kick must lead. Result after faders: KICK -11.1, DRUMS -14.7,
BASS -13.1, LEADS -13.6; master Tool +4 dB, fader -2.5 dB -> ~-7.6 LUFS, ~-1.8 dBTP. Breakdown should sit ~5-7 dB under the drop.

## Faders that don't move the sound (botanica song)
- A fader that "does nothing" = volume automation on that track/group overrides it. Never put movement/gaps on group
  faders: put them on a stock Tool's Volume in the group (finish.py) and keep the fader for the mix.
- `delete_all_automation_lanes()` doesn't reach mixer lanes; `bitwig_automation(track, param="volume", points=[],
  clear=true)` deletes the lane's events (fixed in server.py). Check `has_arranger_automation` is False.
- `volume` / `pan` / `send:<bus>` mean the MIXER only with device=None; a device's own 'Volume' (Tool) needs the
  device index (this collision once wrote the gaps onto the group fader).
- Drop vs breakdown contrast: master breakdown ~5-7 dB under the drops; if the music groups are boosted for the
  drop, dip them -3 dB outside drops/builds on their Tool Volume (finish.py `calm`). Re-check the sidechain dip
  after moving KICK (measured -19 dB after kick vs offbeat).
- Bitwig faders stop at +6 dB: the rest goes on the group's Tool Gain (finish.py `set_level`).
- Mix by loop: render group stems in 3 slices (2 drops + breakdown), level += target - measured, 3 rounds
  (sidechain/buses aren't linear). Then master: Tool at the START of the master chain = drive (LUFS), the final
  limiter's ceiling = true peak (<= -1 dBTP), master fader fixed at 0 dB; iterate.
- Botanica/colour/speed drop targets: KICK -11, BASS -13, MUSIC -14, DRUMS -15.5, VOCALS -19, PERC -21, GRAINS -22,
  BOTANICA -23, PERC FX -22; breakdown NATURE -26, FX -21; master -8 LUFS, TP <= -1 dBTP.

## Debugging a silent / weak group
1. Render the member alone (post-fader and `prefader=true`) - if the member plays but the group doesn't:
2. Check the group's own devices and automation lanes (`<group model>.:device_chain.:devices`,
   `.:automation_lanes.:lanes[i].:value_atom.:name`) - a filter on the GROUP closes every member (found one on LEADS:
   low-pass closed in the intro/breakdown, opened in drops - possibly the user's own; ask before removing).
3. Wiring: `<target>.:input_summation_point.:sources` lists what feeds a track (model truth); `track_destination.:engine_destination`.
4. Live check: `transport.setPosition(x)`, `transport.play()`, read `meters` (rms/peak per track index in the tracks bank order).
5. Stale engine routes: per-track deactivate/activate (`bitwig_mix(output=...)` does it); a full `app.deactivateEngine()` +
   `bitwig_projects(action="engine")` rebuilds everything.

## Gain staging many elements (from the botanica song)
- "I can't hear half the instruments" = guessed levels. Per track: render pre-fader over the last 16 beats of a section where it
  plays, fader = target LUFS - measured (clamp -24..+6), then re-audit post-fader. Targets: leads -24..-27, pads -30,
  nature -32, grains -32, bass grains -36. A track at -70 is silent at the source - fix that, not the fader.
- Movement after staging: volume automation (dB, overrides the fader - base it on the staged level), auto-pan (-1..1), pumps.
