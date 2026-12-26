#!/bin/sh
set -e
export DATA_DIR=/tmp/claimworker
# Both databases are sample data, so a restart begins with an empty folder.
rm -rf "$DATA_DIR"
mkdir -p "$DATA_DIR"
exec python -m claimworker
