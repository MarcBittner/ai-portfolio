#!/bin/sh
# The registry stores absolute paths, so the seed is copied to the path it was built at.
# A registry already there is kept, so a restart keeps the champion.
set -e
if [ ! -f /app/state/seeded ]; then
  rm -rf /app/state
  cp -r /app/seed /app/state
fi
exec python -m signoff
