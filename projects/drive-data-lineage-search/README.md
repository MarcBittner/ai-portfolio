# Which data did this driving model see?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://drive-data-lineage-search.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![LanceDB](https://img.shields.io/badge/LanceDB-1f4e79)](https://lancedb.com/)

A team training a self-driving model has to find rare road events, add them to the training data, and later
say whether its safety test can be trusted. This demo does that on text descriptions of clips and finds two
planted faults that make the test result worthless.

**Live demo: [drive-data-lineage-search.demo.tanglement.ai](https://drive-data-lineage-search.demo.tanglement.ai)**

The data is invented: 1,440 written clip descriptions from 120 drives.

![Search results and release gates](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/drive-data-lineage-search/docs/main.webp)

## Try it

1. Press **Reset demo**, since visitors share the data. Under **Mine events**, keep the text `person on a bike cuts in after dark`, choose "fog" and press **Search**. You see the closest matching clips.
2. Press **Add these clips to perception_train**. A new dataset version is written and the change is shown.
3. Press **Run release gates**. Both fail: 120 drives are on both sides, and batch-07 agrees 72%.
4. Press **Trace the bad label batch** to see the dataset versions and models that contain it.
5. Press **Split by drive, quarantine, rebuild**. Both gates pass and a new model is registered.

## What it does

| Part | What it does |
|---|---|
| Mine events | Searches clip descriptions by similarity, with a weather filter |
| Curate them into the training set | Appends the found clips that are not already there, as a new version |
| Check the release and trace the cause | Runs two gates and traces one label batch |
| Rebuild and compare | Splits by drive, drops the failing batch and lists versions and models |

## Why it is built this way

- **Two gates test whether the result can be trusted.** No drive may be in both training and safety test data, and each label batch in them must agree at least 95% with an auto-labeller. Limit: the gates only report, and the auto-labeller is a word rule over the clip text.
- **Dataset versions are Lance table versions.** Reading an old version checks out that table version. Limit: a reset drops the version history the app shows, and adding or rebuilding with 20 training versions resets first.
- **A bad batch is traced forward.** The trace gives the number of drives, the dataset versions holding its clips and the models trained or tested on them. Limit: the button traces batch-07, the one planted; other batches go through `/lineage`.
- **The rebuild splits by drive.** Clips from one drive share road, light and weather, so they stay on one side. Limit: clips added by hand afterwards are not checked, and can make a gate fail again.

![The trace of the bad label batch](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/drive-data-lineage-search/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  G[Seeded clip generator] --> S[Store]
  A --> S
  S --> L[(LanceDB tables)]
  S --> Q[Release gates]
  S --> T[Batch trace to models]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Uvicorn |
| Data | LanceDB tables with PyArrow schemas |
| Search | 256-number vectors built with NumPy, cosine distance |
| Page | One HTML file with an inline script |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/drive-data-lineage-search
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn drivedata.api:app --port 8080
```

## Technical details

- **API:** `/search`, `/curate`, `/rebuild` and `/reset` take posts. `/state`, `/lineage` and `/health` are reads.
- **Filters:** the API also filters by time of day, and by road type except the work zone one.
- **Data:** a fixed seed builds the clips, so each start has the same ones. One batch has cyclist and pedestrian labels swapped.
- **First split:** every fifth clip goes to safety testing, which puts clips of one drive on both sides on purpose.
- **Storage:** tables live in a temporary folder, and a restart builds them again from the seed.
- **Privacy:** there is no sign-in. Your search text can appear in the shared version history as the note on a new version.
- **Tests:** they cover versioning, the trace of the bad batch and both gates before and after the rebuild.
- **Not included:** no video or sensor data, no trained model, and no scale or speed figure.
