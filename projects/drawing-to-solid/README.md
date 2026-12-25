# From a part drawing to an editable 3D model

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://drawing-to-solid-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![NumPy](https://img.shields.io/badge/NumPy-013243?logo=numpy&logoColor=white)](https://numpy.org/)

A workshop often has only a drawing of a part, sometimes a poor scan, and needs a 3D model it can change.
This app looks for small round holes on a top view with a small neural network and builds a plate you can edit and export.

**Live demo: [drawing-to-solid-demo.tanglement.dev](https://drawing-to-solid-demo.tanglement.dev)**

The drawings and parts that come with the app are invented.

![A scanned drawing with found holes and the 3D model](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/drawing-to-solid/docs/main.webp)

## Try it

1. Press **Reset demo** to start on v1. Keep **Gearbox cover (scanned paper print)** and press **Build 3D model**. Model v1 finds 9 holes, and hole 6 sits on a square mark.
2. Under **Model release**, press "Run release check on v1". It fails on the scanned set.
3. Press "Run release check on v2", then "Promote v2".
4. Press **Build 3D model** again. Model v2 finds 8 holes and leaves the square alone.
5. In **Features (editable)**, change **Diameter mm** of Hole 4 and press **Apply changes**. Then press **Download OpenSCAD** or **Download STL**.

## What it does

| Part | What it does |
|---|---|
| Drawing | Three invented drawings: a clean motor plate, a scanned cover and a scanned vent panel |
| Build 3D model | Finds the plate outline and holes, then shows a model you can rotate |
| Features (editable) | Change, add or remove holes and rebuild |
| Model release | Checks a network version, promotes it or rolls back |
| Use your own PNG | Reads an uploaded drawing with a plate width and thickness you give |

## How the AI is kept honest

- **A new network version must pass a check before it serves.** It needs 97% of holes found, 97% of reported holes real and a mean diameter error of at most 1 pixel. Limit: v1 serves from the start although it fails on scans, and Roll back or Reset demo returns to it.
- **Clean and scanned drawings are scored separately.** Both groups must pass, so a good average cannot hide a bad group. Limit: each group is 25 generated drawings, and no real scan was tested.
- **Code re-fits each circle to the ink.** A circle is dropped unless ink lies within about a pixel of at least 70% of the points tested around it. Limit: other shapes can pass this, as the square mark does under v1.
- **Edited features that cannot be cut are refused.** If two holes overlap or one crosses the edge, the app shows an error instead of rebuilding. Limit: reading a drawing can merge close holes or drop one near the edge without saying so, and walls between holes are not checked.

![The release check of both versions](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/drawing-to-solid/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> O[Find plate outline]
  O --> N[Network proposes holes]
  N --> F[Code fits circles to ink]
  F --> P[Part with features]
  P --> E[OpenSCAD or STL]
  G[Release check] --> N
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Uvicorn |
| Network | NumPy, two hidden layers over 25 x 25 pixel patches, trained weights committed |
| Images | Pillow |
| Page | HTML and plain JavaScript with canvas drawing |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/drawing-to-solid
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn drawing_to_solid.api:app --port 8080
```

## Technical details

- **Measured by the release check:** v1 finds real holes on clean drawings but only 92.5% of its reports on scans are real. v2 passes both groups, with 99.3% on scans.
- **Training:** `training/train.py` makes the drawings and trains both versions, adding the false holes the network reported back into the data.
- **Outline:** the outermost long, thick lines are taken as the plate edge, so a thick frame around the plate would be read as the plate. The width you give sets the scale.
- **Upload limits:** 2 MB and 4,000,000 pixels. Width must be over 5 and at most 2000 mm, thickness over 0.2 and at most 300 mm. Larger images are shrunk to fit 360 by 260. Holes larger than those in the samples can be missed without a message. A very small width or a very long thin image can give a server error.
- **Model limits:** a part holds up to 60 holes, each over 0.5 and at most 500 mm across.
- **Export:** the OpenSCAD file keeps width, height, thickness and the hole list as variables. The STL is a text mesh.
- **Shared state:** the serving version is shared by all visitors and resets on restart.
- **Privacy:** an uploaded drawing is read in memory. The app code does not save it.
- **Not included:** no reading of dimension text, no side views, no features other than round through holes, and no sign-in.
