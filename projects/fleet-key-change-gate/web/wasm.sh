#!/bin/sh
# Builds the gate for the browser into web/public. Run it before `npm run build`.
set -e
cd "$(dirname "$0")/.."
GOOS=js GOARCH=wasm CGO_ENABLED=0 go build -trimpath -ldflags "-s -w" -o web/public/keygate.wasm ./cmd/keygate-wasm
gzip -9 -k -f web/public/keygate.wasm
cp "$(go env GOROOT)/lib/wasm/wasm_exec.js" web/public/wasm_exec.js
