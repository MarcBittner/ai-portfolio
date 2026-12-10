# detections-in-git

![Detections in Git: coverage map, pull request checks and alerts](docs/screenshot.png)

A threat detection programme for one client, small enough to read in one sitting. Four raw log feeds (endpoint, network, cloud audit, sign-in) are normalised into one schema and enriched. Detections are files in Git with unit tests beside them. CI decides what may merge. The ATT&CK map turns green only when a replayed attack actually raises an alert.

Live: https://detections-in-git.demo.tanglement.ai

All users, hosts, addresses and traffic are invented.

## What to try (about three minutes)

1. **Pipeline.** Open a source and compare the raw record with the normalised one. One broken record is dead-lettered with the reason, not silently dropped.
2. **Close a coverage gap.** Two techniques are red. Press **Gap: draft a rule**. A model drafts the rule, code checks it against tests the model did not write, and you approve the merge. The square turns green and the new alert appears.
3. **Try to cut noise the wrong way.** Press **Only alert on PowerShell on servers**. Blocked: the real attack ran on a workstation. Then press **Stop alerting on the software-deploy tool** and merge it. Five false alerts disappear and the attack still alerts.
4. **Respond.** Press **Playbook** on an alert. Read-only steps run directly; steps that change the client's environment wait for approval and are logged.

## Why it is built this way

- **A detection is a file with its tests.** Reviewable in a pull request, and each one names its ATT&CK technique and response playbook.
- **Coverage is proven, not declared.** A rule that exists but misses the replayed attack does not count.
- **The model drafts, code decides.** The draft is limited to known fields and operators, runs as bound-parameter SQL, and must pass the same CI as a person's change. If it fails, the page says so and uses a template.
- **A person merges and a person approves.** Nothing changes the rule set or the environment on its own.

## Limits

One synthetic day, a few dozen events, an OCSF-style subset rather than the full schema, batch replay rather than streaming. Playbook actions are simulated. State is in memory.

## Technical details

Python 3.11, FastAPI, SQLite. No build step for the page.

| File | What it does |
|---|---|
| `src/detgit/telemetry.py` | The raw day, four record shapes, with the answer key |
| `src/detgit/pipeline.py` | Normalisation, enrichment (asset tier, threat intel), dead-letter, SQL load |
| `src/detgit/rules/*.json` | One detection per file: filter, correlation window, tests, playbook |
| `src/detgit/engine.py` | Validation, compile to SQL, correlation, unit tests, replay, CI checks |
| `src/detgit/draft.py` | Model draft for a gap, with a deterministic fallback |

```
pip install -e .[dev]
pytest -q
LLM_GATEWAY_URL=http://localhost:8080 uvicorn detgit.api:app --port 8000   # gateway optional
```
