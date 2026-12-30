# Compliance evidence collector

Security settings are pulled from three customers' systems, mapped to NIST SP 800-171 controls and kept
current, and service desk tickets follow the evidence.

All customers, users and devices are made up. The three systems are simulated in memory: no Microsoft,
security vendor, ticketing or AWS account is connected. The five control checks are simplified examples,
not an assessment.

**Live demo: [compliance-evidence-collection-demo.demo.tanglement.ai](https://compliance-evidence-collection-demo.demo.tanglement.ai)**

## Try it

1. Press **Collect now**: five controls for three customers, and a ticket for each failure.
2. Press **Make the fix** on a ticket, then **Collect now**: new evidence closes it.
3. Press **Close without fixing** on another, then **Collect now**: it reopens.
4. Press **Break the endpoint tool**, then **Collect now**: its evidence turns stale.

## How it works

- `sources.py` stands in for an identity directory, an endpoint tool and a privileged access tool, with
  paging, expiring tokens, rate limits and credentials bound to one tenant.
- `core.py` retries, waits out rate limits, keeps only listed fields, fingerprints each evidence set so a
  rerun adds no copy, and keeps one ticket for each customer and control.
- The server keeps nothing: the browser sends its steps and the server replays them.

## Run

```
pip install -e '.[dev]'
pytest
uvicorn evidence.api:app --app-dir src --port 8080
```
