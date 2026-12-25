# Claims

- "A new network version must pass a check before it serves. It needs 97% of holes found, 97% of reported holes real and a mean diameter error of at most 1 pixel. Limit: v1 serves from the start although it fails on scans, and Roll back or Reset demo returns to it." | src/drawing_to_solid/release.py:93 | tests: promote before check and promote of failed v1 returned 409; live page: v1 serving at start, failed the check, Roll back returned to it
- "Clean and scanned drawings are scored separately. Both groups must pass, so a good average cannot hide a bad group. Limit: each group is 25 generated drawings, and no real scan was tested." | src/drawing_to_solid/release.py:14 | ran the check for v1: clean passed, scanned failed, version failed
- "Code re-fits each circle to the ink. A circle is dropped unless ink lies within about a pixel of at least 70% of the points tested around it. Limit: other shapes can pass this, as the square mark does under v1." | src/drawing_to_solid/release.py:25 | built the scanned cover with v1 on the live page: hole 6 sat on a square mark (screenshot looked at)
- "Edited features that cannot be cut are refused. If two holes overlap or one crosses the edge, the app shows an error instead of rebuilding. Limit: reading a drawing can merge close holes or drop one near the edge without saying so, and walls between holes are not checked." | src/drawing_to_solid/solid.py:28 | tests post two overlapping holes and one over the edge to /api/model: 422
- "Measured by the release check: v1 finds real holes on clean drawings but only 92.5% of its reports on scans are real." | src/drawing_to_solid/release.py:45 | live page check of v1: scanned precision 92.5%, clean row passed
- "v2 passes both groups, with 99.3% on scans." | src/drawing_to_solid/release.py:45 | live page check of v2: both rows Pass, scanned precision 99.3%
- "Three invented drawings: a clean motor plate, a scanned cover and a scanned vent panel" | src/drawing_to_solid/drawings.py:131 | built all three: 5, 9 and 18 holes with v1

## Not run
- This session could not reach a live address. A second reader walked the Try it steps in a headless browser on a local copy.
- `docker build`: not printed, not run.
- Upload limits: width below 5 mm, a 2.1 MB body and a junk file were tried; the pixel limit was read in the code.

## Pictures
pending: docs/main.webp and docs/after.webp are added by a script later.

## Unsure
none
