# Hermetic build replay checker

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://hermetic-build-replay-checker.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

When one source builds into different bytes, a team has to find out why. This app replays
a small recorded build on a second simulated worker and names the cause of a difference.

**Live demo: [hermetic-build-replay-checker.demo.tanglement.ai](https://hermetic-build-replay-checker.demo.tanglement.ai)**

The sources, tools and workers are invented. No real compiler runs.

![Replay table for a build with a timestamp baked into one object](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/hermetic-build-replay-checker/docs/main.webp)

## Try it

1. Press **Hermetic build**. The verdict reads "REPLAYS IDENTICALLY", and the five build steps show matching digests.
2. Press **Timestamp baked into an object**. In the table, `kernel.o` differs with cause `clock`, and the two steps after it are marked downstream. A box below states the reason and the fix.
3. Press **Worker died mid-write**. The linked program's half-written cache entry is rejected, that step is rebuilt, and its digest matches the recording.
4. Tick **use the language model** and **simulate a wrong model answer**, then press **Explain this result**. A canned wrong answer is rejected, and the template text is shown.
5. Press **Run all scenarios**. A table lists the expected and found cause for each scenario.

## What it does

| Part | What it does |
|---|---|
| Scenario buttons | Pick a clean build or one planted defect: timestamp, build directory, link order, different compiler, stale cache, or half-written cache entry |
| Replay table | Recorded and replayed digests, result and cause |
| Finding box | Reason and suggested fix for each step that has a cause |
| Explain | Template text, or a model's wording if a gateway is set up |
| Run all scenarios | Compares the checker's answer with the expected one |

## Why it is built this way

- **The model words the result but does not decide it.** Status and cause come from comparisons in `core.py`. The model's answer appears only in the Explain box. The limit: the defects are planted in a toy build.
- **A cause is found by experiment.** When a step with no cause yet differs although the built files it reads match the recording, it is rebuilt with the clock, build directory or listing order changed, one at a time. The first change that alters the digest names the cause. The limit: a downstream step is not probed, so a second defect there would be missed.
- **A half-written cache entry is not used.** Its content is hashed and compared with the recorded digest, and on a mismatch the step is rebuilt. A stale entry is flagged, but its bytes still go to the link step.
- **The model's text gets a narrow name check.** An answer naming `libfoo.o`, which is not in the build, is replaced by the template. So is one with a cause id such as `stale_cache` that this replay did not find. The limit: meaning is not checked. A wrong sentence about a real step passes.

![Replay table for a stale cache hit](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/hermetic-build-replay-checker/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Static page] --> A[FastAPI app]
  A --> C[core.py: record, replay, probe]
  A --> E[explain.py: template and name check]
  E -->|optional| G[LLM gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11 or newer |
| Web | FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file with an inline script |
| AI | Optional call to an LLM gateway's chat completions route |
| Tests | pytest, with no real model call |
| Container | Dockerfile, Python 3.11 |

## Run it

Needs Python 3.11 or newer. Run from this project's folder.

```bash
pip install -e ".[dev]"
pytest -q
uvicorn replaycheck.api:app
```

Then open http://127.0.0.1:8000.

## Technical details

- **Data:** the build has five steps: three object files, one link and one proof replay. Output bytes are made from hashes, and a planted defect can change what goes into them.
- **Toolchain case:** the compile steps are marked refused because the replay worker's compiler differs from the recorded one. The table still shows the digests that worker produced.
- **Storage:** no database. The replay and its cache are built in memory for each request.
- **Model call:** the gateway receives the findings and an `x-visitor-id` header. The app sends no API key.
- **Failures:** with no gateway set, or a refused connection, the template text is shown. Some odd replies, such as empty (null) content, make the request fail.
- **The score:** expected causes are written in `core.py`. The page's count of "planted defects" includes the clean build.
- **Not included:** real compilers, remote workers, a shared cache, importing your own build.
