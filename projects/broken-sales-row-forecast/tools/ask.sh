#!/bin/sh
# Asks the Claude model once per saved prompt and stores what it says, unchanged.
cd "$(dirname "$0")/../src/breadrows/data" || exit 1
for p in prompts/*/*.txt; do
  a="answers/${p#prompts/}"
  [ -s "$a" ] && continue
  mkdir -p "$(dirname "$a")"
  echo "$p $a"
done | timeout 280 xargs -P 4 -n 2 sh -c 'timeout 100 claude -p --model sonnet --setting-sources "" \
  --strict-mcp-config --tools "" < "$0" > "$1.tmp" && mv "$1.tmp" "$1"'
