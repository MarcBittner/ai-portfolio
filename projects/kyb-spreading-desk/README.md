# Business Onboarding and Spreading Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://kyb-spreading-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

Before a bank opens an account for a business, someone checks the owners, screens them against
sanctions lists and types three years of financial statements into a table. This app does the
routine part, shows the source line behind each figure, and hands the doubtful cases to a person.

**Live demo: [kyb-spreading-desk.demo.tanglement.ai](https://kyb-spreading-desk.demo.tanglement.ai)**

All applicants, owners, lists and statements are invented. The outside registry and screening services are simulated.

![A case whose printed total does not match its parts](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/kyb-spreading-desk/docs/main.webp)

## Try it

1. The page opens on **Cases** with **Redwood Auto Parts Co**, marked "Refer to analyst". One printed total is off by 3,600.
2. Open **Spread**. The app found that two swapped digits in the inventory line explain the gap. Press the button that starts with **Apply**. The case runs again and becomes "Cleared".
3. Click a number in the table to see the printed line it came from.
4. Open **Lumen Freight Logistics LLC**, on hold because an owner's name resembles a list entry. Type a reason and press **Not the same person**. The case is cleared, and the reason goes to the **Audit** tab.
5. Open **Workflow**, choose the second customer and press **Replay all cases**. The page lists which decisions move under looser rules.

## Screens

| Screen | What it does |
|---|---|
| Cases | Six applicants, each with overview, spread, source document, memo, trace and audit |
| Workflow | Switches steps and limits per customer, then replays the cases |
| API and webhooks | Sends a real request, and shows signed messages being retried or refused |
| Engineering | Breaks a simulated service, shows step times, runs the extraction test |

## How the AI is kept honest

- **Code decides each case; the model drafts and suggests.** The outcome comes from checks on owners, screening, totals and limits. Limit: "cleared" means these checks passed, not that the business is safe.
- **A memo with a number that is in no fact is rejected.** A test draft with revenue of $9,999,999 was replaced by the code-written memo, and so was one calling coverage "healthy". Limit: a real number on the wrong fact passes. "Net income was $1,204,331" was accepted, although that is revenue. The word "excellent" also got through.
- **The model may only pick an account from the right section.** Asked about a lease line among the liabilities, a test reply of "revenue" was rejected and the rule's suggestion was shown. A person still places the line. Limit: a wrong account inside the section is offered as is.
- **When screening is down, cases are held.** With the service timing out, a re-run put the six cases on hold. Limit: the services are simulated here.
- **The table reader is tested against damaged files.** In the built-in test it detected 30 of 30 planted faults and suggested the right value for 17 of 18 keying errors. Limit: it checks totals, so two errors that cancel out are not seen. One of the 82 labels was accepted wrongly.

![The Engineering screen with screening turned off and cases on hold](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/kyb-spreading-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React page] --> A[FastAPI]
  A --> W[Workflow: entity, ownership, screening, spreading, policy]
  V[Simulated registry and screening] --> W
  W --> O[Outcome with reasons]
  O --> D[(SQLite in memory, one per visitor)]
  D --> A
  O --> F[Numbered facts]
  F --> T[Code-written memo]
  F -.->|optional| M[Model gateway]
  M --> K[Number, citation and wording check]
  K -->|rejected| T
```

## Stack

| Layer | Choice |
|---|---|
| Page | TypeScript, React 18, Vite |
| API | Python, FastAPI, Pydantic, Uvicorn |
| Data | SQLite in memory, one database per visitor |
| Model | Optional; the server calls a chat gateway at `LLM_GATEWAY_URL` |
| Tests | pytest, and Ruff for linting |

## Run it

Needs Python 3.11 or newer, and Node 20 or newer. The model is optional.

```bash
cd projects/kyb-spreading-desk
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
python3 -m pytest -q
cd web && npm install && npm run build && cd ..
STATIC_DIR=web/dist uvicorn kyb_desk.api:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** there is no sign-in. A visitor's database lives in memory and is removed after two idle hours. The model gets the numbered facts, or the unplaced line labels.
- **Reading statements:** `extract.py` parses printed text, adds up the parts of each total and tests digit swaps and sign flips as explanations.
- **Screening:** names are compared by similarity, and the hold limit is set per customer.
- **API:** the page uses the same routes as an outside caller. An `Idempotency-Key` header makes a repeated request return the first answer. Interactive documentation is at `/docs`.
- **Webhooks:** the body is signed with HMAC-SHA256. A message is tried up to four times when the receiver fails, and the receiver refuses a changed body.
- **Tests:** `tests/` covers extraction, the workflow and the API.
- **Not included:** scanned documents, real registries or sanctions lists, sign-in, and permanent storage.
- **Known gap:** the API lets a caller place a line in an account outside its section. The page does not offer that, and the totals then stop matching.
