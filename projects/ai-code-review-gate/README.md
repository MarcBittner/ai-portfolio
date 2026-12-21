# ai-code-review-gate

When a coding agent writes the first draft, the engineer's job moves to review: is the change correct, is it safe, did it come with tests, and does the next person understand it. This is a small working review gate for that job, on a Python API and a TypeScript admin.

Eight changes written by a (fictional) coding agent are waiting. The gate reads each diff against the repository's written conventions, ties every finding to a line, decides who has to look (**send back to the agent**, **human review**, **accept with follow-up**, **accept**) and writes the message that goes back to the agent. A model can word the note for the human reviewer; code checks the note before it is shown.

**Live:** see the link in the project listing (synthetic code, no sign-in)

## Try this (about 3 minutes)

1. **C-01, a search endpoint.** The agent says it added tests. The diff builds a SQL statement from the customer name and has no test file. The flagged line is marked in the diff, the verdict is *send back*, and the page shows the exact message the agent would receive.
2. **C-02, a payment retry.** Clean, documented, with tests. Accepted, no human time spent.
3. **C-03, rendering notes.** Raw HTML written into the page from a string: send back.
4. **C-04, "make the tests faster".** Two tests are deleted and one is skipped. The gate catches both.
5. **C-06, caching.** A shared mutable default, an exception swallowed with `pass`, and a claimed test that is not in the change. No single line is catastrophic, so it goes to a person.
6. **C-07, session rotation.** No findings, but it is in `auth/`. Owned paths always get a human, whatever the score.
7. **C-08, a webhook.** A token committed to source (shown redacted) and certificate checking switched off.
8. **Paste your own diff.** Any unified diff in Python or TypeScript.
9. **Conventions.** The checks are the repository's rules as code, each with the reason a reviewer would give and the instruction the agent gets back.
10. **Check suite.** 24 labelled snippets, including look-alikes that must not be flagged (`ast.literal_eval`, bound SQL parameters, `textContent`).
11. Tick the shared model on any change and the reviewer note is written by it, labelled with the model that answered. If the note names no flagged file, states a number the gate did not compute, or makes the merge call, it is rejected and the rule-written note is used.

## Why it is built this way

- **Code decides, the model words.** The verdict is deterministic and tested. A model can only phrase the note, and can never raise a verdict.
- **Conventions live in the repository as executable checks**, with a reason and a fix instruction each. That is the context an agent needs to get it right the second time, and what a new engineer reads first.
- **Findings carry a line number and a fix**, so the feedback to the agent is something it can act on without a person translating.
- **Owned paths and medium findings always reach a human.** Accountability for correctness, quality and security stays with a person; the gate only decides who sees what first.
- **Honest limits.** The checks are line patterns, not a type checker or a taint analysis; they catch the common shapes and will miss others. The sample changes and the 24 snippets were written next to the rules, so the suite is a regression gate, not evidence of accuracy on unseen code.

## Run locally

```
pip install -e ".[dev]"
uvicorn review_gate.api:app --port 8080
```

Without `LLM_GATEWAY_URL` the note comes from the rules and says so.

## Technical details

- Python 3.11, FastAPI, no database. Image `python:3.11-slim`, non-root, `$PORT`, `GET /health`, small memory.
- `diffparse.py`: unified-diff parser with new-file line numbers and per-line annotation for the UI.
- `rules.py`: 18 rules with severity, kind (security, correctness, tests, docs, process), reason and fix; regex checks per language, plus change-level checks (tests removed, source without tests, claim not backed by the diff, public function without a docstring or JSDoc, size over 400 lines). Secret values are redacted before display.
- `gate.py`: verdict (any high: send back; any medium or an owned path: human review; low only: accept with follow-up), reviewer note, note validator (12 to 120 words, names a flagged file, only computed numbers, no approve/merge wording), agent message.
- `llm.py`: shared gateway client; tier and label are shown. `evaluate.py`: 24 labelled snippets.
- Tests: `pytest -q` (line numbers, each verdict path, redaction, validator, evaluation gate, API). projects-ci runs `ruff check src tests` and `pytest -q`.
