# Sprinkler hydraulic design checker

[![run it locally](https://img.shields.io/badge/run_it-locally-1f6feb)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A fire sprinkler designer needs to know whether the water supply can feed a pipe layout.
This app turns a short description, or a simple drawing file, into a plan, calculates the
pressure it needs, and suggests larger pipes where that helps.

No public demo is running at present, so start it on your own machine with **Run it** below.

All layouts are invented and the tables are illustrative demo values. This is not a code compliance tool.

![A sprinkler plan with the checks beside it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/sprinkler-hydraulic-design-checker/docs/main.webp)

## Try it

1. Start the app, open port 8080 of your machine and press **Office floor: pipe too small**. A plan appears with the checks beside it, and **Pipe velocity at most** 20 ft/s shows FAIL.
2. Press **Suggest fixes**. A table lists each pipe made one size larger, with the pressure then needed and the supply margin.
3. Press **Apply these sizes to the drawing**. The checks are calculated again and pass.
4. Press **Storage room: heads too far apart**, then **Suggest fixes**. No pipe change is proposed, because each head covers too much floor.
5. Open **Drawing round trip (DXF)**, press **Export current layout**, then **Import and check**. The layout is read back and calculated again.

## Screens

| Screen | What it does |
|---|---|
| Design | Description, plan view, hazard and water supply fields, checks and suggested fixes |
| Drawing round trip (DXF) | A panel on Design that exports the layout as DXF text and imports it |
| Eval | **Run eval** shows offline test results for the rules, the checks and the drawing file |

## How the AI is kept honest

The model is optional. Tick the box beside **Build layout and check it** to use it.

- **The arithmetic is code.** Pressure, flow and speed come from `hydraulics.py`, which calls no model. The limit is that it handles branching pipe trees with demo tables, not loops.
- **The text rules win a disagreement.** Where the model and the rules read a field differently, the rule value is kept. A rule that misreads the text still wins.
- **Review wording is screened for new numbers.** A reply with a figure that is not in the computed facts gives way to a template built from those facts. The screen compares plain digits, so signs, exponents, leading points, thousands commas and number words slip by, and the digits 0 to 4 pass.
- **It runs without a model.** With no gateway set, a rule parser and a template built from the facts do the work. If you tick the model box then, the page says the model was not used.

![A table of suggested pipe size changes](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/sprinkler-hydraulic-design-checker/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> P[Rule parser]
  A --> H[Hydraulic solver]
  A --> F[Fix search]
  A --> X[DXF reader and writer]
  A -.optional.-> G[LLM gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 and FastAPI, served by Uvicorn |
| Page | One static HTML file with an SVG plan view |
| Model | A gateway named by `LLM_GATEWAY_URL`, optional |
| Tests | pytest, plus an offline eval |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/sprinkler-hydraulic-design-checker
pip install -e ".[dev]"
pytest -q
python -m shdc.evals
uvicorn shdc.api:app --port 8080
```

## Technical details

- **Method:** Hazen-Williams friction with C set to 120, added lengths for elbows and tees, 0.433 psi per foot of rise, and heads that flow by K times the square root of pressure.
- **Remote area:** heads ranked by distance from the riser along the pipe, fittings counted, taken until the hazard class's design area is covered or no heads are left.
- **Checks:** supply margin (a warning under 5 psi), pipe speed, a 175 psi ceiling and floor area per head.
- **Fix search:** enlarges the fastest pipe that is over the speed limit and below the largest size. With none, and the supply failing, it enlarges the pipe losing the most pressure to friction. It stops after 12 steps at most.
- **Drawing format:** ASCII DXF with `PIPE-<size>` lines, `HEAD-K` circles, a `SOURCE` point and optional fitting points.
- **Limits:** the description rules know a narrow set of phrases. A fraction such as 3/4 inch can be misread, so compare what the page shows with what you wrote.
- **Eval:** its descriptions were written by the author of the parser, so it guards against regressions and says nothing about unseen wording.
- **Data:** the server writes nothing to disk and has no database.
