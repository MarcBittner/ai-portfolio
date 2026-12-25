# Claims

- "Code decides and the model writes text." | src/bpmndesk/api.py:96 | live: with the box ticked the class and patch were the same; only the text changed
- "The model's digits are compared with the facts." | src/bpmndesk/narrate.py:27 | tests/test_core.py test_narration_rejects_invented_numbers passed
- "A patch waits for a person." | src/bpmndesk/api.py:115 | live: the config changed only after Approve patch; tests/test_api.py reject test passed
- "An "If" sentence with no comparison is refused." | src/bpmndesk/parse.py:88 | live: vague sample rejected; run locally: "over 5,000" parsed as > 5, "Unless ..." read as a step
- "It needs a word such as over or under, then a number, and the same holds for "When"." | src/bpmndesk/parse.py:11 | as above
- "The support triage sample stops at its gateway because no case has a risk score." | src/bpmndesk/engine.py:74 | run locally: incident "cannot evaluate '= risk_score > 70'"

## Not run
No Try it step was skipped. The Run it block was run in a fresh copy with the virtual environment made by uv, because this machine has no ensurepip.

## Pictures
Pending.

## Unsure
None.
