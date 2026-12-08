#!/usr/bin/env bash
# Usage: gate.sh <env>   Fails the job unless the gate says PROMOTE. Needs GATE_URL, terraform, jq.
set -euo pipefail
cd "$(dirname "$0")/../terraform/envs/${1:?env}"
terraform init -input=false >/dev/null
terraform plan -input=false -out=tfplan >/dev/null
# Plan JSON can contain secrets: post it only to a gate you run yourself.
verdict=$(terraform show -json tfplan | jq '{plan: ., explain: false}' |
  curl -fsS -H 'content-type: application/json' --data-binary @- "${GATE_URL:?}/api/analyze" |
  jq -r .decision.verdict)
echo "$1: $verdict"
[ "$verdict" = PROMOTE ]
