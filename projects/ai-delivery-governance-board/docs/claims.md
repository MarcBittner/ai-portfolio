# Claims

- "Rules decide, the model only proposes values." | src/dgov/kit.py:61 | live page: model proposal was checked and blocked; pytest test_model_answer_is_validated
- "A change that loosens review or the scan is blocked." | src/dgov/domain.py:121 | live page risky change: review and scan checks failed
- "A blocked proposal is refused at approval." | src/dgov/api.py:90 | live page: Approve on the risky change showed the failed checks
- "The rule planner stands in for a missing model." | src/dgov/kit.py:68 | pytest test_model_unreachable_falls_back_to_rules
- "so anyone who can open the page can approve a passing one." | src/dgov/api.py:85 | read every route
- "Four programs, with every number editable" | src/dgov/static/index.html:33 | live page form
- "four blocking findings." | src/dgov/domain.py:64 | live page: Blocking findings 4
- "Try the other three programs" | src/dgov/domain.py:30 | four scenarios listed
- "the server keeps the last 200 proposals and 50 audit entries." | src/dgov/api.py:36 | read

## Not run

- None of the five Try it steps: walked on the live address with Chromium on 2026-12-24, except the other three programs, which pytest and the evaluation cover.

## Pictures

- Pending, a script adds them.

## Unsure

- Nothing.
