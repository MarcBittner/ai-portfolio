# Claims checked for README.md

- "Check rows carry numbers." | src/game_asset_forge/gates.py:14 | browser table for candidate A: 17 rows with value and limit
- "Each row has a measured value, a limit and a suggested fix, shown when you hover over "fail"." | src/game_asset_forge/gates.py:15 | browser: the title of a fail cell was the fix
- "The limit of this: values are rounded, and the power-of-two row shows a limit of 1, which is not a size." | src/game_asset_forge/gates.py:71 | browser table: albedo.png 250 px, limit 1, fail
- "One candidate is faulty on purpose." | src/game_asset_forge/generators.py:1 | candidate A in the browser: open edges 159, tiling seam 53, clipping 6.7%
- "On the sample concept at 1280 triangles it fails 11 kinds of check." | tests/test_forge.py:25 | pytest; script counting distinct failed gates at 1280 gave 11
- "At 5120 its triangle budget passes, so it fails 10." | src/game_asset_forge/generators.py:161 | pipeline.inspect for candidate A at 5120 gave 10 distinct failed gates (320 gave 11)
- "Candidate B passes every check on the six stress briefs, but that says nothing about a real model." | tests/test_forge.py:19 | pytest passed; also no B failure for 22 prompts at five budgets
- "The same brief gives the same files." | src/game_asset_forge/generators.py:36 | two separate Python processes downloaded /api/pack.zip for A and for B: the 8 file hashes matched
- "Your own files reach the same checking code." | src/game_asset_forge/app.py:80 | posted rock.glb, png and wav files to /api/check
- "A `.glb` check measures only the first plain triangle list in the file." | src/game_asset_forge/gates.py:24 | read of prims[0]; upload of rock.glb with 3 meshes gave one set of rows and no LOD row
- "A `.wav` is read as 16-bit audio, so an 8-bit file at full volume can pass the clipping check." | src/game_asset_forge/gates.py:87 | posted an 8-bit file alternating 255 and 0: clipping 0.0, pass
- "**Limits:** uploads over 4 MiB are refused." | src/game_asset_forge/app.py:14 | pytest posts 4 MB plus 1 byte and gets 413
- "Uploaded sounds are allowed 2 seconds plus 15%." | src/game_asset_forge/app.py:92 | posted a 3 second wav: length follows request failed

- "The files inside the pack match from one run to the next." | src/game_asset_forge/generators.py:36 | per-file hashes matched across two processes; the zip bytes themselves differ by timestamp


## Not run

- Try it step 5, opening the pack in Godot: no Godot here. The download link and zip contents were checked.
- The hosted demo: its old address forwards to the source folder, so all steps were run on a local server.
- The video file upload under Video to motion reference: not tried.

## Pictures

pending: docs/main.webp and docs/after.webp

## Unsure

none
