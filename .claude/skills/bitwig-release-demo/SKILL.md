---
name: bitwig-release-demo
description: Ship a finished song as a portable demo and release the MCP - save the project into demo/, collect every sample as OGG (relative links), scan for personal paths, write the demo README, bump the version, regenerate docs, commit, tag and publish the GitHub release with the extension. Use for "move this song to demo/example", "convert all samples to ogg", "release this mcp to repo", "ปล่อย release", "ทำ demo", "release v1.x".
---

# Song -> demo, MCP -> release

Run only when the user asks (saving a project elsewhere, committing and publishing are all outward-facing). Order matters:
demo first (it needs the live Bitwig), then docs, then the release.

## 1. Move the song into `demo/<Project Name>/`
1. `bitwig_projects(action="save")` the open song first (never lose edits).
2. `bitwig_projects(action="save", path="<repo>/demo/<Name>/<Name>.bwproject")` - save-as; Bitwig makes the folder, the copy
   becomes the active document. "Move" = copy: **leave the original project** unless the user says to delete it (it holds
   the renders and stems the song was built from).
3. `bitwig_collect(format="ogg", quality=6)` - every audio clip / Sampler file is converted with ffmpeg into
   `<project>/samples/*.ogg`, re-pointed **relative to the project**, saved, closed and reopened. Check the result:
   `still_outside` must be empty and `references` > 0. Hundreds of files: run it in the background (minutes).
   Typical gain: WAV -> OGG q6 is about 10x smaller (a 264 MB sample folder becomes ~25 MB).
   If it dies: Bitwig may have crashed mid-relink (half-done state is saved) - relaunch, reopen the demo, rerun; it resumes.
   Lessons (cover-art wavs, stale location, same-name documents): bitwig-projects-recovery "Collect samples".
4. Only the project file + `samples/` go in the repo. Never copy `mix/` (renders, `*.raw`), `auto-backups/`, `.bitwig-project`
   scratch. `demo/.gitignore` already ignores `auto-backups/` and `*.raw`.
5. Prove it: move any leftover wavs out of `samples/`, reopen the demo -> every `_file_refs` `local_path` exists and is inside
   the demo; copy the folder somewhere else, open the copy -> still all inside the copy (relative links); render 8-16 beats of
   Master (lossy samples move LUFS ~+0.4). Then delete the leftovers. Re-read the master plugin's saved state (a Maximizer
   ceiling once came back changed) and make sure only ONE document of the project is open at the end.
6. Keep `.claude/skills/bitwig-make-song/examples/<song>/` (the build scripts) next to it: the demo README points there.

## 2. Privacy scan (public repo, user rule: no personal paths / emails)
Before every commit, over the diff **and** new files:
`grep -n -i "<user name>\|<email>\|<library drive paths>\|C:/Users\|/Users/"` - must be empty in `*.py`, `*.md`, scripts.
Library locations belong in the user's environment (`BITWIG_LIBRARIES`), never in files. The `.bwproject` is binary: check
it with `grep -a -c` for the same strings and tell the user what is inside if any remain. Sample packs are commercial: the
README license note stays (check the pack licenses before redistributing).

## 3. Demo README (`demo/<Name>/` entry in `demo/README.md` + root README "Demo")
Tempo/key/length (beats/BPM), what it demonstrates (which MCP features), **plugins needed** (list the plugin devices in the project:
`bitwig_snapshot`), "open `<Name>/<Name>.bwproject` in Bitwig Studio 6", sample sizes before/after OGG, and a pointer to the
skill + example scripts. Short.

## 4. Release the MCP
1. New tools in `server.TOOLS` must be in the README tool table; then `python -I docs/gen_tools.py` (regenerates
   `docs/tools.md`). New skill -> row in `docs/skills.md`.
2. Version: `pyproject.toml`, the fallback in `server._version`, the `uv.lock` entry for `bitwig-mcp`, README `@v<x.y.z>`
   pin. Minor bump for new tools/features.
3. `python -I -c "import server, plugins"` and one live smoke call before tagging.
4. Commit (message = what changed, user-facing), `git push`, `git tag v<x.y.z>`, `git push origin v<x.y.z>`.
5. `gh release create v<x.y.z> BitwigMCP.bwextension --title "Bitwig MCP v<x.y.z>" --notes-file <notes>`. Attach the
   extension from `build/` (rebuild with `./build.sh` only if `extension/` changed; it also installs into the user's
   Extensions folder). If unchanged, verify its sha256 equals the previous release asset's digest and say "the extension is
   unchanged". Notes: bold headline per feature, 2-4 lines each, update command
   `uvx --from git+https://github.com/LogicCuteGuy/bitwig-mcp@v<x.y.z> bitwig-mcp`.
6. Verify: `gh release view`, and that the tag installs (`uvx --from git+...@v<x.y.z> bitwig-mcp --help` or import check).
   The user's own MCP config pins a tag: tell them to bump it (do not edit their global config unasked).

## Don'ts
No force-push, no deleting tags/releases, no committing `build/`, `.venv`, scratch renders, `settings.local.json`.
