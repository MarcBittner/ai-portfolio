#!/bin/sh
# Build the registry from nothing and count all 180 cases again. Needs Python 3.11 and package downloads.
set -e
cd "$(dirname "$0")"
python3 -m venv .build/venv
.build/venv/bin/pip install -q -e ".[count]"
.build/venv/bin/python -m modelback.build .build/registry
