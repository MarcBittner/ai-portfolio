#!/bin/sh
# Rebuilds plan.json for both sample accounts with the real Terraform and AWS provider.
# AWS itself is a local moto server (aws_stub.py): 2026.50 is applied to it, then 2026.51 is planned
# against that state. Needs terraform on PATH, and a python3 with moto[server].
set -eu
here=$(cd "$(dirname "$0")" && pwd)
export AWS_ACCESS_KEY_ID=test AWS_SECRET_ACCESS_KEY=test AWS_REGION=eu-west-1 AWS_MAX_ATTEMPTS=2

make_plan() ( # name account port
  work=$(mktemp -d)
  MOTO_ACCOUNT_ID=$2 python3 "$here/aws_stub.py" "$3" >"$work/server.log" 2>&1 &
  server=$!
  trap 'kill $server; rm -rf "$work"' EXIT
  sleep 4
  export AWS_ENDPOINT_URL="http://127.0.0.1:$3" TF_VAR_account_id="$2"
  cp -r "$here/terraform/2026.50" "$work/tf"
  cd "$work/tf"
  terraform init -input=false >/dev/null
  terraform apply -input=false -auto-approve >/dev/null
  cp "$here"/terraform/2026.51/* .
  terraform plan -input=false -out=release.tfplan >/dev/null
  terraform show -json release.tfplan | python3 -c '
import json, sys
text = sys.stdin.read().replace(sys.argv[1], "https://sqs.eu-west-1.amazonaws.com")
plan = json.loads(text)
keep = ("format_version", "terraform_version", "resource_changes")
json.dump({k: plan[k] for k in keep}, sys.stdout, indent=1)
' "$AWS_ENDPOINT_URL" >"$work/plan.json"
  cp "$work/plan.json" "$here/../src/parkedrun/samples/$1/plan.json"
)

make_plan staging 222222222222 5055 &
one=$!
make_plan production 111111111111 5057 &
wait $one
wait $!
