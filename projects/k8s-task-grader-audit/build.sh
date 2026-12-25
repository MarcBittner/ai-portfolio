#!/bin/sh
# Builds the browser checker next to the page, for running without Docker.
set -e
cd "$(dirname "$0")"
web=src/graderaudit/web
go run ./cmd/prerender > "$web/first.json"
GOOS=js GOARCH=wasm go build -trimpath -ldflags="-s -w" -o "$web/checker.wasm" ./cmd/wasm
gzip -9f "$web/checker.wasm"
cp "$(go env GOROOT)/lib/wasm/wasm_exec.js" "$web/"
