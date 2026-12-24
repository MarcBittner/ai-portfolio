# Escaped defect release desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://escaped-defect-release-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A service that protects people's personal digital lives has to keep working on every phone and
laptop after every release. This app decides which tests to run for a release, holds it when a
problem members already reported is not tested, and turns those reports into new tests.

**Live demo: [escaped-defect-release-desk-demo.tanglement.dev](https://escaped-defect-release-desk-demo.tanglement.dev)**

All releases, tests, tickets, crash reports and history are invented.

![The release gate holding a release, with the unmet criterion named](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/escaped-defect-release-desk/docs/gate.webp)

## Try it

1. On **Release gate**, the first release candidate shows **HOLD**. One criterion is not met and names the report group `S-C-201`.
2. Press **Member signals** and find **Sev 2 Android app**. Press **Draft regression test** and wait for the draft. Open **Exactly what was sent**: the email address and phone number are gone.
3. Press **Approve into suite**. A pytest skeleton for the new test appears.
4. Press **Release gate**. The release is now **GO**, and `RG-C-201` is under **Tests to run** with the reason "escaped defect".
5. Drag **Test time budget** down to 20. The release goes back to **HOLD** because critical member paths are cut. **Reset** starts over.

## Screens

| Screen | What it does |
|---|---|
| Release gate | Pick a release and a time budget. Shows GO or HOLD, four release criteria, risk by component, and which tests run or do not, with the reason |
| Member signals | Tickets and crash reports in groups, with severity, support tier, response target, whether a test already matched, and the draft and approve buttons |
| Quality metrics | Escaped defects, regressions, rollbacks and hours to triage by release, open groups past target, and coverage by component |

The second release changes the desktop agent and sign in. It needs two approved tests before it can ship.

## How the AI is kept honest

- **A person approves every test.** A draft does nothing until someone presses Approve. Reject throws it away.
- **Contact details never reach the model.** Email addresses and phone numbers are replaced before grouping, display and drafting. The page shows the exact text that was sent.
- **Bad drafts are thrown away.** A draft is refused if a line is missing, if it states a number that is not in the reports, if it shares too few words with them, or if its THEN line describes the defect instead of the correct behaviour. A plain template takes its place and says why.
- **The model has no say in the gate.** Grouping, severity, test selection and GO or HOLD are all ordinary code.
- **The grouping is scored, and it misses.** It is compared with hand labels on the same data. One ticket says the same thing in different words and is left on its own, so recall is below 100%.

![A drafted test with its checks and the approve button](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/escaped-defect-release-desk/docs/draft.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI app]
  A --> R[Redact and group reports]
  R --> G[Test selection and release criteria]
  R -->|redacted reports| M[Language model]
  M --> C[Draft checks] --> P[Person approves]
  P --> G
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, uvicorn |
| Page | One HTML file with plain JavaScript |
| AI | An OpenAI-style chat endpoint set by `LLM_GATEWAY_URL`, with a template fallback |
| Tests | pytest and ruff |

## Run it

Needs Python 3.11 or newer.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
export LLM_GATEWAY_URL=...   # optional
uvicorn releasedesk.api:app --app-dir src --port 8080
```

## Technical details

- **Selection order:** critical member paths and approved regression tests first, then tests on changed components, flaky ones last, higher risk first. A test is added while it fits the budget.
- **Risk:** impact weight times the sum of changed lines (per hundred, at most four) and half the number of member reports.
- **Grouping:** word weighting and cosine similarity between reports on the same component. No model.
- **Severity:** fixed phrase rules. A report worded in an unexpected way gets the lowest severity, which is why a person still reads the list.
- **State:** drafts and approved tests are held in memory per visitor, with a cookie, for at most 300 visitors. Drafting is capped at 20 per visit. A restart clears everything.
- **Not included:** running the tests, fixing the defect, real ticket or crash feeds, and sign in.
