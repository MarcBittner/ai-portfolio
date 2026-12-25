# Claims

- "**Code picks the verdict that the gate uses.** The rules read the burn rates and the evidence, and the gate checks an action against that result. The gate reads the rules verdict, not the model's answer." | src/paydesk/api.py:95 | read; tests/test_core.py test_model_disagreement_does_not_change_the_verdict passes
- "**The model's evidence is checked.** A reply in plain prose, or one citing only E99 when the page has no E99 is marked rejected on the page. The one-line reason the model gives is not checked." | src/paydesk/investigate.py:38 | parse() on five bad replies: the four named cases rejected, an invented reason accepted. A cause sent as a list raises TypeError instead (code fault)
- "**The model's summary gets a number check.** The check compares strings of digits: words, reformatted numbers and a right number in the wrong place can pass." | src/paydesk/record.py:64 | unsupported_numbers() flagged a new number; a number spelled in words passed
- "**A replay is blocked when failed requests lack an idempotency key.** The count comes from the sample data, not from a payment system." | src/paydesk/gate.py:25 | replay on the sales-spike incident, on the live demo and in Python: blocked, 21 of 4521
- "**The audit log is a hash chain.** Each entry holds a hash of the one before, and the page checks the chain when it writes the postmortem. An entry edited without redoing its hash fails the check." | src/paydesk/record.py:36 | changed one entry: verify False; rehashed the whole chain: verify True

## Not run

- `python3 -m venv .venv`: ensurepip is missing on this machine, so the environment was made with `uv venv`; the other lines of the block ran.
- The `git clone` line: a copy of the checked-out folder was used.

## Pictures

pending

## Unsure

none
