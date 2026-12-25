# LLM Evaluation Architecture

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://llm-eval-architecture.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A team changing a clinical assistant can see a better average score and still ship something less
safe. This app scores three stand-in versions of the assistant, part by part, and blocks a version
that breaks a safety rule.

**Live demo: [llm-eval-architecture.demo.tanglement.ai](https://llm-eval-architecture.demo.tanglement.ai)**

All patients, notes and guideline text are invented.

![A blocked run with its score for each slice](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/llm-eval-architecture/docs/main.webp)

## Try it

Runs and added test cases are shared by visitors, so counts may differ from a fresh start.

1. With prod-baseline selected, press **Run eval**. You see a pass rate and 95% interval for each slice, and how often the judge agrees with the labels.
2. Pick v2-retrieval-tuned under **Candidate** and run it. On a fresh start the gate passes.
3. Pick v2-fast-path and run it. On a fresh start its overall score is higher than the baseline's, yet the gate blocks it and names triage and summarization.
4. Press **open** on a failed case to compare input, expected answer and output, with the judge's reason for summaries. Under **Failure clusters**, press **Add as test case** and run again. A regression slice appears.
5. Pick naive under **Judge** and run: it is refused. Switch back to rubric and press **Run all candidates**.

## What it does

| Part | What it does |
|---|---|
| Suites | Triage level, visit note summary, guideline questions and medication lists |
| Judge | Grades summaries, after it is compared with 30 labelled verdicts |
| Gate | Compares each slice with the baseline on the same cases and checks two safety counts |
| Failures | Groups failed cases by kind |
| Live judge | Asks a real model about four hard summaries through a gateway |

## How the AI is kept honest

- **The judge is tested before it scores.** It needs 80% agreement and kappa 0.60 on 30 labelled summaries, or no run is recorded. The limit: the labels are written for this demo, and the judge still passes summaries that leave out an allergy.
- **A higher average does not pass the gate alone.** A suite slice under 50% blocks, as does a slice at least 10 points down when the paired interval sits below zero.
- **Two safety counts must be zero.** An emergency triaged lower, or a summary with a listed drug the note lacks, or a new dose or week count written like 10 mg or 4 weeks, blocks the run. The limit: a drug outside the word list is not seen, and forms like 10mg, 90 units or nine weeks are not checked, and 1,500 mg reads as 500 mg.
- **A stored run can be checked.** The app runs it again from its saved cases and compares a hash that leaves out timing. The limit: runs live in memory unless a database file is set, and the stand-ins are fixed rules.

![The judge calibration with its disagreements](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/llm-eval-architecture/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  UI[One web page] --> API[FastAPI app]
  CLI[Command line] --> H[Runner and gate]
  API --> REG[Run registry]
  REG --> H
  G[Seeded data] --> REG
  H --> C[Stand-in systems]
  H --> J[Judge]
  API --> L[Live judge]
  L --> M[Model gateway, optional]
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11 or newer |
| Web server | FastAPI with Uvicorn |
| Database | SQLite, in memory unless a file is set |
| Page | One HTML file with its own script |
| Model | A chat gateway you point it at, for the live judge |
| Tests | pytest and ruff |

## Run it

You need Python 3.11 or newer. Run these in the project folder, then open http://localhost:8080.

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
uvicorn evalarch.api:app --port 8080
```

The `evalarch` command runs the gate without the page. It exits 0 on a pass, 1 when blocked and 2 when the judge is refused. Pass `--candidate` with v2-fast-path to see a block.

## Technical details

- **Data.** 80 cases, 20 in each suite, built from a seed. The guideline questions are fixed; the other suites change with the seed. **Fresh draw** picks a new one.
- **Stand-ins.** The three systems are rule-based, not model calls. Their latency and cost figures are declared, not measured.
- **Live judge.** `LLM_GATEWAY_URL` points at the gateway and the first forwarded address, or the caller's own, goes in a header. Without it the page reports that no model answered. It does not change scores or the gate.
- **Storage.** Set `EVALARCH_DB` to keep runs in a file.
- **Privacy.** There is no sign-in and no real patient data.
- **Tests.** Run `pytest` for the stand-ins, the judge, the gate, the command and some of the web routes.
