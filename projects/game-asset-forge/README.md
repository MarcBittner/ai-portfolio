# Game asset checker: does a generated model work in the game?

[![Live demo: offline](https://img.shields.io/badge/live_demo-offline-lightgrey)](https://github.com/MarcBittner/ai-portfolio/tree/main/projects/game-asset-forge)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A game artist asks an AI for a 3D model, a texture or a sound. It can look fine in a preview
and still break in the game. This app measures generated files against engine limits, puts
them in a small playable scene and writes feedback for the people who train the model.
Small local programs stand in for the AI models.

**Live demo: [offline for now, run it from the source](https://github.com/MarcBittner/ai-portfolio/tree/main/projects/game-asset-forge)**

The data is made up by the program.

![The Game Asset Forge page](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/game-asset-forge/docs/main.webp)

## Try it

Run the app (see Run it), at http://localhost:8000.

1. Under **Concept to asset**, leave **Concept** as it is, set **Model candidate** to **A** and press **Generate and load into the game**. The table **Gates on what was just generated** marks most rows "fail", with the measured value and the limit.
2. Click the game and move with the arrow keys or WASD. Touch a crystal to collect it.
3. Press **Use the sample bounce**. The heights of a built-in bouncing path drive the crystal. With candidate A the loop check reports "fail".
4. Press **Run 6 game briefs on A and B**. A score table and candidate A's feedback note appear.
5. Press **Download engine pack (GLB, PBR maps, VFX sheet, WAV)**. To view the two models in Godot, unzip it into a `pack` folder inside `engine/godot`.

## What it does

| Part | What it does |
|---|---|
| Concept to asset | Makes two models, texture maps, an effect sheet and a sound from one line of text |
| Play it in engine | A small browser game that uses the generated files |
| Gates on what was just generated | Measured value, limit and pass or fail for each check |
| Video to motion reference | Tracks a moving subject in the first 3 seconds of a clip and drives the crystal's bob |
| Stress-test the candidates | Runs two candidates over the same briefs and compares them |
| Check your own model output | Measures an uploaded `.glb` mesh, `.png` texture or 16-bit `.wav` sound |

## Why it is built this way

- **Check rows carry numbers.** Each row has a measured value, a limit and a suggested fix, shown when you hover over "fail". The limit of this: values are rounded, and the power-of-two row shows a limit of 1, which is not a size.
- **One candidate is faulty on purpose.** Candidate A has open meshes, a seamed texture, clipped audio and other defects. On the sample concept at 1280 triangles it fails 11 kinds of check. At 5120 its triangle budget passes, so it fails 10. Candidate B passes every check on the six stress briefs, but that says nothing about a real model.
- **The same brief gives the same files.** The files inside the pack match from one run to the next. The stand-ins take their random seed from the concept text, so a failure can be reproduced.
- **Your own files reach the same checking code.** A `.glb`, `.png` or `.wav` upload skips the level-of-detail, colour, fade-out and loop checks. A `.glb` check measures only the first triangle part in the file. A `.wav` is read as 16-bit audio, so an 8-bit file at full volume can pass the clipping check.

![Check results for candidate A](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/game-asset-forge/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page and three.js game] --> A[FastAPI app]
  A --> P[pipeline.py]
  P --> S[generators.py stand-ins]
  P --> W[glb.py writer]
  A --> G[gates.py checks]
  P --> G
  U[Uploaded file] --> A
  A --> Z[Engine pack zip] --> V[Godot viewer]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Uvicorn |
| Assets and checks | NumPy, Pillow, a small glTF 2.0 reader and writer |
| Browser | Plain JavaScript and three.js |
| Engine viewer | A Godot script |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. The browser page loads three.js from a public CDN, so the page needs a network connection.

```bash
cd projects/game-asset-forge
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn game_asset_forge.app:app --port 8000
```

## Technical details

- **Checks on meshes:** triangle budget, watertightness, degenerate triangles, UV wrap smear (or missing UVs) and, for generated meshes, a level-of-detail chain.
- **Checks on other files:** on the colour texture, power-of-two size, tiling seam and colour distance from a target colour; then effect fade-out, clipping, length and loop closure. The other generated textures are not checked.
- **Privacy:** a video is decoded in your browser and the tracked heights and candidate letter are sent, not the frames. An uploaded file is read into memory, and the app does not write it to disk.
- **Limits:** uploads over 4 MiB are refused. Draco-compressed meshes are not supported. The `.glb` reader expects a single buffer. Uploaded sounds are allowed 2 seconds plus 15%.
- **Data:** there is no database. Files are built on request and a few builds are cached in memory.
- **Not included:** a call to an AI model, a judgement of looks or style, and a full game in Godot. The Godot viewer shows the two models and plays the crystal's animation.
