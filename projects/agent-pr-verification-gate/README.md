# agent-pr-verification-gate

Coding agents can open pull requests faster than a team can read and test them. This demo shows a path from pull
request to merge that keeps up: it runs only the tests a change can affect, stops the changes that would hurt in
production, sends the judgement calls to a person, and shows each team where its time goes.

Live: https://agent-pr-verification-gate.demo.tanglement.ai (synthetic repository, no sign-in)

## Try it (about 3 minutes)

1. **An index that would lock the table.** Blocked, with the line that caused it. A model suggests how to test it.
2. **A "flaky test fix" that skips the test.** Green CI is not enough: the gate sees the test was turned off.
3. **A safe change.** Only the web suites run, and it merges on its own.
4. **An access change.** A person approves or sends it back, and the choice is logged. Blocked changes cannot be approved.
5. **Spend cap reached.** The review moves to a cheaper model and says why.
6. **Evaluation.** Labelled pull requests, scored per outcome, including look-alikes.
7. **Where each team waits.** Time in CI, review and QA by team, with one coaching suggestion each.
8. **Decision record.** A short written proposal built from the numbers on screen.

Untick "use the shared free model" to run everything on rules alone.

## Why it is built this way

- **Code decides, the model advises.** Test selection and verdicts are plain tested code. A model can suggest an extra
  check but cannot unblock, approve or merge anything.
- **A suggestion has to point at a line.** If the quoted text is not on the line the model cites, it is thrown away and
  the page shows the rejection.
- **Selection fails open.** A file in an unknown folder runs every suite.
- **Teams, not people.** The delivery view has no per-person figure to rank.
- **Honest labels.** The page names what wrote each piece of text: the hosted model, the small fallback model or rules.

## Limits

The repository, pull requests and month of delivery data are invented. Gates are pattern rules over diff lines, not a
SQL or Terraform parser. The evaluation cases were written alongside the rules, so it is a regression gate and not a
measure of coverage on unseen changes. Model prices are list-price placeholders; the demo spends nothing.

## Technical details

Python 3.11, FastAPI, one static page. No database; the approval log lives in memory.

```
pip install -e '.[dev]'
ruff check src tests && pytest -q
python -m pr_gate.evaluate
LLM_GATEWAY_URL=<gateway url> uvicorn pr_gate.api:app --app-dir src --port 8080
```

| File | What it holds |
|---|---|
| `src/pr_gate/gates.py` | suite selection, blocking gates, review reasons, model spend router |
| `src/pr_gate/review.py` | model prompt, citation validator, rule fallback |
| `src/pr_gate/delivery.py` | seeded delivery month, decision record, number and effect-claim checks |
| `src/pr_gate/samples.py` | the queued and labelled pull requests |
| `src/pr_gate/llm.py` | client for the shared free model gateway |

`GET /health`, `GET /api/queue`, `POST /api/prs/{id}/run`, `POST /api/prs/{id}/decide`, `GET /api/eval`,
`GET /api/delivery`, `POST /api/record`.
