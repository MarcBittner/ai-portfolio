#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
case "${1:-serve}" in
  serve) PORT=${PORT:-8080} go run ./cmd/rateexplorer ;;
  test) test -z "$(gofmt -l .)" && go vet ./... && go test -race ./... && go run ./cmd/rateexplorer eval ;;
  *) echo "usage: ./run.sh [serve|test]"; exit 2 ;;
esac
