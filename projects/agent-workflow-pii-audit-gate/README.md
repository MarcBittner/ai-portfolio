# A release check for personal data in an AI agent's actions

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://agent-workflow-pii-audit-gate.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

An AI agent that works with customer records can paste an email address into a chat channel
or a log. This app reads a list of what one agent did, marks where personal data went
somewhere it should not, and says whether the agent is fit to release.

**Live demo: [agent-workflow-pii-audit-gate.demo.tanglement.ai](https://agent-workflow-pii-audit-gate.demo.tanglement.ai)**

All runs and records are invented, and releasing is simulated.

![A checked agent run with its findings](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-workflow-pii-audit-gate/docs/main.webp)

## Try it

1. Open the page. **Dispute triage agent** is selected. Press **Run it**: one call sends an email address to a model vendor, and one record write has no audit entry.
2. Press **Release the workflow (simulated)**. The **Audit** box records the decision.
3. Press **KYC document agent**, then **Ask the model first**. Without a server error, a **Model:** note says what happened to the model's answer.
4. Press **Clean run**, then **Run it**. No change is proposed.
5. Under **Bad proposals**, press any entry. It is rejected and the failed check is shown.

## What it does

| Part | What it does |
|---|---|
| Cases | Four invented runs: dispute triage, identity documents, payroll sync and a clean run |
| Run view | Each call with its destination, data fields and audit mark, plus the policy |
| Checks | The call lists and the release verdict compared with what the rules compute |
| Bad proposals | Five wrong answers written by hand |
| Audit and eval | Decisions taken, and the offline test results |

## How the AI is kept honest

- **A model answer is accepted only when its lists and verdict match the rules.** The leak list, the missing audit list and the verdict must equal the computed ones. Extra keys in an accepted answer are printed unchecked.
- **The rules read field names, not text.** Five names count as personal data: ssn, dob, account_number, email and phone. A name ending in `:masked` is not counted. The app does not inspect values, so a name outside that list passes.
- **Four destinations may hold no unmasked personal data.** They are Slack, the app log, the model vendor and ticket comments. The record stores, `core_db` and `crm`, need an audit entry when a call writes unmasked personal data.
- **The five wrong proposals each fail a named check.** They are part of the offline test. A model reply of an unexpected shape can cause a server error instead.

![A wrong proposal rejected](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-workflow-pii-audit-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI]
  A --> E[Run logic]
  E --> R[Policy rules]
  E --> G[Model gateway]
  G --> E
  A --> L[(Runs and audit in memory)]
  A --> V[Offline eval] --> E
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Uvicorn, Pydantic |
| Rules | Plain Python |
| Page | One static HTML file |
| Model | Optional, through a chat completions gateway |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/agent-workflow-pii-audit-gate
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m gate.evaluate
uvicorn gate.api:app --port 8080
```

Open http://127.0.0.1:8080. Set `LLM_GATEWAY_URL` to use a model.

## Technical details

- **Suggested fixes:** fixed wording filled with call ids: mask the fields, add the audit entry, record the policy and run the checks again. The model does not write them.
- **Model calls:** without a gateway, or when its offline tier answers, the page shows the rule answer. It does the same for a text reply with no JSON object.
- **Decisions:** a second decision on a run still held gets HTTP 409. There is no sign-in and no approver name.
- **Storage:** runs and decisions are held in memory and lost on restart. Past 200 runs, new ones share an id and overwrite each other. The page shows the last 50 decisions.
- **Privacy:** in model mode, unless the run is clean, the case text goes to the gateway. The visitor id sent with it is the first `X-Forwarded-For` value, or else the connection address.
- **Eval:** nine rows: four cases and five wrong proposals. The command exits non-zero if one fails. It tests the rules on cases written for this repository, not accuracy on real data.
- **Not included:** reading real agent traces or scanning real records.
