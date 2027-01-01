# Three teams want to release: which one do you stop?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://three-team-release-check-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Inspect](https://img.shields.io/badge/Inspect-evaluations-555555)](https://pypi.org/project/inspect_ai/)
[![SciPy](https://img.shields.io/badge/SciPy-8CAAE6?logo=scipy&logoColor=white)](https://scipy.org/)

A manager has three teams, each with a new version of an AI tool, each for a client with its own limits. This app says
which team may release and which may not, shows the example that broke, and names one place where a team is stuck.

**Live demo: [three-team-release-check-demo.tanglement.dev](https://three-team-release-check-demo.tanglement.dev)**

The clients, teams, cases and figures are made up.

![Three release decisions, with the broken example beside the stopped one](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/three-team-release-check/docs/screenshot.png)

A **case** is one example request with the right answer. Each case was run 5 times on the old version and on the new.

## Try it

1. Press **Check the three releases**. The freight firm reads **Stop**: 9 cases about dangerous goods now fail, although its total score rose from 85 to 88 of 100. The other two read **Release**.
2. Under **Where a team is stuck**, press **Show case 41**. Old and new both pay a load from the firm's own depot, which should go to a claims handler.
3. Under **Change one client's rule**, keep **Freight firm**, set **Cases that worked before and may now fail** to 10, set **Kind of case that may never fail** to "no kind", and press **Apply the rule**. The freight firm turns to **Release**.
4. Choose **Equipment maker**, set the number to 1 and press **Apply the rule**. It turns to **Stop**: 2 cases that worked before fail now.
5. Press **Reset sample data**. The first screen comes back with every rule as before.

## What it does

| Part | What it does |
|---|---|
| Three releases | Release, stop or cannot tell for each client, with the reason in a sentence |
| Broken case | What came in, the old answer, the new answer and what the client says is right |
| Stuck team | Finds a case that failed in 4 versions in a row while the edits covered other things |
| Client rule | How many cases may break, and which kind may never break |
| The count | The check and a plain average rule, both tried on 40 pairs with known truth |
| How this was decided | Changed cases, p values and the grader's marks against a person's |

## Why it is built this way

- **A rising total does not release.** Old and new are compared case by case. A case is broken when its passes fell by more than chance explains (Fisher's exact test, one side, 5 in 100).
- **A lower total does not stop by itself.** An exact coin-toss test (`scipy.stats.binomtest`) runs on the cases that changed. The spare part finder drops 2 points with 2 cases worse and 1 better, which is chance.
- **Too few cases is its own answer.** A net loss of more than 5 in 100 that the test cannot confirm reads "cannot tell", with the number of cases needed.
- **The grader is checked too.** A second model grades the letters. Its marks are set against 40 marks of a made-up person. On tone they agree on 20 of 40, so that score is not used.
- **The check is counted.** On 40 made-up pairs it judges 32 rightly and lets no real fall through. "The average may fall 2 points" judges 14 rightly and lets 8 of 16 real falls through. The pairs were committed before the check was written.

![The count of the check next to the average rule](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/three-team-release-check/docs/detail.png)

## Who runs it this way

- [Demystifying evals for AI agents](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents): several trials per task, regression evals that should pass nearly always, and model graders calibrated against people.
- [Inspect](https://pypi.org/project/inspect_ai/), the evaluation framework of the UK AI Security Institute. It runs the scoring here and writes the logs in `logs/`.

## Architecture

```mermaid
flowchart LR
  R[recorded answers] --> I[Inspect: a scorer per client, 5 epochs]
  I --> L[(logs/*.json.gz)]
  L --> C[rule.py: case by case]
  C --> A[FastAPI]
  A --> P[one page]
  A -. optional .-> M[Model gateway: one sentence]
```

## Stack

| Layer | Choice |
|---|---|
| Scoring | Inspect (`inspect_ai`), run while building |
| Statistics | SciPy `fisher_exact` and `binomtest` |
| API | Python 3.11, FastAPI, Uvicorn |
| Page | Plain HTML, CSS and JavaScript |
| Tests | pytest, ruff |
| Container | Docker |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/three-team-release-check
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m releasecheck
```

Then open http://localhost:8080. `python -m releasecheck.evaluate` scores the recordings again with Inspect.

## Technical details

- **Recorded answers:** a Claude model answered each saved prompt 5 times (`scripts/record.py`, `data/recordings`). Inspect plays them back through a small model provider. The app calls no model for a verdict.
- **Model sentence:** with `LLM_GATEWAY_URL` set, a model may reword the stuck sentence. Code checks the case number, length and wording. The page says who wrote it.
- **Privacy:** the app stores nothing, and a visitor's rule travels with the request.
- **Tests:** the rule, the three releases, the count, the API, and a second Inspect run that must give the same marks.
- **Limits:** answers hardly vary between runs here. With a bad grader the check was right on only 3 of 8 pairs, because a grader that passes almost everything agrees often when a person does too.
- **Assumption:** each client can name its right answers and say how strict it is.
- **Left out:** sign-in, uploads, charts, staffing plans and live model runs, which the one decision does not need.
- **Main choice:** logs are written once and the app reads them with `gzip` and `json`. Running Inspect on each click was not taken, to keep the container small.
- **At ten times the size:** logs would move into a database and be read case by case, not loaded whole into memory.
- **Data and law:** every name is made up. Real client cases and logs would fall under the law for that client's data, which this demo does not assess.
