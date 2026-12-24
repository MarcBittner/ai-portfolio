# Who does the work: people, agents, or both

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://agent-human-work-allocator.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

When a team works with coding agents, the scarce thing is often the hours of people who review
and fix what the agents write. This app plans four weeks of work for a made-up insurer: who
does each item, which data rules apply, and what fits in the hours.

**Live demo: [agent-human-work-allocator.demo.tanglement.ai](https://agent-human-work-allocator.demo.tanglement.ai)**

The company, the work items and the numbers are invented.

![The four-week plan with engineer hours and who does each item](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-human-work-allocator/docs/main.webp)

## Try it

1. On **Allocation**, read the base plan: 11 of 14 items committed and 268 of 270 engineer hours used.
2. Tick **Approve a PHI-safe agent workspace**. Most health-data items move to agent drafts, and 13 items fit. Untick it.
3. Press **Force agent** on a health-data row. The plan is blocked and the row names the failing control.
4. Tick **An engineer leaves mid-quarter**. The hour cap drops to 225, 9 items fit and a single-reviewer flag appears.
5. Open **Intake a request** and press **Sort it** on the first sample. Then open **Board note** and **Check the checks**.

## Screens

| Screen | What it does |
|---|---|
| Allocation | Scenarios, the hour count and each item with its mode and status |
| Intake a request | Sorts a new request by team, data class and risk, then re-plans |
| Board note | Drafts a short note from the plan's numbers |
| Check the checks | Rule cases, intake accuracy on two labelled sets and the note checks |

## How the AI is kept honest

- **Code plans, the model words.** Modes, hours, controls and the committed list are plain functions. The model sorts request text and drafts the note.
- **The merge leans cautious.** When the model's answer is used, the higher of its data class and risk and the keyword result applies. Where both miss a sensitive detail, it stays missed.
- **The note is checked before it is accepted.** Code looks for listed words such as "compliant", for numbers outside a short list of the plan's figures and for the bottleneck. These are simple text checks, and a misleading note can pass them.
- **The controls are a simplified model.** They name audit, health privacy and security rules to show a gate in planning. Passing them is not a compliance finding.

![A sorted request showing the keyword result, the model result and what was applied](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-human-work-allocator/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> E[Planning rules]
  L[Invented work items] --> E
  A --> K[Keyword sorter]
  A -->|text and note| G[Model gateway]
  G --> V[Format and number checks]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, pydantic |
| Page | One static HTML file, no build step |
| Data | In memory, listed in the source |
| AI | A chat model gateway set with `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/agent-human-work-allocator
python -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn ahwa.api:app --port 8080
```

Then open http://127.0.0.1:8080 in a browser.

## Technical details

- **Hours:** an item done by people costs eight hours a day of work. An agent draft costs 35 percent of that to review, plus rework that grows as test coverage falls. An agent merge costs 10 percent. The second-pass reviewer scenario lowers review on low-risk drafts.
- **Saving:** reported after review and rework hours.
- **Without a gateway:** planning works, and intake and the note show no model result.
- **Request length:** 8 to 400 characters.
- **State:** recent model jobs and running counters are kept in memory.
- **Not included:** real staff data, a task tracker and sign-in.
