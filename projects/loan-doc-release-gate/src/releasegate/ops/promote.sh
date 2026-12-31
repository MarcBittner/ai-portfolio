#!/usr/bin/env bash
# promote.sh STATE.json ENVIRONMENT: asks the gate; exit 0 = go, 1 = blocked, 2 = could not ask.
# GATE_URL is the address of the gate.
set -euo pipefail
[ $# -eq 2 ] || { echo "usage: promote.sh STATE.json ENVIRONMENT" >&2; exit 2; }
url=${GATE_URL:?set GATE_URL}
body=$(python3 -c 'import json,sys; print(json.dumps({"state": json.load(open(sys.argv[1])), "target": sys.argv[2]}))' "$1" "$2") || exit 2
answer=$(curl --silent --show-error --fail --max-time 20 -H 'Content-Type: application/json' --data-binary "$body" "$url/api/promote") || exit 2
python3 -c '
import json, sys
a = json.loads(sys.argv[1])
if a["ok"]:
    print("GO " + sys.argv[2])
    sys.exit(0)
print("BLOCKED " + sys.argv[2])
for b in a["blockers"]:
    print(" - " + b)
sys.exit(1)
' "$answer" "$2"
