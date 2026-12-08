# soc-pilot-deployment-desk

The work around an AI alert-triage service when it goes into a customer's locked-down network: check that the network can take it, size it, run it on alerts that look like what the customer's SIEM produces, and watch it afterwards.

**Live:** https://soc-pilot-deployment-desk.demo.tanglement.ai · every customer, host, user and alert is invented.

## Try this (about three minutes)

1. **Readiness review.** Press *Review Harbor*: ready, with one warning (the proxy rewrites TLS, so the model call needs the proxy's certificate). Press *Review Fenwick*: not ready. Egress is denied but the plan used a hosted model, the firewall logs have no parser, clocks are 47 seconds apart, and the collector account is a domain admin. Each finding has its fix.
2. **Sizing.** Under the review, tick *drop repeat alerts* and *model only for unclear alerts*. Fenwick falls from 84 workers to 12, which its hardware can hold.
3. **Triage.** Open tab 2. Pick **N04** (a backup job deleting shadow copies; the vendor rule says high, the code says benign because a change ticket covers it) and **N03** (the same command from an Office macro, malicious). Pick **N05**: a log line tries to instruct the analyst to close the case; the code counts it as evidence against the host. Every alert shows its case timeline and each fact with its points.
4. Tick *also ask the language model* and open an alert. The page shows the note, which tier wrote it, and drops it if it contradicts the verdict.
5. **Monitoring.** In week 3 the forwarder renames the change-management fields. Precision and recall do not move, but the input check (alerts missing the field) and the analyst queue both fire, and the advice is to fix the mapping, not retrain.
6. **Eval.** Rules against "vendor severity is high" on 45 alerts, with a pass/fail gate.

## Why it is built this way

- **Code decides, the model words it.** Features, score and verdict are plain tested code. The model writes one sentence for the case note and nothing else.
- **A missing field is not a "no".** `None` and `False` are different inputs. A parser change that empties a field raises "missing input" and sends the alert to a person instead of quietly flipping verdicts.
- **Text inside an alert is data.** Instruction-like log text adds to the score.
- **The review reads like the first week on site.** Egress, TLS inspection, log lag, parsers, clock skew and service accounts are what usually stop a pilot, and each finding names its fix.

## Limits

The 45 alerts come from a generator in this repo, so a perfect score means the rules survive variation, not that they would on a real network. Sizing uses stated constants (13 tokens a second on a small CPU model), not a benchmark of the customer's hardware.

## Run locally

```
pip install -e ".[dev]"
uvicorn socpilot.api:app --port 8080
python -m socpilot.evaluate      # prints the eval, exit 1 if the gate fails
pytest -q
```

Set `LLM_GATEWAY_URL` to enable the model note; without it the page says so.

## Technical details

- Python 3.11, FastAPI, one static page, no database; state is rebuilt on start. 256 MB container for the always-on host.
- `data.py` generates nine scenarios (five attacks, four look-alikes) as SIEM-shaped events; `features.py` turns events into named values; `rules.py` holds weighted facts with thresholds 60 and 30; `triage.py` builds the verdict, next step and timeline; `readiness.py` has the review checks and the capacity arithmetic; `monitor.py` replays four weeks and compares inputs and queue size to week 1; `model.py` is the shared-gateway client.
- Endpoints: `GET /health`, `/api/alerts`, `POST /api/triage`, `/api/review`, `/api/size`, `GET /api/monitor`, `/api/eval`.
