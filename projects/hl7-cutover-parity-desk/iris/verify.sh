#!/usr/bin/env bash
# Compiles the transforms on InterSystems IRIS for Health Community, runs every case and
# compares with tests/iris_output.json. `verify.sh --write` records it instead.
set -euo pipefail
cd "$(dirname "$0")/.."
name=cutover-iris-$$
work=$(mktemp -d)
trap 'docker rm -f "$name" >/dev/null 2>&1 || true; rm -rf "$work"' EXIT
PYTHONPATH=src python3 -m paritydesk.cases > "$work/cases.json"
docker run -d --name "$name" --memory 3g intersystems/irishealth-community:latest-em >/dev/null
for _ in $(seq 90); do
  [ "$(docker inspect -f '{{.State.Health.Status}}' "$name")" = healthy ] && break
  sleep 3
done
docker cp iris/Cutover "$name:/tmp/Cutover"
docker cp "$work/cases.json" "$name:/tmp/cases.json"
docker exec -i "$name" iris session IRIS -U USER <<'OS'
set sc=$system.OBJ.LoadDir("/tmp/Cutover","ck",.errors,1) if 'sc do $system.Status.DisplayError(sc)
set sc=##class(Cutover.Harness).Run("/tmp/cases.json","/tmp/out.json") if 'sc do $system.Status.DisplayError(sc)
halt
OS
docker cp "$name:/tmp/out.json" "$work/out.json"
if [ "${1:-}" = --write ]; then
  python3 -c 'import json,sys; json.dump(json.load(open(sys.argv[1])), open(sys.argv[2],"w"), indent=1)' "$work/out.json" tests/iris_output.json
else
  python3 -c 'import json,sys; a,b=(json.load(open(f)) for f in sys.argv[1:]); sys.exit(0 if a==b else "IRIS output differs")' "$work/out.json" tests/iris_output.json
  echo "IRIS output matches tests/iris_output.json"
fi
