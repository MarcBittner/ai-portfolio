# Claims

- "Code picks the cause, and a model only words it." | src/ftc/agent.py:214 | ran the guided incidents with no model: causes and actions unchanged
- "A model summary is dropped unless its text contains an involved unit's name." | src/ftc/api.py:87 | tests/test_api_llm.py grounded-summary case
- "The limit: a reply with the wrong cause or the opposite advice can pass." | src/ftc/api.py:87 | read _summary(): only unit names and digits are compared
- "The conclusion points at its evidence." | src/ftc/evidence.py:9 | clicked a chip: the CDU reading slice opened
- "Evidence chips open the reading slice, log event or manual section, and the eval checks that each cited id resolves." | src/ftc/evaluate.py:32 | ./run.sh eval: evidence_resolves 1.000
- "A change to the plant waits for approval." | src/ftc/actions.py:68 | pressed Try to run without approval: HTTP 409
- "While a proposed action is held, running it before approval is refused and written to the audit log." | src/ftc/actions.py:69 | audit log showed "execute refused: not approved"
- "Some alarms get no action." | src/ftc/agent.py:109 | generator and rack buttons both showed No action; tests/test_core.py covers a test over its range
- "The audit log is a hash chain." | src/ftc/actions.py:30 | page showed "hash chain verified"
- "Changing the action or event of a kept entry without recomputing the hashes breaks the check." | src/ftc/actions.py:37 | read verify_chain()
- "The limit: the hash has no key, and dropping the newest entry is not noticed." | src/ftc/actions.py:37 | read verify_chain(): a shorter list passes
- "Eval: six causes on 8 seeds each, so 48 incidents, plus 12 manual questions." | src/ftc/evaluate.py:65 | ./run.sh eval printed 48 incidents, 12 manual questions
- "Three fouling cases come out inconclusive." | src/ftc/evaluate.py:76 | ./run.sh eval: chiller-fouling seeds 2, 4 and 6

## Not run

- The live address is refused by this session's network. Try it was done in Chromium against a local run of the same code.
- The Dockerfile was not built. No model gateway was run.

## Pictures

Pending: a script adds docs/main.webp and docs/after.webp.

## Unsure

- The live address comes from scripts/live-urls.json and was not opened.
