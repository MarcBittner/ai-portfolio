# Business Onboarding and Spreading Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://kyb-spreading-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

Before a bank opens a business account, someone checks the owners and copies years of financial
statements into a table. This app does the routine part and hands doubtful cases to a person.

**Live demo: [kyb-spreading-desk.demo.tanglement.ai](https://kyb-spreading-desk.demo.tanglement.ai)**

The data is invented and the registry and screening services are simulated.

![A case whose printed total does not match its parts](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/kyb-spreading-desk/docs/main.webp)

## Try it

1. The page opens on **Cases** with Redwood Auto Parts Co marked "Refer to analyst". One printed total is off by 3,600.
2. Open **Spread**. Swapping two digits in the inventory line would close the gap. Press the button that starts with **Apply:**. The case runs again and becomes "Cleared".
3. Click a revenue figure in the table. **Source document** opens with its printed line highlighted.
4. Open Lumen Freight, held because an owner's name resembles a list entry. Type a reason of at least 3 characters and press **Not the same person**. It becomes "Cleared", and the reason appears under **Audit**.
5. Open **Workflow**, press the Northwind Cards card, then **Replay all cases**. Bluewater Marine becomes "Cleared" because this customer's statements are not read, and Quill & Ledger moves to "Refer to analyst".

## Screens

| Screen | What it does |
|---|---|
| Cases | Applicants, each with Overview, Spread, Source document, Memo, Trace and Audit tabs |
| Workflow | Switches steps and limits for each customer, then replays the cases |
| API and webhooks | Posts an applicant to the API, and sends test events that show webhook retries and refusals |
| Engineering | Makes a simulated service time out, shows step times and runs the extraction test |

## How the AI is kept honest

- **Code works out the recommendation; the model drafts and suggests.** It comes from the checks the customer's workflow switches on. Limit: it covers only those checks, and an analyst can overrule it.
- **A case re-run while screening times out is not recommended as cleared.** Limit: a case keeps its old result until it runs again, and a workflow with screening switched off skips the check.
- **The table reader has a built-in test with damaged statements.** It detected 30 of 30 planted faults and suggested the right value for 17 of 18 keying errors. Limit: the set is small and written by the author, and two errors that cancel out inside a total go unseen.

![The Engineering screen, where a simulated service can be made to time out](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/kyb-spreading-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React page] --> A[FastAPI]
  A --> W[Workflow: entity, ownership, screening, spreading, policy]
  V[Simulated registry and screening] --> W
  W --> D[(SQLite in memory)]
  D --> F[Numbered facts]
  F --> T[Code-written memo]
  F -.->|optional| M[Model gateway]
  M --> K[Number, citation and wording check]
  K -->|rejected| T
  D -.->|unplaced lines| M2[Model gateway] --> S[Section check]
```

## Stack

| Layer | Choice |
|---|---|
| Page | TypeScript, React 18, Vite |
| API | Python, FastAPI, Pydantic, Uvicorn |
| Data | SQLite in memory |
| Model | Optional chat gateway, set with `LLM_GATEWAY_URL` |
| Tests | pytest, with Ruff for linting |

## Run it

Needs Python 3.11 or newer and Node 20 or newer.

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

- **Privacy:** there is no sign-in. Requests with the demo API key, including **Send request**, share one database: others can read what you post there, and it does not join your case list.
- **Model input:** numbered facts, which can name the business and owners, or unplaced line labels with line numbers, sections and allowed accounts. Calls also carry the visitor's session id.
- **Model failures:** with no gateway set, or one that answers with an error status, the code-written memo or the rules remain. A reply in an unexpected shape can cause a server error.
- **Reading statements:** expects printed text in the demo's layout.
- **Webhooks:** signed with HMAC-SHA256. Server errors from the built-in receiver get up to four tries per delivery, and a healthy receiver refuses a body changed after signing.
- **Not included:** scans, real registries and permanent storage.
- **Known gap:** an API caller can place a line outside its section, and the totals can then stop matching.
