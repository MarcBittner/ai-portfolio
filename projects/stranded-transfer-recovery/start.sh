#!/bin/sh
set -e
# The database is throwaway sample data: each start begins from an empty folder.
dir="${DATA_DIR:-/tmp/stranded-transfer-recovery}"
rm -rf "$dir" && mkdir -p "$dir"
export DB_PATH="$dir/desk.db"
exec node --disable-warning=ExperimentalWarning --max-old-space-size=128 dist/src/main.js
