#!/bin/sh
# The store is throwaway: emptied first, so a restart starts clean.
set -e
export DATA_DIR="${DATA_DIR:-/tmp/liveyes}"
rm -rf "$DATA_DIR" && mkdir -p "$DATA_DIR"
exec python -m liveyes
