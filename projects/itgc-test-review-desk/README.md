# ITGC test review desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://itgc-test-review-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A manager signs off tests of IT general controls (ITGC): who has access, and who may change systems.
If a test marked "effective" does not hold up, the external auditor finds out late, when a fix can no longer be proven.
This desk does each test again from its evidence. For a failed control it gives the last day a fix can go live.

**Live demo: [itgc-test-review-desk-demo.tanglement.dev](https://itgc-test-review-desk-demo.tanglement.dev)**

The client, team, tests and evidence are invented.

![Six control tests marked effective, one of which holds up](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/itgc-test-review-desk/docs/screenshot.png)

## Try it

1. Press **Reset sample data**. The team marked 6 tests effective and 1 holds up. **CM-02** is open: 20 tested releases passed, but 7 releases in the deployment log are missing from the sampled list. **Sign as effective** is locked.
2. Press **Return to preparer**, then **Load corrected files**. The 7 releases are now tested, 3 of them fail, and the verdict becomes *Not effective, and the paper says so*.
3. Set **Fix goes live on** to 1 December 2026. The fix now comes too late: about 15 releases would follow, and a retest needs 20. The last day is 22 November.
4. Press **Sign as not effective**. The **Status note** below counts it.
5. Open **AC-03**. Two failures were explained away in the notes. Its fix must be live by 19 October, 14 days after the review date.

## What it does

| Part | What it does |
|---|---|
| Waiting for your sign-off | What the team says and what the evidence says, for each test |
| Must be settled before sign-off | Each gap, the items behind it, and what the preparer must do |
| Fix goes live on | Whether a fix leaves enough time to retest before year end |
| Every tested item, done again | The team's result beside the result from the evidence |
| Files | The four files behind a test. Edit, paste or upload, then test again |
| Test your own files | Three example rows to replace with your own test, for four types of control |
| Status note | What failed, by when to fix it, and what still needs a roll-forward |
| Sampling policy | Sample sizes, tolerated failures and confidence, editable |

## Why it is built this way

- **The list is checked before the sample.** The sampled list is compared with a second source, such as the deployment log. Limit: a gap in both files stays hidden.
- **A note does not turn a failure into a pass.** A manager may accept a judgement point with a reason, but not an item the evidence fails, missing evidence or a conclusion that does not follow. Limit: only the length of a reason is checked.
- **It says when to stop.** After a clear failure, open testing gaps move to a "no longer worth the hours" list. One stray failure in a busy control is different: AC-01 may still hold with 34 tests in total and no second failure. Limit: not for access used after a person left, or controls that run weekly or less.
- **The deadline comes from the control's own pace.** 74 leavers in nine months means 20 more take 74 days. Limit: it assumes the same pace until year end.
- **A signature covers exact files.** Change the evidence or the sampling policy afterwards and the sign-off lapses. Limit: it is not a digital signature.

![A failed control and the last day its fix can go live](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/itgc-test-review-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  F[FastAPI] -->|built files only| B[React page]
  C[Pasted or uploaded CSV] --> P[CSV reader]
  P --> R[Review rules]
  S[Sampling policy] --> R
  R --> W[Fix deadline]
  R --> D[Desk: return, accept, sign]
  W --> D
  D --> B
  D -->|sample tests only| L[(Browser storage)]
```

## Stack

| Layer | Choice |
|---|---|
| App | TypeScript, React 18, built with Vite |
| Server | Python 3.11 and FastAPI, serves the built files and `/health` |
| Tests | Vitest for the rules, pytest for the server |

## Run it

Needs Node 22 and Python 3.11.

```bash
cd web && npm ci && npm test && npm run build && cd ..
pip install -e ".[dev]" && pytest -q
python -m uvicorn reviewdesk.main:app --port 8080
```

## Technical details

- **Privacy:** files are read in the browser tab. The server has no route for them, and its content security policy blocks fetch requests and form posts. Your own tests are gone once the tab reloads or closes; edits to the sample tests stay in the browser's storage.
- **Visitors:** each browser has its own desk. A server restart loses nothing.
- **Sampling:** the default sizes are common starting values, not a standard. After one failure, the larger sample uses the hypergeometric distribution, at 10% tolerated failures and 90% confidence.
- **Input:** dates must be YYYY-MM-DD, and a file may hold 2 MB. A bad line means no verdict, and the message names it.
- **Limits:** working days ignore public holidays. The deadline assumes a report as of year end, not over a period. Roll-forward is named, not tested. Deficiencies are not graded.
- **Not included:** sign-in, shared desks, links to compliance platforms, a language model.
