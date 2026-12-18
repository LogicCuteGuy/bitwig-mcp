# Bitwig MCP

Control and analyze **Bitwig Studio 6** from Claude (or any MCP client) - everything the Bitwig UI can do, plus things
it can't do without a mouse: write and arrange MIDI, place samples, load **Serum 2** presets by name, insert any stock
device or VST3 plugin, set any parameter, route and group tracks, draw curved automation, swing, mix by measurement,
render mixes and stems offline in the background, analyze audio (LUFS, true peak, spectrum), manage several projects,
collect samples, and relaunch Bitwig by itself after a crash.

Vendor: **LogicCuteGuy** · License: [MIT](LICENSE) · **Windows, macOS, Linux** (tested: Bitwig Studio 6.1 on Windows 11;
macOS/Linux use Bitwig's standard locations and are not yet tested - reports welcome).

```
Claude / MCP client ──stdio──> server.py ──TCP 127.0.0.1:8417──> BitwigMCP.bwextension (inside Bitwig)
                                                                   ├─ Bitwig controller API
                                                                   └─ Bitwig's internal document model
```

| piece | language | what it does |
|---|---|---|
| `extension/` → `BitwigMCP.bwextension` | Java | a controller extension: opens a local socket and evaluates expressions against the controller API **and** Bitwig's internal model (the objects the UI edits) |
| `server.py` | Python (stdlib) | the MCP server with high-level tools; talks to the extension |
| `.claude/skills/` | Markdown + Python | know-how for Claude: song workflow (any genre), mixing, automation, plugins, rendering, recovery, reference analysis |

---

## What you can ask for

- "Make a 128 BPM future bounce song from this MIDI, use Serum 2 presets, arrange intro/breakdown/build/drop."
- "Load the Serum 2 preset *LD Future Bounce 01* on the Lead track and lower its Porta Time."
- "Put OTT on the music bus at 30 % depth, route the bass group into SideChain."
- "Automate the high-pass on the music bus from 120 Hz to 2 kHz over the last 8 bars with a slow-start curve."
- "Render bars 41-56 as stems and tell me the LUFS of every group." / "Mix it like these reference tracks."
- "Bitwig crashed - reopen my last project and keep going."

---

## Requirements

| need | why | check |
|---|---|---|
| **Windows 10/11, macOS or Linux** | OS-specific paths and process control live in `platformx.py` | |
| **Bitwig Studio 6.x** (controller API 24) | the host | Help > About |
| **JDK 21+** (`javac`, `jar` on PATH) | build the extension (e.g. Eclipse Temurin 21) | `javac -version` |
| **[uv](https://docs.astral.sh/uv/)** *(recommended)* or **Python 3.12+** | the MCP server; `uvx` installs and runs it with its dependencies, no clone needed | `uvx --version` |
| `sh` (Git Bash on Windows) | run `build.sh` (Windows: or the PowerShell commands below) | `sh --version` |
| **ffmpeg** | audio analysis, `bitwig_collect`. Windows uses the copy bundled with Bitwig; macOS/Linux: install it (`brew install ffmpeg` / `apt install ffmpeg`) or set `FFMPEG` | `ffmpeg -version` |
| `pip install soundcard` *(optional)* | `bitwig_capture` (record live output). Windows: loopback works; Linux: PulseAudio monitor; macOS: needs a virtual device such as BlackHole | |
| `pip install zstandard` *(optional)* | Serum 2 `.SerumPreset` loading | |
| `pip install numpy` *(optional)* | the skill/example scripts (song building, reference analysis) | |
| **Claude Code** (or another MCP client) | to use the tools | `claude --version` |

---

## Install

### Quick install (uvx)
1. Download **`BitwigMCP.bwextension`** from the [latest release](https://github.com/LogicCuteGuy/bitwig-mcp/releases/latest)
   and put it in your Bitwig Extensions folder (`~/Documents/Bitwig Studio/Extensions/`, Linux `~/Bitwig Studio/Extensions/`).
2. In Bitwig: **Settings > Controllers > + Add Controller > LogicCuteGuy > Bitwig MCP**.
3. Register the server - `uvx` fetches and runs it straight from GitHub:
   ```sh
   claude mcp add bitwig --scope user -- uvx --from git+https://github.com/LogicCuteGuy/bitwig-mcp bitwig-mcp
   ```
   Pin a version with `git+https://github.com/LogicCuteGuy/bitwig-mcp@v1.3.0`; add live capture with
   `uvx --from "bitwig-mcp[capture] @ git+https://github.com/LogicCuteGuy/bitwig-mcp" bitwig-mcp`.
4. Restart Claude Code and ask: *"Use bitwig_snapshot and tell me what's in my project."*

The steps below are the same install from source (build the extension yourself, run `server.py` with Python).

### 1. Get the code
```sh
git clone <this repo> bitwig-mcp
cd bitwig-mcp
```

### 2. Build and install the Bitwig extension
In a terminal (Windows: **Git Bash**):
```sh
./build.sh
```
`build.sh` detects the OS and uses Bitwig's standard install and user folders:

| OS | Bitwig install (`BITWIG_DIR`, has `bin/bitwig.jar`) | extension goes to (`BITWIG_USER_DIR`/Extensions) |
|---|---|---|
| Windows | `C:/Program Files/Bitwig Studio` | `~/Documents/Bitwig Studio/Extensions` |
| macOS | `/Applications/Bitwig Studio.app/Contents/app` | `~/Documents/Bitwig Studio/Extensions` |
| Linux | `/opt/bitwig-studio` | `~/Bitwig Studio/Extensions` |

Different place? `BITWIG_DIR="/path/to/Bitwig Studio" BITWIG_USER_DIR="/path/to/Bitwig Studio user folder" ./build.sh`.
It compiles `extension/src/bitwigmcp/*.java` against `bin/bitwig.jar`, packs `build/BitwigMCP.bwextension` and installs it.

Windows without a shell (PowerShell), the same thing by hand:
```powershell
$BW = "C:\Program Files\Bitwig Studio"
Remove-Item -Recurse -Force build -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force build\classes\META-INF\services | Out-Null
javac --release 21 -nowarn -cp "$BW\bin\bitwig.jar" -d build\classes extension\src\bitwigmcp\*.java
Set-Content -Encoding ascii build\classes\META-INF\services\com.bitwig.extension.ExtensionDefinition "bitwigmcp.BitwigMcpDefinition"
Push-Location build\classes; jar cf ..\BitwigMCP.bwextension .; Pop-Location
Copy-Item build\BitwigMCP.bwextension "$env:USERPROFILE\Documents\Bitwig Studio\Extensions\"
```

### 3. Enable it in Bitwig
1. Start Bitwig Studio.
2. **Settings > Controllers > + Add Controller** → hardware vendor **LogicCuteGuy** → **Bitwig MCP** → Add.
3. It needs no MIDI ports. Bitwig reloads the extension automatically whenever you rebuild (~15 s).
4. Optional check: **Settings > Controllers > Bitwig MCP > Show console** prints `Bitwig MCP listening on port 8417`.

### 4. Register the MCP server
**Claude Code (CLI)** - all projects:
```sh
claude mcp add bitwig --scope user -- python -I "/path/to/bitwig-mcp/server.py"     # Windows: python, macOS/Linux: python3
# or, from this clone with uv (installs zstandard automatically):
claude mcp add bitwig --scope user -- uvx --from /path/to/bitwig-mcp bitwig-mcp
```
or only for one project, a `.mcp.json` in that project:
```json
{
  "mcpServers": {
    "bitwig": {
      "type": "stdio",
      "command": "uvx",
      "args": ["--from", "git+https://github.com/LogicCuteGuy/bitwig-mcp", "bitwig-mcp"],
      "env": { "BITWIG_LIBRARIES": "<your sample folder>;<your installed-packages folder>" }
    }
  }
}
```
**Claude Desktop / other clients**: same `command` + `args` in their MCP config.

Restart Claude Code after adding or updating the server so it loads the tools.

### 5. Test it
With Bitwig open and the controller added, ask Claude: *"Use bitwig_snapshot and tell me what's in my project."*
Or from a terminal:
```sh
cd bitwig-mcp
python -c "import server; print(server.bitwig('eval', ['app.projectName().get()', 'transport.tempo().value().getRaw()']))"
```
You should see the project name and tempo.

### 6. (Optional) Skills
The skills in `.claude/skills/` load automatically when Claude Code runs **inside this repo**. To use them everywhere,
copy the folders to `~/.claude/skills/`. Their scripts need `numpy` (and ffmpeg for reference analysis).

---

## Configuration (environment variables of the MCP server)

| variable | default | meaning |
|---|---|---|
| `BITWIG_MCP_PORT` | `8417` | socket port of the extension (change both sides if you change it) |
| `BITWIG_DIR` | per OS (see the build table) | Bitwig install (also used by `build.sh`) |
| `BITWIG_EXE` | Windows `<BITWIG_DIR>\Bitwig Studio.exe`, macOS `/Applications/Bitwig Studio.app`, Linux `bitwig-studio` | what to start when Bitwig crashed |
| `BITWIG_USER_DIR` | `~/Documents/Bitwig Studio` (Linux `~/Bitwig Studio`) | Projects, Library, Extensions |
| `BITWIG_DATA_DIR` | Windows `%LOCALAPPDATA%\Bitwig Studio`, macOS `~/Library/Application Support/Bitwig/Bitwig Studio`, Linux `~/.BitwigStudio` | Bitwig's caches (plugin scan, device index), temp/backup projects |
| `BITWIG_MCP_DATA` | Windows `%LOCALAPPDATA%\bitwig-mcp`, macOS `~/Library/Application Support/bitwig-mcp`, Linux `~/.local/share/bitwig-mcp` | this MCP's caches |
| `SERUM2_PRESETS` | `~/Documents/Xfer/Serum 2 Presets/Presets` | Serum 2 preset library |
| `FFMPEG` | Bitwig's bundled ffmpeg, else `ffmpeg` on PATH | ffmpeg binary |
| `BITWIG_AUTO_RELAUNCH` | `1` | `0` = don't relaunch Bitwig automatically |
| `BITWIG_LIBRARIES` | *(empty)* | your own `;`-separated sample/pack folders for `bitwig_files` (`;`, or `:` on macOS/Linux; Bitwig's install, user and data folders are always searched) - e.g. a custom Bitwig package location from Settings > Locations |

Caches in `BITWIG_MCP_DATA`: `file-index.json` (library index), `presets/` (converted Serum 2 presets), `state.json` (last project).

---

## Tools

| tool | purpose |
|---|---|
| `bitwig_eval` | run expressions: controller API, internal model (`.::` dump, `.:?` commands, `.:name(...)`), raw Java reflection |
| `bitwig_describe` · `bitwig_actions` · `bitwig_snapshot` | discover the API, list/run every menu action, project overview |
| `bitwig_files` | search your sample / preset libraries (cached index) |
| `bitwig_place_audio` · `bitwig_place_clip` | put audio files / launcher clips on the arranger instantly |
| `bitwig_import_midi` | import a `.mid` file as a clip (arranger or launcher slot) without Bitwig's tempo dialog |
| `bitwig_render` | offline render of any range: mix or many stems in one pass, groups, pre-fader taps |
| `bitwig_analyze_audio` · `bitwig_capture` | LUFS, LRA, true peak, spectrum, stereo; record live output |
| `bitwig_load_preset` | Serum 2 `.SerumPreset` (converted to plugin state), `.vstpreset`, `.bwpreset` |
| `bitwig_insert_plugin` | by name: Bitwig **stock** device first, then **CLAP**, **VST3**, **VST2** (64-bit, then 32-bit); AU listed on macOS |
| `bitwig_plugin_params` | read/set every parameter of any plugin or stock device by name |
| `bitwig_plugin_state` | read / edit / write back a plugin's **complete state** (JUCE XML, iZotope JSON) and swap it in place, unseen - what host parameters can't reach (Ozone's module chain, Auto-Tune scale) |
| `bitwig_plugin_health` | find crashed plugins and reload them |
| `bitwig_note_receiver` | route a track's notes or audio into a device (Note / Audio Receiver: vocoder modulator, MIDI-targeted Auto-Tune) |
| `bitwig_grid` · `bitwig_sampler` | list / wire / tweak Grid modules; Sampler as a granular / sampling instrument (load a sample, playback engine, params) |
| `bitwig_delete_device` · `bitwig_delete_track` | remove a device (also inside nested slots) or a track |
| `bitwig_mix` | volume, pan, mute, solo, sends, **output routing** (tracks and groups) |
| `bitwig_group` | create a group, move tracks into a group, dissolve a group |
| `bitwig_automation` | arranger automation with curves or steps on device params, volume, pan, sends |
| `bitwig_groove` | global swing / accent |
| `bitwig_projects` | list / open / switch / save / close / new / audio engine / recovery backups |
| `bitwig_collect` | gather all samples into the project as ogg/flac/wav, relinked relative to the project |
| `bitwig_read_project` | read `.dawproject` / `.bwproject` files without opening them |

Full parameter reference: [docs/tools.md](docs/tools.md) · How it works: [docs/architecture.md](docs/architecture.md) ·
Bitwig internals and what (not) to do: [docs/internals.md](docs/internals.md) · Skills: [docs/skills.md](docs/skills.md)

---

## Demo
[`demo/`](demo/README.md) - a full future bounce track (128 bars) made entirely through this MCP: Serum 2 patches,
grouped sidechain routing, curved automation, reverb blooms, rendered and mixed by measurement. All samples are collected
as OGG (2.6 MB) and linked relative to the project. Needs the plugins listed in its README.
A second demo, [Botanica Colour Speed House](demo/README.md) (150 BPM botanica / colour bass / speed house with a vocal),
adds sampling and granular layers, MIDI-driven Auto-Tune Pro, a vocoder, and an Ozone 12 master - 100 OGG samples (8.7 MB).

---

## Troubleshooting

| symptom | fix |
|---|---|
| "Cannot reach Bitwig on port 8417" | Bitwig not running, or the controller isn't added (step 3). With auto-relaunch on, the server starts Bitwig itself - the first call after that may time out while the extension loads; retry. |
| Bitwig says the extension needs a newer API | rebuild against your Bitwig (`./build.sh`); Bitwig 6.x = API 24. |
| Extension not in the vendor list | the `.bwextension` isn't in `Documents/Bitwig Studio/Extensions`, or Bitwig needs a restart once. |
| Tools missing in Claude | restart Claude Code after `claude mcp add` or after updating `server.py`. |
| `bitwig_files` finds nothing | set `BITWIG_LIBRARIES` to your sample folders, call `bitwig_files` with `refresh=true`. |
| Serum 2 preset fails | `pip install zstandard` (installed automatically with `uvx`); the preset must be a Serum 2 `.SerumPreset`. |
| Audio analysis fails | Windows uses Bitwig's bundled ffmpeg; macOS/Linux: install ffmpeg or set `FFMPEG`. |
| macOS/Linux: plugin lists, presets or recovery empty | Bitwig's data folder differs on your system: set `BITWIG_DATA_DIR` (and `BITWIG_USER_DIR`). |
| Something broke after a Bitwig update | internal (obfuscated) names change between versions; see [docs/internals.md](docs/internals.md). The controller-API parts keep working. |

**Safety:** save often (`bitwig_projects(action="save")`). The MCP can do anything the UI can, including deleting tracks.
[docs/internals.md](docs/internals.md) lists the operations known to crash Bitwig - the tools avoid them.

## Uninstall
Remove the controller in Bitwig (Settings > Controllers), delete `BitwigMCP.bwextension` from the Extensions folder,
`claude mcp remove bitwig` (with uvx: `uv cache clean bitwig-mcp`), and optionally the `BITWIG_MCP_DATA` folder.

## Other files
- `platformx.py` - per-OS locations, ffmpeg lookup, detecting/launching Bitwig (Windows, macOS, Linux)
- `plugins.py` - Serum 2 preset conversion; plugin lists (CLAP, VST3, VST2 32/64-bit, AU) and stock devices from Bitwig's caches
- `cbor_codec.py` - minimal CBOR codec (Serum 2 state)
- `wigcompat.py` - WigAI-compatible `call()` so older scripts keep working
- `examples/test_song.py` - first end-to-end test song

## License
[MIT](LICENSE) © 2026 LogicCuteGuy. Bitwig Studio is a trademark of Bitwig GmbH; Serum is a trademark of Xfer Records.
This project is not affiliated with either. The demo's samples come from commercial sample packs - check their licenses
before redistributing the demo.
