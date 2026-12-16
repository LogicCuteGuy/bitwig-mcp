"""Per-OS locations and process control for Bitwig MCP (Windows, macOS, Linux).

Every value can be overridden with an environment variable, so unusual installs work without code changes:
BITWIG_DIR, BITWIG_EXE, BITWIG_USER_DIR, BITWIG_DATA_DIR, BITWIG_MCP_DATA, SERUM2_PRESETS, FFMPEG.
Windows is tested; macOS/Linux follow Bitwig's documented default locations.
"""
import os, shutil, subprocess, sys

WINDOWS = sys.platform.startswith("win")
MACOS = sys.platform == "darwin"
LINUX = not WINDOWS and not MACOS
HOME = os.path.expanduser("~")


def _env(name, default):
    v = os.environ.get(name)
    return v if v else default


# Bitwig installation (contains bin/bitwig.jar)
if WINDOWS:
    _DEFAULT_DIR = r"C:\Program Files\Bitwig Studio"
elif MACOS:
    _DEFAULT_DIR = "/Applications/Bitwig Studio.app/Contents/app"
else:
    _DEFAULT_DIR = "/opt/bitwig-studio"
BITWIG_DIR = _env("BITWIG_DIR", _DEFAULT_DIR)

# What to start when Bitwig isn't running
if WINDOWS:
    BITWIG_EXE = _env("BITWIG_EXE", os.path.join(BITWIG_DIR, "Bitwig Studio.exe"))
elif MACOS:
    BITWIG_EXE = _env("BITWIG_EXE", "/Applications/Bitwig Studio.app")
else:
    BITWIG_EXE = _env("BITWIG_EXE", shutil.which("bitwig-studio") or os.path.join(BITWIG_DIR, "bitwig-studio"))

# User folder (Projects, Library, Extensions, Controller Scripts)
USER_DIR = _env("BITWIG_USER_DIR", os.path.join(HOME, "Bitwig Studio") if LINUX else os.path.join(HOME, "Documents", "Bitwig Studio"))
EXTENSIONS_DIR = os.path.join(USER_DIR, "Extensions")

# Bitwig's app data (cache/, index/, plugin-states/, temp-projects/, installed-packages/, logs)
if WINDOWS:
    _DATA = os.path.join(os.environ.get("LOCALAPPDATA", os.path.join(HOME, "AppData", "Local")), "Bitwig Studio")
elif MACOS:
    _DATA = os.path.join(HOME, "Library", "Application Support", "Bitwig", "Bitwig Studio")
else:
    _DATA = os.path.join(HOME, ".BitwigStudio")
BITWIG_DATA = _env("BITWIG_DATA_DIR", _DATA)

# Our own caches (file index, converted presets, last project)
if WINDOWS:
    _MCP = os.path.join(os.environ.get("LOCALAPPDATA", os.path.join(HOME, "AppData", "Local")), "bitwig-mcp")
elif MACOS:
    _MCP = os.path.join(HOME, "Library", "Application Support", "bitwig-mcp")
else:
    _MCP = os.path.join(os.environ.get("XDG_DATA_HOME", os.path.join(HOME, ".local", "share")), "bitwig-mcp")
MCP_DATA = _env("BITWIG_MCP_DATA", _MCP)

# Serum 2 factory/user presets
SERUM2_PRESETS = _env("SERUM2_PRESETS", os.path.join(HOME, "Documents", "Xfer", "Serum 2 Presets", "Presets"))


def ffmpeg():
    """FFMPEG env, then the copy bundled with Bitwig, then ffmpeg on PATH."""
    if os.environ.get("FFMPEG"):
        return os.environ["FFMPEG"]
    for cand in (os.path.join(BITWIG_DIR, "bin", "ffmpeg.exe" if WINDOWS else "ffmpeg"),
                 os.path.join(BITWIG_DIR, "lib", "ffmpeg")):
        if os.path.isfile(cand):
            return cand
    found = shutil.which("ffmpeg")
    if found:
        return found
    raise FileNotFoundError("ffmpeg not found: install it (PATH) or set FFMPEG=/path/to/ffmpeg")


def bitwig_running():
    """Is a Bitwig Studio process alive?"""
    if WINDOWS:
        out = subprocess.run(["tasklist", "/NH"], capture_output=True, text=True).stdout
        return any(l.startswith(("Bitwig Studio.exe", "BitwigStudio")) for l in out.splitlines())
    out = subprocess.run(["pgrep", "-fl", "-i", "bitwig"], capture_output=True, text=True).stdout
    return any(("bitwig studio" in l.lower() or "bitwig-studio" in l.lower() or "bitwigstudio" in l.lower())
               and "bitwig-mcp" not in l.lower() for l in out.splitlines())


def launch(project=None):
    """Start Bitwig detached, optionally opening a project."""
    null = dict(stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, close_fds=True)
    if WINDOWS:
        flags = getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
        subprocess.Popen([BITWIG_EXE] + ([project] if project else []), creationflags=flags, **null)
    elif MACOS:
        subprocess.Popen(["open", "-a", BITWIG_EXE] + ([project] if project else []), **null)
    else:
        subprocess.Popen([BITWIG_EXE] + ([project] if project else []), start_new_session=True, **null)
