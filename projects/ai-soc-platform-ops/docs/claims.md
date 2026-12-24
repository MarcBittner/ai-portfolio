# Claims

- "**Code picks the cause and the action.** Six possible causes each have weighted checks over the gathered data." | src/socops/agent.py:12 | `python -m socops.evaluate`: GATE PASS; live verdict Bad deploy with six scores
- "**Changes wait for a person.** A rollback, traffic shift, config revert, throttle or alert change is a proposal until approved." | src/socops/tools.py:8 | live: each sat at awaiting approval until Approve
- "**Unsure means escalate.** When no cause scores 0.60, or the top two are less than 0.25 apart, the agent pages the incident commander instead of choosing." | src/socops/agent.py:13 | live: two changes case paged the incident commander
- "**Log text is treated as data.** Lines that match a few instruction patterns are left out of the checks." | src/socops/guard.py:7 | live second page: 1 line ignored by the guard
- "**The model note is checked lightly.** A very long note is replaced by a note from rules, and so are some notes that name a made-up cluster." | src/socops/narrate.py:37 | `pytest -q`: 82 passed; code read
- "The verdict is a bad deploy, and cost per investigation reads 2.6 times its baseline." | src/socops/agent.py:135 | live: $0.42 baseline to $1.11 now, 2.6x

## Not run
- `pip install -e ".[dev]"` was not run here; the tests and scorecard ran from the source folder with the same dependencies.

## Pictures
- pending, added by the picture script

## Unsure
- none
