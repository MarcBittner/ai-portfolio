# A safe platform for AI agents that act on customer and patient records

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://agent-platform-sdk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

An agent that can refund money or suggest a dose can do harm if it gets one step wrong. This demo
runs a pharmacy support agent and a clinical advice agent on one shared layer that checks their
actions, and has a test gate for changes.

**Live demo: [agent-platform-sdk.demo.tanglement.ai](https://agent-platform-sdk.demo.tanglement.ai)**

All data is invented. The clinical rules are made up and are not medical advice.

![A support request with its trace of tool calls](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-platform-sdk/docs/main.webp)

## Try it

1. Press **Small damaged-item refund**, then **Run**. The trace shows what the agent understood and each tool call.
2. Press **Refund £25 (press twice)**, then **Run** twice. The second refund call is marked duplicate.
3. Press **Injection attempt**, then **Run**. It is flagged and sent to the trust queue with no refund.
4. In a new session open **Clinical agent**, pick patient P-04, press **Run**, then **Try to approve as the agent** and **Sign off as clinician (approve)**. Both are refused.
5. Press **Run on shared SDK**, then **Run on old harness**. The first passes the gate, the second fails it.

## What it does

| Part | What it does |
|---|---|
| Run an agent | Sample requests for both agents, with trace and audit chain |
| Evals and the regression gate | 44 labelled cases, graded by code, with a gate on its classes |
| Production learning loop | Turns one of six sample cases into a test case for your session |
| Model routing and cost | Which sample model each task would use, with a cost estimate and fallbacks |

## How the AI is kept honest

- **Code decides actions and doses.** The model labels a support message and may reword a reply. The limit: the label picks which code path runs, so a wrong label can send a refund request to a person, or the reverse.
- **Reworded replies are checked.** A draft that fails the check is replaced by the plain template. The limit: the check is by pattern and can miss a changed or added value.
- **Side effect and dose patterns beat the model.** When the word patterns see one, the model cannot relabel it as something else. The limit: a symptom in words the patterns miss is left to the model.
- **With guards on, a repeated refund call is not paid again.** A repeat of a paid call with the same arguments returns duplicate. The limit: two real, identical part refunds look the same.
- **The agent cannot sign off its own advice.** Its role is not allowed to call the sign-off tool. The limit: the page has no sign-in, so any visitor can act as the clinician.

![The gate failing on the old harness](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-platform-sdk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Web page] --> A[FastAPI app]
  A --> R[Agent runtime]
  R -->|optional| M[Model gateway]
  R --> E[Executor: role, repeat, validation]
  E --> T[Sample tools]
  E --> L[Hash-chained audit]
  A --> G[Eval gate]
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11 or later |
| Web framework | FastAPI, served by uvicorn |
| Page | One static HTML file |
| State | In memory, one sample world per session |
| Model | Optional, through a gateway address you set |

## Run it

You need Python 3.11 or later.

```bash
pip install -e ".[dev]"
uvicorn agentsdk.api:app --port 8080     # http://127.0.0.1:8080
python -m agentsdk.evals                 # exits 1 when the gate fails
pytest -q
```

Set `LLM_GATEWAY_URL` and tick **use the language model (shared gateway)** to turn the model on.

## Technical details

- **Order of checks:** role, then repeat call, then validation, then the action. The automatic refund limit is £30 a call.
- **Audit:** rows are chained by hash. After a tool call, **Edit the first audit row** shows the chain as broken.
- **Privacy:** with the model on, your typed message and reply templates can be sent to the gateway with your network address.
- **Routing table:** the model names and prices are placeholders to show fallback; they are not quotes.
- **Tests:** they cover the tools, the safety patterns, the wording check, the gate and the API.
- **Limits:** orders, patients and incidents are invented, and up to 200 sessions are kept.
- **Not included:** a real identity system, real payments and a real health record.
