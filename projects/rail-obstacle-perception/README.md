# Rail obstacle perception

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://rail-obstacle-perception.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![PyTorch](https://img.shields.io/badge/PyTorch-EE4C2C?logo=pytorch&logoColor=white)](https://pytorch.org/)

A self-driving rail vehicle needs a long way to stop, so it must spot a person or a fallen
rock early, in fog and at night too. This demo shows what a detector sees from the front of
the vehicle, whether it can stop in time, and whether a newer model may replace the old one.

**Live demo: [rail-obstacle-perception.demo.tanglement.ai](https://rail-obstacle-perception.demo.tanglement.ai)**

All camera and lidar data is invented by a simulator.

![A person detected on the track in fog, beside the release gate](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/rail-obstacle-perception/docs/main.webp)

## Try it

1. Open the page. **Condition** is fog, **Obstacle** is person at 70 m and **Model** is v2. An **EMERGENCY** banner says the person is closer than the 84 m needed to stop at 45 km/h.
2. Set **Model** to **v1: trained on clear days**. On the same frame it reports debris at 34 m that is not there.
3. Press **Run approach**. With v1 the person is confirmed at 76 m, too late to stop. Switch **Model** to v2 and press **Run approach** again: confirmed at 164 m, in time.
4. Read **Release gate**. v2 does far better than v1 in fog, yet it is held there: it finds 88.7% of obstacles, under the 90% floor.
5. Under **Data mining**, tick two rows and press **Build dataset version**. You get a name for that set of frames and a count by weather condition.

## What it does

| Part | What it does |
|---|---|
| Camera frame and decision | Draws detections and says PROCEED, BRAKE or EMERGENCY |
| Approach run | Drives toward one obstacle and records when it is confirmed |
| Release gate | Compares v1 and v2 on frozen test frames for five weather conditions |
| Data mining | Lists frames worth labelling and names the set you tick |

## Why it is built this way

- **One failing weather condition holds the new model.** Each condition is judged alone, on rounded scores: recall of at least 90% and no more than 2 points below v1. False brakes are limited too. The limit: the gate is a report. The page opens on v2 although v2 is held.
- **Lidar backs up the camera.** A lidar cluster with no camera match is reported as unclassified, and it can still call for braking. The limit: simulated lidar reaches 80 m in fog and 115 m in rain.
- **The approach run waits for a second sighting.** The tracker needs sightings at a matching position in 2 of the last 3 frames. The limit: the banner on a still frame judges that one frame alone.
- **The newer model learned partly from frames picked without labels.** Frames were ranked by lidar returns the camera missed, unsure pixels and weak detections. The limit: the picker in the page does not retrain anything.

![The release gate holding v2 on fog](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/rail-obstacle-perception/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> S[Simulator frame and lidar]
  S --> M[ONNX Runtime model]
  M --> F[Lidar fusion]
  F --> D[Stopping decision]
  T[Saved scorecard and queue] --> A
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Uvicorn, Pydantic |
| Inference | ONNX Runtime on one CPU thread, NumPy, Pillow |
| Training | PyTorch |
| Screen | One HTML page with a canvas |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. From this folder:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install torch --index-url https://download.pytorch.org/whl/cpu
pip install -e '.[dev]'
pytest -q
python -m railperc
```

Then open http://localhost:8080. Installing the CPU build of PyTorch first avoids the much larger GPU download on Linux. To serve the demo alone, `pip install -e .` is enough.

## Technical details

- **Model:** a small encoder-decoder segmentation network of about 112,000 parameters on 160x96 frames, saved as ONNX. A test checks the ONNX and PyTorch outputs agree.
- **Range:** the camera estimate assumes flat ground, and is replaced by the lidar range when a lidar cluster is matched to the detection.
- **Braking:** 0.5 s reaction time and 1.0 m/s² deceleration, both fixed assumptions.
- **Scores:** 300 simulated frames for each condition, rendered from fixed seeds. The scores are saved in the repository. `scripts/score.py` rebuilds them, `scripts/train.py` retrains both models (it also needs `pip install -e '.[train]'`), and `scripts/operating_point.py` sweeps the detection threshold on separate validation seeds.
- **Privacy:** no sign-in, and the app stores nothing you send it.
- **Tests:** renderer, range estimate, lidar fusion, braking decision, tracker, release gate, API, ONNX agreement and the fog score.
- **Not included:** real sensor data, radar, curved or graded track, edge hardware. Simulated frames are far easier than a real railway, so the scores say nothing about real performance.
