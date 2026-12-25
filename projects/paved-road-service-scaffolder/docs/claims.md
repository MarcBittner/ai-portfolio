# Claims

- "Code decides, the model narrates." | src/paveroad/session.py:36 | read: findings, fixes, files and cost come from rules.py and generate.py; llm.py only returns note text; pytest 27 passed
- "A reply containing a run of digits that is not in the facts is replaced by a template." | src/paveroad/llm.py:76 | read llm.py:41-42 and 76-77; tests/test_llm.py ran in pytest, 27 passed
- "Roles come from what the service uses." | src/paveroad/rules.py:141 | live: payout sample asked for roles/editor, roles list on Generated pack had no editor
- "Approval waits for blocking findings." | src/paveroad/session.py:61 | local curl: approve with PR-009 open gave 409, blank name 422, fix after approval 409
- "Fixes are checked by an eval." | src/paveroad/evaluate.py:80 | ran python -m paveroad.evaluate: fix_clears 1.0, PASS
- "The right side shows six findings, five of them blocking, each with a short note." | src/paveroad/data.py:2 | live: status "6 finding(s), 5 blocking." with a note under each
- "On seven labelled requests it applies the default fixes and confirms that no finding is left." | src/paveroad/evaluate.py:74 | ran the eval: 7 labelled requests
- "Privacy: requests are kept in memory, up to 200 sessions, under an id the browser makes up." | src/paveroad/session.py:10 | read session.py:83-91 and static/index.html:82

## Not run

- `pip install -e ".[dev]"` as printed: dependencies were installed with uv instead, and the app, tests and eval were run with PYTHONPATH=src.
- Model notes against a local gateway: only the live demo's notes were seen.

## Pictures

pending

## Unsure

none
