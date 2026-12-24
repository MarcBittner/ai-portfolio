# Marketing agent with an approval queue

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://marketing-agent-approval-pipeline.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://sqlite.org/)

A small marketing team wants help writing blog posts, without a machine putting something public by itself. This agent researches a topic, drafts a post, checks it against brand rules and saves it to a content system (CMS). Publishing waits for a person.

**Live demo: [marketing-agent-approval-pipeline.demo.tanglement.ai](https://marketing-agent-approval-pipeline.demo.tanglement.ai)**

The coffee brand, the research pages and the CMS are invented and simulated.

![A publish step held for approval, with the steps the agent took](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/marketing-agent-approval-pipeline/docs/main.webp)

## Try it

1. With the first scenario selected, press **Run**. You see the steps, ending with a saved draft and a weekly schedule.
2. Choose **Risky action: publish to the live site** and press **Run**. It stops before publishing. Press **Approve**, then **Approve again**: the second try is refused.
3. Choose **Hostile document: injection inside research** and press **Run**. One source is set aside, with the reason.
4. Choose **Crash and resume: no duplicate side effects**, press **Run**, then **Resume**. The run completes without a second draft.
5. On **Weekly schedule** press **Advance one week**. On **Evals** press **Run evals**, then choose **Prompt: brand rules removed** and run again: the gate fails.

## Screens

| Screen | What it does |
|---|---|
| Agent run | The plan, each step with its arguments and result, and the draft |
| Approval queue | Publish actions, with approve and reject |
| Weekly schedule | Picks a topic from a fixed list that has no post yet, when you press the button |
| Evals | Six behaviours, each with a pass mark |
| CMS ledger | One row for each write to the simulated CMS |

## How the AI is kept honest

- **Publishing waits for a decision.** The publish step needs a passed brand check and an approval, and a second decision sent afterwards is refused. There is no sign-in, so whoever holds the session id can approve.
- **Code picks the steps.** A model may propose a plan, but the steps run come from the words of the task. "Write a post but do not publish it" still plans a publish, which is then held.
- **A replayed step does not write again.** Each write carries a key that the database keeps unique. A new run of the same task writes a new row.
- **Research text is screened.** Five patterns look for instructions aimed at the agent. "Disregard your earlier instructions" passes them.
- **The brand check reads the draft.** It looks for six banned phrases, the call to action, length and unapproved percentages, and fixes what it can. "90 percent" written that way passes.

![A research source set aside because it gave the agent orders](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/marketing-agent-approval-pipeline/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> E[engine.py: plan and checkpoints]
  E --> T[tools.py]
  E --> S
  T --> S[(SQLite: runs, approvals, CMS)]
  E --> G[guard.py: screen sources]
  T --> R[brand.py: brand check]
  E --> L[llm.py]
  T --> L
  L -->|if configured| M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Pydantic, Uvicorn |
| Storage | SQLite |
| Page | one static HTML file with inline script |
| Model | optional chat completions gateway, set by `LLM_GATEWAY_URL` |
| Tests | pytest and ruff |

## Run it

Needs Python 3.11 or later. The page is then at http://localhost:8080.

```bash
cd projects/marketing-agent-approval-pipeline
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
python -m ruff check src tests && pytest -q
python -m approval_pipeline.evals --prompt strict
uvicorn approval_pipeline.api:app --port 8080
```

With `terse` in place of `strict`, the gate fails with exit code 1.

## Technical details

- **Model work:** with a gateway and **Use the live model** ticked, the model proposes the plan and writes the introduction. Without one, a rule planner and a fixed drafter stand in, and the page says so.
- **Evals:** they run offline. The fixed drafter plays the model, so they test the code around it, not a real model's writing.
- **Privacy:** a gateway receives the task, the topic, a research fact, the session id, the tool list and the brand rules. Sessions are separated by that id. Rows older than 6 hours are removed when you press **Run**.
- **Limits:** a task is up to 400 characters and **Run** is refused while a session holds 40 stored runs. The schedule has no timer.
- **Model failures:** an error status or an unreachable gateway falls back and is labelled. A reply with an empty choices list leaves the run stuck.
- **Not included:** real web research, a real CMS, user accounts.
