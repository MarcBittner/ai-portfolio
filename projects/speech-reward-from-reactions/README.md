# Speech reward from listener reactions

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://speech-reward-from-reactions-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![PyTorch](https://img.shields.io/badge/PyTorch-EE4C2C?logo=pytorch&logoColor=white)](https://pytorch.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A team building a voice model wants to learn what people like from how they behave while
listening: who laughs, leans in or cuts the reply off. This demo turns those reactions into
training data, trains a small model to score spoken replies, and tests it.

**Live demo: [speech-reward-from-reactions-demo.tanglement.dev](https://speech-reward-from-reactions-demo.tanglement.dev)**

The voices, listeners and reactions are invented. The audio is tones shaped like sentences, not speech.

![Four takes of one reply with the model's pick, and the training settings](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/speech-reward-from-reactions/docs/main.webp)

## Try it

The first load can take a minute.

1. Under **1. Hear one scene**, play Take A to Take D. The words are the same and the delivery differs.
2. Press **Train reward model**. A take is marked as the model's pick. Under **3. Benchmark on held-out scenes**, the model agrees with the panel on about 80% of pairs, against 40% to 50% for three fixed rules.
3. Untick **Remove react-to-everything listeners** and press **Train reward model** again. Agreement drops to about 74%.
4. Tick it again, untick **Keep benchmark scenes out of training** and train. The score rises to about 87%, and a note says why that is not a fair test.
5. In the table of runs, press **Show** beside the run from step 2 to go back to the fair model, while that run is still among the newest eight.

## What it does

| Part | What it does |
|---|---|
| Hear one scene | Plays the takes, with their measured pitch, pause and loudness and the reactions they drew |
| Train the reward model | Picks which reactions count, which cleaning runs, the steps and the seed |
| Step table | Shows how much data is left after each cleaning step |
| Benchmark on held-out scenes | Agreement with the panel, a 95% interval and a split by context, beside the fixed rules |
| Table of runs | Recent runs with scores, pair counts and which switches were on |

## Why it is built this way

- **Each pair comes from one listener.** A listener hears two takes, and the take with the better tally of positive minus negative reactions wins. Ties are dropped. The limit: the reactions are simulated; most listeners follow a hidden quality value, and careless ones follow loudness.
- **The fair benchmark uses held-out scenes and direct choices.** By default no training pairs come from 50 held-out scenes, and a panel of three simulated judges picks between their takes. It stops being fair when you untick the box.
- **Cleaning looks at audio measures and reaction counts.** Clipped or near-silent takes go, and so do listeners who react more than 1.4 times as often as the median listener. The limit: a truly expressive listener would be removed too.
- **The model is small.** A layer of 24 units reads pitch range, loudness, pace, pause, a summary of the mel spectrum and the scene's context label. The limit: it does not hear the words.

![The benchmark table with the model against three fixed rules](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/speech-reward-from-reactions/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[One page in the browser] --> A[FastAPI app]
  C[corpus.py: takes, reactions, panel] --> M[model.py: clean, pair, train]
  P[prepare.py: features in shards] --> S[audio.py: synthesis and features]
  A --> M
  A --> P
  A --> R[Latest runs, in memory]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, Uvicorn |
| Model and audio | PyTorch on the CPU, NumPy |
| Page | One HTML file with no build step |
| Tests | pytest with the FastAPI test client |

## Run it

Needs Python 3.11 or newer and a clone of this repository. The first start prepares the audio features into `corpus.pt`.

```bash
cd projects/speech-reward-from-reactions
python3 -m venv .venv && . .venv/bin/activate
export PIP_EXTRA_INDEX_URL=https://download.pytorch.org/whl/cpu
pip install -e ".[dev]"
pytest -q
python -m speechreward
```

Then open port 8080.

## Technical details

- **Data:** 800 takes of 200 scenes and 2800 listening events from 60 listeners, built from fixed seeds.
- **Training:** a Bradley-Terry loss on preference pairs. `python -m speechreward.ddp --procs 2` runs it with DistributedDataParallel on one machine.
- **Limits:** training steps 10 to 300, seed 0 to 999, one training run at a time, and at least 20 preference pairs.
- **Privacy:** there is no sign-in. The page takes no personal input, and runs are shared by visitors. The app keeps the newest eight.
- **Tests:** known audio features, the planted faults, held-out scenes, the model beating the fixed rules, two processes matching one, and the API.
- **API:** data routes under `/api`, described at `/docs`.
- **Not included:** real recordings, a speech language model, GPU or multi-machine training.
