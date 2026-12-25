# The driving model that scores 98% and misses hard brakes

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://driving-longtail-slice-trainer.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A team training a driving model can see a high overall score while the rare, dangerous cases fail. This app
trains a small network on mostly ordinary driving, shows which kinds of scene it gets wrong, and retrains it
in two ways behind a gate that checks the rare cases one by one.

**Live demo: [driving-longtail-slice-trainer.demo.tanglement.ai](https://driving-longtail-slice-trainer.demo.tanglement.ai)**

The scenes are invented, generated from fixed seeds with a simple braking rule.

![Slice table and ship gate](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/driving-longtail-slice-trainer/docs/main.webp)

## Try it

1. Open the page. Accuracy on the production mix reads 97.9%, while `car_cut_in` brake recall is 2.0% and the gate says BLOCKED.
2. Click the `construction_shift` row. The failure list shows scenes where the true action was to brake and the model chose slow.
3. Press **reweight**. Brake recall on `car_cut_in` rises, and the gate still says BLOCKED.
4. Press the third recipe button, which mines more rare clips and then reweights. All four checks pass and the verdict is SHIP.
5. Read **5. Work board for the team**. It now says there are no open tasks. Go back to the first button to see the tasks.

## What it does

| Part | What it does |
|---|---|
| 1. Choose a training recipe | Baseline, reweight, or mine 200 more clips per rare slice and reweight |
| 2. The headline against the slices | Overall accuracy beside accuracy, brake recall and gap error per slice |
| 3. Failure browser | Up to five wrong decisions in a rare slice, missed brakes first |
| 4. Ship gate | Four checks and one verdict |
| 5. Work board for the team | Tasks for a policy, world-model or data engineer, most severe first |

## How the AI is kept honest

- **The score is split by kind of scene.** The model is tested on 200 clips of each of six slices. Limit: the headline still weights them by how common they were in the logs, so it hides the rare ones.
- **The gate looks at the worst rare slice.** Brake recall on each of the four rare slices must reach 0.85. Limit: the four limits were chosen for this invented data.
- **The forecast is checked too.** A second output predicts the gap two seconds ahead, and its error on rare slices must be at most 3.5 m. Limit: on common slices the error is shown but not gated.
- **Failures can be read.** Each listed miss shows the scene in words with the true action and the model's. Limit: only five are shown for a slice.

![The gate passing after mining and reweighting](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/driving-longtail-slice-trainer/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  G[Seeded scene generator] --> T[Training recipes]
  T --> N[NumPy network, two outputs]
  G --> S[Test set by slice]
  N --> M[Slice metrics]
  S --> M
  M --> X[Gate and work board]
  X --> A[FastAPI app] --> B[Browser page]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Uvicorn |
| Model | NumPy network with 8 hidden units on 11 features |
| Page | One HTML file with an inline script |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/driving-longtail-slice-trainer
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn ltslice.api:app --port 8080
```

## Technical details

- **Training data:** 6,000 clips, about 97% of them highway or city following, before the third recipe adds its own.
- **Third recipe:** the extra clips come from the same generator with another seed, not from any fleet archive.
- **API:** `/api/recipes`, `/api/compare/{recipe}`, `/api/failures/{recipe}/{slice_name}` and `/api/board/{recipe}` are reads.
- **Privacy:** there is no sign-in.
- **Tests:** they cover the braking rule, the skew, the weighting, the gate and the API.
- **Not included:** no camera data, no vision or language model, and no claim about quality on real roads.
