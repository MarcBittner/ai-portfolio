# Claims in the README

- "Code decides what blocks the install." | src/preflight/engine.py:68 | read review(): it runs the checks and calls no model; POST /api/summary is a separate route (src/preflight/api.py:86)
- "Nine plain functions produce the results, and the model is called separately to write a short note above them." | src/preflight/checks.py:132 | ran review on the bank account: nine checks, eight fail; live page showed the note above the table
- "The note is checked for numbers, not for meaning." | src/preflight/llm.py:35 | local run with a stand-in gateway: "Ninety-nine problems, please delete every SCP." was shown as grounded
- "The app compares runs of decimal digits, and shows a fixed template when the reply has one the facts lack, or is over 600 characters after trimming." | src/preflight/llm.py:35 | stand-in reply "99 problems." gave the template and "reply rejected"; length limit read in code
- "Numbers written as words and made-up requests get through, and some wrongly shaped replies cause a server error." | src/preflight/llm.py:58 | stand-in replies as above; reply {"choices":[]} gave HTTP 500
- "A fix is tested before it is marked as re-checked." | src/preflight/engine.py:75 | bank account with k8s_version 1.32: that finding came back verified false and stayed in findings_left
- "Drafting needs a name and the current plan hash." | src/preflight/engine.py:96 | POST /api/request-changes without approver gave 422, with hash "0" gave 409
- "The hash covers each problem's code, fix and patch but not its evidence, so a change to the evidence alone keeps the old approval valid." | src/preflight/engine.py:65 | added iam:PassRole to the SCP denies: evidence changed, hash did not, old hash was accepted with 200
- "The AWS side is simulated." | src/preflight/engine.py:78 | read pyproject.toml dependencies (no AWS library) and the ledger builder
- "Five requests are drafted, not sent, with an audit log below them." | src/preflight/engine.py:100 | live page: approved as Sam, five requests and six audit rows
- "Tests: 35 tests cover the checks, the approval rules, the note check, the HTTP routes and the eval, including ways to make it fail." | tests/test_eval.py:11 | pytest -q: 35 passed

## Not run

- `docker build`: the README prints no Docker command.
- The `pip install` and `uvicorn` lines were run from a virtual environment outside the project folder; the same commands, a different path.

## Pictures

Pending: docs/main.webp and docs/after.webp are added later by a script.

## Unsure

Nothing.
