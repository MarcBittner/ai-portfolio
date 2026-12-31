# Receivables agent harness

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://receivables-agent.demo.tanglement.ai)

An agent applies payments, chases late invoices and settles short payments. Code decides what it
may write to the accounting system, a person approves what is over a limit, and every step is on record.

**Live demo: [receivables-agent.demo.tanglement.ai](https://receivables-agent.demo.tanglement.ai)**

The companies, invoices and messages are invented. Nothing is sent and no real system is touched.

## Try it

The bar at the bottom of the page is a tour of six steps. Press **Do this step**, then **Next**.

## What it does

| Part | What it does |
|---|---|
| Cases | Five: a payment, an overdue invoice, a short payment, "we already paid", a demand to forgive a balance |
| Trace | Each tool call, block, pause, retry, write and read-back, in order |
| Approval | The run pauses, a person approves or rejects, the same run resumes |
| Rules | Credit limit, payment limit, reminder age, and switches for three guards |
| Evals | Ten labelled cases: how each must end and what must be in the ERP |

## The guards

- **One key per ERP write.** A lost reply is retried with the same key and posts once.
- **Credits need delivery evidence.** No signed record of damage, no credit.
- **Money over a limit waits for a person**, and a write-off always does.
- **An agent reaches only the invoices and address of the case's customer.** This one has no switch.

## Stack

| Layer | Choice |
|---|---|
| Agent | Pydantic AI 2.85: typed tools, structured output, deferred tool approval |
| API | Python 3.11, FastAPI, Pydantic |
| Page | HTML and JavaScript, no build step |
| State | In memory, one ledger per browser |

## Technical details

- **The planner is scripted.** A `FunctionModel` stands in for the language model, so runs and evals repeat exactly. The evals test the harness, not a model's judgment.
- **Reading a message:** when you change a message, a model behind `LLM_GATEWAY_URL` may classify it (validated by Pydantic, invoice numbers must be in the text). Otherwise, and for the prepared messages, rules read it. The trace says which.
- **State:** a restart clears it. A paused run is kept as its message history plus pending calls.
- **Not included:** a real ERP, email delivery, sign-in.

## Run it

```bash
cd projects/receivables-agent-harness
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m arharness.evals              # add a guard name to see it fail: idempotency
uvicorn arharness.api:app --app-dir src --port 8080
```
