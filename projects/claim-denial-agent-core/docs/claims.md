# Claims

- "A workflow pauses for a person when its approval step says so." | src/denialcore/tools.py:111 | live app, CLM-1007
- "Comparison: with no gateway, 24 runs, three workflows over eight claims, give the same step results from the core as from the one-off." | src/denialcore/generalize.py:63 | test_roundtrip_generalized_equals_one_off
- "Code writes the opening of the letter." | src/denialcore/tools.py:86 | ran CLM-1001 on the live app
- "A guard reads the model's text." | src/denialcore/guard.py:19 | live app, CLM-1007 with the scripted reply
- "It is pattern matching, so invented statements can pass, and so can \"385 dollars\"." | src/denialcore/guard.py:19 | second reader ran both
- "Repeats are checked by key." | src/denialcore/tools.py:120 | test_approval_gate_then_submit_then_idempotent
- "Workflow steps are checked first." | src/denialcore/runner.py:8 | validate_workflow tests

## Not run

- The Dockerfile was not built.
- The run commands were run in a copy of the folder on Python 3.13, not on 3.11.

## Pictures

Pending: docs/main.webp and docs/after.webp are linked and will be added by a script.

## Unsure

Nothing.
