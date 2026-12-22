#!/usr/bin/env bash
# Everything in infra/ that can be checked without an AWS account or a cluster.
# Needs bash, curl, unzip, python3. Fetches pinned tools into CR_TOOLS_DIR on first use.
set -euo pipefail

here=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
tools=${CR_TOOLS_DIR:-$HOME/.cache/cr-infra-tools}
mkdir -p "$tools/bin" "$tools/plugins" "$tools/tflint" "$tools/schemas"
scratch=$(mktemp -d)
trap 'rm -rf "$scratch"' EXIT

fetch() { # fetch <binary> <version> <url> <sha256>
  local target="$tools/bin/$1-$2"
  if [ ! -x "$target" ]; then
    curl -sfL --retry 3 -o "$scratch/archive" "$3"
    echo "$4  $scratch/archive" | sha256sum -c --quiet
    case "$3" in
      *.zip) unzip -oq "$scratch/archive" "$1" -d "$scratch" ;;
      *) tar -xzf "$scratch/archive" -C "$scratch" "$1" ;;
    esac
    install -m 0755 "$scratch/$1" "$target"
  fi
  ln -sf "$1-$2" "$tools/bin/$1"
}

fetch terraform 1.17.3 https://releases.hashicorp.com/terraform/1.17.3/terraform_1.17.3_linux_amd64.zip \
  c020da3e2b9e6ab1484119034bfe4233aa2b1669fc10e2455edded020ccd0510
fetch tflint 0.66.0 https://github.com/terraform-linters/tflint/releases/download/v0.66.0/tflint_linux_amd64.zip \
  22be11cadc25cd02401e94c0ccc91aa63467debb8485c2a755d98f4c0a9d1e2e
fetch kubeconform 0.8.0 https://github.com/yannh/kubeconform/releases/download/v0.8.0/kubeconform-linux-amd64.tar.gz \
  9bc2bffbf71f261128533edaf912153948b7ff238f9a531ae6d34466ec287883

export TERRAFORM="$tools/bin/terraform" TF_PLUGIN_CACHE_DIR="$tools/plugins"
export TF_PLUGIN_CACHE_MAY_BREAK_DEPENDENCY_LOCK_FILE=true TFLINT_PLUGIN_DIR="$tools/tflint"

step() { echo "== $*"; }

step "terraform fmt"
"$TERRAFORM" fmt -check -recursive "$here/terraform"

cp -r "$here/terraform" "$scratch/tf"
find "$scratch/tf" -name .terraform -prune -exec rm -rf {} +
for dir in modules/elasticache-cluster examples/device-lookup; do
  step "terraform validate $dir"
  "$TERRAFORM" -chdir="$scratch/tf/$dir" init -backend=false -input=false -no-color >/dev/null
  "$TERRAFORM" -chdir="$scratch/tf/$dir" validate -no-color
done

step "terraform test (mocked provider)"
"$TERRAFORM" -chdir="$scratch/tf/modules/elasticache-cluster" test -no-color

step "tflint"
"$tools/bin/tflint" --chdir="$scratch/tf" --config="$here/terraform/.tflint.hcl" --init >/dev/null
for dir in modules/elasticache-cluster examples/device-lookup; do
  "$tools/bin/tflint" --chdir="$scratch/tf/$dir" --config="$here/terraform/.tflint.hcl"
done

step "plan files say what they claim"
python3 "$here/plans/test_plans.py"
step "plan files match a fresh terraform run"
PLANS_OUT="$scratch/plans" python3 "$here/plans/make-plans.py" >/dev/null
python3 "$here/plans/compare.py" "$scratch/plans"

step "kubeconform"
"$tools/bin/kubeconform" -strict -summary -cache "$tools/schemas" \
  -schema-location default \
  -schema-location 'https://raw.githubusercontent.com/datreeio/CRDs-catalog/main/{{.Group}}/{{.ResourceKind}}_{{.ResourceAPIVersion}}.json' \
  -ignore-filename-pattern 'kustomization\.yaml' \
  "$here/k8s/namespace.yaml" "$here/k8s/app" "$here/k8s/monitoring" "$here/k8s/redis-test"

step "scripts parse"
bash -n "$here/k8s/kind-check.sh"
python3 -c 'import ast,sys; ast.parse(open(sys.argv[1]).read())' "$here/k8s/standin/cachecheck.py"

echo "infra: all checks passed"
