# Claims

- "No approval overrides a block." | src/money_scorecard/gate.py:100 | live page: MM-101 stayed BLOCKED; a diff with idempotencyKey only in a comment had no finding (the stated limit)
- "The author's approval does not count." | src/money_scorecard/gate.py:97 | live page: the author's tick on MM-102 was refused; two other ticks cleared it
- "A model finding warns and does not decide." | src/money_scorecard/gate.py:106 | fake reply naming line 1 was rejected; MM-104 with concerns 1 and both approvals was CLEARED (the stated limit)
- "The note's numbers are checked." | src/money_scorecard/llm.py:79 | fake note "We lost 4000 users." was replaced by the code note; "nine thousand users" passed (the stated limit)

## Not run

Every Try it step was run on the live address with a headless browser. The commands under Run it were run from a copy, and /health answered.

## Pictures

Pending.

## Unsure

Nothing kept.
