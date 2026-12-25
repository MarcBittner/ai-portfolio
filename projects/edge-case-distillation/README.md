# Edge-Case Distillation

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://edge-case-distillation-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![PyTorch](https://img.shields.io/badge/PyTorch-EE4C2C?logo=pytorch&logoColor=white)](https://pytorch.org/)

A self-driving team records far more road footage than people can watch, and the moments that
matter are rare, such as a person stepping out from behind a van. This demo teaches a large
model those moments from a few labelled clips, copies what it learned into a small model that
searches everything, and picks which clips a person should label next.

**Live demo: [edge-case-distillation-demo.tanglement.dev](https://edge-case-distillation-demo.tanglement.dev)**

All clips and labels are invented. There is no video.

![The labelling loop with its score cards and round history](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/edge-case-distillation/docs/main.webp)

## Try it

1. Wait for the message at the top to clear, then press **Start over**. The first card shows the share of rare events the small model finds.
2. Press **Run a targeted labelling round**. The table gains a row with 60 more labelled clips, how many of them were rare, and the new scores.
3. Press **Start over**, then **Run a random labelling round**. Far fewer of the new clips are rare. The score can still rise as much after one round.
4. Read **Where the student still misses** for the score on each rare event, and by day, night and rain.
5. Under **Search the fleet**, pick **Cyclist cuts across the lane** and **Night**, then press **Search**. Each result says match or not a match.

## What it does

| Part | What it does |
|---|---|
| Active-learning loop | Runs targeted or random labelling rounds and compares the large and small models |
| Where the student still misses | Shows how many events were found per rare event, and the score by condition |
| Search the fleet | Finds clips of one rare event, optionally in one condition, and times both models |

## How the AI is kept honest

- **Scores come from clips that are not offered for labelling.** A separate set of 6,000 clips is generated with its own seed, and the picker chooses only from the other 8,000. The limit: both sets come from the same generator, so the score says nothing about real footage.
- **The large model's own layers stay frozen.** In the large model, each round trains only small add-on layers (LoRA) and a new classifier. The limit: before that, the large model was pretrained to recover the hidden numbers the generator used to make each clip, which real footage would not give.
- **The small model learns mainly from the large model's answers.** It trains on 600 rare-looking and 2,400 random clips labelled by the large model, some of them repeats, plus the labels. The limit: it copies the large model's mistakes.
- **In search, the large model only re-orders a shortlist.** The small model scores the clips and passes on its best 200. The limit: a clip the small model ranks below that is not seen by the large one in that search.
- **Targeted picking looks for rare and doubtful clips.** For each of five rare events it takes 12 clips, ranked by how likely they are to be that event and how much the models disagree. The limit: more rare clips does not mean a better score at once. In my run, random picking led after one round and targeted picking led after four.

![The rare events the small model still misses](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/edge-case-distillation/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> L[loop.py]
  G[corpus.py generated clips] --> L
  W[pretrain.py teacher weights] --> L
  L --> T[Teacher plus LoRA]
  L --> S[Small student]
  T -->|soft labels| S
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Uvicorn |
| Models | PyTorch on the CPU |
| Page | One static HTML file with its own script |
| Data | NumPy, generated from fixed seeds |
| Tests | pytest |

## Run it

Needs Python 3.11 or later. The default PyTorch download is large. The first start trains the large model once and saves it.

```bash
cd projects/edge-case-distillation
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn edgedistill.api:app --port 8080   # http://localhost:8080
```

## Technical details

- **Data:** each clip is three made-up feature vectors standing in for camera, lidar and vehicle motion, 112 numbers in all. The small drawings on the page are made from each clip's true label and condition, not from those numbers.
- **Score:** if an event has N true clips in the scoring set, it is the share of them found in the model's top N. Day, night and rain scores apply this within that condition's clips.
- **Models:** the large model has one encoder per input and two joining layers. The small one has two hidden layers of 48 units.
- **Sessions:** there is one loop in memory, shared by visitors, so **Start over** resets it for them too. After four rounds of one loop, another round is refused.
- **Privacy:** there is no sign-in, the app sets no cookie, and no model outside the app is called.
- **Tests:** they cover repeatable data, targeted picking against random after two rounds, model sizes, search order and filters, bad input and the round limit.
- **Not included:** real sensor data, a foundation model, multi-GPU training, reinforcement learning and sign-in.
