# Claims checked for the README

- "Rules decide, and a model only words the note." | src/dcreview/narrate.py:54 | Asked for a review and a note in the local app: the review route does not call the model code
- "A model note is checked before it is shown." | src/dcreview/narrate.py:27 | Local test endpoint wrote "Fix SRS-999.": rejected. Direct calls: "The release is approved." rejected; "You can ship this release today." and "There are 9 minor findings." passed, so the README says so
- "The note says where it came from." | src/dcreview/static/index.html:79 | Read the source line for a template, an accepted draft and a rejected draft
- "It works without a model." | src/dcreview/narrate.py:22 | Ran with no endpoint: "rule-based template (no model configured)"
- "It reads "Not ready for release", with 9 major findings and 1 minor." | src/dcreview/rules.py:113 | Read in the local app
- "The finding closes, the major count drops to 8, and the traceability matrix shows the test on the release build." | src/dcreview/rules.py:105 | Pressed Record fix on VT-12 in the local app

## Not run

- The live address: blocked by the network here. Steps 1 to 5 were done on the app running locally.
- A note from a real language model: only a local test endpoint was used.

## Pictures

Pending: `docs/main.webp` and `docs/after.webp`.

## Unsure

None.
