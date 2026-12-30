# Test stand run review desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://test-stand-run-review-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![NumPy](https://img.shields.io/badge/NumPy-013243?logo=numpy&logoColor=white)](https://numpy.org/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://sqlite.org/)

After a test-stand run, an engineer has to look through the sensor data, decide what is real, and
know which hardware it happened to. This demo does that on one screen.

**Live demo: [test-stand-run-review-desk-demo.tanglement.dev](https://test-stand-run-review-desk-demo.tanglement.dev)**

All data is made up. No real company, rig or part is shown.

## Try it

1. Run **R-102** is open. Two checks failed. Read them beside the charts.
2. Press **Confirm** on the vibration finding. The unit is held.
3. Under **Unit record**, press **Receive design release BRG-310 rev D** to see which installed part is now built to an old revision.
4. Under **Review note**, press **Sample draft with two planted errors**, then **Check the note**.

## What it does

| Part | How |
|---|---|
| Run checks | Limits, lost samples, drift against a reference run, and vibration orders from an FFT (NumPy) |
| Decisions | Confirm or dismiss each finding; a dismissal needs a reason; a confirmed high finding holds the unit |
| Traceability | Recursive SQL over the as-built parts: what is inside a unit, its inspections, other units sharing a lot |
| Design revisions | Installed revision against the released one, before and after a new release |
| Note check | Every figure and identifier in a note must exist in the computed record. It does not judge the wording |

The page calls no language model. The sample draft is written by the program to stand in for one.
The check matches values, not their place in a sentence: a real figure used for the wrong thing passes.

## Run it

```
pip install -e ".[dev]" && pytest -q
uvicorn runreview.api:app --port 8080
```

Guides can be replayed with **Guided tour**. **Start over** clears your decisions.
