#!/bin/sh
# The store is throwaway: every start begins from the versions built into the image.
set -e
rm -rf "$STATE_DIR"
cp -r /app/seed "$STATE_DIR"
exec python -m editioncheck
