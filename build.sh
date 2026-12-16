#!/bin/sh
# Builds BitwigMCP.bwextension against the API classes shipped inside Bitwig itself and installs it.
# Works on Windows (Git Bash / MSYS), macOS and Linux. Overrides: BITWIG_DIR (Bitwig install), BITWIG_USER_DIR.
set -e
cd "$(dirname "$0")"
case "$(uname -s)" in
  Darwin)               DEF_BW="/Applications/Bitwig Studio.app/Contents/app"; DEF_USER="$HOME/Documents/Bitwig Studio" ;;
  Linux)                DEF_BW="/opt/bitwig-studio";                           DEF_USER="$HOME/Bitwig Studio" ;;
  MINGW*|MSYS*|CYGWIN*) DEF_BW="/c/Program Files/Bitwig Studio";               DEF_USER="$HOME/Documents/Bitwig Studio" ;;
  *) echo "unknown OS $(uname -s): set BITWIG_DIR and BITWIG_USER_DIR"; DEF_BW=""; DEF_USER="" ;;
esac
BW="${BITWIG_DIR:-$DEF_BW}"
JAR="$BW/bin/bitwig.jar"
[ -f "$JAR" ] || { echo "bitwig.jar not found at $JAR - set BITWIG_DIR to your Bitwig install"; exit 1; }
rm -rf build && mkdir -p build/classes/META-INF/services
javac --release 21 -nowarn -cp "$JAR" -d build/classes extension/src/bitwigmcp/*.java
echo bitwigmcp.BitwigMcpDefinition > build/classes/META-INF/services/com.bitwig.extension.ExtensionDefinition
(cd build/classes && jar cf ../BitwigMCP.bwextension .)
DEST="${BITWIG_USER_DIR:-$DEF_USER}/Extensions"
mkdir -p "$DEST"
cp build/BitwigMCP.bwextension "$DEST/" && echo "installed -> $DEST/BitwigMCP.bwextension"
