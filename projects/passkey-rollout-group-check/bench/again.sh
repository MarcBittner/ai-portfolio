#!/bin/sh
# Makes the counts on the page again.
cd "$(dirname "$0")" && node run.mjs && python3 count.py
