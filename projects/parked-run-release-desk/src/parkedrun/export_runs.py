"""python -m parkedrun.export_runs STATE_MACHINE_ARN [...] > runs.json

Collects the open runs of some state machines through the AWS CLI. It only reads.
"""

import hashlib
import json
import subprocess
import sys
from datetime import UTC, datetime

from .runs import parked_at


def aws(*words):
    done = subprocess.run(
        ["aws", "stepfunctions", *words, "--output", "json"], capture_output=True, text=True, check=False
    )
    if done.returncode:
        raise SystemExit(f"aws stepfunctions {words[0]} failed: {done.stderr.strip()}")
    return json.loads(done.stdout)


def export(machines):
    definitions, executions = {}, []
    for machine in machines:
        listed = aws("list-executions", "--state-machine-arn", machine, "--status-filter", "RUNNING")
        for item in listed["executions"]:
            arn = item["executionArn"]
            # A run keeps the definition it started with, which can be older than the live one.
            text = aws("describe-state-machine-for-execution", "--execution-arn", arn)["definition"]
            key = hashlib.sha256(text.encode()).hexdigest()[:12]
            definitions[key] = text
            events = aws("get-execution-history", "--execution-arn", arn, "--include-execution-data")["events"]
            kept = [e for e in events if e["type"] == "ExecutionStarted" or e["type"].endswith("StateEntered")]
            open_names = [s["name"] for s in parked_at(events)]
            latest = {e["stateEnteredEventDetails"]["name"]: e for e in kept if "stateEnteredEventDetails" in e}
            executions.append(
                {k: item[k] for k in ("executionArn", "stateMachineArn", "name", "status", "startDate")}
                | {"definitionKey": key, "events": [latest[n] for n in open_names]}
            )
    now = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    return {"exportedAt": now, "definitions": definitions, "executions": executions}


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    json.dump(export(sys.argv[1:]), sys.stdout, indent=1)
