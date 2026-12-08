#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
case "${1:-serve}" in
  serve) exec go run ./cmd/inboxagent serve ;;
  eval) exec go run ./cmd/inboxagent eval ;;
  test) exec go test ./... ;;
  *) echo "usage: run.sh [serve|eval|test]"; exit 2 ;;
esac
