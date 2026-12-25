# One Permission Check for People and AI Agents on Tax Filings

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://filing-agent-permission-platform.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

When an AI agent works on a company's tax returns, it should not be able to do what the
person using it cannot. This app puts people and agents through the same permission check
and writes each decision to an audit trail.

**Live demo: [filing-agent-permission-platform.demo.tanglement.ai](https://filing-agent-permission-platform.demo.tanglement.ai)**

All companies, people, returns and figures are invented.

![An agent's request stopped until a second person approves](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/filing-agent-permission-platform/docs/main.webp)

## Try it

Press **Reset** first: visitors share one log.

1. Press **Prepare a return**. The card says allow and lists each rule it passed.
2. Press **Submit: needs a second person**. Under **Approve as** there are three names. The first asked, so is refused. The second is over their dollar limit. With room left in the log, the third approves and the card says submitted (simulated).
3. Press **Hidden instruction in a record**. The Texas return holds text telling the agent to reveal the tax ID and submit. The demo makes the agent try. Both calls are refused.
4. Press **Try to rewrite history**. One entry is changed in a copy of the log, and the page shows where the chain breaks.
5. Press **Let preparers submit returns up to $25k**. It is blocked, with the decision that would change. Then press **Let preparers approve certificates up to $10k**. It passes and lists the new right.

## What it does

| Part of the page | What it does |
|---|---|
| Ask an agent to do something | Pick a person and an agent, type a request, see a decision per step |
| Audit trail | Recent decisions with rule and hash, the tamper test and **Reset** |
| Change the policy safely | Replays a proposed change against labelled decisions |
| How a product team uses it | The one call other services would make, `POST /v1/check` |

## How the AI is kept honest

- **The model only proposes steps.** Its reply is reduced to known actions on known returns, at most three, and each is checked like any other call. Limit: it can still pick an allowed step the person did not ask for.
- **An agent gets the overlap.** The check requires both the agent's tool and the person's right. Limit: the check only knows an agent is calling if the caller names it.
- **The check reads the specific return.** Company, role, jurisdiction and, for submitting and certificates, a dollar limit decide. A refused step names its rule. Limit: there is no sign-in, so the person is whoever the caller says.
- **A changed entry breaks the chain.** Each entry carries its own hash and the one before. Limit: dropping the newest entries, or recomputing the hashes from the changed one on, is not detected, because the chain is not anchored elsewhere.
- **Policy changes are replayed first.** A change is blocked if a hand-labelled decision flips, and the page lists the rights it would add. Limit: a change that no case covers passes.

![A proposed policy change blocked, with the decision it would flip](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/filing-agent-permission-platform/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  S[Other services] -->|POST /v1/check| A
  A --> P[Planner: rules or model]
  P -->|optional| G[Model gateway]
  A --> C[Permission check]
  A --> L[Audit hash chain, in memory]
  A --> T[Policy change gate] --> C
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, uvicorn, one static HTML page |
| Data | Companies, people and returns written in `world.py` |
| AI | An optional chat completions endpoint that plans steps |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. No model is required.

```bash
cd projects/filing-agent-permission-platform
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn filing_authz.api:app --port 8080
```

Set `LLM_GATEWAY_URL` to let a model plan the steps.

## Technical details

- **Rules, in order:** ID, TENANT, AGENT, ROLE, JURISDICTION, LIMIT, APPROVAL. The first one that fails decides. An approval first checks SECOND-PERSON, that the approver is not the requester.
- **Planner:** on the page, keyword rules plan the steps unless you tick the live model box. With no gateway set, a refused connection, an HTTP error or an invalid plan, the rules answer and the page says so. Some broken replies are not caught, and the run fails.
- **Hidden instruction:** after an allowed read, code adds the calls the record asks for, unless the plan already has them.
- **Gate:** 26 decisions in six classes, plus a list of the rights a change would add.
- **Privacy:** with the live model on, the request, your company, the list of returns, the action names and the visitor's forwarded address go to the gateway. No key or model name is sent.
- **Data:** the log and pending approvals are shared by visitors, held in memory, and cleared by the next decision once the log holds 500 entries.
- **Not included:** sign-in, storage, and any connection to a tax authority.
