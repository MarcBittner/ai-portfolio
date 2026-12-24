# Running a detection model over many images on unreliable GPUs

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://vision-batch-inference-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

Teams that run image models in bulk pay for rented GPUs that can be taken back mid-job. This
demo processes camera frames through such failures, stores the results and shows where the
GPU time and money went.

**Live demo: [vision-batch-inference-desk.demo.tanglement.ai](https://vision-batch-inference-desk.demo.tanglement.ai)**

The frames are invented. GPU time and faults are simulated. The detectors work on the pixels, and the larger one also reads the frame's lighting label.

![A batch run with its counts and one bar per GPU](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/vision-batch-inference-desk/docs/main.webp)

## Try it

1. Press **Run on a fresh job**. The counts show reclaimed GPUs, a storage retry, three corrupt files set aside and 477 frames processed.
2. Press **Run the same job again**. The 477 good frames are skipped as already done.
3. With `detector-large` selected, set **Batch** to 64 and run a fresh job: a batch runs out of memory and is halved. Untick `prefetch`, run another fresh job, and compare the rows in the report table.
4. Press **Find the cheapest pool** to compare a fixed set of GPU counts and batch sizes against your deadline, planned without faults.
5. Press **pedestrians at night** to see the filter and the first matching frames. Then press **Run the evaluation**.

## What it does

| Part | What it does |
|---|---|
| Run the batch | Splits the frames into shards, leases them to GPUs and retries failures |
| GPU time and cost report | Shows utilisation, waiting, loading, wasted and idle time, and cost |
| Ask the results for a view | Turns a sentence into a filter over the stored results |
| Which model is good enough? | Compares two detectors by class and by lighting, with a pass or fail check |

## How the AI is kept honest

The two detectors are simple colour-mask code, not neural networks. A language model is optional and only reads your question; rules do it without one.

- **A reply is used only when its object, lighting and camera equal what word rules read from your sentence.** The limit: the model cannot fix a sentence that the rules misread.
- **A rerun skips stored results.** Each result is keyed by frame, model version and a hash of the pixels. The limit: results live in memory, so a restart loses them.
- **Each batch is saved as it finishes.** After a reclaim, saved batches stay, and the last one is sent again and ignored as a duplicate. The limit: this needs the `checkpoint each batch` box ticked, and the reclaims are scripted.
- **A batch that does not fit in memory is halved.** With Batch at 64, the large detector's shards of 32 frames run as batches of 16. The limit: memory use is a formula, and a model too large even for one frame makes the run hang.

![Frames matching a request, with their boxes](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/vision-batch-inference-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI app]
  A --> P[Pipeline on a virtual clock]
  F[Invented frames] --> P
  P --> M[Model registry]
  P --> S[In-memory result store]
  A --> Q[Question to filter] --> S
  Q -->|optional| G[Model gateway]
  A --> E[Evaluation]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file with its own script |
| Store | A small document store in memory, with Mongo-style filters |
| Model | Optional gateway, set by `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/vision-batch-inference-desk
./run.sh setup
./run.sh test
./run.sh eval
./run.sh serve
```

Then open http://localhost:8141 in a browser.

## Technical details

- **Data:** 480 seeded frames from four cameras, in day, night and fog, with true boxes for vehicles, pedestrians and signs. Three files are corrupt.
- **Evaluation:** on these frames the small detector finds the daylight objects and none at night or in fog. The frames and detectors were written together, so the scores say nothing about real images.
- **Cost:** each simulated frame stands for 25 real ones, and a GPU hour costs $0.80. These are illustrations.
- **Your own model:** register a class with a `spec` and a `predict` method that returns results shaped like the built-in ones, and the pipeline, store and cost report take it. It has to fit on one GPU, or the run hangs.
- **Question rules:** they match word patterns, and some match inside other words, so "knight" reads as night. Phrases such as "below 0.5" or "unsure" set a confidence limit.
- **Limits:** the server keeps 20 jobs and drops the one used longest ago.
- **Privacy:** there is no database. When a gateway is set, it receives your question and the caller's network address as the server sees it.
- **Model replies:** with no gateway set, the rules answer. Some gateway failures and unexpected replies can still cause an error.
- **Tests:** pytest covers the pipeline, the store, the question rules, the reply check, the evaluation and some of the web routes.
- **Not included:** no real GPU, cluster, object storage or database server.
