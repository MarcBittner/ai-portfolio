#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
case "${1:-serve}" in
  serve) exec go run ./cmd/triage serve ;;
  eval) exec go run ./cmd/triage eval ;;
  test) exec go test ./... ;;
  *) echo "usage: run.sh [serve|eval|test]"; exit 2 ;;
esac
