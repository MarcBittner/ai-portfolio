# Affected test merge desk: what must run, and may it merge

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://affected-test-merge-desk.demo.tanglement.ai)
![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)

Edit files in a small monorepo, as an engineer or a coding agent. The desk picks the tests the change
reaches, reuses results whose inputs did not change, spreads the rest over machines and says whether it
may merge.

**Live demo: [affected-test-merge-desk.demo.tanglement.ai](https://affected-test-merge-desk.demo.tanglement.ai)**

All code, timings and test history are invented.

## Try it

Press **Start the tour**.

## What it does

| Part | What it does |
|---|---|
| Test selection | Follows dependencies from each edited library to every test that uses it |
| Cache | Fingerprints each test's inputs; an unchanged fingerprint reuses the result from main |
| Flaky tests | A test that both passed and failed on identical inputs runs but cannot block |
| Machines | Longest test first onto the least loaded machine |
| Merge gate | A failure blocks; an agent editing `ci/` or `deploy/`, or refused access, waits for a person |

## What is real

The selection, fingerprints, packing and gate are computed on each request. No test is executed and no
sandbox is started: results, timings and the sandbox rules are fixed examples. Nothing typed is stored.

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/affected-test-merge-desk
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn mergedesk.app:app --port 8080
```
