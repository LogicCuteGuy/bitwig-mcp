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
Lessons from a 1009-reference song (100 unique files):
- ffmpeg gets `-vn`: library wavs with embedded cover art have a video stream and `.ogg` then picks theora ("Encoder not found").
- Right after save-as, `:location` is stale for a moment: `projects(save, path)` now waits until it is the new path. Collecting
  against the stale one wrote OGGs into the *original* project's `samples/` (deleted again; only files made by that run).
- Save-as copies the samples into `<new>/samples` as wav; collect now converts those too (not just files outside) and deletes
  the superseded wavs once the reopened project has no reference outside `dest`. Same name from two packs gets `_2`.
- Rewriting ~1000 file_references in 200-line batches killed the engine (access violation, Bitwig exits; the half-done state is
  saved, so just rerun - it resumes). Batches are 50 lines + 0.4 s now.
- Prove it before shipping: move the leftovers away, reopen, `_file_refs` -> 0 missing / 0 outside; then open a *copy in another
  folder* and check every `local_path` is inside the copy (relative links). Render 8 beats of Master: lossy samples shift LUFS ~+0.4.
- Two open documents with the same project name (a failed close / double open) confuse `projects list|close` (names only). Tell them
  apart with `WFD.@vKa[i].:document.:has_active_engine` / `.:is_modified`; never save the stale one (it overwrites the good file).
- The .bwproject also stores absolute paths of the machine that made it (old project folder, library packs); it loads from relative
  links elsewhere, but tell the user that the binary contains them.
