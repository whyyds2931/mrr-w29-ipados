#!/usr/bin/env bash
set -euo pipefail
TASK=/mnt/h/matepad-linux/port/MRR-W29-iPadOS
ROOT=/home/whyyds/ipados-research/repos/UniXNU/out-r30-fresh/mrr-w29/ipados-17.7.11-21H461/mrr_w29/tree
export WORKSPACE="$ROOT"
EDK2="$ROOT/refer/edk2"
export PACKAGES_PATH="/mnt/h/matepad-linux/edk2-src:$EDK2"
export EDK_TOOLS_PATH="$EDK2/BaseTools"
export CONF_PATH="$ROOT/../package/Build/Conf"
export CLANG_BIN="$ROOT/../toolchain/"
export PYTHON_COMMAND=python3
export PATH="$EDK_TOOLS_PATH/BinWrappers/PosixLike:$EDK_TOOLS_PATH/Source/C/bin:$PATH"
cd "$ROOT"
build -p MrrButtonsPayload.dsc -a AARCH64 -b DEBUG -t CLANGPDB -n 4 > "$TASK/.scratch/r31-keys-build.log" 2>&1
