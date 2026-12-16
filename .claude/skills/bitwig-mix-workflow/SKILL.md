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
4. Master: the user's chain (... clipper, lamb) + a stock Tool at the start for drive. Loudness = Tool Gain into the chain;
   true peak = master fader (after the chain, moves TP 1:1). Re-render one slice of Master only to confirm, then nudge the
   fader (no more renders needed: it's linear after the limiter).
5. Save; report the table (before/after) and anything odd you didn't change.

## Future bounce drop targets (LUFS of the group stem in the drop) - worked on "Mcp Future Bounce - Full Song"
KICK -11, BASS -13, LEADS -13.5, DRUMS (clap/snare/hats) -15, KEYS -18, VOCALS -18, PERC -19; master ~-7.5 LUFS, TP <= -1 dBTP.
First measurement had DRUMS louder than KICK (-12.4 vs -15.2): kick must lead. Result after faders: KICK -11.1, DRUMS -14.7,
BASS -13.1, LEADS -13.6; master Tool +4 dB, fader -2.5 dB -> ~-7.6 LUFS, ~-1.8 dBTP. Breakdown should sit ~5-7 dB under the drop.

## Debugging a silent / weak group
1. Render the member alone (post-fader and `prefader=true`) - if the member plays but the group doesn't:
2. Check the group's own devices and automation lanes (`<group model>.:device_chain.:devices`,
   `.:automation_lanes.:lanes[i].:value_atom.:name`) - a filter on the GROUP closes every member (found one on LEADS:
   low-pass closed in the intro/breakdown, opened in drops - possibly the user's own; ask before removing).
3. Wiring: `<target>.:input_summation_point.:sources` lists what feeds a track (model truth); `track_destination.:engine_destination`.
4. Live check: `transport.setPosition(x)`, `transport.play()`, read `meters` (rms/peak per track index in the tracks bank order).
5. Stale engine routes: per-track deactivate/activate (`bitwig_mix(output=...)` does it); a full `app.deactivateEngine()` +
   `bitwig_projects(action="engine")` rebuilds everything.
