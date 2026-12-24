# Thinning machine release desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://thinning-machine-release-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Forestry machines that thin a stand can carry cameras and a small computer that measure each tree. A wrong
diameter can mark the wrong tree. This app helps the person who runs engineering decide three things: is a
new release safe in real field conditions, which machines can take it, and can the teams finish the season's work.

**Live demo: [thinning-machine-release-desk-demo.tanglement.dev](https://thinning-machine-release-desk-demo.tanglement.dev)**

The machines, units, stems and teams are invented.

![Eight machines on four thinning units with their diameter error and the work each needs](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/thinning-machine-release-desk/docs/screenshot.png)

## Try it

1. Open the address. **In the woods** lists eight machines, their diameter error and what each one needs.
2. Press the row for **FB-03**. Under **as the camera saw it**, move **Stem on the check plot**. Then set **Read with** to **release 3.1** and compare the two readings with the hand tape.
3. Press **Release check**. Candidate **3.1** passes and shows a three week rollout. Pick **3.2** and it is held, with the conditions where it fails.
4. Press **Season plan**. Move **Held for long-term work** to 0%, then to 60%, and watch partner commitments and long-term items run late. Add hires under **Data**, **Embedded** and **Vision**.
5. Press **Leadership note**, then **Write the weekly note**.

## Screens

| Screen | What it does |
|---|---|
| In the woods | Error per machine against hand-taped stems, and the fault to fix |
| Release check | Runs a candidate on check plots in five field conditions, then plans the rollout |
| Season plan | Team load, finish week for each piece of work, the effect of hires |
| Leadership note | The week's facts, and the one decision being asked for |

## Why it is built this way

- **The measurement is computed from points.** Each stem is a slice of depth points. Release 3.0 fits one circle to them. Release 3.1 first drops points off the bark. The limit: the points are generated, so they show the method and not real field accuracy.
- **A release is judged condition by condition.** An average can hide a failure in dust or brush. The limit: five conditions are modeled, and a real site has more.
- **A diameter can be withheld.** Release 3.1 reports no number when it sees under 62 degrees of bark. The limit: a confident wrong fit can still get through.
- **Rollout skips machines with a fault.** A camera that needs calibration or a long upload backlog waits. The limit: these two faults are the ones it knows.
- **The model writes a short ask, and code checks it.** A draft with a number or machine outside the facts is replaced by a fixed sentence. The limit: the reasoning in the draft is not checked.

![A stem slice with the points used for the fit, the fitted circle and the two diameters](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/thinning-machine-release-desk/docs/stem.png)

## Architecture

```mermaid
flowchart LR
  UI[Browser page] --> API[FastAPI]
  API --> V[vision: fit a circle to a stem slice]
  V --> F[fleet: score machines and releases]
  API --> P[plan: schedule the season]
  F --> B[brief: facts]
  P --> B
  B --> M[Model gateway]
  M --> C[Checks]
  C --> UI
```

## Stack

| Part | Choice |
|---|---|
| Server | Python, FastAPI, Pydantic |
| Geometry | Standard library only: least squares, random sample consensus, Gauss-Newton |
| Page | Plain HTML, CSS and JavaScript |
| Model | A shared model gateway, set by `LLM_GATEWAY_URL` |

## Run it

Needs Python 3.11 or newer.

```bash
pip install -e ".[dev]"
uvicorn thinrelease.api:app --port 8080
pytest -q
```

Without `LLM_GATEWAY_URL` the leadership note uses the fixed sentence.

## Technical details

- **Data.** Points come from a seeded generator, so a run repeats. Check plots hold 60 stems per machine and 15 per machine in each release condition. The diameter limit is 16 inches.
- **Gate.** Average error within 0.5 in, 9 in 10 stems within 1.5 in, at most 15% not measured, at most 6% on the wrong side of the limit.
- **Schedule.** A team splits each week between partner work and long-term work. One job takes at most three people a week. New hires start in week 5 and reach full speed by week 8.
- **Limits.** The note is limited to 120 model calls an hour. Nothing you enter is stored.
- **Not included.** No real camera input, no stereo matching, no species detection, no over the air update.
- **Tests.** The circle fit, which release passes, the rollout exclusions, the schedule trade and the note checks.
