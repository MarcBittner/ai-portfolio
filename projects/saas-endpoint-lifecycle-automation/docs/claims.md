# Claims

- "The model cannot change the plan." | src/lifecycle/agent.py:18 | read read_request(): the pattern event is returned unchanged
- "A doubtful note is thrown away." | src/lifecycle/agent.py:68 | live page: a model reply was rejected by the validator
- "Three extra rights are held, not refused." | src/lifecycle/execute.py:104 | live page scenario 2, apply without and with the box
- "The audit log shows edits." | src/lifecycle/tenant.py:63 | live page: edit entry 3 and verify
- "One entry per attempted step, linked by hashes" | src/lifecycle/execute.py:104 | read apply_plan(); skipped steps are not logged
- "a request for both finance payer and finance approver is blocked" | src/lifecycle/corpus.py:44 | live page scenario 5: blocked
- "at most 100 sessions, lost on restart." | src/lifecycle/api.py:19 | read MAX_SESSIONS
- "The 27 labelled requests were written with the rules and do not measure real requests." | src/lifecycle/evaluate.py:18 | live Eval: 27 labelled requests

## Not run

- Try it steps were run on the live address. The Run it commands were run in a fresh copy (26 tests passed). The Scripts button output was not executed.

## Pictures

- Pending: added by script.

## Unsure

- Nothing left unproved.
