# Thinning machine release desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://thinning-machine-release-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Forestry machines that thin a stand can measure each tree with cameras, and a wrong diameter
can mark the wrong tree. This app helps an engineering lead decide whether a new release is safe
in field conditions, which machines can take it and whether the season's work fits.

**Live demo: [thinning-machine-release-desk-demo.tanglement.dev](https://thinning-machine-release-desk-demo.tanglement.dev)**

The machines, units, stems and teams are invented.

![The machines with their diameter error and the work each needs](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/thinning-machine-release-desk/docs/main.webp)

## Try it

1. Open the address. **In the woods** lists eight machines, their diameter error and what each one needs.
2. Press the row for FB-03. In the stem panel, the hand tape says 16.0 in and release 3.0 reads 11.5 in. Set **Read with** to **release 3.1** and compare.
3. Press **Release check**. Candidate 3.1 passes and shows a three week rollout. Pick 3.2 and it is held, with the conditions where it fails.
4. Press **Season plan**. Move **Held for long-term work** to 0%, then 60%. Late partner commitments go from 0 to 5.
5. Press **Leadership note**, then **Write the weekly note**.

## Screens

| Screen | What it does |
|---|---|
| In the woods | Diameter error per machine against hand-taped stems, and a sketch of one stem |
| Release check | Runs a candidate on check plots in five field conditions, and plans a rollout if it passes |
| Season plan | Team load, finish week for each piece of work, and the effect of hires |
| Leadership note | The week's facts and the decision being asked for |

## How the AI is kept honest

A model writes the decision being asked for. Code computes the measurements, the gate and the plan.

- **A release is judged condition by condition.** Each of five conditions must meet four error rules. The limit: a real site has more conditions.
- **A diameter can be withheld.** Release 3.1 reports no number when its fit covers under 62 degrees of bark. The limit: a confident wrong fit can still get through.
- **Some machines wait.** A camera that has drifted over 2 percent or an upload backlog of over 24 hours keeps a machine out of the rollout. The limit: other faults do not.
- **Some unsupported drafts are replaced.** A draft gets fixed text instead if it has an unlisted number standing alone, or an unlisted id of two capitals, a hyphen and two digits. The limit: numbers written as words and most of the reasoning are not checked.
- **The measurement is computed from points.** Release 3.0 fits one circle to each slice. Release 3.1 first drops points off the bark. The limit: the points are generated and show the method, not field accuracy.

![The release check table for a candidate](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/thinning-machine-release-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> F[Invented machines and stems]
  F --> V[Circle fitting]
  A --> P[Season scheduler]
  A --> N[Note writer and check]
  N -->|optional| M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Pydantic |
| Geometry | Hand written in Python: least squares, random samples, Gauss-Newton |
| Page | Plain HTML, CSS and JavaScript |
| AI | A model gateway set by `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or later.

```bash
cd projects/thinning-machine-release-desk
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn thinrelease.api:app --port 8080
```

Open http://127.0.0.1:8080. Without `LLM_GATEWAY_URL` the note is fixed text.

## Technical details

- **Rules.** Average error within 0.5 in, 9 in 10 measured stems within 1.5 in, at most 15% not measured and at most 6% on the wrong side of the 16 inch limit.
- **Plan.** A 20 week season, six teams and nine pieces of work. New hires start in week 5.
- **Note limit.** The server asks the model at most 120 times an hour, then uses the fixed text.
- **Privacy.** With the model on, the week's facts and your network address go to the gateway.
- **Not included.** Real camera input, real machines, sign-in and saved plans.
