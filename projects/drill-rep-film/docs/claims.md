# Claims

- "The video stays on the phone." | src/drill_rep_film/static/app.mjs finish() | the body sent holds drill, athlete, duration and reps only; api.py Session has no file field
- "Marks each burst of movement." | src/drill_rep_film/static/reps.mjs | node tests; sample films give 6 of 6 and a recorded webm with 3 bursts gives 3 in Chromium
- "A second send adds nothing and a different set under the same id is refused." | src/drill_rep_film/store.py | tests/test_api.py
- "Each browser sees only its own sets." | src/drill_rep_film/store.py | tests/test_api.py test_one_visitor_does_not_see_another; the key is a random value held in the browser

## Not run

- Not opened on a physical iPhone or Android phone; the phone widths were checked in Chromium.

## Pictures

- docs/main.webp: 1280 px, sample film after Finish set
