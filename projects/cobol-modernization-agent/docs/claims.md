# Claims

- "Rules, verdict and roadmap order come from code." | src/modernizer/agent.py:178 | roadmap() sorts by the risk field; ran the app with no gateway and got rules and verdicts
- "A rejected model draft can be retried once." | src/modernizer/agent.py:101 | tests/test_core.py test_bad_model_draft_is_repaired_then_replaced passed (model, model, translator)
- "Generated code is screened before it runs." | src/modernizer/gate.py:109 | tests test_hostile_drafts_never_do_harm passed; the unsafe-call samples showed "not executed"
- "The run pauses for a person." | src/modernizer/agent.py:141 | test_run_waits_for_approval passed; browser showed Approve this rewrite, then the released text
- "The three sample programs and their figures are invented." | src/modernizer/programs.py:1 | read the module
- "The three programs in order of a sample risk score, with exit and rollback notes" | src/modernizer/agent.py:178 | browser showed slices 1 to 3 with risk 2, 3, 5

## Not run

- The live address answered 502, so the Try it steps were run in a browser against a local server with no gateway. The model path was covered only by the test with a replaced model call.
- Run it was run in a copy of the folder with Python 3.13 (16 tests passed, eval exit 0), not 3.11.

## Pictures

Pending.

## Unsure

Nothing.
