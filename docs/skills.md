# Skills

Skills in `.claude/skills/` are loaded by Claude Code when they match the task. They hold workflow know-how and the
lessons from real sessions (what worked, what crashed, what the user prefers). Genre-agnostic first; genre specifics live
in `bitwig-make-song/genres/`.

| skill | use it for |
|---|---|
| `bitwig-make-song` | making a full song of any genre: blueprint, sounds, parts from a MIDI idea, arrangement as per-section clips, transitions, layering, mix, verify. `genres/` (future-bounce, botanica), `examples/future-bounce/` + `examples/botanica-colour-speed/` (the demos' scripts), `scripts/` helpers |
| `bitwig-mix-workflow` | mixing by measurement: short stem renders, family targets, group faders, master loudness, debugging silent groups |
| `bitwig-automation-groove` | curved automation, volume cuts, reverb blooms, swing, auto-pan, units that work |
| `bitwig-plugin-control` | stock devices first, Serum 2 presets, any VST3, parameters by name |
| `bitwig-render-offline` | rendering mixes/stems/groups, when (not) to render |
| `bitwig-projects-recovery` | crash relaunch, save, several projects, recovery backups, grouping, collecting samples |
| `bitwig-release-demo` | shipping a song as a portable demo (save into `demo/`, samples collected as OGG) and releasing the MCP: privacy scan, docs, version, tag, GitHub release |
| `reference-track-analysis` | learning from reference songs/MIDI: tempo, key, arrangement map, rhythm grids, tonal balance |
| `logiccuteguy-sidechain-style` | LogicCuteGuy's template buses (SideTigger / SideChain / LowCutSide / Lowcut) and groups-first routing |

User preferences captured in them: stock devices before third-party plugins; groups first, odd routing only if needed;
no test renders while building (render on request, only what's needed); never clone/save-as a project unless asked;
grow the MCP when something is missing.
