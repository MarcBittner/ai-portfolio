# Can one county read another county's case files?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://case-record-access-auditor.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A caseworker should see the children's case records of their own county, not of the next one.
This app calls a sample social-services system as different users, shows which requests hand
over records they should not, and then switches on two guards that stop them.

**Live demo: [case-record-access-auditor.demo.tanglement.ai](https://case-record-access-auditor.demo.tanglement.ai)**

The people, counties and records are invented.

![The audit with the endpoints that leak](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/case-record-access-auditor/docs/main.webp)

## Try it

1. With both guards off, 6 of 10 endpoints leak another county's records. An endpoint is one kind of request the system answers.
2. Press **Replay** on a finding to run one example request. The page names the leaked ids and shows up to three returned rows.
3. Tick **Row guard**. One endpoint still leaks: an export with its own hand-written query.
4. Tick **Egress check** as well. The page reports no cross-county leaks, and the count of rightful rows stays at 162.
5. Untick both and press **Write leadership brief**. Code writes a summary first, and a model version may follow.

## What it does

| Part | What it does |
|---|---|
| Findings | Each leaking endpoint with severity, what leaks and a suggested code fix |
| Replay one request | Sends a chosen endpoint as a chosen user |
| Leadership brief | A short risk summary in plain words |
| Scorecard | Compares replaying requests with a keyword scan of the code |

## How the AI is kept honest

- **Code finds the leaks.** It checks each returned row against one access rule. A model takes no part. A subtle mistake in that rule could go unnoticed.
- **Requests are replayed, not just read.** On the 10 hand-labelled endpoints, replay catches 6 of 6 faulty ones and a keyword scan catches 4. This is one small sample.
- **Two guards, because one has a gap.** The row guard filters the normal data path. A raw query goes around it, and the egress check filters the answer on the way out. Both use the same access rule.
- **The model brief is checked by code.** It must name a finding the audit produced, such as F1, and some stray numbers, such as a count of records, reject it. Wrong words and wrong numbers can still pass.

![The same audit with both guards on](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/case-record-access-auditor/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> R[Replay audit]
  R --> E[Sample endpoints]
  E --> D[(Records in memory)]
  R --> W[Code-written brief]
  R -->|optional| G[Model gateway]
  G --> C[Brief check]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file with its own script |
| Data | Sample records built in code, held in memory |
| AI | An optional gateway with a `/v1/chat/completions` route, set by `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. A model is optional. Without `LLM_GATEWAY_URL`, the brief is written by code.

```bash
pip install -e ".[dev]"
python -m pytest -q
uvicorn cra.api:app --port 8080   # http://127.0.0.1:8080
```

The gateway request carries no key and no model name.

## Technical details

- **Users:** one caseworker or supervisor for each of three counties, plus a state reviewer who may read all and change none.
- **Faults planted:** lookup by id alone, unchecked child records, unfiltered search, a county taken from the address bar, and an unchecked write.
- **Writes:** reassigning a case is simulated and changes no record.
- **Privacy:** the gateway, when set, gets up to three findings as short lines, instructions, and a visitor id taken from the request's headers or network address.
- **Gate:** `/api/eval` reports a failure if a labelled fault is missed, a safe endpoint is flagged, a leak survives both guards, or both guards change the total of rightful rows.
- **Not included:** login, field-level permissions and audit logging. The user is picked from a list.
