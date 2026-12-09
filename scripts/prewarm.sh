#!/usr/bin/env bash
# Usage: scripts/prewarm.sh   Replays projects/llm-gateway/prewarm.jsonl into the gateway cache on the Oracle demo host.
set -euo pipefail
HOST=${ORACLE_HOST:-163.192.37.31}
KEY=${ORACLE_KEY:-/gits/cover/docs/spec/untracked/oci_keycloak_ssh}
ROOT=$(git rev-parse --show-toplevel)
# at most 2 concurrent prewarms: each replays every recorded request and a burst OOM-killed the demo host (12-08)
exec 9>/tmp/aip-prewarm-1.lock
if ! flock -n 9; then exec 9>/tmp/aip-prewarm-2.lock; flock -n 9 || { echo "prewarm: 2 already running, skipped"; exit 0; }; fi
SSH="ssh -o BatchMode=yes -o StrictHostKeyChecking=accept-new -i $KEY ubuntu@$HOST"
{ printf 'DATA = %s\n' "$(python3 -c 'import json,sys;print(json.dumps(open(sys.argv[1]).read()))' "$ROOT/projects/llm-gateway/prewarm.jsonl")"
  cat "$ROOT/scripts/prewarm.py"; } | $SSH 'docker exec -i demo-llm-gateway python -u -'
