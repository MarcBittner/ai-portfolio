# Client Books Assistant for Commercial Bankers

[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://sqlite.org/)

A relationship manager at a bank wants to know what changed at a business client without
digging through its books. This app answers in plain English, shows the rows behind each
figure, and says when it does not know.

All clients, customers and figures are invented.

![The client desk with changes flagged and a cited answer](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/client-books-assistant/docs/desk.webp)

## Try it

1. Under **What changed for your clients**, press **Ask: Who owes them money and is late?** on the first card. The answer shows the overdue total. Press **8 source rows** to see each invoice and the SQL.
2. Press **What is their EBITDA margin?**. The answer is **Does not know**, with the reason.
3. Type `How much went to staff?` and press **Ask**. It does not know, which is wrong. Open **This answer is wrong**, tick **Payroll paid in a month**, and press **Save as a test case**.
4. Open **Evals** and press **Run the eval set**. The verdict is **Better**, and your correction appears under **Wrong in both**. Compare `v2` with `v3` and the verdict is **Just different**.
5. Open **Models and cost** to see cost per answer for four routing policies. Press **Score the live model** to grade the small model's tool choices beside the rules.

## Screens

| Screen | What it does |
|---|---|
| Client desk | Flags changes worth a call, then answers questions with cited figures |
| Evals | Runs two versions on the same questions and gives a verdict |
| Models and cost | Prices four routing policies and grades the live model |
| Definitions and MCP | Lists the approved figures and calls a tool over MCP |

## How the AI is kept honest

- **The model does not produce the figures.** Figures come from SQL over invoices and payments. The model can suggest which figure to look up when the rules match nothing, and can add a short note.
- **A note with a new number is thrown away.** Each number in the model's note must appear in its context. This check does not catch a wrong sentence built from right numbers.
- **A refusal by the rules stands.** Forecasts, credit scores, ratios with no definition and similar questions are refused before the model is asked. The patterns are a fixed list.
- **A change is judged question by question.** The eval set counts questions fixed and broken and runs an exact sign test, so a shuffle of right and wrong reads as just different.
- **The headline is shown two ways.** Accuracy by question count sits beside accuracy with each kind of question weighted equally, so a change in the mix is visible.

![The eval verdict with results by kind of question](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/client-books-assistant/docs/evals.webp)

## Architecture

```mermaid
flowchart LR
  Q[Banker question] --> P[Planner: rules, then small model]
  P -->|refused| N[Does not know]
  P --> T[Approved figures in SQL]
  T --> D[(SQLite books)]
  T --> A[Cited answer]
  A --> W[Model note] --> C[Number check] --> A
  A --> E[Eval set and corrections]
```

## Stack

| Part | Choice |
|---|---|
| Service | Python 3.11, FastAPI, Uvicorn |
| Books and figure definitions | SQLite, in memory, built at start |
| Live model | A small open model behind a shared gateway, set by `LLM_GATEWAY_URL` |
| Change signals | Median and median absolute deviation, plain thresholds |
| Tool protocol | MCP over HTTP at `/mcp`: `get_figure` and `ask` |
| Page | One HTML file with plain JavaScript |

## Run it

Needs Python 3.11 or newer.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn clientbooks.api:app --port 8080
```

Without `LLM_GATEWAY_URL` the app runs on rules and templates alone.

## Technical details

- **Data:** six invented clients and up to 18 months of books each, generated the same way on every start. One client's books stopped syncing in September, to show the warning and the refusal question.
- **Traceability:** a test recomputes each approved figure for each client from the source tables and compares.
- **Eval set:** hand-labelled questions with the figures a right answer uses. A case passes when the answer or refusal matches, the chosen figures match, and the figures recompute. It grades the choice of figures, not the model's wording.
- **Known misses:** the current version still fails some phrasings and some questions about old books. They are listed on the Evals screen.
- **Versions:** `v1` to `v3` are rule settings in one code base, not different models.
- **Cost:** prices are assumed example figures and tokens are estimated at four characters each. The stronger model is priced, not called, so its quality is not measured.
- **Corrections:** kept in your browser for the session and sent with the eval run. Nothing is stored on the server.
- **Not included:** sign-in, a real accounting connection, drafting emails, peer data beyond the other five clients, trained classifiers.
