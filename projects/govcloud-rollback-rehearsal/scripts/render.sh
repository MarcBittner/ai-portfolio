#!/usr/bin/env bash
# Renders the sample manifests from chart/ with Helm 3.
set -euo pipefail
cd "$(dirname "$0")/.."
out=web/src/sample
render() { "${HELM:-helm}" template hub chart --namespace intel -f "chart/$1" >"$out/$2"; }
render values-govcloud-4.7.2.yaml running-4.7.2.yaml
render values-govcloud-4.7.3.yaml candidate-4.7.3.yaml
render values-govcloud.yaml candidate-4.8.0.yaml
