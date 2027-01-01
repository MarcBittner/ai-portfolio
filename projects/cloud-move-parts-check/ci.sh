# ci-tools: python
# The image build computes the plans with the real providers; the tests read what it made.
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
