# Checking an insurance appeal before it is sent

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://claim-denial-appeal-gate.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A patient's insurer refused to pay part of a medical bill. A program drafts the appeal.
This app checks the amount, the number of documents, the deadline and whether a person has
to look before anything is approved.

**Live demo: [claim-denial-appeal-gate.demo.tanglement.ai](https://claim-denial-appeal-gate.demo.tanglement.ai)**

Every case, amount and win rate is invented, and nothing is sent to an insurer.

![An appeal case and the problems the checks found](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/claim-denial-appeal-gate/docs/main.webp)

## Try it

1. Press **Appeal larger than the denial, cites documents that are not on file**. You see the amounts and three blocking findings.
2. Press **Use the rule planner**. It proposes a smaller appeal that a person reviews, with each check marked pass.
3. Press **Approve**. The appeal record appears under Approved output.
4. Press **Try a risky change by hand**, then **Approve**. The change is blocked and the approval is refused.
5. Press **Run evaluation** to see the results for each group of test cases.

## What it does

| Part | What it does |
|---|---|
| Pick a case | Four invented cases, with fields you can edit |
| Analyze | Lists what is wrong with the current appeal |
| Ask the model | A model proposes a change, then code checks it |
| Use the rule planner | Code proposes a change without a model |
| Try a risky change by hand | Sends a fixed bad change to the same checks |
| Approve | Shows the output text and records the approval |
| Run evaluation | Runs the test cases written in the code |

The dollar limit for sending without a person is $500, and only with every required document. An appeal above $0 with fewer than 5 days left and no person assigned is flagged. So is one whose expected recovery is under $40, using a win rate per denial reason that is written in the code.

## How the AI is kept honest

- **A blocked change cannot be approved through the app.** The approval request is refused when any check failed. This protects only this app's own approve button and address.
- **A change may not raise the stakes.** It is blocked if it raises the disputed amount, turns automatic sending on or removes a person's review. It is compared with the case as entered, so a person who edits the case changes the baseline.
- **Documents are counted, not read.** An appeal that cites more documents than the number on file is blocked. The app has no document files, so it cannot tell whether a cited document supports the claim.

![A risky change blocked with the failed checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/claim-denial-appeal-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  U[Web page] --> A[FastAPI service]
  A --> R[Rules in code]
  A -.optional.-> M[Model gateway]
  M --> C[Checks]
  R --> C
  C -->|passed| O[Output text]
  O -->|approved| L[Audit list]
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11 or newer |
| Service | FastAPI, served by Uvicorn |
| Page | One static HTML file with an inline script |
| Model | A chat completions gateway at `LLM_GATEWAY_URL`, called with no key and no model name |
| Tests | pytest, plus an offline evaluation |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/claim-denial-appeal-gate
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m cdag.evaluate
uvicorn cdag.api:app --port 8080
```

Then open http://localhost:8080 in a browser. To use a model, set `LLM_GATEWAY_URL` to the gateway before starting. Without it **Ask the model** falls back to the rule planner and the page says so.

## Technical details

- **Model call:** the case fields, the rules, the problems found and the visitor's address are sent to the gateway, plus a short note after a failed first answer. The app asks at most twice, the second time after a blocked or unreadable answer. If the gateway does not answer, the rule planner does. Some malformed gateway replies make the request fail instead.
- **Privacy and limits:** there is no sign-in. Proposals (the last 200) and the audit list (the last 50) are held in memory, shared by all visitors and lost on restart.
- **Required documents:** 2 for not medically necessary or out of network, 1 for duplicate charge or coding error.
- **Evaluation:** it covers the analysis, the checks and the rule planner, not the live model. The cases were written for this project.
