# Store wave go or no-go desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://store-wave-go-no-go-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A program lead taking new checkout and inventory software out to many stores has to say whether
the pilot goes, what a slipped date costs, and what leadership must decide. This app works that
out from one dependency plan and writes the status report from the same numbers.

The program, vendors, defects, dates and store counts are invented. Nothing is connected to a real system.

**Live demo: [store-wave-go-no-go-desk.demo.tanglement.ai](https://store-wave-go-no-go-desk.demo.tanglement.ai)**

## Try it

1. Read the call: the pilot is NO-GO and each failed gate says why.
2. Set a slip on a milestone. On the critical path it moves the pilot date; with float it does not.
3. Apply recovery options; each shows the days it saves.
4. Close the critical defects and record the sign-offs until the call reads GO.
5. Copy the executive status report, or show the plan as CSV.

## How it works

- `data.py` holds the invented plan, recovery options, defects and sign-offs.
- `core.py` schedules each milestone after what it waits on, traces the critical path, checks the four
  release gates and writes the report.
- The browser sends its choices with every request, so nothing is stored.
- Limits: one made-up program, working days without holidays, no project tracker or test tool connector,
  and a closed defect unblocks a fixed number of test cases.

## Run

```
pip install -e '.[dev]'
pytest
uvicorn wavegate.api:app --app-dir src --port 8080
```
