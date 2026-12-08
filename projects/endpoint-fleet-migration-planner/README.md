# endpoint-fleet-migration-planner

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

A working model of moving a mixed Windows, macOS and Linux fleet onto an osquery-based management server (Fleet), run the way a careful platform engineer would run it. It shows how to tell a device that is healthy from one that is merely silent, how to keep the configuration in git with automated checks and drift detection, how to move in phases with acceptance gates, and how two management tools coexist while you do it. A language model drafts osquery policies from plain English and explains each device's problem; code decides everything else.

**Live:** https://endpoint-fleet-migration-planner.demo.tanglement.ai. The fleet is invented: 245 devices, 8 failure causes, no real data.

## Try it in three minutes

1. **Fleet health** opens first. 240 devices should exist, but the console holds 231 records, 5 of which are ghosts (retired devices), and 209 are enrolled. Only 174 are truly healthy. The table below groups the rest by cause, so each fix is planned once.
2. Click the **mdm_conflict** row, then a device, then a log chip: two management tools both set disk encryption on these Macs and fight each other. Press **Explain with the model**: it writes a helpdesk note and gives a second opinion on the cause, and the page says whether it agrees with the rules and which model answered.
3. Open **Config as code**. The pull request has three policies: one passes, one is blocked (the table does not exist on Windows, the interval is under the floor), one is blocked (SELECT * on processes). Below it, the live server differs from git in three ways; the recovery plan restores git's version.
4. Open **Policy drafting**. Press the **encryption, macOS** chip: the model writes a query, the linter passes it, the dry run shows pass and fail counts. Press **encryption, all platforms**: the linter blocks it (the table is not on Windows) and the page offers a per-platform split. Press **encryption, Windows**: Windows devices answer with their own table. The dry run keeps "cannot evaluate" and "no data" apart from "fail", which is the difference between a healthy device and a silent one.
5. Open **Rollout gates**. The pilot (one device from every OS, tool and network cohort) is promoted and lists what it found. Wave 2 is paused: a conflict the pilot did not see pushes the employee-impact gate over its limit. The page names the cohort, the fix, the owner and what to roll back. After the fix the wave promotes.
6. **Coexistence** shows who owns each capability while both tools run, and the two capabilities both tools claim. **Eval** shows per-cause numbers and the regression gate; it runs without a model.

## Why it is built this way

- Missing data is not health. A silent device is classed as healthy-looking, unhealthy, expected offline, not yet migrated or a ghost, from its own log lines and the identity inventory, and each class has a different owner and action.
- Queries are validated before they run. osquery is SQLite, so the dry run is real SQL on per-device databases. A table missing on one platform shows as "cannot evaluate", not as a failing device.
- Code decides, the model drafts. A model-written query is used only if it passes the linter; a model note is shown only if every number in it appears in the facts; the cause pick must be one of the closed list. Otherwise the page shows the template and says why.
- Rollout is gated, not scheduled. Each wave has measurable gates and a pause that names a cohort, so one bad cohort does not stop the whole programme.
- The demo works with no model at all, and the tests and eval never call one.

## Run it

```
pip install -e ".[dev]"
PYTHONPATH=src uvicorn fleetmig.api:app --port 8080
pytest -q && ruff check src tests
PYTHONPATH=src python -m fleetmig.evaluate
```

Set `LLM_GATEWAY_URL` to turn the model on; leave it unset for the deterministic path.

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page, `sqlite3` from the standard library, no database server. All state is generated at start. Container: non-root, `$PORT`, `GET /health`, 256 MB.
- **Fleet** (`data.py`): a seeded generator makes 245 devices with injected causes: rejected enroll secret (8), TLS inspection (9), stopped agent (7), two tools fighting (10), stale query results (6), expected offline (12), ghost record (5), not yet migrated (14). The injected label (`truth`) is never read by the diagnosis code.
- **Diagnosis** (`diagnose.py`): ordered rules over observable fields and log text; first match wins; each result carries evidence references that resolve to a log line or a field. Population numbers use the identity inventory as the denominator.
- **Policy checks** (`osq.py`): static lint (single SELECT, write keywords, table catalog with per-platform availability, unbounded `file`, unfiltered `processes`, interval floors by table cost, secrets, missing resolution text) and a dry run on one in-memory SQLite database per device with only that platform's tables.
- **Config as code** (`config.py`): committed policies, a pull request evaluated file by file, and drift as a three-way classification (changed, missing, extra) with a recovery plan that is itself linted.
- **Rollout** (`rollout.py`): pilot is one device per (OS, management tool, network segment); later waves are a fixed pseudo-random split. Gates: enrollment, freshness, employee impact. Fixes found in a wave carry into the next. Devices not yet migrated are projected healthy on push, which is an assumption.
- **Model use** (`llm.py`): calls go through a shared gateway chain (cache, hosted free models, small CPU model, offline text); the page shows the tier that answered. On the small CPU tier, SQL drafts often fail lint and the template is shown with that said.
- **Eval** (`evaluate.py`): diagnosis per cause on the fleet plus 12 hand-written edge cases (a device on leave that is checking in, flaps below the threshold, a 401 on a device not in the inventory); 16 labelled queries for the linter; the rollout story. The fleet failures are injected, so per-cause rows show consistency, and the edge cases are the real test of the rules.
- **Limits:** no real agent or server is contacted; osquery tables are a small subset; thresholds are invented; the pilot and waves are not time-based.
