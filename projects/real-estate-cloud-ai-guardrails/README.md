# Cloud and AI guardrails for tenant data

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://real-estate-cloud-ai-guardrails.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A property company holds resident records in the cloud and runs an AI assistant on them. This app
checks that setup against written security rules, drafts the fix for each problem and refuses the
fixes that would disrupt too much.

**Live demo: [real-estate-cloud-ai-guardrails.demo.tanglement.ai](https://real-estate-cloud-ai-guardrails.demo.tanglement.ai)**

The estate, its names and its numbers are invented. No cloud account is touched.

![The findings dashboard and drift report](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/real-estate-cloud-ai-guardrails/docs/main.webp)

## Try it

1. Press **Analyze**. You see 7 findings (3 critical, 3 high, 1 medium), coverage by family and a drift report.
2. Press **Open** on the SSH finding, on the resource with bastion_ssh_temp in its name. Three options appear, one marked blocked. Press **Approve** on the blocked one and the server refuses it.
3. Type a name in the approver box and press **Approve** on the recommended option. The change is applied in the simulation, 6 findings are left and an audit entry is added.
4. Open the tab **2. Bring up an environment** and press the three scenarios. One passes, one is stopped by the policy tests, one is rolled back after the first part.
5. Open **3. Policy tests** and **Eval** for the fixture results and the scores.

## What it does

| Tab | What it does |
|---|---|
| Review the estate | Findings with owner and days to fix, drift from the declared state, fix options with diffs and a draft pull request |
| Bring up an environment | Staged rollout of a new environment, with rollback |
| Policy tests | Cases that must trip a rule and decoys that must not |
| Eval | Seeded problems scored against a stored answer key |

## How the AI is kept honest

- **Code finds and ranks.** Rules in code raise the findings, build the options and recommend one. The model only rewords a short note when asked. Limit: the rules cover only what they were written for.
- **A note is checked for new digits.** A reply with a run of digits that the facts do not hold is replaced by the facts as written. Limit: it looks at digits, length and a few past-tense words, so a note can still be wrong.
- **A wide change is refused.** The gate blocks an option that disrupts more than 50 properties, touches more than 1 service or cannot be reversed. Limit: it does not require that the option clears the finding.
- **A person decides.** An approval needs a name of two or more characters. Limit: the name is typed text with no sign-in.

![Fix options for one finding, one of them blocked](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/real-estate-cloud-ai-guardrails/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  S[Declared and deployed state] --> R[Policy rules]
  R --> F[Findings]
  S --> D[Drift report]
  D --> W
  F --> O[Fix options and gate]
  O --> A[Approval and audit, in memory]
  P[Web page] --> W[FastAPI]
  W --> R
  W -->|on request| M[Model gateway]
  M --> C[Number check]
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11 or newer |
| Web | FastAPI and Uvicorn |
| Policy | Plain Python functions over a resource list |
| Diffs | Resource text and diffs built in code |
| Model | Optional chat completions gateway in `LLM_GATEWAY_URL` |
| Tests | pytest and an offline evaluation |

## Run it

You need Python 3.11 or newer. From this folder:

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m secbase.evaluate
uvicorn secbase.api:app --port 8080
```

Then open http://127.0.0.1:8080.

## Technical details

**Data.** The declared and deployed estates are generated in `src/secbase/site.py`, with some hand edits and some module defects planted.

**Pipeline.** The stages are validate, policy tests, plan, canary apply, verify and apply the rest, with a rollback if verify fails. All of it is simulated.

**State.** Approvals are kept in server memory under a session id that the page holds. Old sessions are dropped, and a restart clears them.

**Evaluation.** The answer key was written next to the rules, so the scores show the checks still agree with themselves, not accuracy on real systems.

**Not included.** A cloud connection, a real Terraform plan, sign-in and saved history.
