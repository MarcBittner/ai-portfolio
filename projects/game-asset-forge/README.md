# game-asset-forge

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](LICENSE)

An AI-native game asset pipeline that ends in a playable scene. Type a concept, and it produces a mesh with LODs, PBR maps, a looping animation, a VFX flipbook and a sound effect. Every file is checked against engine limits before it goes into the game, and the same checks become written feedback for whoever trains the model.

**Live:** https://game-asset-forge-demo.tanglement.dev (the first load can take a minute while it wakes).

The generators are small local stand-ins for hosted image, 3D, motion and audio models, so the demo costs nothing to run and gives the same result twice. **Candidate A** carries the defects generative output often has (holes, smeared UV seams, ignored triangle budget, textures that do not tile, clipped audio). **Candidate B** meets the limits. No external model is called. The checks work on any `.glb`, `.png` or `.wav` you upload.

![the game, using the generated assets](docs/screenshot.png)

## Try this (about 3 minutes)

1. **Open the page.** The default concept is already in the game. Collect crystals with WASD, the arrow keys or by dragging.
2. **Switch the model candidate to A** and generate again. Read which gates fail and by how much.
3. **Video to motion reference.** Use the sample bounce, or load a short clip of something moving on a still background. The crystals follow it.
4. **Run the stress test.** Six game briefs on both candidates, scored on quality, controllability and pipeline fit, with a feedback note that names each failure and how to reproduce it.
5. **Take it into an engine.** Download the pack, unzip it into `engine/godot/pack/` and open that folder in Godot 4.3.

## Why it is built this way

A model output that looks good in a preview can still be unusable: too heavy, open where it should be closed, or seamed where it should tile. Those are measurable, so they are measured, and a failure comes with the number, the limit and the fix. Looks, style match and artistic judgement are not measured here and still need a person.

## Technical details

- Python (FastAPI, NumPy, Pillow). The browser game is three.js.
- `generators.py` is the model interface: swap a function for a call to a hosted model and the rest of the pipeline is unchanged.
- `glb.py` writes and reads glTF 2.0 binary. The reader handles uncompressed, single-buffer files; Draco is rejected with a message.
- `gates.py` holds the engine limits: triangle budget, watertightness after welding, degenerate triangles, UV wrap smear, LOD chain, power-of-two size, tiling seam, colour distance from the prompt, flipbook fade-out, clipping, length, loop closure.
- The Godot loader imports the GLB at run time through `GLTFDocument`; it was run headless on Godot 4.3. There is no Unreal or Unity importer here.
- Run it: `pip install -e .[dev] && uvicorn game_asset_forge.app:app`. Tests: `pytest`.
