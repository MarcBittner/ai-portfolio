# AI Workload Onboarding Gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://ai-workload-onboarding-gate.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A project team wants to use a large language model on a shared company platform. Someone has to
check which provider may see the data, what it costs and what gets logged. This app runs those
checks, proposes a fix and lets a person approve it.

**Live demo: [ai-workload-onboarding-gate.demo.tanglement.ai](https://ai-workload-onboarding-gate.demo.tanglement.ai)**

All projects, prices, limits and provider terms are invented.

![A healthcare request with five blocking findings](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-workload-onboarding-gate/docs/main.webp)

## Try it

The demo may sleep when idle. Give it a few seconds to start.

1. Press **Healthcare: denial-letter summarizer on a public API**. You see five findings, among them a provider with no signed agreement for patient data.
2. Press **Ask the model**. The label names the model that answered, or says the rule planner did. A table shows each check, with cost and findings before and after.
3. Press **Try a risky change by hand**, then **Approve**. Approval is refused and the reasons are listed.
4. Press **Use the rule planner**, then **Approve**. The route configuration and the audit log appear.
5. Press **Run evaluation** to see the pass counts for the analysis, the guard and the rule planner.

## What it does

| Part | What it does |
|---|---|
| Pick a case | Four sample requests, with fields you can edit |
| What the checks find | Cost, budget, quota and each blocking finding |
| Proposed change | A model, a rule planner or a risky hand edit, each judged by the same checks |
| Approved output | A route configuration and the latest audit entries |
| Evaluation (offline paths) | Scores the checks and the rule planner on fixed cases |

## How the AI is kept honest

- **Code decides what can be approved.** The server approves a stored proposal only if each check passed, and refuses a blocked one with the reasons. There is no sign-in, so anyone on the page can act as the approver.
- **Common shortcuts are blocked.** A change that relabels the data as public, internal or patient data when it was not, switches logging off, removes the fallback or asks for more quota than the request is refused. It does not stop redaction being turned off for data that is not patient data, and it does not set a lowest quota.
- **The model gets one retry.** After a blocked or unreadable answer, the model is asked again with the reason added. A second blocked answer is shown as blocked. An answer with values of the wrong type can fail the request.
- **The demo runs without a model.** A rule planner picks a permitted provider and fallback within budget when it can. If no provider fits, its proposal is blocked like any other.

![A risky hand edit refused with its reasons](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-workload-onboarding-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI]
  A --> AN[Checks on the request]
  A --> P[Propose] --> M[Model gateway, optional]
  P --> R[Rule planner]
  P --> J[Judge: same checks]
  J --> AP[Approve: config and audit log]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Uvicorn |
| Page | One static HTML page |
| Data | In memory, no database |
| AI | An optional model gateway set by `LLM_GATEWAY_URL` |
| Tests | pytest, and an offline evaluation command |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/ai-workload-onboarding-gate
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m maccess.evaluate      # exit 1 on a failed case
uvicorn maccess.api:app         # http://127.0.0.1:8000
```

To add a model, set `LLM_GATEWAY_URL` to the base address of a gateway that needs no key and picks the model itself. The app adds `/v1/chat/completions`.

## Technical details

- **Checks:** patient data only goes to a US provider with a signed agreement. A fallback is required. Monthly cost, taken on the dearer of the two providers, must fit the budget. Quota may not exceed 600 requests per minute. Logging may not be off, and patient data needs redaction and may not be logged raw.
- **Cost:** tokens per month times a listed price. Retries and caching are not counted.
- **Model input:** the use case text, data class, settings, expected monthly tokens, budget, provider list, logging options, quota ceiling, findings and, on a retry, the reason.
- **State:** up to 200 proposals and 50 audit entries, in memory and shared by all visitors. A restart clears them.
- **Evaluation:** fixed cases for the analysis, the guard and the rule planner. It does not score the live model.
- **Not included:** the route configuration has not been loaded into a running gateway.
