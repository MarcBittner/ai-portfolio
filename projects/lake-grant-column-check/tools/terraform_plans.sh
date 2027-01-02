#!/usr/bin/env bash
# Makes src/lakecheck/data/plans with Terraform, offline: made-up keys, no data source, no refresh, nothing applied.
# Needs terraform on PATH and hashicorp/aws 6.75.0 (from the registry or a local mirror).
set -euo pipefail
cd "$(dirname "$0")/.."
here=$PWD tf=$PWD/src/lakecheck/data/terraform w=$(mktemp -d)
trap 'rm -rf "$w"' EXIT
cat > "$w/provider.tf" <<'TF'
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "6.75.0"
    }
  }
}

provider "aws" {
  region                      = "us-west-2"
  access_key                  = "made-up"
  secret_key                  = "made-up"
  skip_credentials_validation = true
  skip_requesting_account_id  = true
  skip_metadata_api_check     = true
  skip_region_validation      = true
}
TF
mkdir "$w/today"
cp "$tf"/today/*.tf "$w/provider.tf" "$w/today/"
(cd "$w/today" && terraform init -input=false >/dev/null && terraform plan -input=false -out=p >/dev/null &&
  terraform show -json p > ../today.json && terraform providers schema -json > ../schema.json)
(cd "$w" && python3 -B "$here/tools/state_from_plan.py")
for choice in a-name b-tag c-tag-internal d-second-table; do
  mkdir "$w/$choice"
  cp "$tf"/today/*.tf "$w/provider.tf" "$w/$choice/"
  for f in "$tf/$choice"/*.tf; do cp "$f" "$w/$choice/pr_$(basename "$f")"; done
  cp "$w/state.json" "$w/$choice/terraform.tfstate"
  (cd "$w/$choice" && terraform init -input=false >/dev/null &&
    terraform plan -input=false -refresh=false -out=p >/dev/null &&
    terraform show -json p > "$here/src/lakecheck/data/plans/$choice.json")
done
