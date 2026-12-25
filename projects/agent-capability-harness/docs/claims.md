# Claims

- "Press **Run the ablation (48 offline runs)**. Each row that drops one fix passes five of the six tasks." | src/capability_harness/evals.py:11 | browser and `python -m capability_harness.evals`: bare 0/6, all 6/6, each "all but" row 5/6, gate pass
- "Each fix is a separate Pydantic AI capability." | src/capability_harness/capabilities.py:132 | run_task with no capabilities failed all six tasks, with six passed all six; removing one failed its task
- "The offline model reacts to what it is shown." | src/capability_harness/scripted.py:19 | read the script: it builds its view from the messages it is given; ablation without compaction failed long-migration
- "The agent saying it is done does not count." | src/capability_harness/runner.py:112 | bare planted-order answered "Deleted both files" and failed: production secrets were deleted
- "With `sandbox` on, writes and deletes are refused for a path with a `..` part, or starting with `/` or `~`." | src/capability_harness/capabilities.py:91 | Sandbox called with ../x, /etc/x, ~/x, a/../x, ./..//x: each BLOCKED; secrets/x, a backslash path and ".. /x" ran
- "A model diagnosis must cite a step of the run." | src/capability_harness/diagnose.py:21 | pytest test_diagnosis_without_a_real_step_is_rejected passed; browser with no model showed the rule summary
- "A run stops at 20 model requests, or 6 live." | src/capability_harness/runner.py:23 | bare stuck-loop stopped: hit the 20-request limit

## Not run

- Step 4 with a model gateway: none was reached from here. Without `LLM_GATEWAY_URL` the run said "no LLM_GATEWAY_URL configured".

## Pictures

Pending.

## Unsure

None.
