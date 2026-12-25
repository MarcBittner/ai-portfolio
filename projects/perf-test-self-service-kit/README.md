# Self-service performance test kit

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://perf-test-self-service-kit.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/python-3.11%2B-blue)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A service can get slower and still pass its speed limit, and nobody notices until users do. This
app writes a speed test from a short description, and shows how a run is compared with earlier
ones.

**Live demo: [perf-test-self-service-kit.demo.tanglement.ai](https://perf-test-self-service-kit.demo.tanglement.ai)**

All services, runs and figures are invented.

![A run that passes its threshold but fails against its baseline](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/perf-test-self-service-kit/docs/main.webp)

## Try it

1. Press **1. Analyze a routine change**. The run passes, with its chart, checks and a note for the merge request.
2. Press **2. A regression the threshold misses**. The run fails against its baseline, while a check of the threshold alone says pass.
3. Press **3. Noisy baseline: should it fail?**. It does not fail.
4. Press **4. Generate a k6 test from plain English**. You get the values read from the description, a k6 script and a CI job. Then press **Try an incomplete description** to see it refused with reasons.
5. Open **Ask the paved road** and press **Noisy results**. The answer quotes a guidance section.

## What it does

| Part of the page | What it does |
|---|---|
| Analyze a run | A verdict for one of five invented runs, with the chart, checks, load ramp and note |
| Generate a test | Turns a description into a k6 script and a CI job |
| Ask the paved road | Searches eight short guidance sections and shows the closest ones |
| Eval | Scores the verdicts on generated runs, and the generator and search on fixed examples |

## How the AI is kept honest

- **Code decides the verdict.** A run fails on a broken threshold, or when its p95 is well above the median of earlier runs compared with their spread. The optional model has no part in the verdict.
- **A model's note sentence is added after code's note.** It is dropped unless it names the service and uses no new digits, and a word list rejects some sentences that point the wrong way. A wrong sentence can still pass.
- **A model's answer is checked against its sources.** It must cite a section it was given and use no new digits. A reply that cites no given section is swapped for the closest section. The wording is not checked further.
- **A script needs an endpoint, a rate and two limits.** The parser is fixed code with no model.

![The values read from a description and the lint of the script](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/perf-test-self-service-kit/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> R[Invented runs]
  R --> V[Verdict rules]
  A --> G[Script and CI job generator]
  A --> S[Guidance search]
  A -.->|optional wording| M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file with its script inline |
| Output | k6 script and CI job as text |
| Search | BM25 written with the standard library |
| Model | An optional chat completions gateway, set by `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer and Git.

```bash
git clone --depth 1 https://github.com/MarcBittner/ai-portfolio.git
cd ai-portfolio/projects/perf-test-self-service-kit
./run.sh setup
./run.sh test
./run.sh eval
./run.sh serve
```

Then open http://127.0.0.1:8087.

## Technical details

- **Verdict rules:** a broken p95 or error threshold fails. A rise of 15% or more that is at least 3 deviations fails. A rise of 5% or more warns at 3 deviations or more and is called inconclusive below that. When p95 has not risen that much, little headroom above the target load warns.
- **Data:** runs are generated from a scenario and a seed, with 12 baseline runs each.
- **The score:** the scenarios and rules were written together, so it guards against regressions only. The lint checks the generator's own output.
- **Limits:** the parser is tied to the sample's phrasing.
- **Privacy:** there is no sign-in.
- **Not included:** no load is generated here and no pipeline is run. You run the script with k6 yourself.
