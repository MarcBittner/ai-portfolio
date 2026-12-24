# Claims

- "Code decides the verdict, the model only explains it." | src/ai_assisted_code_change_bar/api.py:61 | tests/test_api.py with a model reply citing a made-up rule: verdict stayed block
- "A missing fact stops the decision." | src/ai_assisted_code_change_bar/core.py:36 | POST /api/check with spec_linked false and coverage null returned needs-info with R1 failed
- "The model's citations are checked." | src/ai_assisted_code_change_bar/core.py:72 | pytest test_verify_rejects_invented_rule_id; live page showed the verified mark
- "A change in the rules is measured." | src/ai_assisted_code_change_bar/evaluate.py:40 | ./run.sh eval printed overall 1.0
- "there are 10." | src/ai_assisted_code_change_bar/spec.json:25 | POST /api/check with empty facts listed R1 to R10 as unknown
- "coverage, reviewers or diff lines sent as text return a server error, and `1` counts as true." | src/ai_assisted_code_change_bar/core.py:26 | POST with reviewers "2" gave 500; spec_linked 1 gave pass
- "after a block or review it names up to three failing rules and their fixes" | src/ai_assisted_code_change_bar/core.py:55 | read

## Not run

- None of the five Try it steps: all were walked on the live address with Chromium on 2026-12-24.

## Pictures

- Pending, a script adds them.

## Unsure

- Nothing.
