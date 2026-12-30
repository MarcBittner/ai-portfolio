# FMS leg verification desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://fms-leg-verification-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

When a test fails on a lab bench, the team has to know whether the software or the bench is at fault,
and whether the tests that pass prove enough. This app computes the lateral legs of a route, runs
requirement-based tests on a simulated bench, and checks decision coverage.

**Live demo: [fms-leg-verification-desk.demo.tanglement.ai](https://fms-leg-verification-desk.demo.tanglement.ai)**

All waypoints, requirements and builds are invented and the bench is simulated in software. It is not for
navigation and is not certification evidence.

## Try it

Press **Take the tour**, or:

1. Under **Route and turns**, press **Compute legs**.
2. Choose build **1.5 (candidate)** and press **Run tests**. TC-04 and TC-05, the turns across north, fail.
3. Choose build **1.4** and a frozen position source, then run again. The affected tests show BENCH, not FAIL.
4. Press **Check coverage**, then **Add the missing test case**. Coverage goes from 3 of 4 conditions to 4 of 4.

## What it does

| Part | What it does |
|---|---|
| Route and turns | Great circle distance and course per leg, turn angle, turn radius with a 25 degree bank limit, fly-by turn start |
| Requirement tests | Eight requirements traced to tests, a result and cause per test, CSV download |
| Decision coverage | Unique-cause MC/DC pairs for the waypoint sequencing decision, and the case that is missing |

## Run it

Needs Python 3.11 or newer. Run these from this project's folder.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn legdesk.api:app --app-dir src --port 8080
```

## Technical details

- **Privacy:** no accounts and no cookies. Nothing you enter is kept.
- **Geometry:** spherical earth, radius 3440.065 NM. No ellipsoid, wind or vertical path.
- **Candidate build:** 1.5 carries one deliberate fault: it does not wrap the turn angle across north.
- **Bench fault:** a test is marked BENCH when the inputs that reached the code differ from the test case.
- **Coverage:** one decision is analysed. A real project measures every decision with a qualified tool.
- **Not included:** real avionics hardware, ARINC 424 navigation data, datalink, and sign in.
