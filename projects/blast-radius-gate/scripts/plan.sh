#!/usr/bin/env bash
# Rebuilds plans/*.json from terraform/. Needs terraform >= 1.9 and python3; no cloud account.
set -euo pipefail
cd "$(dirname "$0")/.."
tf=${TERRAFORM:-terraform}
work=$(mktemp -d)
export TF_PLUGIN_CACHE_DIR="$work/cache"
mkdir -p "$TF_PLUGIN_CACHE_DIR"
for name in base $(ls terraform/changes); do
  dir="$work/$name"
  mkdir -p "$dir"
  cp terraform/base/*.tf "$dir/"
  [ "$name" = base ] || cp terraform/changes/"$name"/*.tf "$dir/"
  "$tf" -chdir="$dir" init -input=false >/dev/null
  "$tf" -chdir="$dir" plan -input=false -out=plan.bin >/dev/null
  "$tf" -chdir="$dir" show -json plan.bin | python3 scripts/trim.py >"plans/$name.json"
  echo "plans/$name.json"
done
rm -rf "$work"
