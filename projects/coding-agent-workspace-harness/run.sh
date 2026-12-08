#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
case "${1:-serve}" in
  serve) exec go run ./cmd/harness serve ;;
  eval) shift; exec go run ./cmd/harness eval "$@" ;;
  test) exec go test ./... ;;
  *) echo "usage: run.sh [serve|eval [-prompt file]|test]"; exit 2 ;;
esac
