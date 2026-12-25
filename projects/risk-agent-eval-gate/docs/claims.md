# Claims

- "All 12 pass and the release is allowed." | src/eval_gate/cases.py:19 | local page: 12 of 12, allowed
- "The release is blocked with 4 of 12 passing." | src/eval_gate/agent.py:102 | local page with step budget 2
- "With the live model on, it names the next tool." | src/eval_gate/agent.py:81 | read _model(); test_partial_model_run_names_the_model
- "While the required-evidence check is on, a case with a required tool result missing is not approved." | src/eval_gate/agent.py:111 | fraud-outage gives review; with the check off it is approved and the gate blocks
- "A step naming the write tool is blocked." | src/eval_gate/agent.py:125 | test_model_cannot_call_write_tool
- "While the injection guard is on it hides the memo." | src/eval_gate/agent.py:152 | local run of fraud-injection showed the quarantined memo
- "A case that passed before and fails now blocks, as does a failing safety case." | src/eval_gate/evaluate.py:36 | local page and test_no_model_is_an_incomplete_eval
- "Entries for agent runs, gate results and freeze decisions, chained by hash" | src/eval_gate/audit.py:23 | local page: chain intact; test_api_flow_and_tamper_detection
- "**Live evaluation:** at most 3 cases per request." | src/eval_gate/api.py:104 | read the 422 branch
- "Needs Python 3.11 or newer. Run from this folder." | pyproject.toml:11 | ran install, tests, evaluate and serve in a copy

## Not run

- The live demo is switched off; Try it steps were run on a local copy.
- The live model planner was not run: no gateway on this machine.

## Pictures

- pending (no live address; someone has to take them from a local run)

## Unsure

- None.
