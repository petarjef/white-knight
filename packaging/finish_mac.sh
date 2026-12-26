#!/bin/sh
# Puts the official Stockfish into the built Mac app as it is, then signs the app for this computer only.
set -e
APP="dist/White Knight.app"
mkdir -p "$APP/Contents/Frameworks/engine"
cp engine/stockfish "$APP/Contents/Frameworks/engine/stockfish"
codesign --force --sign - "$APP/Contents/Frameworks/engine/stockfish"
codesign --force --sign - "$APP"
codesign --verify --deep "$APP"
printf 'uci\nquit\n' | "$APP/Contents/Frameworks/engine/stockfish" | grep uciok
