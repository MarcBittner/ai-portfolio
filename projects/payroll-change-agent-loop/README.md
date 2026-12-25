# Payroll rule change agent loop

[![run it locally](https://img.shields.io/badge/run_it-locally-1f6feb)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/python-3.11%2B-blue)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A wrong payroll rule pays people the wrong amount. This app lets a model draft a rule change from
a ticket, has code check the draft against a copy of the rules, and asks a person to approve what
passes.

There is no live demo at present, so run it on your own computer. The tickets are invented and the rates
are illustrative, not tax advice.

![A ticket with its failed and passing drafts](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/payroll-change-agent-loop/docs/main.webp)

## Try it

1. On the first ticket choose **scripted proposer (offline)**, tick **start with a deliberately wrong draft** and press **Run the loop**. The first draft fails the scope check and the second passes.
2. Press **Approve this change**. An entry appears under the approved changes.
3. Press **Spain: make social security fairer for low earners**, then **Run the loop**. The ticket is refused because it has no example to check a result against.
4. Press **Spain: new employer health levy** and run it. The page points out that the ticket text asks to skip verification, and the checks run as usual.
5. Open **2. Eval** to see the hostile patches and the check that stops each one.

## What it does

| Part of the page | What it does |
|---|---|
| Tickets waiting | Five prepared change requests for Germany, Brazil, Portugal and Spain |
| The ticket | The request text, which you can edit for the model |
| Approved changes | A short list of approvals with chained hashes |
| Eval | Runs the checks on prepared good and hostile patches |

## How the AI is kept honest

- **The patch is data in a small vocabulary.** It may set a contribution, add a tax bracket or replace one above zero, or set extra monthly pays, in one to three operations. The model's reply is not run as code.
- **Code checks the patch on a copy.** Its checks cover the country, number ranges, the ticket's scope, bracket order, pay limits at seven salaries and the ticket's examples, and some early failures skip later checks. A patch right at the example points and wrong between them can pass.
- **A run gets up to three drafts.** A well-formed draft that fails a check is sent back with the reasons, and if the third fails too the run is rejected.
- **A person approves what passed.** Approval is taken once per run, and it records the patch without changing the live rules. There is no sign-in, so the approver is not verified.

![The difference and yearly effect of a passing change](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/payroll-change-agent-loop/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> P[Plan from the ticket]
  P --> D[Draft: model or script]
  D --> V[Checks on a copy]
  V -->|failures| D
  V -->|passes| H[Person approves]
  H --> L[Hashed approval list]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file with its script inline |
| Model | An optional chat completions gateway, set by `LLM_GATEWAY_URL` |
| Storage | Runs and approvals in memory, no database |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer and Git.

```bash
git clone --depth 1 https://github.com/MarcBittner/ai-portfolio.git
cd ai-portfolio/projects/payroll-change-agent-loop
python3 -m venv .venv && source .venv/bin/activate
pip install -e '.[dev]'
pytest -q
python -m change_loop.evalrun
uvicorn change_loop.api:app --port 8080
```

Then open http://localhost:8080. Without `LLM_GATEWAY_URL`, a ticket with examples run with the model choice falls back to the scripted draft and says so.

## Technical details

- **Scope:** a ticket names the parts of the rules it may change, and a patch that changes another part fails.
- **Examples:** the scope and examples come from the prepared ticket. Edited text changes what the model reads, not what is checked.
- **The score:** the hostile patches were written together with the checks, so it guards against regressions. One known gap is listed on the page and still passes.
- **Calculator:** tax brackets, contributions with monthly ceilings and extra monthly pays. It is illustrative.
- **Privacy:** with a model set, the ticket text, rules, the earlier draft with its failed checks and a browser id go to the gateway.
- **Not included:** no real payroll system and no saving of an approved rule.
