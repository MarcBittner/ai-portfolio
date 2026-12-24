# Drone radar field test desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://drone-radar-field-test-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A team that protects vehicles from small drones has to pick a radar, then prove that it sees a
drone early enough to act. This desk turns what operators say into requirements, compares three
radars on paper, and checks one of them against flight test results.

**Live demo: [drone-radar-field-test-desk-demo.tanglement.dev](https://drone-radar-field-test-desk-demo.tanglement.dev)**

The radars, requirements and flights are invented.

![Requirements and the comparison of three radars](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/drone-radar-field-test-desk/docs/main.webp)

## Try it

1. Read **2. Trade study: three candidate radars**. Radar A passes the five requirements on paper. The other two each miss at least one.
2. Read the table under **3. Flight test of Radar A: does it do what the paper says?**. The open field is verified. The treeline and crossing flights failed, and **Findings for engineering** names who should act.
3. Set **Warning time (s)** to 180 and press **Update requirements**. No candidate meets all five now.
4. Set **Warning time (s)** back to 60 and press **Update requirements**. In **Flight log**, change `open,3000,60,57` to `open,3000,5,5` and press **Analyse flights**. Five hits out of five is not enough data to pass.
5. Press **Restore sample log**, then open **Model export (SysML v2 style text)** to see the requirements and the flights that test the first one.

## What it does

| Part | What it does |
|---|---|
| What the operator needs | Seven inputs, turned into five requirements with the operator's words beside them |
| Trade study | Pass or fail for each radar on each requirement, with the figure behind it |
| Flight test of Radar A | A verdict per flight condition, and a chart of predicted against flown |
| Findings for engineering | What went wrong, and which team owns it |
| Update for the customer | A plain text summary of results and actions |

## Why it is built this way

- **The required range follows from the operator's needs.** It is drone speed times warning time, plus the keep-out distance. Drone speed, warning time and keep-out distance set the range that both the comparison and the flight verdicts are judged against. The other four inputs do not change the verdicts. It assumes a drone that flies straight in at constant speed.
- **A few lucky passes do not close a requirement.** A result is verified only when the low end of its 90% interval reaches 80% detection. This is judged on one log row, so weak results further out do not change it.
- **A pass is not guessed from shorter flights.** With 100 hits out of 100 at 1000 m and nothing flown at the required range, the result is "Not enough data". A fail can be called from closer in, because more distance does not help a radar.
- **Flights measure the real signal loss.** The desk finds the extra loss that best explains the hits and misses, which came to 15 dB behind the treeline against 6 dB planned. The fit is only as good as the radar formula, and it is skipped when the drone is too slow to be seen.

![Flight results against the prediction, with findings for each team](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/drone-radar-field-test-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Web page] -->|needs| P["/api/plan"]
  B -->|needs and flight log| T["/api/test"]
  P --> R[Radar range formula]
  T --> V[Intervals, loss fit and verdicts]
  V --> R
  V --> O[Findings, customer update, model export]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Uvicorn, Pydantic |
| Maths | The Python standard library |
| Page | One static HTML file with inline script and SVG charts |
| Data | A sample log in `src/radardesk/analysis.py`, no database |
| Tests | pytest with the FastAPI test client |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/drone-radar-field-test-desk
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
python -m pytest
uvicorn radardesk.api:app --port 8080   # http://localhost:8080
```

## Technical details

- **Radar formula:** the radar range equation for a Swerling 1 target and one coherent dwell, with a false alarm probability of 1e-6. The slowest visible speed is three Doppler bins of ground clutter. The fastest comes from the pulse rate.
- **Statistics:** Wilson 90% intervals, and a maximum likelihood fit of the loss in 0.1 dB steps from -10 to 30 dB.
- **Flight log:** four columns, at most 500 rows. A row with an unknown condition, more hits than looks or a range outside 100 to 50000 m is refused with its line number.
- **Privacy:** nothing is stored. Each request carries its own needs and log.
- **Limits:** only Radar A has flights. The model export is plain text and has not been checked in a SysML tool.
- **Tests:** the range equation, recovery of a known loss, the verdict rules and refused input.
- **Not included:** false alarm analysis, multipath, tracking over several looks, and other sensors.
