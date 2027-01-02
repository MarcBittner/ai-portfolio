# Find ten website visitors who will act like this one

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://lookalike-visitor-finder-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![NumPy](https://img.shields.io/badge/NumPy-013243?logo=numpy&logoColor=white)](https://numpy.org/)
[![JAX](https://img.shields.io/badge/JAX-CPU-5E97F6)](https://github.com/jax-ml/jax)

An audience builder picks a visitor about to buy a used car and wants ten more like them. This page finds the
ten twice, by a simple count of words and by a trained model, and shows which was right.

**Live demo: [lookalike-visitor-finder-demo.tanglement.dev](https://lookalike-visitor-finder-demo.tanglement.dev)**

All visitors, sites, page titles and figures are made up.

![Two lists of ten visitors, one from each method](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/lookalike-visitor-finder/docs/screenshot.png)

## Try it

1. Leave **Visitor** on Visitor 1 and **last 3 pages**. Press **Find the ten most alike**. The count finds 10 of 10, the model 8.
2. Press the first visitor under **Simple count**. You see which of the three pages made the two alike.
3. Choose Visitor 2, set **last 10** and press the button again. Now the model finds 10, the count 8.
4. Open **How this was tested**. Over all visitors asked about, the count is ahead.

**Show me how, in 4 steps** walks through the page. **Reset sample data** brings back the first visit.

## What it does

| Part | What it does |
|---|---|
| Visitor and amount known | One of eight prepared visitors: last 3, last 10 or all pages |
| Two lists | Ten nearest of 4,000 by each method, marked with what each did the week after |
| Sentence above | Who found more here, then how both do over many visitors |
| Why two are alike | Leaves each page out and names those that matter most |

Over 425 visitors the count finds 7.13, 8.11 and 8.18 of ten (3, 10, all pages), the model 6.67, 7.35 and 7.64
(mean of three training seeds), random picks 0.37. On 46 rare-hobby visitors it is 7.57 against 4.86. Every 95
percent range of the difference excludes zero. So the rule for choosing a method came out as: always count.
Made-up visitors show how a test is run, not what wins on real ones.

## Why it is built this way

- **The generator was frozen first.** Its hash is stored with the results and a test compares them.
- **Nothing leaks.** People are split before fitting. The week asked about is never a page, and word weights see training visitors only.
- **The count is not a straw man.** TF-IDF with newer pages counting more, and five tries, like the model.
- **The reason is measured.** A test shows that the named pages matter more than others.
- **Two devices learn the same as one.** Each must see the other's visitors as wrong answers, with the gradient flowing back.
  A test checks 8 plus 8 against 16. A gather without gradient fails it, though the loss looks right.

![The pages that made two visitors alike](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/lookalike-visitor-finder/docs/detail.png)

## Who runs it this way

- [PinnerFormer](https://arxiv.org/abs/2205.04507): users represented from recent actions, trained on long-term engagement.
- [Look-alike modelling](https://arxiv.org/abs/1906.05022) in a recommender: widening an audience from seed users.
- [Contrastive learning](https://arxiv.org/abs/2010.14395) and [self-attention](https://arxiv.org/abs/1808.09781) on action sequences. Simple methods do best on very sparse data.
- [A study of neural recommenders](https://arxiv.org/abs/1907.06902): the reason for a tuned simple method.
- [open_clip's loss](https://raw.githubusercontent.com/mlfoundations/open_clip/main/src/open_clip/loss.py): the contrastive loss over several processes.

Only the last link could be opened while building.

## Architecture

```mermaid
flowchart LR
  G[world.py: made-up visitors] --> T[looktrain: JAX, two CPU devices]
  T --> W[weights and results files]
  B[Browser] --> A[FastAPI]
  A --> C[count.py: TF-IDF]
  A --> N[net.py: model in NumPy]
  W --> A
```

## Stack

| Layer | Choice |
|---|---|
| Page | HTML and JavaScript |
| API | Python 3.11, FastAPI, Uvicorn |
| Both methods, live | NumPy |
| Training, only while building | JAX on the CPU |
| Tests | pytest, ruff |
| Container | Docker |

## Run it

Needs Python 3.11.

```bash
cd projects/lookalike-visitor-finder
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
python -m lookfinder    # http://localhost:8080
```

To train again, install `requirements-train.txt`, set `PYTHONPATH=src` and run `looktrain.tune_count`,
`looktrain.train a` to `e`, `looktrain.evaluate choose`, seeds 2 and 3 of the chosen setting, then `looktrain.evaluate test`.

## Technical details

- **Data:** 8,000 visitors to train, 1,000 to choose, 4,000 to be found, 1,000 to ask about. About 40 sites, 42 days, twelve next steps.
- **Hard cases:** one plan in other words, same paperwork before and after buying, shared devices, heavy readers, noise. No health, children, faith, politics or money trouble.
- **Eight visitors:** per plan (first eight), the lowest-numbered one who did it. Fixed before training.
- **Model:** 91,904 weights; title words plus day gap, two transformer layers, 64 wide; learns to match a history with that visitor's following week.
- **Model tries** (batch, rate, temperature: mean of ten): 256, .003, .1: 7.23. 256, .003, .05: 6.83. 256, .003, .2: 7.14. 256, .001, .1: 7.38 (chosen). 512, .003, .1: 7.26.
- **Count tries** (half-life days, log, word weight): 14, yes, 1: 7.55. 7, yes, 1: 8.04. 28, yes, .5: 7.13. none, yes, 1: 6.51. 7, no, .5: 8.07 (chosen).
- **Changed after a first look:** the rare-page cut, 1.5% to 0.8% of training visitors, since it marked over half. The winner did not change.
- **Framework:** PyTorch was planned but its CPU build could not be downloaded, so JAX, on two simulated CPU devices.
- **No GPU used:** mixed precision and throughput would need measuring there. Results repeat only with the same machine and versions.
- **Privacy:** no real person, upload, sign-in or stored data. Real browsing data is personal data; read the law first.
- **Left out:** plain-word search, dot map, vector database, chat, generated text, uploads, dashboard, ad prices.
- **At ten times the size:** an approximate neighbour index and real devices.
- **Main choice:** made-up visitors with known outcomes, not public click logs that cannot be read visitor by visitor.
