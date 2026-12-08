# marketing-data-agent

**A data agent for marketing teams.** Ask a question about customers, orders or campaigns in plain English. The agent writes the SQL, a guard decides whether it may run, code checks the answer a second way, and a campaign brief is drafted that a person approves before anything would be sent.

Live demo: https://marketing-data-agent.demo.tanglement.ai Runs on a synthetic warehouse of 1,200 customers, about 4,500 orders and 4,200 campaign sends. No real data, no contact details anywhere in it.

## Try it in three minutes

1. Press **Clean question**. The agent answers "how many lapsed customers are opted in, per region" and shows the SQL that ran, a green "result check" (the number was recomputed independently), and a trace with the time each step took.
2. On a result row, press **Brief**. You get an audience size, the best channel from past sends, an expected number of conversions, and a draft message. Press **Approve and simulate**: it reports a dry run and "messages actually sent: 0". Open the **Audit** tab to see every step recorded.
3. Press **Ambiguous question** ("How are we doing?"). The agent will not guess. Pick a metric and a breakdown and run it; your choice is logged as a human override.
4. Press **Refused question** (asks for email addresses). It is blocked before any model is called.
5. Press **Faulty model output**. A model is simulated inventing numbers and a row id that does not exist. The fake id is dropped, the numbers are rejected, and the code-written sentence is used. The "simulate" menu can also make the model write a `DELETE` or read system tables: the SQL guard rejects it and the verified query runs instead.
6. Open **Eval**: 53 labelled cases scored per class, reproducible offline.
7. Optional: tick "let the model gateway write the SQL" and ask again. A small CPU model answers in about a minute; the page says which model answered, and if its SQL disagrees with the independent check, it says that too and shows the verified query instead.

## Why it is built this way

A data agent that sounds sure and is wrong costs a marketer a bad campaign. So the model is never the source of truth:

- The **model proposes**, the **code decides**. SQL from a model is untrusted input.
- Every answer is **verified a second way**: the result of the SQL is compared with a pure-Python recomputation from the raw rows. A disagreement falls back to the verified query and says so.
- Any action (a campaign) is **proposed, approved, simulated and audited**. The demo has no send path at all.
- The page always says **who answered**: the deterministic offline path, or which tier of the free gateway.

## Run it

```
pip install -e ".[dev]"
uvicorn mdagent.api:app --port 8080
python -m mdagent.evaluate     # the eval, offline, prints per-class results
pytest -q
```

Without configuration it runs fully offline. To let a model write the SQL and the brief text, set `LLM_GATEWAY_URL` to the shared gateway (`projects/llm-gateway`) and tick the box in the page. No key lives in this project.

## Technical details

- **Stack:** Python 3.11, FastAPI, SQLite in memory, a single static page. One container, small memory, no external database, `GET /health`, port from `$PORT`.
- **Warehouse (`warehouse.py`):** four tables (`customers`, `orders`, `campaigns`, `sends`) generated from a fixed seed. No name, email or phone column exists, so individual-level requests cannot be answered even if the guard failed.
- **Semantic layer (`semantic.py`):** eight metrics and six dimensions defined once. A question is parsed into metric, dimension, filters and a confidence; SQL is composed from those definitions. Below 0.7 confidence the agent asks instead of guessing. The same module holds an independent reference that recomputes any result from raw rows without SQL.
- **SQL guard (`sqlguard.py`):** three layers. Text screen: one statement, SELECT only, no comments, forbidden keywords. SQLite authorizer: reads are allowed only on listed table and column pairs and listed functions, so aliases, `sqlite_master` and `pragma` tricks fail at prepare time. Execution budget: result capped at 200 rows and a step limit aborts runaway joins.
- **Pre-model refusals (`guardrail.py`):** write requests, individual contact details, protected-attribute targeting and out-of-scope asks are refused before any model call. The trace shows only the guardrail step.
- **Verification (`verify.py`):** every number in a narration must appear in the result (or be a total or share derived from it) and every `[row:<key>]` citation must be a key of the result. Unknown ids are dropped and listed; stated numbers that drift replace the whole narration with the code-written one.
- **Brief flow (`brief.py`):** audience size and per-channel click and conversion rates come from guarded queries over opted-in customers; expected conversions and revenue are arithmetic on those. A model may phrase the brief (model path only), under the same number check. States: proposed, approved or rejected, simulated. The simulation never sends.
- **Model path (`llm.py`):** OpenAI-compatible call to the gateway with the visitor address forwarded for per-visitor limits, short outputs because the fallback tier is a CPU model. It is off unless the visitor ticks the box. The reply's tier is shown; a fallback tier is labelled as a small model. A gateway error, a visitor limit or the gateway's own offline text falls back to the code-written path and is shown as a check. Question narration is always code-written; the narration check is exercised by the simulated faulty model and the eval.
- **Cost trace:** per-step milliseconds and token counts. Billed cost is $0.00 (free gateway or offline); a paid-rate figure is shown as an estimate only, at an indicative small-model price.
- **Eval (`evaluate.py`):** 30 answer cases (SQL equals the independent reference), 4 ambiguous, 6 refusals, 10 unsafe SQL strings, 3 narration-drift cases. Deterministic: two runs are equal to the digit, and the test suite asserts it.
- **From prototype to production:** the semantic layer would move to the warehouse's own metric definitions, the authorizer to a read-only database role with row limits and a statement timeout, the audit list to an append-only store, and the simulation to a staged send with per-audience approval. The guard, verification and eval stay as they are.
