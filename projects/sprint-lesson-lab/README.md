# sprint-lesson-lab

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Ruff](https://img.shields.io/badge/lint-ruff-261230.svg)](https://github.com/astral-sh/ruff)

A workbench for the instructor of an AI-engineering bootcamp, built around three jobs that repeat every sprint: keep the lesson materials current, teach the code live, and coach teams of four or five fellows toward a Demo Day where they have built, evaluated and deployed one AI system.

All sprints, answer keys and teams are synthetic illustrations.

## Try this (about 3 minutes)

1. **Adapt the sprint.** Open *Sprint 4: retrieval-augmented generation*. The lab scans each slide's code for patterns that no longer match current libraries (a removed OpenAI call, a moved LangChain import, a hard-coded model id), shows the old and new code side by side, and marks which demo-guide steps must be re-run before you teach them. The project brief is shown with its acceptance criteria. Sprints 6 and 2 show the agent and FastAPI versions of the same problem.
2. **Live lecture.** Run cells 2, 3 and 4 in order. Each cell shows the code it runs. Cell 4 measures keyword ranking (BM25) against keyword ranking plus a rerank step on an 18-question answer key: mean reciprocal rank rises from 0.907 to 0.944, and the two questions still missed are listed so the lecture can end on them.
3. **Guide the teams.** Open *Team Birch*: its judge score fell between two runs, its README has no try-it path, and one fellow has made two commits. Open *Team Cedar*, three days out: one eval run, no health route, nothing deployed. *Team Atlas* is ready. Each team gets a verdict and the one thing to cover in the next coaching session.
4. **Explain with model.** Any sprint or team can be sent to the shared free LLM gateway for a two-sentence note. The page shows which tier answered; a reply that states a number not in the facts is rejected and the template shown. Without a gateway the template is used and labelled.

## Why it is built this way

- **Rules decide, the model only narrates.** Drift findings, readiness verdicts and retrieval scores are plain tested functions; the model phrases them.
- **The lecture code is the code that runs.** Each cell displays its own source with `inspect`, so what students read is what produced the numbers.
- **Honest stand-in.** The reranker is a lexical function marked as a stand-in for a cross-encoder. Swapping a real one changes one function.
- **Regressions block.** A team whose metric falls more than 0.03 between runs is not ready, however good the latest number looks.

## Technical details

- Python 3.11, FastAPI, stdlib only for retrieval (`retrieval.py`: tokenizer, BM25 with k1 1.5 and b 0.75, rerank, MRR and hit rate at 3).
- `drift.py` holds regex rules with a severity; `teams.py` holds the readiness rules (regression threshold 0.03, minimum 3 commits).
- Routes: `GET /health`, `GET /api/catalog`, `GET /api/sprint/{id}`, `GET /api/team/{id}`, `POST /api/lecture/run`, `POST /api/note`.
- `LLM_GATEWAY_URL` points at the shared gateway (`projects/llm-gateway`). Tests and the evaluation never call a model.
- Run: `pip install -e '.[dev]' && pytest -q && ruff check src tests`, then `uvicorn sprintlab.api:app`.
