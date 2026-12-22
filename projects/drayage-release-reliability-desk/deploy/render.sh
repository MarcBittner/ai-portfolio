#!/bin/sh
# Renders every release with Helm. The app's release checks read these files.
set -eu
cd "$(dirname "$0")"
out=${1:-../src/drayrel/rendered}
for f in releases/*.yaml; do
  "${HELM:-helm}" template "$(basename "$f" .yaml | tr 'A-Z' 'a-z')" chart -f "$f" >"$out/$(basename "$f")"
done
