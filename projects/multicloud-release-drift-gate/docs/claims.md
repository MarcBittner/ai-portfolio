# Claims

- "Code decides promote or hold." | src/release_gate/gate.py:6 | live walk: PROMOTE for AWS, HOLD for the others; tests passed
- "The limit: a pasted plan is judged with a healthy budget and a restore tested today unless you send another age." | src/release_gate/app.py:21 | live: pasted on-prem plan showed burn 0.3x and "restore tested 0 days ago"
- "The ids in a pick are checked." | src/release_gate/triage.py:57 | live: two replies citing a non-existent item fell back to keyword rules
- "The limit: the explanation is not checked, a real id can be the wrong one, and a malformed reply can cause an error." | src/release_gate/triage.py:57 | live GCP card: model named D2 while describing the memory limit, which is D1
- "The page says who picked." | src/release_gate/triage.py:75 | live walk: model tier and keyword fallback both seen
- "The proposed step is worked out again on approval." | src/release_gate/app.py:100 | read decide(); live approval recorded

## Not run

- `python3 -m venv .venv` and `pip install`: this machine's python3 cannot make a venv; the same venv and editable install were made with uv. ruff and pytest (16 passed) were run. The server was not started for this project; the live address was walked instead.
- Terraform and the pipeline templates: not run.

## Pictures

Pending: main.webp and after.webp are added by a later script.

## Unsure

Nothing.
