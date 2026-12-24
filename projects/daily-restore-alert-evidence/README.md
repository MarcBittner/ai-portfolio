# Daily restore and alert evidence

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://daily-restore-alert-evidence.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

Teams that run regulated systems must show that backups restore and that alerts reach a
person. This app runs both checks on a set of pretend environments and writes each result as
a record a program can read.

**Live demo: [daily-restore-alert-evidence.demo.tanglement.ai](https://daily-restore-alert-evidence.demo.tanglement.ai)**

All environments, data and incidents are invented. No real backup or pager is touched.

![Today's run with a card for each environment and the failed checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/daily-restore-alert-evidence/docs/main.webp)

## Try it

1. The page opens on **A bad morning**. You see 4 checks passed, 2 failed and 2 unproven.
2. Under the failed checks, press **Draft on-call note**. You get a short handover.
3. Press **A healthy day**, then **Inject and re-run**. With the first choices in both lists, one check fails.
4. Press **Edit a record, then verify**. The page changes one result in a copy and reports the record where the chain breaks.
5. Press **Run the test set** to see how often each injected fault was caught.

## What it does

| Part | What it does |
|---|---|
| Today's run | One card per environment with its targets and whether it is proven |
| What failed, and the runbook fix | What was found, runbook text and the note button |
| Last 14 days | One square per day and environment; earlier days are scripted |
| The evidence record | The records, their hashes, an OSCAL-style JSON export and the chain check |
| Check the checks | Each fault on each environment over several days, plus clean days |

## Why it is built this way

- **A backup is tested by restoring it.** The app loads the backup into an empty in-memory database and compares row counts and checksums with a list made at backup time. Restore time is calculated from a stated size, not measured.
- **An alert is followed through to a person.** A test signal is followed through the threshold, the silence, the route and the on-call list. All of these are simulated.
- **A missing result is not a pass.** A check marked as not reported shows as unproven. Here a simulated fault withholds the report, and the first view has one.
- **Code decides pass or fail, not the model.** The model only words the note. The filter on its wording still lets advice such as "turn the alert off" through.
- **The hash chain shows edits.** Each record carries the previous hash. It is not a signature: someone who recalculates the hashes, or cuts the last few records off, passes the check.

![A failed check with its finding, runbook fix and on-call note](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/daily-restore-alert-evidence/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> J[job.py: checks, records, hash chain]
  J --> R[restore.py: SQLite restore]
  J --> L[alerts.py: simulated alert path]
  A --> M[llm.py: note draft and filter]
  M -->|optional| G[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Uvicorn |
| Page | One HTML file with its own browser script |
| Restore | SQLite, through `serialize` and `deserialize` |
| AI | An optional model gateway with a chat completions endpoint |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. No database server and no key.

```bash
cd projects/daily-restore-alert-evidence
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m restore_evidence.job
uvicorn restore_evidence.api:app --app-dir src --port 8080
```

Open http://localhost:8080. `python -m restore_evidence.job` runs the fault test set in the terminal. Set `LLM_GATEWAY_URL` for model-written notes.

## Technical details

- **The model call:** the app posts to `/v1/chat/completions` with no key and no model name. A reply in an unexpected shape can fail the request.
- **Privacy:** with a gateway set, the note's facts and a visitor address from the request are sent to it. Facts are the environment name, the check, what was found and the fix.
- **Targets:** by default, lose at most 24 hours, restore in 120 minutes and page in 10 minutes. An environment states only what differs.
- **Controls:** the records name NIST 800-53 controls as an illustration, not an official mapping. This is not an assessment.
- **Export:** it follows the layout of OSCAL 1.1.2 assessment results and is not validated against the official schema.
- **State:** nothing is written to disk. The daily run is worked out again each time. Test-set results stay in memory until a restart.
