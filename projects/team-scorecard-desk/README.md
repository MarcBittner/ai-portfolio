# Team scorecard desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://team-scorecard-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

An engineering manager has to know which services are healthy, whether a change written by a
coding agent may merge, and what fits in the quarter. This app shows one team's answers to
those three questions.

**Live demo: [team-scorecard-desk.demo.tanglement.ai](https://team-scorecard-desk.demo.tanglement.ai)**

The services, people, changes and plan are invented.

![The team's service levels](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/team-scorecard-desk/docs/main.webp)

## Try it

1. Under **1. Scorecards**, click the webhook-relay row. The list below shows the eight rules it fails, starting with a missing owner.
2. Open **2. Review an AI change**, keep PR-412 (a retried card charge) and press **Review this change**. The pattern checks find nothing. Read what the model says, if it answers, and judge it yourself.
3. Pick PR-421 and press **Review this change**: SQL built from a string is sent back. Press **Approve** with no reason, and it is refused.
4. Open **3. Quarter plan**. The product's ask is over capacity by 7 engineer-weeks. Press **My counter-proposal**, then **Draft the note to product with the model**.
5. Open **4. Eval** to see which planted bugs the pattern checks caught and which they missed.

## Screens

| Screen | What it does |
|---|---|
| Scorecards | Six services graded Bronze, Silver, Gold or none, with the rules each one fails |
| Review an AI change | Runs pattern checks and a model over a diff, then records your decision |
| Quarter plan | Compares chosen work with the weeks left after leave and on-call |
| Eval | Scores the pattern checks on ten sample changes |

## How the AI is kept honest

- **A model can add a concern but cannot remove a pattern finding.** The limit: a model concern does not block the **Approve** button's request, which rechecks the patterns and service level.
- **Approving against that recheck needs a reason of 10 characters or more.** The limit: the text is not judged.
- **A model finding must point at a line the change added.** The limit: whether the stated bug is real is not checked.
- **Numbers in a drafted note are compared with the computed plan, and a mismatch rejects it.** The limit: number words and some digit forms, such as .5, are not read, and it does not check how a number is used.

![A change sent back for SQL built from a string](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/team-scorecard-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[One page] --> A[FastAPI]
  A --> C[Scorecard rules]
  A --> K[Pattern checks and merge gate]
  A --> Q[Capacity and plan]
  A -->|review or note| G[Model gateway]
  G --> V[Checks on the reply] --> A
  A --> L[(Decision log in memory)]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI and Pydantic |
| Front end | One page of plain HTML with its own script |
| AI | A model behind a gateway, for reviews and notes |
| Data | Services and diffs written into the code |
| Tests | pytest, ruff |

## Run it

Needs Python 3.11 or newer. Run from the project folder, inside a virtual environment.

```bash
pip install -e ".[dev]"
pytest -q
python -m ruff check src tests
uvicorn scorecard_desk.api:app --port 8080
```

Then open port 8080 on your own machine. Set `LLM_GATEWAY_URL` to use a model, and `LLM_MODEL` if it needs a model name. Without a gateway the screens run on code alone.

## Technical details

- **No model:** with no gateway, or a text reply that holds no JSON object, a change that would pass is marked for a person. A JSON object of the wrong shape still counts as a review.
- **Capacity:** 5 engineers for 13 weeks, less 8 weeks of leave and the hours taken by pages in the last 90 days.
- **Privacy:** there is no sign-in. Decisions and typed reasons are shared with other visitors, the last five are shown, and a restart clears them.
- **Eval:** the patterns caught four of seven planted bugs and raised no alarm on three clean changes. They were written alongside the samples, so this is not an accuracy claim.
- **Missed by the patterns:** the retried card charge, money in floating point and an inverted delete condition.
- **Not included:** links to real services or code hosts, accounts and a permanent audit record.
