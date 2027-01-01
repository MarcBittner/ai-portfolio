# ci-tools: python
# The image build computes the plans with the real providers; the tests read what it made.
# Then Flux runs for real in a kind cluster: roll out, change by hand, and see it put back.
set -euo pipefail

tag="cloud-move-parts-check-ci:$$"
docker build -t "$tag" .
mkdir -p build
id=$(docker create --label "$label" "$tag")
docker cp "$id:/app/build/plans.json" build/plans.json
docker cp "$id:/usr/local/bin/flux" build/flux
docker rm "$id" >/dev/null
docker rmi "$tag" >/dev/null

ci_python

tools=$(mktemp -d)
cp build/flux "$tools/flux"
fetch() { # fetch <url> <sha256> <name>
  curl -fsSL -o "$tools/$3" "$1"
  echo "$2  $tools/$3" | sha256sum -c - >/dev/null
  chmod +x "$tools/$3"
}
fetch https://github.com/kubernetes-sigs/kind/releases/download/v0.33.0/kind-linux-amd64 \
  aee6151561422756b764a4ae28e7f44cda5af5a9eead3cc9985112b1de8d8e0d kind
fetch https://dl.k8s.io/release/v1.34.1/bin/linux/amd64/kubectl \
  7721f265e18709862655affba5343e85e1980639395d5754473dafaadcaa69e3 kubectl
PATH="$tools:$PATH" "$scratch/v/bin/python" scripts/flux_run.py --record "$tools/flux-run.txt"
rm -rf "$tools"
