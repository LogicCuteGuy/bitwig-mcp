# Architecture

```
Claude / MCP client
   │  stdio JSON-RPC (MCP)
server.py  ── high-level tools, caches, audio analysis (ffmpeg), Serum 2 conversion (plugins.py)
   │  TCP 127.0.0.1:8417, 4-byte big-endian length + JSON {"id","op","exprs","depth"}
BitwigMCP.bwextension (extension/src/bitwigmcp)
   ├─ BitwigMcpExtension.java  socket server, expression evaluator, roots, value conversion
   ├─ Model.java               internal document model access by stable member names, undoable writes
   ├─ Raw.java                 unrestricted Java reflection (fields, methods across class chain)
   └─ Sink.java                receiver for Bitwig's own render engine (audio bytes, progress, completion)
```

## Expression language (`bitwig_eval`)
A chain of steps separated by `.`; arguments are JSON; `{"$":"expr"}` passes another expression's result.
| syntax | meaning |
|---|---|
| `name`, `name(args)`, `[i]` | controller API getters/calls, bank/list index |
| `X.::` | dump every member of a model object (values, child objects, `"command"`) |
| `X.:?` | every model command with parameter names and types |
| `X.:name` / `X.:name(args)` | read a model member / run a model command or set a property |
| `X.@field`, `X.!method(args)`, `X.@@`, `X.!!` | raw Java field, method, all fields, all methods |
| `$v = expr`, `$v` | variables kept in the extension |
| roots | `host app transport arranger mixer groove project tracks fx master scenes cursorTrack cursorDevice ... meters` |
| helpers | `track("Name")` (exact case wins), `fxTrack(...)`, `action("id")`, `cls("java.Class")`, `writes` |
| `tx(["expr", ...])` | run raw expressions in one undoable transaction on the event thread |
| `ui(["expr", ...])` | run on Bitwig's GUI event thread without a transaction (open/close projects) |
| `sink(path)` | render receiver (`.@proxy`, `.@state`, `.!request(src, from, to)`, `.!start(doc)`) |

API object → model object: `proxy.@mTarget.@v33`. Model objects have stable names (the same as in `.bwproject`):
`track.:main_note_clip_lane.:arrangement_timeline.:events`, `.:device_chain.:devices[i].:device_contents.:parameters`, ...

## Writes are asynchronous
Model writes must run inside an undo transaction on Bitwig's event thread (`ControlSurfaceObject.exec`). The job runs
after the request returns, so a write returns `{"queued": id}`; results are collected through the `writes` root.
`server.wait_writes()` polls and substitutes them, so tools look synchronous. Queries (`get_`, `is_`, `find_`, ...) run
immediately.

## Rendering
`bitwig_render` uses the same path as Bitwig's internal command server: per track the post-fader audio source
(`track.!AZY()`, or `.:pre_fader_source`), `Sink.request(source, from, to)` queues it on the project's render queue,
`Sink.start(document)` starts it. Raw PCM streams into the sink; the server writes the WAV header (project sample rate,
bit depth). Groups render through their internal master track.

## Routing
`bitwig_mix(output=...)` calls the output chooser's own setter (`UWr.EwU(target.input_summation_point)`) in a transaction,
then deactivates/reactivates the track so the audio engine rebuilds its route. Wiring can be inspected at
`target.:input_summation_point.:sources`.

## Crash recovery
If the socket is gone and no Bitwig process runs, the server starts Bitwig with the last saved project, waits for
the extension and activates the audio engine. The last project is remembered in `state.json`.

## Platforms
All OS differences are in `platformx.py`: Bitwig install / user / data folders, this MCP's data folder, Serum 2 presets,
ffmpeg lookup (env `FFMPEG` -> Bitwig's bundled copy -> PATH), process detection (`tasklist` / `pgrep`) and launch
(`Bitwig Studio.exe` / `open -a` / `bitwig-studio`). Each value has an environment override. The Java extension is
platform-independent (same `bitwig.jar` on every OS).

## Caches (in `BITWIG_MCP_DATA`)
- `file-index.json` - sample/preset library index for `bitwig_files`
- `presets/` - converted Serum 2 `.vstpreset` files
- `state.json` - last saved project (for crash relaunch)
