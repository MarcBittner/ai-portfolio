# Finishing cell recipe promoter

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://finishing-cell-recipe-promoter-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A robotic sanding cell is tuned on a customer's factory floor, and the lesson then has to
reach the next customer. This app turns floor complaints into defined problems, judges
tuning runs, and says which site fix is ready to become a setting for the platform.

**Live demo: [finishing-cell-recipe-promoter-demo.tanglement.ai](https://finishing-cell-recipe-promoter-demo.tanglement.ai)**

All sites, notes and readings are invented.

![Floor notes turned into problem classes, and the site runs with their verdicts](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/finishing-cell-recipe-promoter/docs/main.webp)

## Try it

1. Press **Define the 7 floor notes**. Each remark from the floor gets a status, a problem class where one fits, and a next step. "Can the robot make the whole plant run better?" is marked split first.
2. Replace the sentence in the box below with "The cycle is eleven minutes" and press **Define it**. It is marked measure first, because it holds no digit.
3. Press **Check the 6 site runs**. Each run shows its change from the platform recipe and a verdict. The run with 3 parts is marked insufficient.
4. In the second box, one reading is 1.7 against a limit of 1.6. Press **Judge these parts** to see it fail. Change 1.7 to 1.6 and press again to see it pass.
5. Press **Decide what to promote**. Lower force and finer grit on aluminum castings are marked promote, because two sites passed with close values. The carbon composite and steel rows stay local.

## What it does

| Part | What it does |
|---|---|
| What the floor said | Marks each note ready or measure first with a problem class, or split first with none |
| Did the tuning run meet the acceptance standard? | Marks each run pass, fail or insufficient, and judges readings you type |
| What goes back into the platform | Marks settings that passing runs changed as promote, diverge or stay local, and a material with no such run as stay local |

## Why it is built this way

- **A problem needs a number before anyone builds.** A note with no digit is not marked ready. The limit: the check is for a digit, so "since the 2nd shift" counts as a number.
- **A run is judged on its worst part.** Each material has a fixed Ra limit and needs 5 parts. An average inside the limit does not rescue one rough part. The box for your own readings judges aluminum castings only, and silently drops entries such as "1.7um" that are not positive numbers.
- **A site fix needs a second site.** A setting is marked promote when passing runs from at least two sites changed it and each value is within 15% of the median. With two such sites and values further apart, it is marked diverge. Settings are compared one at a time, and the sample data has no diverge case.
- **No model writes a verdict.** Keyword patterns sort the notes and arithmetic judges the runs, so the same input gives the same answer. The limit: a complaint worded outside the patterns is marked split first.

![Which settings are marked for promotion, with the sites and the reason](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/finishing-cell-recipe-promoter/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[One page in the browser] --> A[FastAPI app]
  A --> P[problems.py: note rules]
  A --> T[tuning.py: verdict]
  A --> R[promote.py: promotion rule]
  R --> T
  T --> D
  A --> D[data.py: notes, runs, limits, recipe]
  R --> D
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, Pydantic, Uvicorn |
| Page | One HTML file with its own inline script |
| Data | Python lists and dictionaries in `data.py`, with no database |
| Tests | pytest with the FastAPI test client |

## Run it

Needs Python 3.11 or newer and a clone of this repository.

```bash
cd projects/finishing-cell-recipe-promoter
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn finishcell.api:app --port 8080
```

Then open port 8080 on your machine.

## Technical details

- **Privacy:** there is no sign-in. A typed note or reading is sent to the server to be judged and is not saved.
- **API:** `/api/notes`, `/api/runs` and `/api/promotion` read the sample data. `/api/note` and `/api/tune` take JSON. `/health` answers with a status of ok.
- **Limits:** a typed note must be 10 to 400 characters. The page reports a longer one with the message for a short one. An empty readings box, or one with no positive number or more than 50, shows "undefined". Use a decimal point, because a comma separates readings.
- **Data:** seven notes, six runs, four sites and three materials, written by hand in `data.py`.
- **Tests:** they cover the note rules, the verdict at the limit, the promote and stay local decisions, and the API.
- **Not included:** no model, no database, no link to a robot or gauge. A row marked promote does not change the platform recipe.
