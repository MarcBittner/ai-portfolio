# Drowsiness model bench

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://drowsiness-model-bench-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![PyTorch](https://img.shields.io/badge/PyTorch-EE4C2C?logo=pytorch&logoColor=white)](https://pytorch.org/)
[![scikit-learn](https://img.shields.io/badge/scikit--learn-F7931E?logo=scikitlearn&logoColor=white)](https://scikit-learn.org/)

A team that spots drowsy drivers from eye movements must pick a model and decide if it is
safe to ship. This app plays an invented drive, compares five models, adjusts one to a
single driver, and holds a release that misses too much for one group.

**Live demo: [drowsiness-model-bench-demo.tanglement.dev](https://drowsiness-model-bench-demo.tanglement.dev)**

All drivers and recordings are invented, so the scores say nothing about real people.

![The live drive screen with a drowsiness prediction](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/drowsiness-model-bench/docs/main.webp)

## Try it

1. The page opens on "Driver 162", **Headset, 120 Hz** and **1D convolutional network on the signal**. Press **Play drive**. The window counter runs to 40 / 40 and the probability line is drawn across the orange bands, which mark the drowsy windows.
2. Leave **Labelled windows per state** at 3 and press **Calibrate on this driver**. A dashed line appears. On the windows not used for calibration, the text reports accuracy going from 71% to 88%.
3. Under **Release to device**, leave **Model** on the convolutional network and press **Run release checks**. The answer is **Hold**: it misses too many drowsy windows for drivers aged 50 and over.
4. Set **Model** to **Recurrent network (GRU) on the signal** and press **Run release checks** again. The answer is **Release**, with a link to download the model file and its SHA-256.

## What it does

| Part | What it does |
|---|---|
| Live drive | Plays 40 windows of 10 seconds each, with eyelid, pupil and gaze traces and a drowsiness probability |
| Which model, and why | Compares the five models on people they did not train on: ranking score, misses, false alarms, size and training time |
| Release to device | Runs five checks on one model build and answers Release or Hold, with a manifest. Classical models: float32 only |
| Where it fails, and what changes with drowsiness | Scores by camera, age and glasses, and how each eye measure shifts by age group |

## How the AI is kept honest

- **The test drivers never appear in training.** People are split by number: 0 to 119 train, 120 to 143 pick each network's best training round and the calibration weight, and 144 to 173 are scored. The app refuses other driver numbers. This stops holding for real use: the test people come from the same invented generator as the training people.
- **Each camera feeds the models at 60 Hz.** A window from the 250, 120 or 30 Hz camera is resampled before a model sees it, so one model file serves all three. Resampling adds no detail: the recorded score of the convolutional network is a little lower at 30 Hz than at 120 Hz.
- **The release check reads the worst group, not only the average.** It takes the camera, age or glasses group with the most missed drowsy windows. The convolutional network has the highest overall ranking score here and is still held. Groups are checked one at a time, not in combinations, and you set the limit yourself.
- **Calibration adjusts to one driver without retraining.** A few labelled windows of each state give an alert and a drowsy average of six eye measures. How much nearer a window is to one of them shifts its score. It does not help every driver: with the convolutional network and three windows per state, 4 of the 30 test drivers lost accuracy on the headset camera.

![The release checks panel with its decision](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/drowsiness-model-bench/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> G[Invented drive generator]
  G --> R[Resample to 60 Hz]
  R --> O[ONNX models, one CPU thread per request]
  J[report.json: recorded scores] --> A
  T[train.py: PyTorch and scikit-learn] --> O
  T --> J
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI and Uvicorn |
| Page | One HTML page with an inline script |
| Models | Logistic regression and gradient boosted trees (scikit-learn); a 1D CNN, a GRU and a small Transformer (PyTorch) |
| Running models | ONNX Runtime; networks also have int8 builds |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. The trained models are in the repository, so no training is needed.

```bash
cd projects/drowsiness-model-bench
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn drowsybench.api:app --port 8080
```

Then open http://localhost:8080. 

## Technical details

- **Privacy:** there is no database and no sign-in.
- **What is measured when:** the comparison and group tables, the release scores and the all-driver calibration average come from `report.json`, written at training time. Probabilities, one driver's calibration, time per window and file hash are computed by the server, so a slow server can turn a release into a hold.
- **Training:** `train/train.py` generates data, trains, keeps the best network epoch on the validation people, exports to ONNX, builds int8 versions and writes `report.json`. To rerun it: `pip install -e ".[train]" && python train/train.py`.
- **Tests:** they check model input shapes at each camera rate, that no person is in two splits, that each committed model file scores within 0.05 of its recorded value, and the release check.
- **Not included:** video gaze estimation, real recordings.
