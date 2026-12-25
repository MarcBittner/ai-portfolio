# Claims

For the reviewer: each line is a sentence of the README, where the code backs it, and what was run.

- "1. Read the totals: 59 of 72 past quotes would change and 0 of 3 systems are safe to retire." | src/consolidate/engine.py:93 | live demo: 59 of 72, 0 of 3
- "The total price difference falls to 18,504 and the machining system reads "REDIRECT"." | src/consolidate/engine.py:53 | live demo: 18,504 and REDIRECT after the two earlier moves
- "**Past quotes are the test.** Each system's quotes are priced with all of its listed rules, then with the rules moved so far." | src/consolidate/engine.py:36 | read in code; live demo: each move changed the counts
- "**Matching price is not enough.** A job can cost the same and still reach the factory without its drawing revision, export control flag or material certificate." | src/consolidate/engine.py:40 | live demo job S-1041: same price, material certificate lost
- "**The verdict is a fixed rule.** Retire means no quote changes and no field is lost. Redirect means no field is lost and price differences total at most 2% of quoted value." | src/consolidate/engine.py:11 | live demo: KEEP, REDIRECT and RETIRE seen; pytest 7 passed
- "**Estimates can be challenged.** Each card shows the team's figure next to the sum of days for the rules." | src/consolidate/engine.py:79 | live demo cards

## Not run

None.

## Pictures

Pending: added later by a script.

## Unsure

None.
