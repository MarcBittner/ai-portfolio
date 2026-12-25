# Claims

- "The verdict comes from rules." | src/devsecops_pipeline_stage_gate/core.py:32 | ./run.sh test 11 passed; ./run.sh eval accuracy 1.0
- "Cited rule ids are checked." | src/devsecops_pipeline_stage_gate/core.py:72 | test_llm_rejected_when_it_invents_a_rule passed
- "The model is asked only about failures." | src/devsecops_pipeline_stage_gate/api.py:61 | test_llm_not_called_for_pass passed; box disabled locally
- "Two facts are absent, so the verdict is NEEDS-INFO." | src/devsecops_pipeline_stage_gate/core.py:36 | button pressed in Chromium: sast and sca "not provided"
- "Cases: 15 labelled samples across the four verdicts, with 10 rules." | src/devsecops_pipeline_stage_gate/spec.json:130 | ./run.sh eval printed 7, 4, 2, 2 cases; listed rules R1 to R10

- "A model explanation is marked rejected if it holds no id written like [R6], or one such id that did not fail." | src/devsecops_pipeline_stage_gate/core.py:73 | read verify(); test_verify_rejects_invented_rule_id passed

## Not run

- Live address: none. scripts/not-live-demos.txt records a 404, and both address forms answered 404.
- A real model gateway: none available. Stand-in replies only, through the tests.
- Dockerfile: not built.

## Pictures

Pending: docs/main.webp and docs/after.webp are added later by a script.

## Unsure

Nothing.
