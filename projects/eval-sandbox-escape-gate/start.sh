#!/bin/sh
# Inspect writes traces and eval logs under HOME and TMPDIR; the image may be mounted read-only.
export HOME=/tmp/escapegate
rm -rf "$HOME" && mkdir -p "$HOME"
exec python -m escapegate
