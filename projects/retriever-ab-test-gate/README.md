# Retriever A/B Test Gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://retriever-ab-test-gate-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![PyTorch](https://img.shields.io/badge/PyTorch-EE4C2C?logo=pytorch&logoColor=white)](https://pytorch.org/)
[![NumPy](https://img.shields.io/badge/NumPy-013243?logo=numpy&logoColor=white)](https://numpy.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)

A recommendation team trains several new models that find posts for people. Only one can go into a live
test this week. The usual offline score favours whatever is live today, because it filled the log. This
page corrects the score, replays each model through the ranker, and says which one gets the test.

**Live demo: [retriever-ab-test-gate-demo.tanglement.dev](https://retriever-ab-test-gate-demo.tanglement.dev)**

People, posts and saves are invented. The models are really trained on them.

![Four runs compared by logged recall, corrected recall and replayed saves](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/retriever-ab-test-gate/docs/screenshot.png)

## Try it

1. Open the page. It says **Give the A/B slot to** Run C. The table shows why that is not obvious: logged recall ranks production first, corrected recall ranks Run B first. The page also says that Run D is ready and that this log cannot tell the two apart.
2. Look at **Run B**. It finds more, yet it would lose saves: it changes 19.2 of the 20 slots, and the posts it puts in get 3.0 saves per 100 times shown, against 3.6 for the ones it takes out.
3. Press **Run the A/B test anyway**. The test on invented people shows the loss, near the 16.6% that the replay said.
4. Press **Works beside production**. Now Run D gets the slot, and Run B changes to **Log too thin**, with the days of log it would need.
5. Under **Check your own log**, press **Fill in an example**, then **Check this log**. Or paste your own.

## What it does

| Part | What it does |
|---|---|
| Settings | Replace or add, number of candidates, days of log, and your two limits |
| Retriever table | Three readings of each run, the 95% range and the verdict |
| Where it gains and loses | Fresh and older posts, people with few and many past saves |
| Settle it | A simulated two-week A/B test, drawn from the true taste of the invented people, with its sample size |
| Check your own log | The same rule on your CSV |

## Why it is built this way

- **A save counts by how unlikely it was to be seen.** Production showed each post with a known chance. A save shown with chance p gets the weight 1/p. The limit: you must log that chance, and some slots must be filled evenly.
- **The verdict uses slots, not recall.** Recall counts what a person would save among all posts. Only 20 posts are shown. The replay counts the saves on posts that the ranker would really show. The limit: the ranker stays as it is, it is not trained again for the new candidates.
- **The range decides, not the best guess.** A run is ready when its likely lift is worth shipping and the low end stays above the loss you accept. Else the page says stop, or how many days of log it takes. The limit: comparing several runs at once is not corrected for.
- **The range is checked against the truth.** On 100 redrawn logs it held the true lift in 738 of 800 readings. That is 92%, not 95%, and the page says so.

![Run B in detail, with the slot swap, the slices and the finished A/B test](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/retriever-ab-test-gate/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  W[Invented people and posts] --> L[Log written by production]
  L --> T[PyTorch: 4 two-tower runs and a ranker]
  T --> F[(Candidate lists, ranker weights, log)]
  F --> R[Replay in NumPy]
  U[Your CSV] --> R
  R --> V[Verdict]
  W -->|true taste| A[A/B test]
  V --> P[React page]
  A --> P
```

## Stack

| Layer | Choice |
|---|---|
| Training | PyTorch, run once, results stored in the project |
| Replay and API | Python, NumPy, FastAPI |
| Page | React, TypeScript, Vite |
| Tests | pytest, Vitest |

## Run it

Needs Docker.

```bash
docker build -t retriever-ab-test-gate .
docker run -p 8080:8080 retriever-ab-test-gate
```

To train the models again, needs Python 3.11:

```bash
pip install -e ".[dev,train]"
python train/build.py
python train/coverage.py
pytest -q
```

## Technical details

- **Runs:** in-batch, uniform or mixed negatives, with or without logQ correction, loss weights and a post ID embedding. `train/build.py` holds the settings of each run.
- **Data:** 3,000 people and 5,000 posts. In the training log, saves are about 2 in 100 posts shown, so the ranker trains on sampled negatives that count more.
- **Error:** the linearised error of a ratio, grouped by person. A test compares it with a bootstrap.
- **Days needed:** the range shrinks with the square root of the log. It is a rule of thumb.
- **Your log:** one row per save, at most 50,000 rows and 3 MB. The server reads it in memory and does not store it.
- **Shared use:** settings live in your browser tab, so visitors do not disturb each other. **Reset sample data** puts them back.
- **Limits:** the A/B test draws at most 40,000 people per arm and says so when that is too few. It assumes that taste does not change and that people do not tire of a post.
- **Not included:** approximate search and its recall loss, delayed saves, sign-in.
