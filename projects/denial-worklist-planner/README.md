# Denial worklist planner

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://denial-worklist-planner-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://sqlite.org/)

A medical biller has hundreds of denied claims and six hours. Sorting by dollar amount leads to
claims a payer will never pay, while small ones run out of appeal window unseen. This app orders
the day, works a whole reason code in one press, and refuses the corrections a person must make.

**Live demo: [denial-worklist-planner-demo.tanglement.dev](https://denial-worklist-planner-demo.tanglement.dev)**

Every claim, patient, payer and provider is invented.

![The plan for six biller hours, the buckets and the open claims](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/denial-worklist-planner/docs/screenshot.png)

## Try it

1. Press **Reset sample data**. The plan for six hours appears, then the buckets and the open
   claims, closing windows first.
2. Set **Biller hours today** to `1`. The advice names the claims whose window closes within five
   days and no longer fit. Set it back to `6`.
3. In **Work in bulk**, press **Work this batch** on the `Northstar Health Plan` row for
   `CO-16` with `N290`. Some go out; the rest are listed by name with the edit that held them.
4. Press the held claim marked `COVERAGE_IDENTITY`, then **Read the payer's remark**. Under
   **Correct it**, press **Use this coverage** on the patient's own row, then **Resubmit this claim**.
5. In **Check a claim of your own**, press **Check this claim**. It is scrubbed, priced and placed
   in today's order. Edit the JSON and press again.

## Screens

| Part | What it does |
|---|---|
| Capacity today | Hours and biller cost per hour, the plan they buy, that plan as a CSV |
| Buckets | Window closing, workable, not worth the time, not workable, past the window |
| Open claims | Each denial with its reason code, window, correction, minutes and value |
| One claim | Edits, the payer's sentence, the corrections it will take, the audit |
| Work in bulk | One payer and one reason code, with the claims it held back |
| Check a claim of your own | A pasted claim scrubbed and priced by the same rules |

## How the AI is kept honest

- **A model answer is thrown away unless the claim has that edit open.** The model reads the
  payer's free-text remark and names one fix class and field. The check in `ai.py` keeps it only
  if an error-level edit carries that fix class and sits on that field; otherwise the reason code
  table decides and the screen says why. The limit: it proves the fix class matches an open edit,
  not that the model read the sentence right.
- **With no gateway, or one that does not answer, the table answers.** `/api/claims/{id}/triage`
  returns 200 either way and the panel names the source. The limit: the table holds one fix class
  per reason code, so for a generic `CO-16` it is often wrong.
- **Bulk work applies only a correction the practice already holds.** The NPI comes from the
  provider directory, the unit cap from the fee schedule. Coverage, authorisation, modifier and
  diagnosis fixes are `bulk: false` in `fixes.py` and refused with 422. The limit: with no
  sign-in, any visitor may make a biller's decisions.
- **Nothing is resubmitted while an error-level edit stands.** `_resubmit` re-runs every edit and
  the appeal window at the moment of submission, so a stale screen cannot push a bad claim out.
  The limit: the demo marks the claim resubmitted; no clearinghouse is called.

![The payer's remark, the practice's appeal counts, and the dropped model answer](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/denial-worklist-planner/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React page] --> A[FastAPI]
  A --> S[scrub.py: claim edits]
  A --> C[score.py: bucket, value, plan]
  A --> D[(SQLite under TMPDIR)]
  A --> T[ai.py: triage and check]
  T -. optional .-> M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Page | React 18, TypeScript, Vite |
| API | Python 3.11, FastAPI, Uvicorn, Pydantic |
| Data | SQLite in the container, rebuilt from a fixed seed |
| AI | Optional OpenAI-shaped gateway, `LLM_GATEWAY_URL` |
| Tests | pytest, Vitest, ruff |
| Container | Docker |

## Run it

Needs Python 3.11 and Node 22.

```bash
cd projects/denial-worklist-planner
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
cd web
npm ci
npm test
npm run build
cd ..
python -m denialplanner
```

Then open http://localhost:8080. The API reference is at `/docs`.

## Technical details

- **Data:** claims across five payers from a fixed seed, dated relative to the build day. The
  database is a file under `TMPDIR`. A restart keeps it; a new container builds it again.
  Visitors share it, and **Reset sample data** rebuilds it.
- **Value:** expected recovery is the allowed amount times the practice's overturn rate for that
  reason code, less the minutes at the biller rate. Both counts behind the rate sit on the claim.
- **Known gap:** minutes and overturn rate come from the reason code, not the edit the scrubber
  found, so a claim whose code and edits disagree is priced by its code.
- **Privacy:** a gateway receives the reason code and the remark text, with the forwarding
  header's first address as a visitor id. Pasted claims are never written.
- **Bulk safety:** `POST /api/batches/work` needs an `Idempotency-Key`; a repeat returns the first
  answer with `replayed: true`.
- **Not included:** sign-in, claim or remittance files, a clearinghouse, appeal letters,
  per-payer rates, a second practice.
