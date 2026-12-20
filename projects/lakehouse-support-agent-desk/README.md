# Support-desk agent on a lakehouse

A support-desk agent is only as good as the data it reads and the checks around it. This demo builds a small lakehouse (bronze, silver and gold layers with data-quality rules), lets you ask it questions in plain language, and measures an agent that answers support tickets: accuracy by week, drift, cost, latency and the failure alerts a production workflow carries.

**Live:** https://lakehouse-support-agent-desk.demo.tanglement.ai

All data is synthetic: CRM companies, 241 support tickets over six weeks and 90 invoices.

## Try this (about 3 minutes)

1. **Ingest batch 1**, then **batch 2 (incremental)**. The table shows each source's row count and the rules that failed. Rows with a missing id, a bad owner address, an unknown account or a non-positive invoice amount go to quarantine; the second batch merges newer versions of two companies instead of duplicating them.
2. Press one of the questions under **Ask the gold views**. Each maps to one reviewed read-only SQL statement, shown with its result. Type something unrelated and it is refused.
3. **Run the evaluation.** Weeks 1 to 4 sit near 90%. In weeks 5 and 6 a new kind of ticket (partner payouts) appears: tickets get closed with the wrong answer, accuracy falls under the floor, and three alerts fire: accuracy, wrong resolutions and unseen words. The audit rows below name each failing run.
4. **Add payout rule and re-run.** The same ticket set is scored again and the release gate checks that no week got worse and that alerts shrank. The drift alert stays, because the words really are new.
5. **Draft handoff note.** The shared model gateway writes two sentences from the evaluation facts. The page shows which model tier answered; a small fallback model is labelled as one.

## Why it is built this way

- **Trusted data first.** The agent reads `gold.account_health`, never raw tables. Bad rows are quarantined with a reason instead of silently dropped.
- **Questions become reviewed SQL.** A plain-language layer that invents SQL is a risk; this one picks from a reviewed list and says when it cannot answer.
- **Wrong answers are worse than escalations.** The evaluation counts a ticket closed with the wrong answer separately from one escalated to a human.
- **Drift without labels.** The unseen-word rate needs no human labels, so it can run on live traffic and warn before accuracy can be measured.
- **Every run leaves an audit row** with run id, agent version, input hash, tools used, decision, owner, latency and estimated cost.

## Technical details

- Python 3.11, FastAPI, SQLite. Schemas are attached databases (`bronze`, `silver`, `gold`, `quarantine`), addressed `schema.table` like a catalog's `catalog.schema.table`; gold tables are materialised once per request, the way a materialised view would be.
- The agent is rule based on purpose, so the evaluation is deterministic and runs in tests. A model is used only for the handoff note, through `LLM_GATEWAY_URL`; its text is dropped if it does not use the facts.
- Cost is estimated from token counts at an illustrative price per 1,000 tokens; latency is measured per run.
- Thresholds: accuracy floor 85%, wrong-resolution rate 3%, unseen-word rate 12%, baseline vocabulary taken from weeks 1 and 2.
- Run: `pip install -e ".[dev]" && uvicorn lakehouse_agent.api:app --port 8080`; tests: `pytest -q`; lint: `ruff check src tests`.
