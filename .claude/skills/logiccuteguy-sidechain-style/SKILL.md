---
name: logiccuteguy-sidechain-style
description: LogicCuteGuy's personal sidechain/bus style from his LogicTemplate Bitwig project (SideTigger trigger bus, SideChain RMSC ducker, LowCutSide, Lowcut) and how to hook new tracks into it with the Bitwig MCP. Use whenever mixing in his template or any project with these buses - sidechain, ducking, pump, จัด sidechain, ส่งเข้า bus.
---

# LogicCuteGuy sidechain style (his LogicTemplate)

This is **his own style** - keep it, don't replace it with a generic sidechain compressor.

## The buses (FX/return tracks in the template)
| bus | device | output | role |
|---|---|---|---|
| **SideTigger** | (empty) | Master | trigger: what plays here drives the ducking (the kick) |
| **SideChain** | RMSC (den_po), sidechain input = SideTigger POST, attack 0 ms, release 80 ms | Master | ducks everything that reaches it |
| **LowCutSide** | Bitwig Filter (high-pass) | **SideChain** | low-cut + ducked (leads, chords, keys, vocals) |
| **Lowcut** | Bitwig Filter (high-pass) | Master | low-cut, not ducked (percussion, tops) |

Template tracks are pre-routed by output: `v0 Zap Kick` -> SideTigger, `Sub` -> SideChain, `Clapham - Clap` -> Lowcut, `E Piano` -> Master.

## Hooking tracks in (MCP) - groups first (his rule)
Group tracks by family; members output to their group (default), and the **group** outputs to the bus:
```
bitwig_group(tracks=["Kick", "v0 Zap Kick"], name="KICK");  bitwig_mix(track="KICK",  output="SideTigger")  # trigger
bitwig_group(tracks=["Sub", "Bass"], name="BASS");          bitwig_mix(track="BASS",  output="SideChain")   # ducked
bitwig_group(tracks=[leads...], name="LEADS");              bitwig_mix(track="LEADS", output="LowCutSide")  # low-cut + ducked
# KEYS, VOCALS -> LowCutSide; PERC -> Lowcut; DRUMS, FX -> Master
```
Normal faders on every track; group faders balance families; reverb/delay sends POST.
`output=` is real routing (Bitwig's output chooser `UWr.EwU(...)` + deactivate/activate so the engine rebuilds).
The old trick (track fader -inf + PRE send into the bus) works but makes a confusing project - avoid unless a sound needs it.

## Verify
Render SideChain (`bitwig_render(["SideChain"], ...)`) and compare RMS 30 ms after each kick vs the off-beat:
measured -12.9 dB dip with the template settings. Cutoff movement: automate LowCutSide's Filter `CUTOFF`
(raw pitch value; 47 is the template's ~120 Hz) - it sweeps every ducked music track at once.
