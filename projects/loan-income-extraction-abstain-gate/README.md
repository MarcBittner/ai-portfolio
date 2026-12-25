# Pay-stub income check that leaves a blank when the reads disagree

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://loan-income-extraction-abstain-gate.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A wrong income figure can mislead a loan decision, so a blank is safer. This demo compares two typed versions of a pay stub, standing for
PDF text and a scan, and works out monthly income. If their gross pay lines disagree, income stays blank.

**Live demo: [loan-income-extraction-abstain-gate.demo.tanglement.ai](https://loan-income-extraction-abstain-gate.demo.tanglement.ai)**

All pay stubs and amounts are invented.

![A clean pay stub with its proposed fields and checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/loan-income-extraction-abstain-gate/docs/main.webp)

## Try it

1. Select **A clean biweekly stub** and press **Run it**. Monthly income is 6,250.01, with a list of ticked checks. A display flaw shows failure text under some ticks.
2. Press **Pass fields to the income calculation (simulated)**. The audit table shows recent decisions.
3. Select **A scanned stub where the reads disagree** and press **Run it**. Gross pay and income are null, and the queue asks for a re-scan or the PDF stub.
4. Press **Pick the text-layer figure when the reads disagree**. The page shows it as rejected, with the failed check.
5. Select **Reads agree, year-to-date does not** and press **Run it**. No income figure appears, and the queue asks for the prior stub and an employer letter.

## What it does

| Part | What it does |
|---|---|
| Cases | Five made-up stubs, including a semi-monthly one and an unreadable one |
| Run it | For a readable stub, code works out the fields and checks them |
| Ask the model first | A language model proposes the fields and code checks them |
| Bad proposals | Five hand-written wrong answers to send through the checks |
| Underwriter queue | Next steps written by code |
| Audit | Recent decisions |
| Eval | Results for the cases and wrong answers |

## How the AI is kept honest

- **A model proposal is marked verified only if its figures match the code's.** `verify` compares gross pay, year-to-date and monthly income with values the code works out itself. The limit: flags are compared loosely, the model's note is checked only for type and length, and extra fields are not checked. An accepted proposal is shown with both.
- **Gross pay needs two matching reads.** The amount on the "Gross pay this period" line must be equal in both, or gross pay and income are null. The limit: an error that is the same in both reads gets past this check.
- **Year-to-date must fit the pay period.** When both reads give the same year-to-date, a gap over 1% from gross pay times the period number blanks income. The limit: if the two year-to-date amounts differ, this check is skipped and income can still be filled in.
- **Some failed model calls fall back to the code's answer.** This covers an unset gateway and its offline tier. The limit: some other odd replies make the request fail with no result.

![A hand-written wrong answer rejected by the checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/loan-income-extraction-abstain-gate/docs/after.webp)

In **Run it**, the code checks its own answer, so those ticks are expected.

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> E[engine.py]
  E --> R[domain.py: rules and checks]
  E -->|Ask the model first| G[Model gateway, optional]
  A --> M[(Runs and audit in memory)]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file |
| AI | An outside gateway with a chat-completions address, set by `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/loan-income-extraction-abstain-gate
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
PYTHONPATH=src python -m gate.evaluate
PYTHONPATH=src uvicorn gate.api:app --port 8080
```

Then open port 8080 on your machine. Without `LLM_GATEWAY_URL`, **Ask the model first** on the clean stub shows the code's answer and says the variable is not set.

## Technical details

- **No real document reading:** there is no upload, PDF parsing or OCR. Both reads, the pay frequency and the period number are typed into `domain.py`.
- **Unreadable case:** it is skipped because its case ID is on a list, not because the code judges legibility. The model is not asked.
- **Periods per year:** weekly 52, biweekly 26, semi-monthly 24, monthly 12.
- **Approvals:** the pass button can appear when income is blank. No loan system is connected.
- **Privacy:** there is no sign-in, and visitors share one audit list. When a model is asked, the visitor's network address, as the server sees it or as a forwarding header gives it, goes to the gateway.
- **Storage:** runs and decisions live in memory and are lost on restart.
