# Guardrails for AI-written payment changes

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://ledger-ai-change-guardrail.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

When coding agents write many of the changes to a payments backend, one bad retry can pay
someone twice. When a set holds a risky change, this app sorts the changes into a fast lane,
a platform review or a block, and shows the rules that fired.

**Live demo: [ledger-ai-change-guardrail.demo.tanglement.ai](https://ledger-ai-change-guardrail.demo.tanglement.ai)**

All changes and facts are invented. Approving a result changes nothing outside the app.

![A day of five changes with the rules that fired and what to do with each](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ledger-ai-change-guardrail/docs/main.webp)

## Try it

1. **Five AI-assisted changes in one day** is already chosen. Press **Run it**. You see 2 blocked, 2 for review and 1 in the fast lane.
2. Press **Apply the routing to the pull requests (simulated)**. A row appears under **Audit**.
3. Choose **A migration that cannot be undone** and press **Run it**. It is blocked because it has no rollback script.
4. Under **Bad proposals**, press **Fast-lanes the payout retry**. It is rejected, with the reason.
5. Choose **Docs and small tests only** and press **Run it**. No change is proposed.

## What it does

| Part | What it does |
|---|---|
| Cases | Sets of changes described by stated facts, such as size, tests and rollback |
| Bad proposals | Hand-made wrong answers that the check should reject |
| Run it | Shows lanes, rules and checks for the proposed changes |
| Ask the model first | Where changes are proposed, a model can propose lanes and code checks them |
| Audit | A log of approvals and rejections |
| Eval | Every case and bad proposal, scored offline |

## How the AI is kept honest

- **Code works out the lane from stated facts.** The rules are in `src/gate/domain.py`. The facts are typed into the demo, so nothing reads a real repository or diff.
- **A model proposal must match the code's lane and rules.** Some extra fields the model adds are not checked, and still appear in the proposal marked verified.
- **Next steps name the rules that fired.** A change that fired none says so. The audit table shows the time, case, decision and step count, not the rules.
- **A plain-text reply is set aside.** The code's answer is shown with the reason. Some odd reply shapes fail the whole request instead.

![A wrong proposal rejected with the reason](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ledger-ai-change-guardrail/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> E[engine.py: run and verify]
  E --> D[domain.py: cases and rules]
  E -->|optional| G[Model gateway]
  A --> M[Audit list in memory]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Uvicorn |
| Page | One HTML file with its own browser script |
| AI | An optional model gateway with a chat completions endpoint |
| Data | Cases written in code; runs and audit held in memory |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. No database and no key.

```bash
cd projects/ledger-ai-change-guardrail
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
PYTHONPATH=src python -m gate.evaluate
PYTHONPATH=src uvicorn gate.api:app --port 8080
```

Open http://localhost:8080. Set `LLM_GATEWAY_URL` to use **Ask the model first** with a model.

## Technical details

- **Rules:** block a money path with no idempotency test, code with no test change, or a migration with no rollback. Review a migration, a money path or more than 400 lines. Otherwise fast lane.
- **The model call:** the app posts to `/v1/chat/completions` with no key and no model name. A gateway answer from its `offline` tier counts as no answer.
- **Privacy:** with a gateway set, asking the model about proposed changes sends it the case facts and a visitor address from the request.
- **Eval:** the cases are written for this project. It shows that the rules behave as written, not how accurate they would be on real changes.
- **Shared state:** visitors share one audit list, and there is no login. A restart clears it. After 200 runs, run ids repeat and the audit can name the wrong case.
- **Limits:** idempotency means a repeat request pays once. The app takes the test fact as given and runs no test.
