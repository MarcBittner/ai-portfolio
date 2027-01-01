# Which model should warn the pump firm?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://pump-warning-model-picker-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![scikit-learn](https://img.shields.io/badge/scikit--learn-F7931E?logo=scikitlearn&logoColor=white)](https://scikit-learn.org/)

A firm with 40 water pumps wants a warning before one fails. Three ready models could do it. Which one should the firm take?
You set three limits, and the app names one model and says why.

**Live demo: [pump-warning-model-picker-demo.tanglement.dev](https://pump-warning-model-picker-demo.tanglement.dev)**

The firm, the pumps and all readings are made up.

![Three limits, one recommendation and the three models side by side](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/pump-warning-model-picker/docs/screenshot.png)

## Try it

1. Press **Pick a model**. The answer is the weighted sum model: it warned ahead of 21 of 26 failures. Boosted trees also meet the limits, but the gap could be luck.
2. Drag **Failures warned ahead, at least** to **9 of 10**. The answer changes to the boosted trees model, the only one that meets all three.
3. Drag **False alarms a week, at most** to **3 a week**. The page says no model meets all three limits, and which single limit would have to give.
4. Press **Use this** beside "Allow 4 false alarms a week". The boosted trees model comes back.
5. Press **Reset sample data** to return to the first visit.

**Take the 4-step tour** shows the same.

## What it does

| Part | What it does |
|---|---|
| Three limits | False alarms a week across 40 pumps, failures warned 1 to 3 days ahead (of 10), and milliseconds to answer |
| Recommendation | One model with the reason in two sentences, or what would have to give |
| Side by side | Each model against each limit, with likely ranges, and its file size |
| Model card | How the models were tested and what was left out |

## Who runs it this way

- scikit-learn documents choosing the warning threshold after training, as its own decision: [classification threshold](https://scikit-learn.org/stable/modules/classification_threshold.html).
- scikit-learn documents timing answers one at a time, apart from batches: [computational performance](https://scikit-learn.org/stable/computing/computational_performance.html).
- Model Cards propose short documents that report how a trained model was evaluated: [paper](https://arxiv.org/abs/1810.03993).

## Why it is built this way

- **No pump-week is on two sides.** Models learn from year one on 18 pumps. The threshold is set on 10 other pumps over the next 18 weeks. The test uses 12 more pumps over the last 34 weeks. A test checks this.
- **A reading written after the failure is left out.** The raw file has `repair_code`, filled in at the repair. A test changes it and checks that no model input moves.
- **Few failures mean wide ranges.** Only 26 failures are in the test part. When the ranges of two passing models overlap, the app calls it a tie and takes the simpler one, in the order weighted sum, trees, network.
- **The threshold never sees the test part.** `FixedThresholdClassifier` applies a threshold chosen to keep your false-alarm limit on the middle part. The test part can come out above it, and then the model misses the limit.
- **Times come from this server.** At start, each model answers 300 single readings. The slowest 1 in 20 is held against your limit.

![No model meets all three limits, with what would have to give](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/pump-warning-model-picker/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  G[data.py: made-up readings] --> T[train.py: fit, threshold, test]
  T --> F[(models and results files)]
  F --> A[api.py: FastAPI, times the models at start]
  A --> J[judge.py: limits, ties, what gives]
  A --> P[Browser page]
```

## Stack

| Layer | Choice |
|---|---|
| Page | HTML, CSS and plain JavaScript |
| API | Python 3.11, FastAPI, Uvicorn |
| Models | scikit-learn: `LogisticRegression`, `GradientBoostingClassifier`, `MLPClassifier`; NumPy |
| Tests | pytest, ruff |
| Container | Docker, trains at build time with fixed seeds |

## Run it

Needs Python 3.11 or newer. The app trains the models when it starts, then serves http://localhost:8080.

```bash
cd projects/pump-warning-model-picker
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
ruff check src tests
pytest -q
python -m pumppick
```

## Technical details

- **Privacy:** no sign-in, no upload, nothing stored. Your limits travel with each request, so visitors do not affect each other.
- **Limits:** false alarms 1 to 20, failures 1 to 10, time 0.05 to 10 ms on the page. The tie rule is a simple overlap check, not a formal statistical test.
- **Data:** made up from a fixed seed, with bearing faults, blockages and sudden failures. The seed was picked so that the limits can change the answer. The results say nothing about real pumps.
- **Tests:** the split, the left-out reading, no use of later days, ties, what would have to give, and the API.
- **Assumption:** a warning counts if it comes 1 to 3 days before the failure. A flagged day with no failure in the next 3 days is a false alarm.
- **Left out:** own data upload, training by visitors, a language model and specialist curves. None helps the one question.
- **Main choice:** the threshold follows your false-alarm limit. The option not taken was one fixed threshold of 0.5.
- **At ten times the size:** train outside the image build, store the models apart from the code, and time them on the real target computer.
- **People's data:** none is held. Real repair logs may name staff; remove names before training and follow the data protection law where they work.
