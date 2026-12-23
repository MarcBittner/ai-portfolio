# drowsiness-model-bench

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://drowsiness-model-bench-demo.tanglement.dev

![live drive screen with a calibrated drowsiness prediction](docs/screenshot.png)

A team that reads driver drowsiness from eye movements has to answer two questions: which model is good enough, and will it still work for this person, on this camera, on a small device. This demo trains five models on eye-tracking signal, scores them on people they never saw, adapts to one driver from a few examples, and blocks a release that fails a group of users. All drivers and recordings are invented, so the scores say nothing about real people.

## Try it

1. The page opens on **Driver 162**, **Headset, 120 Hz** and **1D convolutional network on the signal**. Press **Play drive**. The window counter runs to 40 / 40 and the probability line rises across the orange bands.
2. Leave **Labelled windows per state** at 3 and press **Calibrate on this driver**. On the windows not used for calibration, accuracy goes from 71% to 88%, and a dashed line appears.
3. Under **Release to device**, leave **Model** on the convolutional network and press **Run release checks**. The answer is **Hold**: it misses too many drowsy windows for drivers aged 50+.
4. Set **Model** to **Recurrent network (GRU) on the signal** and press **Run release checks** again. The answer is **Release**, with a model binary to download and its SHA-256.

## Why it is built this way

- Train, validation and test are split by person, never by window. A model that has seen a driver's eyes would score better than it will on a new one.
- Every camera is resampled to 60 Hz before a model sees it, so one binary serves a 250 Hz tracker and a 30 Hz phone camera.
- The release gate checks the worst group, not only the average. The network with the best overall score fails it here.
- Calibration moves the score towards one person's alert and drowsy examples without retraining, so it can run on the device. It helps on average and not for every driver.

## Technical details

- Python 3.11, FastAPI REST API (`/docs`), one HTML page with plain JavaScript.
- Models: logistic regression and gradient boosted trees on nine eye measures (scikit-learn), a 1D CNN, a GRU and a small Transformer on the signal (PyTorch). All are exported to ONNX and run with ONNX Runtime on one CPU thread. The networks also have int8 builds.
- `train/train.py` is the whole cycle: generate data, train, keep the best epoch on validation people, export, quantise, score unseen people and write `report.json`. To rerun it: `pip install -e ".[train]" && python train/train.py`.
- Tests check the shapes at every camera rate, that no person is in two splits, that each committed binary still reaches its recorded score, and the release gate.
- Not included: gaze estimation from video, real recordings, a self-supervised or foundation model, reinforcement learning and a packaged device SDK.

```sh
docker build -t drowsiness-model-bench . && docker run -p 8080:8080 drowsiness-model-bench
```
