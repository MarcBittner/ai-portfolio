# Windows patch rollout health

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://windows-patch-rollout-guardian.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)

During a Windows patch release the management console can report a computer as fine while
the computer itself says otherwise. This app compares the two and marks wider groups as blocked
when the real state is not good enough.

**Live demo: [windows-patch-rollout-guardian.demo.tanglement.ai](https://windows-patch-rollout-guardian.demo.tanglement.ai)**

The fleet of 72 devices and its failures are invented.

![The ring gate with console and agent figures side by side](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/windows-patch-rollout-guardian/docs/main.webp)

## Try it

1. Read the ring gate. The broad ring shows 88.9% on the console and 50% from the agents.
2. Press **Lower pilot threshold to 80**. The pilot ring turns healthy, and the broad ring now blocks the last ring. Then press **Break the policy** and read the reasons.
3. Open **Failures**. Press **Write it (offline)**, then **Propose for the selected cluster** and **Approve**. The apply step is simulated.
4. Open **osquery** and press **Ask (template)**. Then type `SELECT * FROM hosts` in the query box and press **Lint and run**: it is refused.
5. Open **Eval** to see four labelled suites and the gate.

## Screens

| Screen | What it does |
|---|---|
| Fleet & gate | An editable ring policy, the ring gate and devices where console and agent disagree |
| Failures | Failure groups, an incident update, a proposed fix and the audit log |
| osquery | A question or a query, checked and then run on the invented fleet |
| Eval | Pass counts against a stored baseline |

## How the AI is kept honest

- **Code decides the ring verdicts.** A device counts as successful when its agent shows the target build and no error. The limit: a device on the target build with disk encryption off still counts.
- **A quiet agent is unverified.** After more than 72 hours without a report, the device is not counted as successful.
- **A model update is checked.** Code looks for device ids and error codes from another group, unexpected digits and the action line. The limit: lowercase ids, claims in words and some digits get through.
- **A query is linted before it runs.** The linter refuses the patterns it knows, such as `SELECT *` or a file scan. Variants like a table alias with a star slip through.
- **A proposal waits for approval.** It lists a retry limit, a backoff and a first batch, but nothing is applied for real.

![A failure group with its incident update and proposal](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/windows-patch-rollout-guardian/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  F[Invented fleet] --> C[Console view]
  F --> A[Agent view]
  C --> G[Ring gate]
  A --> G
  P[Policy JSON] --> G
  A --> Q[Linted SQLite queries]
  A --> K[Failure groups and proposals]
  M[Optional model] -.-> Q
  M -.->|update text| K
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI |
| Queries | SQLite in memory, with osquery style table names |
| Model | An optional chat completions endpoint set by `LLM_GATEWAY_URL` |
| Page | One static HTML file |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/windows-patch-rollout-guardian
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m patchguard.evaluate
uvicorn patchguard.api:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Policy:** the canary ring starts on day 0, offer days increase, and a wider ring may not accept a lower success threshold.
- **Decisions:** healthy, hold, halt or scheduled. A ring is blocked by an earlier ring that holds or halts.
- **Model:** the live demo uses free hosted models with a small fallback. With no model, templates and fixed text are used.
- **Data:** proposals and the audit log are shared by visitors and reset on restart. No sign-in.
- **Limits:** no real Intune or osquery connection. Build numbers are compared as text in queries.
