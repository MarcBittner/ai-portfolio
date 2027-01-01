#!/bin/sh
# Nothing is written to disk: a restart starts from the same files.
cd "$(dirname "$0")/src" && exec python3 -m helpercheck.server
