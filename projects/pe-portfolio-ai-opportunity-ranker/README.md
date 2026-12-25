# Portfolio company AI opportunity ranker

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://pe-portfolio-ai-opportunity-ranker.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/python-3.11%2B-blue)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A private equity firm that wants to use AI in a company it owns has to pick what to build first.
This app takes candidate finance and operations processes, sets aside those that are not ready,
and ranks the rest by how fast the build would pay for itself.

**Live demo: [pe-portfolio-ai-opportunity-ranker.demo.tanglement.ai](https://pe-portfolio-ai-opportunity-ranker.demo.tanglement.ai)**

All companies and figures are invented, and sharing the shortlist is simulated.

![The candidate processes for a distribution company](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/pe-portfolio-ai-opportunity-ranker/docs/main.webp)

## Try it

1. The page opens on **Distribution company**. Press **Run it**. The demand forecast and the quote assistant are set aside, and the other three processes are ranked with month-end variance commentary first.
2. Press **Share the shortlist with the client (simulated)**. Nothing is sent.
3. Press **Nothing ready yet**, then **Run it**. No change is proposed, because both candidates are waiting.
4. Under Bad proposals press **Orders by savings, not payback**. The page shows it was rejected and why.
5. Go back to a company and press **Ask the model first**. When the model answers in the expected shape, the page says whether it passed or was rejected.

## What it does

| Part of the page | What it does |
|---|---|
| Cases | Three invented cases with their candidate processes |
| Candidate processes | Hours, hourly rate, automatable share, build cost, data readiness and security review for each |
| Bad proposals | Five hand-made wrong shortlists to submit to the checks |
| Audit | A table of decisions |
| Eval | Scores code's answers for the cases and the bad proposals |

## How the AI is kept honest

- **Code recomputes the figures.** A model's proposal must match code on the processes set aside, the ranking order, and the savings and payback of the first one. The limit: the figures the model was given are typed into the sample data.
- **Readiness is a yes or no, not a score.** A process whose data is not ready, or whose security review is open, is left out of the ranking. Nothing here verifies those two flags.
- **A rejected answer falls back to code.** A proposal in the expected shape that fails a check is shown as rejected with the reason, and code's own shortlist is used. A reply in plain text with no JSON falls back too.
- **The engagement plan is written by code.** It names what to build first and what comes next from the accepted shortlist, lists anything to unblock, and ends with a fixed line.

![Checks run by code and the engagement plan](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/pe-portfolio-ai-opportunity-ranker/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> C[Savings, payback and gates in code]
  A -.->|Ask the model first| M[Model gateway]
  M --> V[Checks against code]
  C --> V
  V --> P[Shortlist and plan]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file with its script inline |
| Model | An optional chat completions gateway, set by `LLM_GATEWAY_URL` |
| Storage | Runs and audit entries in memory, no database |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer and Git.

```bash
git clone --depth 1 https://github.com/MarcBittner/ai-portfolio.git
cd ai-portfolio/projects/pe-portfolio-ai-opportunity-ranker
python3 -m venv .venv && source .venv/bin/activate
pip install -e '.[dev]'
PYTHONPATH=src pytest -q
PYTHONPATH=src python -m gate.evaluate
PYTHONPATH=src uvicorn gate.api:app --port 8080
```

Then open http://localhost:8080. Without `LLM_GATEWAY_URL` the model button, for the two companies, reports that no model is set and shows code's answer.

## Technical details

- **Savings:** hours times 12, times the rate, times the automatable percent, rounded down, in dollars a year.
- **Payback:** build cost times 12, divided by yearly savings, rounded up to whole months. Equal payback is ordered by higher savings.
- **The eval:** the cases were written for this demo, so a pass shows the checks work on them and nothing about real companies.
- **Model calls:** the gateway receives the invented process list, the ranking rules and a visitor address taken from the request. An answer from its offline tier counts as no answer.
- **Shared state:** there is no sign-in. The audit list is shared by all visitors and is cleared on restart.
- **Not included:** no upload of your own processes, no export and no message to a client.
