# Claims checked for README.md

- "The models switch to their lowest level of detail and the **triangles drawn** number drops to roughly a tenth." | game/main.gd:281 | local server in a headless browser: 121412 at LOD0, 13436 at LOD2
- "The site calls no model." | src/asset_level/app.py:25 | read of app.py: no outbound call; the server ran with nothing else running
- "The 3D models share one clean-up script." | pipeline/clean.py:45 | read of clean.py: one loop over relic, guardian, pillar, urn and explorer; the script was not run
- "It removes loose parts under 1% of the faces, cuts to a triangle budget, unwraps, bakes the colour and makes three levels of detail." | pipeline/clean.py:54 | read of clean.py
- "The limit: it does not close holes, and the record shows 2 of the 5 most detailed meshes as not watertight." | pipeline/clean.py:66 | manifest: lod0_watertight false for guardian and explorer
- "The first texture candidates are scored for seams." | pipeline/textures.py:7 | read of seam(); the script was not run
- "The wrapped ones with a score range from 0.65 to 1.09, and the two unwrapped ones 8.61 and 17.48." | src/asset_level/static/manifest.json:1 | listed the seam values of the texture candidates in manifest.json
- "One candidate scoring 0.70 was rejected because it reads as framed tiles." | src/asset_level/static/manifest.json:1 | ground seed 12: seam 0.7, verdict says framed tiles
- "Rejected candidates stay on the page." | src/asset_level/static/app.js:28 | browser: Gold idol tab showed four candidates with verdicts

## Not run

- The live address: this session's network refuses hosts of that kind, so the steps were run on a local server.
- Playing to a win or a loss: the level was started and the keys 1, 2, 3 and N were pressed. The rules of winning and losing were read in game/main.gd.
- The pipeline scripts: they need a CUDA GPU.

## Pictures

pending

## Unsure

none
