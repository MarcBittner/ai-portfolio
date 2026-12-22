# generated-asset-level

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://generated-asset-level-demo.tanglement.dev

![A game level in play, built from generated textures and 3D models](docs/screenshot.png)

Game studios want to use generated art, but a nice picture is not a game asset. This is a small playable level made from generated textures, 3D models and sound, with a record of what it took: every candidate, why most were rejected, what had to be repaired, and what the model makers should fix. The game and its world are invented.

## Try it

1. Press **Start (Space)**. Move with WASD or the arrow keys, or hold the mouse button. Collect five gold idols and avoid the stone guardians. The counter top left shows idols, hearts and time.
2. Press **3**. The models switch to their lowest level of detail and the **triangles drawn** number drops sharply. Press **1** to switch back.
3. Press **N**. The line reads **normal maps off** and the stone on the floor and walls loses its surface relief. Press **N** again.
4. Under **Pipeline, asset by asset**, press **Gold idol (pickup)**. You see the cut-out, the raw 3D output, the game mesh, the colour atlas and every candidate with its verdict.
5. Scroll to **Feedback for the model and product teams** for the findings, with the measured numbers.

## Why it is built this way

- The art is made ahead of time and the site calls no model, so the level loads the same way every time and costs nothing to run.
- Each 3D model goes through one script: remove loose parts, cut to a triangle budget, unwrap, bake the colour, make three levels of detail. Raw output is far too heavy for a game and has no UVs.
- Textures are generated with wrapped edges and scored for seams, because a floor that repeats shows every bad edge.
- Rejected candidates stay on the page. What a model cannot do is the useful part of a test.

## Technical details

- Game: Godot 4.4, GDScript, Compatibility renderer, exported to the web without threads.
- Art: DreamShaper 8 (images and textures), TripoSR (image to 3D), AudioLDM s-full-v2 (sound, licensed for non-commercial use). Scripts are in `pipeline/`.
- Clean-up: trimesh, fast-simplification, xatlas, SciPy.
- Site: Python 3.11, FastAPI, plain HTML and JavaScript. The exported engine files are committed gzip-compressed.
- Tests: pytest checks that shipped models match the recorded triangle counts and budgets, have UVs, that every candidate has a verdict, and that the engine files are served correctly. CI does not rebuild the game or the art.
- Not included: rigging, skeletal animation, video-to-motion, saved scores.

```sh
pip install . && uvicorn asset_level.app:app --port 8080
```
