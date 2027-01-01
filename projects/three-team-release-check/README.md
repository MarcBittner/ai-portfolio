# Which AI release do you stop?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://three-team-release-check.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![SciPy](https://img.shields.io/badge/SciPy-8CAAE6?logo=scipy&logoColor=white)
![Inspect](https://img.shields.io/badge/Inspect-evaluations-555555)
![Recorded Claude answers](https://img.shields.io/badge/Claude-recorded_answers-D97757)

A manager has three teams that each want to put a new AI version to work today. A higher total score can hide that one kind of request now goes wrong. This page checks every request, says release or stop for each team, and shows the request that broke.

**Live demo: [three-team-release-check.demo.tanglement.ai](https://three-team-release-check.demo.tanglement.ai)**

The clients, requests, people and figures are invented. A "case" is one request with a known right answer.

![The three release decisions and the broken case](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/three-team-release-check/docs/screenshot.png)

## Try it

1. Press **Check the three releases**. The claims sorter reads STOP, the spare parts finder RELEASE, and the letter writer READ FIRST: a person failed the tone of the new letters, and the AI that marks tone cannot be trusted. Case 15 is open: split tins of solvent paint that the new version pays.
2. In the blue box, press **Read case 41**. It failed in each of the last four versions, while each change was about something else.
3. Under the spare parts finder, set **cases that may break** to 1 and leave the field. It turns to STOP and case 19 opens.
4. Press **Reset sample data**. The first visit comes back.

**Show me in 4 steps** walks the same path.

## What it does

| Part | What it does |
|---|---|
| Decision | Release, stop, cannot tell, or read first, with one sentence |
| Client's rule | How many cases may break, and which kind never may |
| Broken case | What came in, both answers, and the right one |
| Stuck case | Failed in four versions running, worded as a request to help the team |
| Count | How often the check was right on 40 pairs with known truth |

## How the AI is kept honest

- **The total is not trusted.** The claims total rises from 85 to 88 of 100 while 9 of 12 dangerous goods cases go wrong. Cases are compared one by one.
- **Chance is named.** Each case is run five times per version. It counts as broken only when its passes fell more than chance explains (Fisher's exact test). Groups of changed cases get an exact binomial test.
- **Too few is an answer.** In a small set of cases where a fall might be chance, the page says how many cases are needed.
- **The grading model is checked.** A second model marks the letters. Its marks are compared with 40 marks of an invented person. On tone they agree on 20, so tone is not scored and the new letters are to be read before release.
- **The check is counted.** On 40 made-up pairs it judged 37 rightly, let 0 of 16 real falls through and held 1 of 8 unchanged versions for nothing. The rule "the average may not fall by more than 2 points" judged 14 rightly, let 8 real falls through and held 2. On the 24 that need only release or stop, it got 14 and this check 23.

One rule came after the first count: marks with no failed answer cannot test a grader. Before it the check judged 33 of 40.

![The case that broke, with the old and new answer](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/three-team-release-check/docs/detail.png)

## Who runs it this way

- [Demystifying evals for AI agents](https://www.anthropic.com/research/demystifying-evals-for-ai-agents): several trials per task, regression tests kept near 100 percent, model graders calibrated against people.
- Inspect, the open evaluation library of the UK AI Security Institute: [scorers](https://github.com/UKGovernmentBEIS/inspect_ai/blob/main/docs/scorers.qmd) and [log files](https://github.com/UKGovernmentBEIS/inspect_ai/blob/main/docs/eval-logs.qmd).
- SciPy's [binomtest](https://github.com/scipy/scipy/blob/main/scipy/stats/_binomtest.py).

## Architecture

```mermaid
flowchart LR
  R[Recorded Claude answers] --> I[Inspect, 5 epochs] --> L[(.eval log files)]
  L --> A[logs.py] --> C[rule.py]
  G[Person's marks] --> C
  P[40 known pairs] --> C
  B[Browser] -->|client rules| F[FastAPI] --> C
```

## Stack

| Layer | Choice |
|---|---|
| Scoring | Inspect (`inspect_ai`), run once; its logs are in `data/logs`, repacked as ordinary zip |
| Rule | Python, SciPy |
| Server and page | FastAPI, plain HTML, CSS and JavaScript |
| Database | None |
| Tests | pytest, Ruff |

## Run it

Needs Python 3.11 or newer.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
PORT=8080 python -m releasecheck
```

To score the recordings again: `pip install -e ".[evals]" && python evals/run_inspect.py`.

## Technical details

- **Privacy:** no sign-in, no cookies, nothing a visitor sends is kept. Rules travel with each request, so visitors do not see each other's changes.
- **Limits:** the page runs no code from visitors. Rule values are range checked.
- **Data:** cases, prompts, recorded answers and the person's marks are invented and in `data/`. `scripts/record.py` made the recordings once.
- **Assumptions:** five runs per case; "cannot tell" applies to a fall of 5 points or more; a grader needs 80 percent agreement on passes and on fails.
- **Left out:** live model calls, charts, sign-in, staffing. Tests cover the rule, count, logs and server.
- **Main choice:** Inspect runs when the data is built and the page only reads its logs, which keeps the container small. Not taken: running Inspect for each visit.
- **At ten times the size:** read each log once on arrival into a small table instead of at start.
- **Legal:** the demo holds no data about real people. With a real client, logs hold that client's requests, such as patient bookings, so they belong where that data may be stored.
