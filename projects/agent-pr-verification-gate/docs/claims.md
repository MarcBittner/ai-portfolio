# Claims

- "The model advises, code decides." | src/pr_gate/gates.py:127 | live walk with the model off: same verdicts; decide() takes no model input
- "A suggestion has to quote its line." | src/pr_gate/review.py:27 | tests/test_core.py citation checks
- "A blocked change cannot be approved." | src/pr_gate/api.py:77 | read the route; tests
- "An unknown folder runs every suite." | src/pr_gate/gates.py:32 | python -m pytest, selection test
- "Ten sample changes, each marked blocked, needs a person or merges itself" | src/pr_gate/samples.py:37 | counted the queue
- "Which of eleven suites would run, their minutes and cost" | src/pr_gate/gates.py:10 | counted SUITES

## Not run
- Docker image build not run. The live model was not used.

## Pictures
- pending

## Unsure
- none
