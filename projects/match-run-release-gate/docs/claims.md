# What was run to check the README

App run locally with `uvicorn matchgate.api:app`, steps pressed in Chromium with a script. Tests: `pytest -q`, 8 passed.

The commands under Run it were run as printed in a fresh copy (Python 3.13): the tests passed and the page answered on port 8080.

- "Five checks, three of them against production, the publish and rollback buttons, and the publication history" | src/matchgate/runs.py:122 | Read the five: recall, field values and published IDs use the production run; precision has a fixed floor of 97% (runs.py:114), and the engine check compares DuckDB with SQLite on the candidate (runs.py:93)
- "The five checks pass, and Publication history gains a snapshot marked "(live)"." | tests/test_matchgate.py:28 | Published Run B in the browser: 5 PASS, second snapshot live
- "A failed check stops the publish." | src/matchgate/service.py:118 | Published Run A: refused with three check names. Marked two different companies Same, then published Run B: refused on precision, recall and IDs
- "Recall is compared on the records production already had." | src/matchgate/runs.py:113 | Ran Run B at threshold 9.0: the recall check fails although the vendor feed adds links
- "A fall of up to half a percentage point is let through." | src/matchgate/runs.py:116 | Read: recall may be 0.005 lower
- "In Run B, a shared web domain alone does not merge two companies." | src/matchgate/match.py:73 | Two made-up records with the same domain, different names and nothing else: score 0.0, not merged. Without this guard, company precision falls to 74.7% and the gate fails
- "The domain rule also asks for similar names." | src/matchgate/match.py:75 | Read: name similarity of 0.8 or more. pytest has the subsidiary case
- "The total score can still link them: "Ironvale Capital" and "Ironvale" are linked that way, and two made-up companies with different names but the same domain, phone, city and industry just reached the limit." | src/matchgate/match.py:127 | Run B: the first pair has no rule, scores 6.5 and shares a cluster. "Acme" and "Zebra Holdings" score 6.0 at the threshold of 6.0 and are merged
- "Two companies with different phones and different cities stay apart, until a reviewer marks them Same." | src/matchgate/match.py:80 | Of 3658 such pairs in Run B none shares a cluster. Marked one pair Same: the two are merged
- "The same ranking runs on two SQL engines." | src/matchgate/master.py:13 | Run B with the freshest_wins ranking: 9 values differ. With its own ranking: none
- "A rollback moves back to the earlier snapshot." | src/matchgate/store.py:29 | Published Run B, pressed Roll back: the first snapshot is live again. Pressed again: refused, no earlier publication
- "Data: 320 records from four sources, generated from a fixed seed." | src/matchgate/synth.py:126 | The page reads "The demo holds 320 source records"
- "one SQL statement ranks the values and keeps the first for each field." | src/matchgate/master.py:34 | Read
- "Production and Run B rank by the trust in the source, then by age. Run A ranks by age first." | src/matchgate/master.py:13 | Printed the ranking of each run: trusted_then_fresh for production and Run B, freshest_wins for Run A

## Not run

- The live address: this session's network refuses it. The same steps were done on a local copy.

## Pictures

Pending: docs/main.webp and docs/after.webp.

## Unsure

Nothing left in the text.
