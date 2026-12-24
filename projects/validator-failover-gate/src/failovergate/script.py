"""The takeover as a shell script. It proves the fence again at run time, because a decision is only as old as its evidence."""
import json
from datetime import timedelta
from shlex import quote

from .evidence import read, stamp
from .gate import decide_facts

HOST_FENCE = '''state=$(aws ec2 describe-instance-status --include-all-instances --instance-ids "$OLD_HOST" \\
  --query 'InstanceStatuses[0].InstanceState.Name' --output text)
case "$state" in
  stopped | terminated) echo "Old host is $state." ;;
  *) stop "the old host is not off (state: $state)" ;;
esac'''

LEASE_FENCE = '''lease=$(curl -fsS "$LEASE_URL/v1/keys/$VALIDATOR")
[ "$(field renewals <<<"$lease")" = closed ] || stop "lease renewals are not closed"
[ "$(field renewed_at <<<"$lease")" = "$LAST_RENEWAL" ] || stop "the lease was renewed after the decision"
[ "$(date -u +%s)" -ge "$SILENT_FROM" ] || stop "the lease and its clock margin are not over yet"
echo "The old signer's lease is over."'''

BODY = '''stop() { echo "STOP: $*" >&2; exit 1; }
field() { python3 -c '
import json, sys
value = json.load(sys.stdin)
for key in sys.argv[1].split("."):
    value = value[key]
print(value)' "$1"; }

# 1. The old signer must still be proven silent.
%s

# 2. The sentry must know at least the chain this decision was made on.
tip=$(curl -fsS "$SENTRY_URL/status" | field result.sync_info.latest_block_height)
[ "$tip" -ge "$DECIDED_AT_HEIGHT" ] || stop "the sentry is behind the height of the decision ($tip)"

# 3. Nobody else may have started the standby.
replicas=$(kubectl -n "$NAMESPACE" get "statefulset/$STANDBY" -o 'jsonpath={.spec.replicas}')
[ "$replicas" = 0 ] || stop "the standby is already started or unknown (replicas: $replicas)"

# 4. The start state goes first. The signer refuses any vote below it.
# An earlier run may have signed above this state, so an existing one is never overwritten.
kubectl -n "$NAMESPACE" create configmap "$VALIDATOR-start-state" --from-literal=priv_validator_state.json="$START_STATE" ||
  stop "a start state already exists or could not be written. If it exists the standby has run before: read the evidence again, then delete it"
kubectl -n "$NAMESPACE" scale "statefulset/$STANDBY" --replicas=1
undo() { echo "Taking the standby down again." >&2; kubectl -n "$NAMESPACE" scale "statefulset/$STANDBY" --replicas=0; }
trap undo ERR
kubectl -n "$NAMESPACE" rollout status "statefulset/$STANDBY" --timeout=120s

# 5. Done only when the chain shows this validator's signature in a commit.
for _ in $(seq 1 60); do
  if curl -fsS "$SENTRY_URL/commit" | python3 -c '
import json, sys
commit = json.load(sys.stdin)["result"]["signed_header"]["commit"]
sys.exit(not any(s["validator_address"] == sys.argv[1] and s["block_id_flag"] == 2 for s in commit["signatures"]))' "$ADDRESS"; then
    echo "$VALIDATOR signs again."
    exit 0
  fi
  sleep 2
done
undo
stop "no signature from $VALIDATOR within two minutes"
'''


def takeover(bundle: dict) -> str:
    f = read(bundle)
    d = decide_facts(f)
    if d["verdict"] != "go":
        raise PermissionError(f"No script while the gate is shut: {d['headline']}. {d['reason']}")
    state = d["start_state"]
    values = {"VALIDATOR": f.validator, "ADDRESS": f.chain["address"], "NAMESPACE": f.kube["namespace"] if f.kube else "validators",
              "STANDBY": f.policy["standby"], "SENTRY_URL": f.policy["sentry_url"], "DECIDED_AT_HEIGHT": d["network"]["tip"],
              "START_STATE": json.dumps(state)}
    if d["fence"] == "host":
        values["OLD_HOST"] = f.kube["instance"]
    else:
        end = f.lease["ends"] + timedelta(seconds=f.policy["skew"])
        values |= {"LAST_RENEWAL": f.lease["renewed_text"], "SILENT_FROM": -int(-end.timestamp() // 1)}
    head = "\n".join(f"{k}={quote(str(v))}" for k, v in values.items())
    log = "" if not d["from_file"] else (
        "# The state file is not enough here: copy data/cs.wal from the old disk into the standby node's data folder first.\n"
        '[ "${LOG_COPIED:-}" = yes ] || { echo "STOP: copy the consensus log, then run with LOG_COPIED=yes" >&2; exit 1; }\n')
    needs = "" if d["fence"] == "host" else ': "${LEASE_URL:?address of the lease service}"\n'
    return (f"#!/usr/bin/env bash\n# Moves {f.validator} to its standby. Decided on evidence read at {stamp(f.now)}.\n"
            f"set -Eeuo pipefail\n{needs}{log}\n{head}\n\n" + BODY % (HOST_FENCE if d["fence"] == "host" else LEASE_FENCE))
