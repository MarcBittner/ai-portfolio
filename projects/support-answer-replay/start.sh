#!/bin/sh
# The library is sample data that visitors change, so every start begins with an empty folder.
set -e
export DATA_DIR="${DATA_DIR:-/tmp/data}"
rm -rf "$DATA_DIR/support-answer-replay"
mkdir -p "$DATA_DIR"
exec python -m answer_replay
