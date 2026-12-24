# Claims checked for the README

- "Code recomputes the numbers." | src/gate/domain.py:96 | test_bad_proposals_rejected passes; live "Threshold 70" rejected
- "The written reason is not fact-checked." | src/gate/domain.py:105 | fake gateway reply with reason "threshold 999" was chosen as the model proposal
- "A rejected answer is usually replaced." | src/gate/engine.py:56 | live "Ask the model first" got invalid JSON and showed the code proposal with the reason; reply with "rules": 5 raised TypeError
- "The label says who proposed." | src/gate/engine.py:49 | live "Run it" showed "Deterministic proposal"
- "The cut-off is 58, the lowest score of a defective example, and 36% of parts go to a person." | src/gate/domain.py:28 | live page
- "Catching each defective example would send 54% of parts to review, above the 20% allowed" | src/gate/domain.py:32 | live page and bad proposal title
- "Code only requires text of 1 to 300 characters." | src/gate/domain.py:105 | code read

## Not run
- Dockerfile build: not run (no image builds in this batch).

## Pictures
- Pending: added later by script.
