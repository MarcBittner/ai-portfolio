#!/bin/sh
# Every visitor's run is throwaway, so a start begins with an empty folder.
set -e
rm -rf "${DATA_DIR:-/tmp}/refundrun"
exec python -m refundrun
