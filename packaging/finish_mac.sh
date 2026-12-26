#!/bin/sh
# Puts the official Stockfish into the built Mac app as it is, then signs the app for this computer only.
set -e
APP="dist/White Knight.app"
sysctl -n machdep.cpu.brand_string
lipo -archs engine/stockfish
engine/stockfish bench 16 1 8 > bench.txt 2>&1 || { echo "The official file stops with code $?"; tail -5 bench.txt; exit 1; }
mkdir -p "$APP/Contents/Frameworks/engine"
cp engine/stockfish "$APP/Contents/Frameworks/engine/stockfish"
codesign --force --sign - "$APP/Contents/Frameworks/engine/stockfish"
codesign --force --sign - "$APP"
codesign --verify --deep "$APP"
"$APP/Contents/Frameworks/engine/stockfish" bench 16 1 8 2>&1 | grep "Nodes searched"
