# Claims

- "Playbooks mined from all customers" | src/fde_tracker/playbook.py:49 | read mine() and tags_by_customer(): it loops over each entry of CUSTOMERS
- "Code decides ready and cause." | src/fde_tracker/diagnose.py:45 | ran all three customers with no model: READY, BLOCKED and secret_rotation
- "A model can add note items, and its diagnosis wording is kept only if it contains the cause's keyword." | src/fde_tracker/diagnose.py:74 | read narrate()
- "A model item needs a real sentence." | src/fde_tracker/extract.py:96 | read propose_with_model(): q must be in sentences(note)
- "READY means the listed checks passed." | src/fde_tracker/integrate.py:96 | pressed Alder: READY, 7 checks; Cinder: blocked on deliveries
- "The limit: open blockers are not checked, so Brightwave reads READY while legal sign-off is pending." | src/fde_tracker/integrate.py:96 | pressed Brightwave: READY with note B2 pending
- "A named fault needs a matching pattern." | src/fde_tracker/diagnose.py:45 | read diagnose(): without a hit the cause is healthy or inconclusive
- "The limit: "500 internal error after 250 ms" reads as healthy, and "order 429 shipped" as a rate limit." | src/fde_tracker/diagnose.py:56 | diagnose() on both lines
- "Extraction: patterns find ten topics in each sentence, then classify it as blocker, commitment, requirement or context." | src/fde_tracker/extract.py:7 | read TAGS
- "Eval: 25 labelled sentences, 14 logs and 13 configuration cases." | src/fde_tracker/evaluate.py:15 | ./run.sh eval and the page printed 25, 14 and 13

## Not run

- The live address is refused by this session's network. Try it was done in Chromium against a local run of the same code.
- The Dockerfile was not built. No model gateway was run.

## Pictures

Pending: a script adds docs/main.webp and docs/after.webp.

## Unsure

- The live address comes from scripts/live-urls.json and catalog.json and was not opened.
