# Claims

- "**The attacked model is simulated.** It is assumed to obey whatever reaches it, so the result measures the safeguards." | src/aisec/redteam.py:1 | live: 0 of 8 stopped with no safeguards, 7 of 8 with all
- "**The gate is plain code.** An open Critical or High risk blocks the release unless a High one is excepted, and so does a safeguard name it does not know." | src/aisec/engine.py:111 | `python -m aisec systems/*.yaml`: two blocked, one passed
- "**Each risk carries references.** A risk names an OWASP LLM Top 10 entry, a MITRE ATLAS technique and a NIST AI RMF function." | src/aisec/catalogue.py:24 | live register columns
- "The page opens on the customer support agent. The gate reads blocked and the red team stops 0 of 8 attacks." | src/aisec/redteam.py:5 | live walk
- "The gate passes and 7 of 8 attacks are stopped." | src/aisec/redteam.py:5 | live walk

## Not run
- `pip install -e ".[dev]"` was not run here; the tests (8 passed) and the command line ran from a copy with the same dependencies.

## Pictures
- pending, added by the picture script

## Unsure
- none
