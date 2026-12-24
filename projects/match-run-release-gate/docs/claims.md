# What was run to check the README

App run locally with `uvicorn matchgate.api:app`, steps pressed in Chromium with a script. Tests: `pytest -q`, 8 passed.

The commands under Run it were run as printed in a fresh copy (Python 3.13): the tests passed and the page answered on port 8080.

- "Five checks against production, the publish and rollback buttons, and the publication history" | src/matchgate/runs.py:122 | Counted the rows on the page: 5
- "The five checks pass, and Publication history gains a snapshot marked "(live)"." | tests/test_matchgate.py:28 | Published Run B in the browser: 5 PASS, second snapshot live
- "A failed check stops the publish." | src/matchgate/service.py:118 | Published Run A: refused with three check names. Marked two different companies Same, then published Run B: refused on precision, recall and IDs
- "Recall is compared on the records production already had." | src/matchgate/runs.py:113 | Ran Run B at threshold 9.0: the recall check fails although the vendor feed adds links
- "A fall of up to half a percentage point is let through." | src/matchgate/runs.py:116 | Read: recall may be 0.005 lower
- "A shared web domain is not enough to merge two companies." | src/matchgate/match.py:76 | Run B without this guard: company precision falls to 74.7% and the gate fails. pytest has the subsidiary case
- "Two companies with different phones and different cities stay apart, until a reviewer marks them Same." | src/matchgate/match.py:80 | Of 3658 such pairs in Run B none shares a cluster. Marked one pair Same: the two are merged
- "The same ranking runs on two SQL engines." | src/matchgate/master.py:13 | Run B with the freshest_wins ranking: 9 values differ. With its own ranking: none
- "A rollback moves back to the earlier snapshot." | src/matchgate/store.py:29 | Published Run B, pressed Roll back: the first snapshot is live again. Pressed again: refused, no earlier publication
- "Data: 320 records from four sources, generated from a fixed seed." | src/matchgate/synth.py:126 | The page reads "The demo holds 320 source records"

## Not run

- The live address: this session's network refuses it. The same steps were done on a local copy.

## Pictures

Pending: docs/main.webp and docs/after.webp.

## Unsure

Nothing left in the text.
