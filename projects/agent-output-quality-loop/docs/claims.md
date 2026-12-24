# Claims

- "One set of checks for agent and human code." | src/quality_loop/engine.py:33 | tests/test_loop.py; api review uses the same run_checks
- "A change that loses a passing task is blocked." | src/quality_loop/engine.py:53 | live button that removes the fee cap and card rule: BLOCKED, two tasks
- "Your snippet is parsed, not run." | src/quality_loop/checks.py:18 | read the code: ast.parse only
- "Each task turns on one rule." | src/quality_loop/engine.py:8 | live versions v1 to v4: scores 0, 2, 4 and 5
- "No task passes in v1 and all five pass in v4." | src/quality_loop/tasks.py:1 | live walk
- "Cost: no model is called." | src/quality_loop/engine.py:8 | read the code

## Not run
- Docker image build not run.

## Pictures
- pending

## Unsure
- none
