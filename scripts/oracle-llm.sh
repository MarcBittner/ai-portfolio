#!/usr/bin/env bash
# Usage: scripts/oracle-llm.sh
# (Re)creates the two CPU model lanes behind the llm-gateway fallback tier on the Oracle demo host:
# 3B (long answers) and 1.5B (<= 60 output tokens). Measured on 4 Neoverse-N1 cores: 3B 8 tok/s
# single / 16 tok/s aggregate at 8 parallel; 1.5B 17 / 23. Parallel slots add throughput only slowly.
set -euo pipefail
HOST=${ORACLE_HOST:-163.192.37.31}
KEY=${ORACLE_KEY:-/gits/cover/docs/spec/untracked/oci_keycloak_ssh}
ssh -o BatchMode=yes -i "$KEY" ubuntu@"$HOST" bash -s <<'REMOTE'
set -euo pipefail
M=/opt/demos/models I=ghcr.io/ggml-org/llama.cpp:server
docker rm -f llm-fallback llm-fallback-small >/dev/null 2>&1 || true
docker run -d --name llm-fallback --network demos --network-alias llm-fallback --restart unless-stopped \
  --memory 3500m --memory-swap 3500m --cpus 3 -v $M:/models:ro $I \
  -m /models/qwen3b.gguf -c 12288 -np 4 -t 3 --alias qwen2.5-3b-instruct --host 0.0.0.0 --port 8080 >/dev/null
docker run -d --name llm-fallback-small --network demos --network-alias llm-fallback-small --restart unless-stopped \
  --memory 1800m --memory-swap 1800m --cpus 1.5 -v $M:/models:ro $I \
  -m /models/qwen.gguf -c 8192 -np 4 -t 2 --alias qwen2.5-1.5b-instruct --host 0.0.0.0 --port 8080 >/dev/null
REMOTE
