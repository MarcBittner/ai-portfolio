#!/bin/sh
# Asks a Claude model once for each saved prompt and keeps the answer as it came.
: "${MODEL:?set MODEL to the Claude model to ask}"
cd "$(dirname "$0")/../src/placegates/recorded" || exit 1
for p in *.prompt.txt; do
  claude -p --model "$MODEL" --setting-sources "" --strict-mcp-config --tools "" <"$p" >"${p%.prompt.txt}.answer.txt"
done
