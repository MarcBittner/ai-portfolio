#!/bin/sh
# Rebuilds changes/*/planned/ from the .tf and .bicep files. No Azure account is used.
# Needs terraform 1.17.3, bicep 0.50.24 and python3 on PATH (or TERRAFORM=, BICEP=).
set -eu
cd "$(dirname "$0")/.."
TERRAFORM=${TERRAFORM:-terraform}
BICEP=${BICEP:-bicep}
export CHECKPOINT_DISABLE=1
sub=11111111-2222-3333-4444-555555555555
for change in changes/first-draft changes/closed-in-a-hurry changes/closed-properly; do
  work=$(mktemp -d)
  cp -r "$change"/sign-in "$change"/platform "$work"/
  (cd "$work/sign-in" && "$TERRAFORM" init -backend=false -input=false -test-directory=checks >/dev/null &&
    "$TERRAFORM" test -test-directory=checks -json -verbose >"$work/test.jsonl")
  (cd "$work/platform" && "$BICEP" snapshot main.bicepparam --mode overwrite \
    --subscription-id $sub --resource-group rg-hub-prod --location westeurope)
  mkdir -p "$change/planned"
  python3 scripts/trim_plan.py "$work/test.jsonl" >"$change/planned/terraform.json"
  cp "$work/platform/main.snapshot.json" "$change/planned/bicep.json"
  cp "$work/sign-in/.terraform.lock.hcl" "$change/sign-in/"
  rm -rf "$work"
done
python3 scripts/hash_sources.py --write
