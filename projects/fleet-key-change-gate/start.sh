#!/bin/sh
# Everything below DATA_DIR is throwaway: a new start means a new fleet with new keys and an empty ledger.
set -e
DATA_DIR="${DATA_DIR:-/tmp/keygate}"
export DATA_DIR
rm -rf "$DATA_DIR" && mkdir -p "$DATA_DIR"
exec "${BIN_DIR:-/app/bin}/control"
