# Experiment Planner Replay

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://experiment-planner-replay-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)

A solar cell lab wants AI agents to choose its next experiments. Are they better than an optimizer
alone, or than chance? This app replays finished campaigns week by week. The agents get only what
was known on that day, and the measured results judge them.

**Live demo: [experiment-planner-replay-demo.tanglement.dev](https://experiment-planner-replay-demo.tanglement.dev)**

The lab, its runs, papers and results are invented.

![The agents reach the target in week 5, the team did in week 11](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/experiment-planner-replay/docs/screenshot.png)

## Try it

1. Press **Plan week 2**. Two papers become claims about where good runs lie, and six runs are picked. The team's final report is held back, because it came out later.
2. Press **Show the results**, then **Play to the end**. The agents reach 28% in week 5. The team did in week 11, and random order needs 5.4 weeks on average.
3. Press **Play again and leak the final report**, then **Play to the end**. The agents now need 2 weeks. The app does not count that score.
4. Choose **Buffer layer growth**. Press **Plan week 2**, **Show the results** and **Plan week 3**. Both papers were about another kind of cell. The lab's own runs speak against them, so both claims are dropped.
5. Press **Score all four campaigns**. The agents save weeks in one campaign and cost weeks in another.

## What it does

- **Replay:** plan a week, look up the results, go on until the target is reached.
- **Claims:** each says that good runs have one setting in a range, and cites papers or runs. You can strike a claim, or add one of your own.
- **Score:** each campaign is played from eight first weeks, once with the agents and once with the optimizer alone.
- **Your own campaign:** paste the runs of a finished campaign as CSV and replay it.

## How the AI is kept honest

- **No answers from the future.** A planner sees measured runs, papers from before that day, and the settings of open runs. Run numbers are replaced, because a high number means that the team ran it late. A test turns all hidden results upside down, and the plan stays the same.
- **Code has the last word.** A claim is dropped if it cites a run nobody has measured yet, or if the lab's own runs speak against it. The reviewer can drop more claims, but cannot bring one back.
- **A wrong claim gets found out.** About one run in four ignores the claims, and the pull of a claim fades each week.
- **Chance is the measure.** The replay can only pick runs that the team had made, and many of those were well chosen. So random order often beats the team, and a planner has to beat random order.
- **The screen says who planned.** If a model is connected, it proposes and reviews. Without one, or if it fails, plain rules do the same job. The score table always uses the rules, so it can be repeated.

![Two claims from papers are dropped because the lab's own runs speak against them](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/experiment-planner-replay/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  C[(Finished campaign)] --> G[Date guard]
  G --> P[Proposer] --> K[Code checks] --> R[Reviewer] --> O[Optimizer]
  G --> O
  O -->|settings only| L[Look up results]
  C --> L --> G
  L --> S[Weeks to target]
```

## Stack

| Layer | Choice |
|---|---|
| Service | Python, FastAPI, Pydantic, Uvicorn |
| Optimizer | Gaussian process with expected improvement, on NumPy and SciPy |
| Agents | any OpenAI-compatible address, or rules |
| Page | TypeScript, React, Vite, charts in SVG |
| Tests | pytest, Vitest |

## Run it

Needs Docker.

```bash
docker build -t experiment-planner-replay .
docker run --rm -p 8080:8080 experiment-planner-replay
```

To connect a model, set `LLM_GATEWAY_URL` to its address in the container. `LLM_MODEL` names the model.

Tests, with Python 3.11 and Node 22:

```bash
pip install -e ".[dev]" && pytest -q
cd web && npm ci && npm test
```

## Technical details

- **Data:** four campaigns of 96 runs, six a week. `tools/make_data.py` wrote them from made-up formulas with noise and failed devices. The app reads only the files.
- **Objective:** a target for the result, and a limit on how much of it is left after heat. Both have a model of their own.
- **Evidence:** at least four runs inside the range and four outside. A gap of 1.5 standard errors against the claim drops it. Other settings change too, so this is a warning sign and no proof.
- **Score:** a difference counts when it is more than two standard errors over the eight starts.
- **State:** the server keeps none. The browser holds the replay, so a restart loses nothing.
- **Limits:** 200 runs, 20 weeks and six settings for your own campaign.
- **Not included:** reading full papers, a link to lab machines, runs that the team never made, and a score of the model over many starts.
