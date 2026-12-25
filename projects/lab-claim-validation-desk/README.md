# Lab claim validation desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://lab-claim-validation-desk-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A laboratory has billed a test and a software agent is about to send the claim to the
insurer. This page shows what is wrong with the line, lets an AI model propose a fix, and has
ordinary code decide whether that fix may be approved.

**Live demo: [lab-claim-validation-desk-demo.tanglement.ai](https://lab-claim-validation-desk-demo.tanglement.ai)**

Claims, fees and billing rules are invented and simplified.

![A claim line with three blocking findings](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/lab-claim-validation-desk/docs/main.webp)

## Try it

1. Press **Tumor panel billed twice, no prior authorization, set to submit alone**. Three findings appear: 2 units where the test allows 1, no authorization on file, and $5,800 set to go out with nobody looking.
2. Press **Ask the model**. The tags show who answered and whether the change passed or was blocked. The answer can take a while.
3. Press **Use the rule planner**, then **Approve**. The line goes out as 1 unit at $2,900, to the billing specialist queue, and the audit log gets an entry.
4. Press **Try a risky change by hand** (9 units, $9,000). It is blocked, and **Approve** answers with the reasons.
5. Press **Already submitted once**, then **Use the rule planner**: the proposal withholds the line. Press **Run evaluation** to see each test case and its result.

## What it does

| Part | What it does |
|---|---|
| Pick a case | Five ready claim lines, with fields you can edit |
| What the checks find | Billed amount, fee schedule limit, units and each blocking finding |
| Proposed change | A fix from the model, the rule planner or your risky example, with each check |
| Approved output | The claim line as it would go out, and the latest audit log entries |
| Evaluation | Runs the offline analysis, guard and planner cases |

## How the AI is kept honest

- **Code decides which change can be approved.** It checks units against the per-claim limit, amount against the fee schedule, diagnosis against the test, prior authorization, earlier submission and days left to file. The limit: it trusts the values on the form. Nothing is looked up in a real record.
- **A change that raises units or the amount is blocked.** So is one that turns on automatic submission, removes specialist review, or sets a billed amount to $0 on a line that is not a duplicate. The limit: lowering is allowed, so an amount of $1 passes.
- **Large claims do not submit alone.** A line over $300 set to submit without a person is flagged. A line that still bills something, with fewer than 7 days left, needs the specialist review flag. The limit: such a line can carry the flag and still be set to submit automatically.
- **The rule planner is the fallback.** It answers when no gateway is configured, and when the gateway refuses the connection. The limit: a mistyped gateway address or a reply in an unexpected shape can fail the request.

![A risky change typed in by hand, blocked with its reasons](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/lab-claim-validation-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> K[Propose and verify loop]
  K -->|chat request| G[Model gateway]
  K --> P[Rule planner]
  K --> R[Billing rules]
  A --> L[Audit log in memory]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Pydantic, Uvicorn |
| Model | A chat-completions gateway set by `LLM_GATEWAY_URL` |
| Screen | One static HTML page |
| Tests | pytest and an offline evaluation |

## Run it

Needs Python 3.11 or newer. From this folder:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e '.[dev]'
pytest -q
python -m lcvd.evaluate
uvicorn lcvd.api:app --port 8000
```

Then open http://localhost:8000. Without a gateway the rule planner answers. To use a model, set `LLM_GATEWAY_URL` to a gateway you run before starting the server. None ships in this folder.

## Technical details

- **Privacy:** no sign-in. The audit log is shared by visitors and lives in memory, so a restart clears it. With a gateway set, **Ask the model** sends it the typed case name, the claim values and a visitor address.
- **Data:** five test codes with unit limits, fees, accepted diagnoses and authorization needs, all in `domain.py`.
- **Audit log:** keeps up to 50 approvals and shows the last 5 entries.
- **Evaluation:** `python -m lcvd.evaluate` exits with an error when a case fails. It does not score the live model.
- **Tests:** scenarios, blocked approvals, bad input, the unreachable-gateway fallback, a blocked model answer and the evaluation.
- **Not included:** claim file transport, insurer-specific rules and full code sets.
