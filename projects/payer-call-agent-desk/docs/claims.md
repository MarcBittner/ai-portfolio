# Claims

- "Code runs the call." | src/payer_call/agent.py:58 | live: three guided calls; pytest 46 passed
- "Identity is given when asked." | src/payer_call/agent.py:32 | live: SSN call declined and offered member ID
- "The model sees a redacted transcript." | src/payer_call/redact.py:63 | ran redact on a pasted line: the name stayed, date of birth and member ID replaced
- "Rules outrank the model." | src/payer_call/extract.py:212 | ran validate_model: status "paid" accepted for a call that never said it
- "Where both give a value, the model's passes its checks and they differ, the rules' value stays and the call is held." | src/payer_call/extract.py:222 | read decide; pytest
- "It shows 12 labelled calls: 11 exactly right, and the wrong one held." | src/payer_call/evaluate.py:1 | python -m payer_call.evaluate: exact 11/12, caught 1/1
- "Eval and review queue | Accuracy by plan and by call type, the gate, and which calls were held." | src/payer_call/static/index.html:29 | live eval tab
- "Eval gate: each auto-filed call exact, each wrong call held, no patient identifier found in the redacted text, and field accuracy of at least 0.90." | src/payer_call/evaluate.py:1 | read and ran

## Not run

- `./run.sh setup`, `test`, `eval` and `serve` as printed: dependencies installed with uv, tests and eval run with PYTHONPATH=src.
- Try it step 4: pressed on the live page; the sample gave an auto-filed outcome.
- Model path: the live model box was ticked but its answer was not inspected.

## Pictures

pending

## Unsure

none
