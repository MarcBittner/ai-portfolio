# Pointing budget desk for a spacecraft tracking payload

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://pointing-budget-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License](https://img.shields.io/badge/license-proprietary-lightgrey)](LICENSE)
![Python 3.11](https://img.shields.io/badge/python-3.11-3776ab)
![FastAPI](https://img.shields.io/badge/FastAPI-009688)

A systems engineer for an optical tracking payload has to show that the line of sight stays on an object, while the spacecraft it rides on keeps changing. This app takes a new interface revision from the bus team, recalculates the pointing error budget, and shows which requirements break, what a design change costs in mass and power, and what to answer at the next interface meeting.

**Live: https://pointing-budget-desk-demo.tanglement.dev**

All spacecraft, values and test results are invented.

![pointing budget desk with three requirements failing after a bus interface revision](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/pointing-budget-desk/docs/screenshot.webp)

## Try it

1. The page opens on **Bus ICD revision B received. 3 requirements failing**. Under **Pointing error budget** the 3 sigma error is 85.5 urad against 80.0 urad allowed, and the jitter term is the largest.
2. Set **Fine steering mirror loop** to **500 Hz bandwidth**, **Vibration isolator** to **Passive isolator** and **Telescope mount** to **Low expansion composite**. The requirements pass at 22.9 kg and 78 W.
3. Press **Load hardware-in-the-loop results**. SUB-TRK-01 fails: tracking loop latency is 12 ms against 10 ms. **Test anomalies** compares predicted with measured.
4. Set **Tracking processor** to **Edge GPU**. The requirements pass again, at 23.7 of 24 kg and 94 of 95 W.
5. Press **Write the note**. You get a recommendation, the interface changes, the design changes and the open items. **Start over** resets the case.

## Screens

The app is one page with these parts.

| Part | What it does |
|---|---|
| Case controls | Load the baseline or revision B, load test results, set range, crossing speed and five design options |
| Pointing error budget | Three bias terms and two random terms, each tied to the interface value or part that drives it |
| Requirements and verification | A flowdown from the mission line to system and subsystem lines, with value, limit, method and pass or fail |
| Interface control | Seven values shared with the bus and guidance teams; type a counter offer to test it |
| Cue to fine track | The acquisition timeline: slew, scan, confirm, hand off |
| Technical interchange note | A text summary of the decision for the next review |

## Why it is built this way

- **Each number traces to an interface or a part.** The budget table names what drives a term. The limit is that the terms are first order and the list is short: there is no optics or control simulation behind them.
- **The same functions give the screen and the note.** The note calls the requirement check the page calls, so they agree for one case. It does not record who approved it.
- **A test result replaces the prediction.** With test results loaded, latency and jitter rejection use the measured values, and the requirement line says so. The results here are two invented correction factors.
- **A fix shows its price.** Each design option carries mass and power, and both are requirements against the interface allocation. Cost and schedule are not modelled.

![acquisition timeline and test anomalies, predicted against measured](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/pointing-budget-desk/docs/hardware-test.webp)

## Architecture

```mermaid
flowchart LR
  P[One HTML page] -->|interface values, design, case| A[FastAPI]
  A --> R[requirements.py: flowdown and pass or fail]
  A --> N[review.py: interchange note]
  R --> M[model.py: budget, timeline, mass and power]
  N --> R
  A --> M
```

## Stack

| Layer | Choice |
|---|---|
| Analysis | Python 3.11 standard library |
| API | FastAPI with Pydantic range checks |
| Screen | One HTML file with plain JavaScript |
| Tests | pytest |
| Packaging | One Dockerfile on `python:3.11-slim` |

## Run it

Needs Python 3.11 or newer. Run from this folder.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn pbd.api:app --port 8080
```

Then open http://localhost:8080. API docs are at `/docs`.

## Technical details

- **Budget rule:** 3 sigma total is the sum of the bias terms plus three times the root sum square of the random 1 sigma terms. The allowed angle is the beam half angle of 30 urad plus the half angle of a 2 m object at the chosen range.
- **Lag:** target angle rate times loop latency, with 20 percent left after rate feed-forward.
- **Jitter:** bus jitter, times the isolator factor, times a first order rejection for the mirror bandwidth.
- **Detection:** signal to noise falls with the square of range and rises with aperture area.
- **State:** each request carries the whole case. The server stores nothing.
- **Privacy:** no sign in, no cookies, no personal data.
- **Not included:** orbit propagation, a real attitude simulator, thermal analysis, and any link to real flight hardware. No language model is used.
