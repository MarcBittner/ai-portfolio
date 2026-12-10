#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
case ${1:-serve} in
  serve) PORT=${PORT:-8044} go run ./cmd/fleetboard ;;
  test) go vet ./... && go test ./... ;;
  *) echo "usage: run.sh serve|test"; exit 1 ;;
esac
