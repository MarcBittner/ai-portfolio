# Cutover gap check

A workload has just been moved out of a data center. Before it takes traffic, this reads its CloudFormation
and says what is open to the internet, unencrypted, over-privileged, unwatched or a single point of failure.
It repairs what needs no decision and adds CloudWatch alarms, an SNS topic, log retention and a dashboard
to the same template. The example system is made up. No AWS account is used and no model runs.

## Try it

Press **Start the tour**, or paste your own template as JSON and press **Check for cutover**.

## What decides

| Part | Where |
|---|---|
| Findings, verdict, safe repairs | `src/cutgate/rules.py` |
| Alarms, log groups, dashboard | `src/cutgate/monitoring.py` |
| Pipeline gate (exit 1 on a blocker) | `src/cutgate/__main__.py` |

The rules are a short list, not a full audit. YAML and intrinsic functions inside the checked values are not
evaluated. Alarm thresholds are starting points, to be set from the workload's own numbers. The tests run
`cfn-lint` on the repaired example; it has not been deployed to an account.

## Run

```bash
pip install -e ".[dev]" && pytest -q
uvicorn cutgate.main:app --port 8080
```
