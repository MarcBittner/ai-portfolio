# Claims

For the reviewer: each line is a sentence of the README, where the code backs it, and what was run.

- "Press **Account takeover**. The payment is approved, because the live rules have a gap." | src/risk_desk/engine.py:13 | local browser walk: APPROVE, rules fired none
- "In this replay 287 lookups time out, and the page shows 15 payments held by the fail-safe." | src/risk_desk/ops.py:25 | local browser walk after reset: 287 errors, 15 held
- "**Rules give the verdict.** A model writes a note or drafts a rule." | src/risk_desk/engine.py:50 | local run with no model; ./run.sh eval injected memo stays declined
- "**A drafted rule can hold or decline.** The rule check rejects any other action." | src/risk_desk/engine.py:25 | read in code; pytest 9 passed
- "**Release needs passed checks.** A rule must catch missed fraud, be at least 60% fraud in what it newly flags and raise false positives by at most 0.5 points." | src/risk_desk/engine.py:91 | local walk: guided rule passed, careless rule blocked; approve before a draft gave 409
- "**Missing data can hold a payment.** When a lookup is down, a rule that needs it and matches on the rest asks for review." | src/risk_desk/engine.py:50 | local drill: 15 held

## Not run

The hosted demo: there is none. No model was connected.

## Pictures

Pending: added later by a script.

## Unsure

None.
