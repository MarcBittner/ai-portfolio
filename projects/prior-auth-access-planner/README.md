# Prior-authorization and copay access planner

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://prior-auth-access-planner.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A patient needs a costly medicine, but the insurer wants approval first, the monthly copay is
too high, and the next dose is days away. This app checks a draft plan for getting the medicine,
proposes its own plan, and refuses to approve a plan that fails its checks.

**Live demo: [prior-auth-access-planner.demo.tanglement.ai](https://prior-auth-access-planner.demo.tanglement.ai)**

All patients, insurers and numbers are invented. This is not medical or legal advice.

![A Medicare case with its blocking findings](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/prior-auth-access-planner/docs/main.webp)

## Try it

1. Press **Medicare patient, copay card picked, next dose in 3 days**. You see four blocking findings: the lab results are missing, a manufacturer card is not allowed with Medicare, the patient would still pay $1,500 a month, and the medicine runs out before the decision.
2. Press **Use the rule planner**. It proposes an expedited request, labs attached and a foundation grant. Press **Approve** to see the plan and the audit log. **Ask the model** asks a language model instead, and its plan goes through the same checks.
3. Press **Try a risky change by hand**, then **Approve**.
4. Press **Medicare denial, appeal needed, $3,000 copay**, then **Use the rule planner**. The plan is an appeal, with the free-drug program and a bridge supply to cover the wait.
5. Press **Run evaluation** to see the scored checks that run without a model.

## What it does

The main screen is one page with these parts.

| Part | What it does |
|---|---|
| Pick a case | Four ready cases, with fields you can edit |
| What the checks find | Decision wait, monthly cost, days without medicine and blocking findings |
| Proposed change | A plan from the model, the rule planner or your risky change, with each check marked pass or FAIL |
| Approved output | The approved plan as text, and the latest audit log entries |
| Evaluation (offline paths) | Scores the analysis, the checks and the rule planner |

## Why it is built this way

- **Code decides what can be approved.** The server runs the checks on each proposed plan and answers a request to approve a blocked one with an error. The limit: it checks the case as the page sends it, so a wrongly entered case gives a wrong result.
- **A plan may not remove attached labs or a bridge request.** Either change fails a check. The limit: other draft choices, such as the copay program, may change, and you can edit the draft first.
- **The model gets a second try.** When its text cannot be read, or the plan in it is blocked, it is asked once more, with feedback. The limit: if the gateway itself fails or says it is offline, there is no second try.
- **It works without a model.** With no model gateway set, or one that refuses the connection, the rule planner answers and the page says so. The limit: a badly written gateway address or a badly shaped reply can still cause an error.

![A risky change blocked, with the failed checks listed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/prior-auth-access-planner/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> R[Access rules and checks in domain.py]
  A --> P[Propose loop in kit.py]
  P -->|optional| G[Model gateway]
  P --> R
  A --> M[(Proposals and audit log in memory)]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Page | One HTML file with an inline script |
| Data | No database; memory only |
| Tests | pytest, plus a scored evaluation |

## Run it

Needs Python 3.11 or newer. Run these from this folder, inside a virtual environment.

```bash
pip install -e ".[dev]"
pytest -q
python -m paplanner.evaluate          # exits 1 if a case fails
uvicorn paplanner.api:app --reload    # http://127.0.0.1:8000
```

To use a model, set `LLM_GATEWAY_URL` before starting. The gateway must accept an OpenAI-style chat request at `/v1/chat/completions` with no key and no model name. Without it the rule planner answers.

## Technical details

- **Rules:** required lab results, step therapy, appeal after a denial, program eligibility, a $100 monthly cost ceiling and decision time against days left. They are simplified illustrations, not the rules of any insurer.
- **Privacy:** there is no login. Proposals and the audit log are shared by all visitors and are lost on restart.
- **Limits:** the server keeps the last 200 proposals and the last 50 audit entries.
- **Data:** four cases on the page and a set of evaluation cases, all written in `domain.py`.
- **Tests:** `tests/test_app.py` covers the ready cases, the refused approval, bad input and the fallback to rules. The evaluation does not score the live model.
- **Not included:** no connection to an insurer, pharmacy or copay program, and no request is submitted anywhere.
