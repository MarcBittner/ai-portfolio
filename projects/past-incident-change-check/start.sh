#!/bin/sh
set -e
export GATE_WORK=/tmp/gate-work
rm -rf "$GATE_WORK"
exec python -m gate
