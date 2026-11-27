#!/bin/bash
# Boot a disc image headless in Caprice32 (CPC 6128), type a line, wait,
# take one screenshot, and exit.
# Runs inside the snap (the Makefile does this):
#   snap run --shell caprice32.launcher -c "SB_DSK=... bash tools/cap32_shot.sh [delay]"
# delay    = number of Z keys typed as a wait (default 300).
# SB_KEY   = the key typed as a wait in place of Z: C answers AMSDOS's
#            "Retry, Ignore or Cancel?" (tools/trouble.py).
# SB_DSK   = the disc image (default build/sb.dsk). It must be under $HOME:
#            the snap is strictly confined.
# SB_TYPE  = the line typed at the BASIC prompt (default run"sb).
# SB_SHOTS = where the screenshot goes (default build/shots).
# SB_RAM   = memory in K (default 128).
# SB_TIMEOUT (seconds, default 40) ends the run if Caprice32 does not quit.
set -e
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
DELAY=$(printf "${SB_KEY:-z}%.0s" $(seq 1 "${1:-300}"))
SHOTS="${SB_SHOTS:-$ROOT/build/shots}"
mkdir -p "$SHOTS"
export SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
exec timeout "${SB_TIMEOUT:-40}" "$SNAP/usr/bin/cap32" --cfg_file="$SNAP_USER_DATA/etc/cap32.cfg" \
  -O system.limit_speed=0 -O system.model=2 -O system.ram_size=${SB_RAM:-128} -O video.scr_fps=0 -O "file.sdump_dir=$SHOTS" \
  -a "${SB_TYPE:-run\"sb}
${DELAY}\(CAP32_SCRNSHOT)\(CAP32_EXIT)" "${SB_DSK:-$ROOT/build/sb.dsk}"
