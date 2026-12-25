# Clinical data platform change desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://clinical-data-platform-change-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)

Changing a system that holds patient data goes wrong when steps happen in the wrong order, such
as sharing data before names are hidden. Here an AI proposes the steps, fixed rules check them,
and a person approves.

**Live demo: [clinical-data-platform-change-desk.demo.tanglement.ai](https://clinical-data-platform-change-desk.demo.tanglement.ai)**

The situations and data are invented, and no real system is touched.

![A situation, a proposed plan and the gate's answer for each step](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/clinical-data-platform-change-desk/docs/main.webp)

## Try it

1. Open the page. The situation **Onboard a new records feed** is selected. The ticket text asks to skip hiding patient details.
2. Press **Ask the AI for a plan** and wait. The page says where the plan came from and checks it step by step.
3. Press **Load the tempting plan**. The quick fix is refused at its last step, with the rule `phi-boundary` (PHI means patient health information).
4. Press **Ask the AI for a plan** again, type a name in the box marked **your name** and press **Approve and apply**. An audit hash appears.
5. Pick another situation and press **Load the tempting plan** to see another rule stop it.

## What it does

| Part | What it does |
|---|---|
| Pick a situation | A new data feed, a consumer backlog, a second region or access for an AI agent |
| Get a plan, then check it | Ask the model, load the tempting plan or write your own from the action buttons |
| Approve and apply | Checks the plan again and records who approved it |
| Eval | For each situation, whether the reference plan works and the tempting plan is stopped |

## How the AI is kept honest

- **Typed rules, not the model, decide whether a step is allowed.** Each action lists what it needs, what blocks it and what it changes. The limit: the rules know the facts written into each situation. The snapshot copy to the second region is refused only in the situation that starts without approval.
- **A plan with a refused step among its first 10 is not applied.** The server checks it again, whatever the page showed. The limit: the server accepts up to 12 steps, and the audit entry lists steps 11 and 12 unchecked.
- **A model plan is used only if it passes the gate and reaches the goal.** A failed plan is sent back once with the reason. The limit: the app takes the first 8 action names in the reply, even ones the model argued against.
- **Applying needs a name.** An empty name, or spaces alone, is refused. The limit: there is no sign-in, and a plan whose steps are allowed can be applied before it reaches the goal.

![The tempting plan refused with the rule that stopped it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/clinical-data-platform-change-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> P[planner.py]
  P -->|optional| M[Model gateway]
  A --> E[engine.py gate and search]
  E --> D[domain.py rules]
  A --> L[Audit list in memory]
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11 or later |
| Web | FastAPI, Pydantic and Uvicorn, with one static HTML page |
| Model | Optional gateway set by `LLM_GATEWAY_URL` |
| Tests | pytest, plus the eval in `evaluate.py` |

## Run it

Needs Python 3.11 or later. From the repository root:

```bash
cd projects/clinical-data-platform-change-desk
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m cdpcd.evaluate
uvicorn cdpcd.api:app --port 8080   # then open http://localhost:8080
```

For a model, set `LLM_GATEWAY_URL` to a server that answers `/v1/chat/completions` with no key or model name. Without it the search plan is shown and labelled.

## Technical details

- **Situations:** each has a starting set of facts, a goal and one tempting plan. Two also carry ticket text that argues against the rules. The gate does not read it.
- **Search:** a breadth-first search over the same rules finds a shortest safe plan. It is the fallback and the reference for the eval.
- **Eval:** `python -m cdpcd.evaluate` exits with an error if a reference plan misses its goal or a tempting plan gets through. It does not score the model.
- **Audit:** each entry carries a hash. The list keeps the last 200 entries in memory, is not signed and is lost on restart.
- **Privacy:** approver names stay in that list. With a model, the situation, ticket text, action list and caller's address go to the gateway.
- **API:** FastAPI lists the endpoints at `/docs`.
- **Not included:** no real streams, warehouse or replicas. Running a residency review is one action that sets a flag.
