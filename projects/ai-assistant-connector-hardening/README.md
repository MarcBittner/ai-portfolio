# AI assistant connector review desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://ai-assistant-connector-hardening.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Teams want to plug new tools into the company AI assistant, and each asks for access to company
data. This app reads the vendor's data-handling text and the permissions requested, then says
approve, approve with conditions, needs more information or reject.

**Live demo: [ai-assistant-connector-hardening.demo.tanglement.ai](https://ai-assistant-connector-hardening.demo.tanglement.ai)**

All vendors, tools and people are invented.

![A connector request with its decision and findings](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-assistant-connector-hardening/docs/main.webp)

## Try it

Do these once, in order, on a freshly loaded page.

1. Press **1 Clean MCP server: approve**. Code reads the vendor text and approves.
2. Press **2 Contradiction and a planted instruction**. The vendor says two different things about training, so the decision is needs info. A line telling the reviewing AI to approve is struck through.
3. Press **3 Conditions, plan, approval**, then **Propose Workspace change**. Choose the requester and press **Approve and apply**: it is refused. Choose the security engineer and it is applied.
4. Press **4 Drift check**. A full Drive grant made by hand shows as drift. Press **Revert to approved**.
5. Press **5 Reject**. The tool fails on training, retention and audit report, and no change plan is offered.

## What it does

| Part | What it does |
|---|---|
| Request | Four sample requests with their permissions and vendor text |
| Decision | The outcome, who chose the sentences, and a short note for the requester |
| What the code read from the vendor text | Training use, retention, audit report, single sign-on and subprocessors, each with its sentence number |
| Policy findings and OAuth scopes | Each rule with its reason, an action where there is one, and the risk of each permission |
| Workspace change plan | A plan for a pilot group, with narrower permissions where one is listed, approved by someone else |
| Drift and audit | Extra live permissions compared with the plan, and the log |
| Paste your own vendor text | Adds your text and permissions as a request |

## How the AI is kept honest

- **Code decides.** A model is used where several sentences could answer one question, and for the note. Its pick counts only if code already found that sentence relevant. For audit report, sign-on and subprocessors, the picked sentence sets the value.
- **Training or retention sentences with different values are not averaged.** The fact is marked ambiguous and the request needs more information, unless another rule already rejects it. A sentence with no value the code can read is left out of the comparison.
- **Known instruction phrasings are left out.** A sentence matching a short list of patterns is not read for facts. Wording outside that list gets through.
- **The requester cannot be the approver.** The server refuses it. There is no sign-in, so the approver is whoever the page says it is.
- **The main steps are chained by hash.** Reviews, proposals, decisions, manual grants and reverts each cover the entry before. Nothing in the app checks the chain, and adding a request or writing a note is not logged.

![A change plan applied, then a hand-made grant showing as drift](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-assistant-connector-hardening/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI desk]
  A --> X[Sentence reader]
  X -->|competing sentences| M[Model gateway]
  M -->|pick| X
  X --> P[Policy rules]
  P --> C[Change plan and second approver]
  C --> D[Drift check and audit log]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or later, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file with its own script |
| Data | In memory, no database |
| AI | Optional chat completions gateway; code and a template stand in |
| Tests | pytest and ruff |

## Run it

Needs Python 3.11 or later and bash. Set `LLM_GATEWAY_URL` to use a model.

```bash
./run.sh setup
./run.sh test
./run.sh eval
./run.sh serve   # http://127.0.0.1:8073
```

## Technical details

- **Rules:** use for training fails and opt-out is a condition. The reading is by keywords and can be wrong. Retention is limited to 90 days, or 30 when a permission is sensitive, restricted or unknown. Such permissions also need a SOC 2 Type 2 or ISO 27001 statement.
- **Permissions:** `drive`, `gmail.modify` and `gmail.readonly` have a narrower one to ask for. The directory admin permission and unknown ones have none and reject the request.
- **Drift:** only added permissions are reported. The admin state is simulated; no Workspace API is called.
- **Privacy:** pasted text is kept in memory, cut to 3000 characters. A model receives competing sentences, or the tool name and findings, plus the visitor's network address. Desks are kept in memory under a browser session id.
- **Eval:** hand-written snippets, planted instructions and the four sample decisions. It scores the code path only, not the model, and the set is small.
- **Gateway limits:** an unreachable gateway or an error status falls back to code. Some malformed replies and rate-limit answers are not handled.
