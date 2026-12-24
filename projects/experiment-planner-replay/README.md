# Experiment Planner Replay

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://experiment-planner-replay-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)

A solar cell lab wants AI agents to choose its next experiments. Do they do better than an optimizer
alone, or than chance? This app replays finished campaigns week by week. The agents get only what
was known on that day, and the measured results judge them.

**Live demo: [experiment-planner-replay-demo.tanglement.dev](https://experiment-planner-replay-demo.tanglement.dev)**

The lab, its runs, papers and results are invented. Without a model, the agents work by fixed rules.

![The agents reach the target in week 5, the team did in week 11](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/experiment-planner-replay/docs/screenshot.png)

## Try it

1. Press **Plan week 2**. Two papers become claims about where good runs lie, and six runs are picked. The team's later final report is held back.
2. Press **Show the results**, then **Play to the end**. The agents reach 28% in week 5. The team did in week 11, and random order needs 5.2 weeks on average.
3. Press **Play again and leak the final report**, then **Play to the end**. The agents now need 2 weeks. The app does not count that score.
4. Press **Buffer layer growth**. Then press **Plan week 2**, **Show the results** and **Plan week 3**. Both papers were about another kind of cell. The lab's own runs speak against them, so both claims are dropped.
5. Press **Score all four campaigns**. The agents save weeks in one campaign and cost weeks in another.

## What it does

- **Replay:** plan a week, look up the results, go on until the target is reached.
- **Claims:** each says that good runs have one setting in a range, and cites papers or runs. You can strike one or add your own.
- **Score:** each campaign is played from eight first weeks, with the agents and with the optimizer alone.
- **Your own campaign:** paste the runs of a finished campaign as CSV and replay it.

## How the AI is kept honest

- **No answers from the future.** A planner sees measured runs, papers from before that day, and the settings of open runs. Run numbers are replaced, because they tell the date. A test turns the hidden results upside down, and the plan stays the same. The limit: the settings that the team tried later are visible.
- **Code has the last word.** A claim is dropped if it cites a run nobody has measured yet, or if the lab's own runs speak against it. The reviewer can drop more claims, but does not bring one back. The code looks at one setting at a time, so it can drop a good claim too.
- **A wrong claim can be found out.** Two of the six runs a week ignore the claims, and the pull of a claim fades each week. Until then a wrong claim costs weeks, as Buffer layer growth shows.
- **Chance is the measure.** The replay picks only runs that the team had made, and many were well chosen. So random order beats the team in the four samples, and a planner has to beat random order. How a planner does on untried settings is not measured.
- **The screen says who planned.** A connected model proposes and reviews. Without one, or if it fails, plain rules do it. The score table uses the rules, so it can be repeated, and says nothing about a model.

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
| Agents | rules, or a model at an address that takes OpenAI-style chat requests without a key |
| Page | TypeScript, React, Vite, charts in SVG |
| Tests | pytest, Vitest |

## Run it

Needs Docker.

```bash
docker build -t experiment-planner-replay .
docker run --rm -p 8080:8080 experiment-planner-replay
```

To connect a model, set `LLM_GATEWAY_URL` to its address in the container. `LLM_MODEL` names the model. No key is sent. After a failed call the rules work alone for a minute.

Tests, with Python 3.11 and Node 22:

```bash
pip install -e ".[dev]" && pytest -q
cd web && npm ci && npm test
```

## Technical details

- **Data:** four campaigns of 96 runs, six a week. `tools/make_data.py` wrote them from made-up formulas with noise and failed devices.
- **Objective:** a target, and a limit on how much is left after heat.
- **Evidence:** at least four runs inside the range and four outside. A gap of 1.5 standard errors against the claim drops it.
- **Random order:** the mean week is worked out exactly from the number of runs that reach the target.
- **Score:** a difference counts when it is more than two standard errors over the eight starts.
- **State:** the server keeps none. A server restart loses nothing, a page reload starts over.
- **Your own file:** at most 200 runs, 20 weeks and six settings.
- **Not included:** reading full papers, lab machines, and a score of the model over many starts.
