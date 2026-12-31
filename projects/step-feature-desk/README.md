# A part file an AI can read

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://step-feature-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)

A STEP file describes a part as thousands of numbered entities: points, curves, surfaces. This app reads that geometry into named features, measures with tolerances, manufacturing checks and a draft process plan, each tied to the face numbers in the file, and writes the same facts as short text for a language model.

**Live demo: [step-feature-desk.demo.tanglement.ai](https://step-feature-desk.demo.tanglement.ai)**

The sample parts are made up.

## Try it

1. Press **Guided tour**.
2. Press **Sensor housing**, then tap a red finding: its faces turn orange.
3. Open **Change the dimensions**, set the pocket corner radius to 6 and the pocket depth to 10, and rebuild.
4. Press **Read your own STEP file**.

## What it computes

| Output | From |
|---|---|
| Holes (through, blind), bosses, inside radii, pockets | cylinder and plane faces and how their edges meet |
| Square inside corners | two planes meeting at a concave edge parallel to Z |
| Thickness between surfaces | rays cast from each face into the material, to the first near-parallel exit |
| Volume | the triangles of a closed solid |
| Tolerances | ISO 2768-1 medium, by size |
| Process plan | the features, with a step put on hold when its faces carry a failed rule |
| Drawing | the model's edges and cylinder outlines, hidden ones dashed |

## Limits

- Reads planes and cylinders bounded by lines and circles, in one solid of up to 400 kB. Cones, tori, splines and trimmed cylinders are listed as not read, and volume is then left out.
- The tool axis is taken to be Z.
- The thickness check samples points on each face. It can miss a thin spot between samples on surfaces that are not parallel.
- Rule limits are shop rules of thumb chosen for this demo. The process plan has no feeds, speeds or times.
- No language model runs here: the app prepares the text one would read.

## Technical details

Python 3.11 and FastAPI; the geometry code uses the standard library only.

| File | Does |
|---|---|
| `app/parts.py` | writes the sample parts as STEP B-rep |
| `app/step.py` | parses STEP and its faces, loops and edges |
| `app/mesh.py` | triangulates faces |
| `app/analyze.py` | features, measures, checks, process plan, text record |
| `app/draw.py` | the two-view SVG drawing |

`tests/occ_part.step` was exported by OpenCascade, so the reader is tested on a file it did not write.

```
pip install -r requirements-dev.txt
pytest -q
uvicorn app.main:app --port 8080
```
