# Image model regression gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://image-model-regression-gate-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![NumPy](https://img.shields.io/badge/NumPy-013243?logo=numpy&logoColor=white)](https://numpy.org/)

A team that serves image models wants to merge a speed-up. The pictures change a little on every
model and GPU type, and a pixel check cannot say whether they got worse. This gate decides, spends
GPU time only where the answer is open, and shows what can still ship when a part is bad.

**Live demo: [image-model-regression-gate-demo.tanglement.dev](https://image-model-regression-gate-demo.tanglement.dev)**

The models, prices, traffic and step times are invented. The pictures come from a small diffusion sampler that runs on the server.

![The verdict and the grid of models and GPU types after eight seeds](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/image-model-regression-gate/docs/screenshot.png)

## Try it

1. Press **Reset sample data**. After eight seeds two pairs are blocked. One is "text-to-image base" on the T4, where the pixel check sees no change.
2. Under its pictures press **Look further for a broken picture**. The first eight look fine. Seed 280 is black.
3. Press **Run until decided**. Open pairs get more seeds. Five pairs end up blocked, for well under half the GPU time of a fixed plan.
4. Press **Find the cause**. The gate undoes one part at a time and offers two ways to ship. Set the daily cost of an exception to 1000 and the advice turns around.
5. Press **Confirm with exceptions**. The changed pairs are judged again on new seeds, and you get the flags file for the merge.

## What it does

| Part | What it does |
|---|---|
| Pull request | Three speed-ups you can switch, and the quality loss you allow |
| Every model on every GPU type | Verdict, reason, seeds used and the pixel check's opinion |
| Pictures of a pair | Old and new code on the same seeds, with the range the loss can still have |
| Two ways to ship | Exceptions for some pairs, or a cut for the whole fleet, with money saved |
| Judge your own results | The same rule on a pasted CSV, with the matrix for the next CI round |

## How the AI is kept honest

- **A model may name a suspect, and a rerun decides.** The gate undoes the suspected part and judges again. A wrong guess costs a run and is put back. The limit: only the first suspect comes from the model; without one, or when it fails, a rule names it and the page says so.
- **Noise is told apart from loss.** Both versions use the same seed, and a pair passes only when the whole range of the likely loss is within the limit. Error rates are split over the rounds, and a skew term widens the range. The limit: the quality score is a stand-in for a real one.
- **The gate shows its own error rate.** Press "How often is this gate wrong?" to replay it 3,000 times on losses of known size. The tests hold it below 3% for passing a loss 20% over the limit. The limit: exactly on the limit, up to one in five may pass, and only five sample pairs are tested.
- **Rare breaks are caught early.** On a T4, half precision means fp16, and a value that is too large turns the picture black. The gate reads how much of that range a picture used and blocks from 80%. The limit: other causes of rare breaks need more seeds.

![The cause of each block, two ways to ship and the flags file](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/image-model-regression-gate/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Page] --> A[FastAPI app]
  A --> F[farm.py: runs per pair]
  F --> T[toy_model.py: diffusion sampler]
  F --> R[rules.py: verdict]
  A --> C[cause.py: undo and rerun]
  C --> F
  C -. first suspect .-> M[Model gateway, optional]
  P[CSV or CI step] --> R
```

## Stack

| Layer | Choice |
|---|---|
| Page | HTML, CSS and JavaScript modules, no build step |
| API | Python 3.11, FastAPI, Uvicorn, Pydantic |
| Sampler and statistics | NumPy, and SciPy for the t distribution |
| AI | Optional gateway, `LLM_GATEWAY_URL` |
| Tests | pytest, ruff |
| Container | Docker, `python:3.11-slim` |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/image-model-regression-gate
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m seedgate examples/results.csv   # exits with 1: the sample holds a real loss
python -m uvicorn seedgate.main:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **CI step:** `python -m seedgate` exits with 0 for merge, 1 for block, 2 for more seeds and 3 for a bad file. With `GITHUB_OUTPUT` set it also writes the verdict and a matrix with only the open pairs.
- **Real and simulated:** fp16 is real float16 arithmetic. bf16 is emulated by cutting digits. No GPU is used, and GPU minutes come from step counts and invented times.
- **Rounds:** 8, 16, 32, 64 and 128 seeds. A pair that is still open after the last round is left to a person.
- **Privacy:** the server stores nothing. The page keeps its settings in your browser. With a gateway set, it receives the blocked pairs and their findings, not your CSV.
- **CSV limits:** 20,000 lines, 200 pairs, 1 MB.
- **Not included:** a runner for real GPUs, a real image quality model, latency tests, a link to your repository.
