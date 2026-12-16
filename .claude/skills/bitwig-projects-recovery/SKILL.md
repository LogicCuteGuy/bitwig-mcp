---
name: bitwig-projects-recovery
description: Run Bitwig safely through the MCP - auto-relaunch after a crash, auto-activate the audio engine, save/save-as, several open projects (list/switch/open/close/new), find and open auto-backup recovery projects, group tracks. Use for crash, Bitwig เด้ง, recovery, กู้โปรเจค, save, เปิดหลายโปรเจค, switch project, group tracks, จัด group.
---

# Projects, crash recovery, groups (Bitwig MCP)

## Tools
- `bitwig_projects(action=...)`: `list` | `open` (path) | `switch` (name) | `save` (path = save as) | `close` (name; saves first
  unless discard) | `new` | `engine` | `recovery` (auto-backups, newest first) | `recover` (path).
- Every other tool acts on the **active** project: `switch` first.
- `bitwig_group(tracks, name)` / `ungroup`: groups keep the members' custom routing (e.g. into sidechain buses).
- Crash: any tool call that finds Bitwig gone starts `Bitwig Studio.exe <last saved project>` and activates the engine
  (`BITWIG_AUTO_RELAUNCH=0` disables). The first call after a relaunch can time out while the extension starts - retry.

## Rules learned the hard way
- **Save before experiments** (`bitwig_projects(action="save")`). Two crashes lost unsaved work.
- **Never save-as / clone / duplicate a project unless the user asks** (LogicCuteGuy rule) - plain save only.
- Never `modulator_grid.:add_empty_device()` and never Zv/TQb render jobs - both crashed Bitwig.
- `select_projectN` actions do NOT switch projects; `app.nextProject()` does. The `Close` action closes the active project
  without asking - only after switching and saving.
- Save-as: Bitwig creates `<dir>/<name>/<name>.bwproject` itself - pass `<dir>/<name>.bwproject` (the tool fixes doubled folders).
- Recovery files: `<project>/auto-backups/**` and `%LOCALAPPDATA%\Bitwig Studio\temp-projects\*\auto-backups\**`.

## How it works
App singleton `cls("com.bitwig.flt.app.Wfd").!AuQ()`: `.@vKa` = open documents, `.!v33(path, callback)` opens a project
(run on the GUI thread with `ui([...])`, no undo transaction). Saving = `document.:save_as_command(path)`.
Grouping = `document.:track_group.:group_tracks([tracks])`. Track lookup prefers the exact name ("Bass" vs group "BASS").

## Collect samples / portable demo - `bitwig_collect(dest, format="ogg"|"flac"|"wav", quality=6)`
Walks every audio clip and Sampler (`_file_refs`, batched), converts each file with ffmpeg into `dest` (default
`<project>/samples`), and re-points the shared `file_reference` objects: `path_in_project` (relative = portable),
`initial_file_location.absolute_path`, `local_path`, `name`, `file_length`. Then save -> close -> reopen so the engine reloads
(compressed files play from Bitwig's decode cache `cache\audio\...\playback.wav` - normal). 32 files: 27.9 MB WAV -> 2.6 MB OGG.
Moving a project = `bitwig_projects(action="save", path=<new dir>\<name>.bwproject)` (only when the user asks) + collect;
delete the copy's `auto-backups` (32 MB here) and git-ignore it. Leave the original project unless the user says to remove it.
Slow parts: one model call per item - batch reads/writes (`bitwig("eval", [many exprs])`).
