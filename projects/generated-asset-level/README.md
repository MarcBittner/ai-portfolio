# A small game level made from generated art

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://generated-asset-level-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A game team that wants to use generated art soon learns that a nice picture is not yet something a
game can load. This is a playable level built from generated textures, 3D models and sound, shown
next to the record of how those files were picked and cleaned up.

**Live demo: [generated-asset-level-demo.tanglement.dev](https://generated-asset-level-demo.tanglement.dev)**

The game and its world are invented.

![The level in play, with the idol, heart and triangle counters](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/generated-asset-level/docs/main.webp)

## Try it

1. Wait for the game to load, then press **Start (Space)**. Move with WASD or the arrow keys, or hold the mouse button. Collect the five gold idols and avoid the stone guardians. The top left shows idols, hearts and lantern time.
2. Press `3`. The models switch to their lowest level of detail and the **triangles drawn** number drops to roughly a tenth. Press `1` to switch back.
3. Press `N`. The line at the top reads "normal maps off" and the floor and walls are drawn without their normal maps. Press `N` again.
4. Under **Pipeline, asset by asset**, press **Gold idol (pickup)**. You see the cut-out, the raw 3D output, the game mesh, the colour atlas and four candidates, each with a verdict.
5. Scroll to **Feedback for the model and product teams** to read what was seen from each kind of model and what to ask its makers.

## What it does

- **Play**: the level runs in the browser. Five idols, three hearts and 75 seconds of lantern light.
- **Pipeline, asset by asset**: the chosen prompt, the stages after picking and the candidate pictures with seed and verdict. 3D assets also list triangle counts before and after clean-up.
- **Sound**: a table of sound clips with peak and leading silence, and play buttons for the four chosen ones.
- **Model feedback**: notes on the image, image to 3D and audio models, and a list of three of the models with their licences.

## Why it is built this way

- **The site calls no model.** The art is made ahead of time, committed as files and served by a small FastAPI app. The limit: a new asset means running the offline scripts, several of which need a CUDA GPU.
- **The 3D models share one clean-up script.** It removes loose parts under 1% of the faces, cuts to a triangle budget, unwraps, bakes the colour and makes three levels of detail. The limit: it does not close holes, and the record shows 2 of the 5 most detailed meshes as not watertight.
- **The first texture candidates are scored for seams.** The score compares the jump across the tile edge with the jump between neighbouring pixels. The wrapped ones with a score range from 0.65 to 1.09, and the two unwrapped ones 8.61 and 17.48. The limit: a low score does not mean a good floor. One candidate scoring 0.70 was rejected because it reads as framed tiles.
- **Rejected candidates stay on the page.** The tests ask for one chosen candidate per asset and a prompt and verdict on each. The limit: the verdicts are stored text, and the image script in the repository holds only the first round of prompts.

![The pipeline view for the gold idol, from cut-out to game mesh](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/generated-asset-level/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  S[Offline scripts on a GPU] --> R[Picked art and sound]
  R --> G[Godot project]
  R --> M[Pipeline record]
  G --> W[Committed web export]
  W --> A[FastAPI app]
  M --> A
  A --> B[Browser page]
```

## Stack

| Layer | Choice |
|---|---|
| Game | Godot 4.4, one game script, Compatibility renderer, web export |
| Art models | DreamShaper 8 for images and textures, u2net through rembg for cut-outs, TripoSR for image to 3D, AudioLDM for sound |
| Clean-up | trimesh, fast-simplification, xatlas, SciPy |
| Site | Python, FastAPI, Uvicorn, one static page with plain scripting |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. The web export of the game is already in the repository, so Godot is not needed to play.

```bash
cd projects/generated-asset-level
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn asset_level.app:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** the game has no accounts and saves no scores.
- **Load:** the first load is about 14 MB. `index.wasm` and `index.pck` are committed gzip-compressed, and the server unpacks them when the request does not name gzip as accepted.
- **Data:** `manifest.json` holds the candidates, sound measurements, mesh counts and feedback that the page shows.
- **Sound licence:** the audio model is licensed CC BY-NC-SA 4.0, so non-commercial use only. The page shows this licence.
- **Tests:** shipped 3D models match the recorded triangle counts and have UVs, the most detailed level is within budget, the pictures the record names are served, and `index.wasm` arrives compressed or plain as asked.
- **Not tested:** the tests do not rebuild the game or the art, and do not play the level.
- **Not included:** rigging, skeletal animation and video to motion. Characters are moved by engine code.
