# What happened to my money this month?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://investing-app-ai-explainer.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A customer of an investing app wants a plain answer about their money, and a wrong figure or a
stock tip from a model would be worse than none. This app computes each figure in code, lets a
model reword a finished summary, and shows the plain version when the text of a reply fails its checks.

**Live demo: [investing-app-ai-explainer.demo.tanglement.ai](https://investing-app-ai-explainer.demo.tanglement.ai)**

The two customers, their banks and all money are invented.

![An account page with monthly figures and an explanation](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/investing-app-ai-explainer/docs/main.webp)

## Try it

1. **Account** shows Ana's figures for the month and flags a bank connection that stopped refreshing.
2. Press **Explain this month** and wait for the text. A label under it says whether a model or the template wrote it. Set **Narrator** to **Template only**, press it again, then press **Reject** on the newer one: the earlier one is active again.
3. Open **Ask**. Press **Should I buy more of the index fund?** and then **Ask**: it is refused. Do the same with **What fees was I charged?** for an answer from the ledger.
4. Open **Safety and audit**. Press **Read the other customer's transactions**: it returns 404 and the audit log records it.
5. Open **Database** for the monthly query plan with and without its index, then **Quality and patches** for the eval table.

A model reply can be slow when the shared model is busy.

## Screens

| Screen | What it does |
|---|---|
| Account | Bank connections, month figures and the explanation with its versions |
| Ask | Single-figure answers about the account, and refusals |
| Safety and audit | Reads your own rows, tries another customer's, and shows the audit log |
| Database | The query plan with and without the index |
| Quality and patches | Eval results and a sample dependency patch check |

## How the AI is kept honest

- **Figures come from the ledger.** Code sums the transactions in whole cents. Limit: the banks are sample data, and staleness is measured from a fixed date.
- **A model reply is checked before it is shown as the model's.** Limit: it does not check that a number sits beside the right label, or numbers written as words.
- **The Ask box does not call a model.** A rule list spots advice questions and other rules pick a figure. Limit: advice phrased another way is not refused; it may get a figure or an out-of-scope reply.
- **A rejected explanation can give way to the one before.** Each is a row. Limit: rows live in memory and are lost on restart.

![A refused advice question](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/investing-app-ai-explainer/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Browser page] --> A[FastAPI app]
  A --> L[Ledger sums] --> D[(SQLite in memory)]
  A --> T[Template text] --> M[Model gateway, optional] --> V[Number and advice checks]
  A --> Q[Question rules]
```

## Stack

| Layer | Choice |
|---|---|
| API | Python, FastAPI, Pydantic |
| Data | SQLite in memory |
| Model | Optional chat gateway set by `LLM_GATEWAY_URL` |
| Page | One HTML file with a short script |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/investing-app-ai-explainer
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m investing_explainer.evaluate
uvicorn investing_explainer.api:app --port 8030
```

Then open http://127.0.0.1:8030 in a browser.

## Technical details

- **Model off:** without a gateway, the template text is used and the label says so.
- **Privacy:** the customer tokens are public sample values and the page picks between them. Bank tokens are shown by their last four characters.
- **Boundary:** a request for another customer's transactions for a month returns 404 and is written to the audit log.
- **Eval:** the questions and planted bad replies are written by hand, so the gate catches regressions and says nothing about real customers.
- **Patch check:** the advisories are made-up samples; installed versions are read from the running app.
- **Not included:** bank or brokerage links, payments, database migrations and real sign-in.
