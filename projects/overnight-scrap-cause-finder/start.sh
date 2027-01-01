#!/bin/sh
# The database is rebuilt from the made-up records at every start, in an emptied folder.
set -e
export DATA_DIR="${DATA_DIR:-/tmp/scrapcause}"
rm -rf "$DATA_DIR"
mkdir -p "$DATA_DIR"
exec uvicorn scrapcause.api:app --host 0.0.0.0 --port "${PORT:-8080}"
