#!/bin/sh
# Records one model answer from one saved prompt, with no tools, settings or other files in reach.
set -e
cd "$(dirname "$0")/../src/clipcheck"
timeout 280 claude -p --model sonnet --setting-sources "" --strict-mcp-config --tools "" <"prompts/$1.txt" >"answers/$1.txt"
