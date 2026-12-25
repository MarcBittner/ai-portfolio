# Release safety check for a banking platform

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://bank-release-safety-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Community banks cannot open accounts while their software platform is down. An engineer
describes a release in plain English, and this desk checks it, plans a staged rollout and
writes the change record an auditor asks for.

**Live demo: [bank-release-safety-desk.demo.tanglement.ai](https://bank-release-safety-desk.demo.tanglement.ai)**

The data is invented and nothing is deployed.

![A risky change with its findings and what the desk read from the request](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/bank-release-safety-desk/docs/main.webp)

## Try it

1. Press **Friday month-end schema migration (risky)**. The desk shows what it read and 6 findings, 4 of them blocking.
2. Open **2. Rollout plan and rehearsal** and press **Rehearse the rollout**. The staged release is rolled back at 25% of banks, and the page compares its downtime with releasing to all banks at once.
3. Go back to **1. Change and gate**, press **Apply every default fix**, then rehearse again. Every stage passes.
4. On the rollout screen, set **Error budget used this month** to 22 and press **Set**. The page reports 1 blocking finding, and the first screen shows it: a change freeze with no default fix. Setting it to 5 clears it.
5. Open **3. Approval and change record**, press **Approve**, then **Release (simulated)**. The change record and the log now show the approval and the release.

## Screens

| Screen | What it does |
|---|---|
| Change and gate | Samples or your own request, most fields read from it, and the findings |
| Rollout plan and rehearsal | Rollout stages, the downtime budget, a simulated rollout and a notice for bank staff |
| Approval and change record | A named approver, the simulated release, the record and the log |
| Eval | Scores seven of the nine rules against labelled requests |

## How the AI is kept honest

- **Rules in code decide what blocks a release.** The model only words a short note on a finding, or a maintenance notice. The limit: the request is read by keyword patterns, and they can be wrong. "Rollback has never been tested" is read as tested, and "No wildcard permissions" raises the wildcard finding.
- **A model note with unfamiliar digits is replaced by a template.** Each run of digits in the reply must also appear in the facts sent to the model. The limit: it compares runs of digits, not whole figures, so a new figure built from known ones passes. Numbers written as words pass too.
- **Approval is refused while a blocking finding is open.** Release needs an approval first, and after it the fixes and the budget are locked. The limit: the approver is a name in a box that arrives filled in, with no sign-in. A default fix also changes what the record says, such as "rollback tested", without anyone doing the work.
- **The rehearsal is a simulation, not a test of real software.** Its faults come from what was read: a migration read as destructive, or one with a stated table size rehearsed on under 1% of the rows. The limit: the word "nullable" in a request clears the destructive reading, even when an index is also dropped. Row counts with commas or in billions are misread.

![The rehearsal rolling back at a quarter of banks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/bank-release-safety-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> I[Keyword reader]
  I --> R[Release rules]
  R --> P[Rollout plan and simulation]
  A --> S[(Sessions and hash-chained log in memory)]
  A -. notes and notice .-> M[Model gateway, optional]
  M --> G[Number check] --> B
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Uvicorn, Pydantic |
| Screen | One static HTML page |
| Model | Optional chat completions gateway, set by `LLM_GATEWAY_URL` |
| State | In memory, no database |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/bank-release-safety-desk
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m releasegate.evaluate
uvicorn releasegate.api:app --port 8031
```

Then open http://127.0.0.1:8031. The evaluation command rewrites `eval-report.md`. Without `LLM_GATEWAY_URL` the notes come from templates.

## Technical details

- **Downtime budget:** a 99.95% uptime target over 30 days allows 21.6 minutes. When that is used up, the change freeze blocks.
- **Privacy:** with a gateway set, facts drawn from your request and the visitor's address go to it. There is no sign-in.
- **Model limits:** 30 notes or notices for each checked change.
- **Log:** each entry stores the hash of the one before. The app has no screen or call that verifies the chain.
- **Data:** state is in memory, at most 200 sessions are kept, and a restart clears them.
- **Evaluation:** 8 labelled requests, written alongside the rules. It can catch a regression in the rules it scores, and gives no field-by-field score for reading free text. The model is not part of it.
- **Tests:** pytest covers the reader, the rules, the rollout, the API, the number check and the evaluation gate.
- **Not included:** real deployments, real monitoring and user accounts.
