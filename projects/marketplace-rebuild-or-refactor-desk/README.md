# marketplace-rebuild-or-refactor-desk

The first big call a new engineering leader gets at a wholesale marketplace: which parts do we rebuild, which do we refactor, and which do we leave alone? This page answers it from delivery numbers, cloud cost, SOC 2 gaps and what the engineers wrote, then turns the answer into a roadmap, a budget and a memo for the board.

**Live:** https://marketplace-rebuild-or-refactor-desk.demo.tanglement.ai. All data is made up.

![The plan page](docs/screenshot.png)

## Try it (about three minutes)

1. **The calls.** With 36 engineers, ordering and the state track-and-trace connectors are rebuilds: their design cannot do what the business needs and the numbers show it. Payments and the mobile app are refactors.
2. **A wish is not evidence.** Click **Catalog and search**. "I would love to rewrite this in Go" is read as an opinion, so the call is to cut unused search capacity and nothing more.
3. **Press Cut to 8.** The plan is blocked: an audit fix lands after the audit and the work runs past three years.
4. **Write the board memo.** A model words it. If it adds a number the plan does not contain, or hides that the plan is blocked, the memo is thrown out and the code-written one is shown.
5. **Run the eval** to see how the note reader scores, including the note it gets wrong.

## Why it is built this way

- **Code decides.** A rebuild needs two things at once: a note saying the design is the limit, and at least two delivery numbers over the bar. A model never changes a call.
- **Evidence is quoted.** Each reading points at the words in the note. A model reading whose quote is not in the note is rejected.
- **Audit work goes first.** SOC 2 fixes are scheduled before any rewrite, and a plan that misses the audit cannot be approved.

## Technical details

Python 3.11, FastAPI, one static page. No database.

| File | Job |
|---|---|
| `src/rrdesk/data.py` | The made-up platform: six areas, metrics, notes |
| `src/rrdesk/notes.py` | Keyword reader and the check on model readings |
| `src/rrdesk/plan.py` | Calls, roadmap, budget, audit and three-year blockers |
| `src/rrdesk/llm.py` | Gateway client and the memo checks |
| `src/rrdesk/evaluate.py` | Labelled notes and the regression gate |

```bash
pip install -e '.[dev]'
pytest -q
PYTHONPATH=src python -m rrdesk.evaluate
PYTHONPATH=src uvicorn rrdesk.api:app --port 8080
```

Set `LLM_GATEWAY_URL` to an OpenAI-style gateway to turn the model on. Without it the page works and says the model is unavailable.

Limits: the thresholds and costs are round planning figures, the roadmap is one stream of work with no dependencies, and the eval set is small and hand written, so it guards against regressions rather than measuring accuracy.
