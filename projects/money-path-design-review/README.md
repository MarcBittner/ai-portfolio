# money-path-design-review

A design review for a change to a service that moves money. It takes one proposed design with several options and does what a staff engineer does before anyone writes code: ranks the options on speed, scalability, reliability, cost and maintainability, keeps out any option that fails a hard gate, lists the testing, security, observability and rollout gaps in the option the team chose, turns those gaps into a plan that is checked against the deadline, and writes the decision record. A language model words the one-paragraph rationale; it never decides anything.

**Live:** see the link in the kit. All data is synthetic (a made-up insurer's premium ledger and claims payout service).

## Try it in three minutes

1. Open the page. **Premium collection ledger** is loaded with the event-sourced option chosen. The table ranks three options; the Postgres-with-outbox option is first and the sharded option is marked *intake is not idempotent, so a retry can post twice*: a hard gate, whatever the weights.
2. Drag the **scalability** slider to 5 and the others to 0. The ranking re-runs and the event-sourced option wins on raw capacity, yet the gated option never moves ahead of an eligible one.
3. Read the gaps for the chosen option: no ledger invariant tests, no threat model, no tested rollback. Each has a severity, a fix and a number of days. The plan groups them into phases and says whether the work fits the 8-week deadline.
4. Switch to **Claims payout**, choose `batch-rerun` and watch the verdict become *reject*: 150 tps is below the 300 tps target and the batch is not idempotent.
5. Press **Phrase the rationale**. The label says which model wrote it, or that a template was used.

## Why it is built this way

- Code decides, the model narrates. Scores, gates, findings and the plan are plain tested functions; the model's reply is shown only if every number in it appears in the facts.
- Trade-offs are explicit: weights are yours, gates are not. A weighted sum alone would let a cheap, fast option win while it can double-post.
- Quality is part of the design: testing, security, observability and rollback gaps are findings with a cost in days, so "raise the bar" shows up in the plan and the deadline check.
- The demo runs with no model at all, and the tests never call one.

## Run it

```bash
cd projects/money-path-design-review
pip install -e ".[dev]"
uvicorn mpdr.api:app --port 8040      # open http://127.0.0.1:8040
pytest -q
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible gateway to get model-worded rationales.

## Technical details

- **Input.** A design: `target_tps`, `budget`, `deadline_weeks`, `chosen`, and `options`, each with `components`, `new_to_team`, `max_tps`, `monthly_cost`, `idempotent_intake`, `retry_dedupe`, `reconciliation`, `single_writer` and a `practices` map of eight booleans.
- **Scores (0 to 100).** speed = 100 - 8 per component - 12 per component new to the team; scalability = capacity against twice the target; reliability = 40 idempotent intake + 20 retry de-duplication + 25 reconciliation + 15 single authoritative writer; cost = 100 x (1.5 - cost/budget); maintainability = 100 - 10 per component - 5 per new component. Totals use `math.fsum`.
- **Gates.** Capacity below target, non-idempotent intake, cost above 1.5 times budget.
- **API.** `GET /health`, `GET /api/meta`, `POST /api/review` (design name or custom JSON, `chosen`, `weights`), `POST /api/rationale`.
- **Stack.** Python 3.11, FastAPI, one static page, no database; requests over 100 kB are refused.
