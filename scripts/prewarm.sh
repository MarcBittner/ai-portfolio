#!/usr/bin/env bash
# Usage: scripts/prewarm.sh   Replays projects/llm-gateway/prewarm.jsonl into the gateway cache on the Oracle demo host.
set -euo pipefail
HOST=${ORACLE_HOST:-163.192.37.31}
KEY=${ORACLE_KEY:-/gits/cover/docs/spec/untracked/oci_keycloak_ssh}
ROOT=$(git rev-parse --show-toplevel)
SSH="ssh -o BatchMode=yes -o StrictHostKeyChecking=accept-new -i $KEY ubuntu@$HOST"
{ printf 'DATA = %s\n' "$(python3 -c 'import json,sys;print(json.dumps(open(sys.argv[1]).read()))' "$ROOT/projects/llm-gateway/prewarm.jsonl")"
  cat "$ROOT/scripts/prewarm.py"; } | $SSH 'docker exec -i demo-llm-gateway python -u -'
