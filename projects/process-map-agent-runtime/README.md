# Invoice Agent That Survives a Crash

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://process-map-agent-runtime.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://sqlite.org/)

An accounts team pays invoices by hand. This app runs that job as an agent and
lets you crash it halfway, to see whether an invoice is paid once, twice or not at all.

**Live demo: [process-map-agent-runtime.demo.tanglement.ai](https://process-map-agent-runtime.demo.tanglement.ai)**

All suppliers, emails, orders and timings are invented.

![A run whose worker was killed and replaced](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/process-map-agent-runtime/docs/main.webp)

## Try it

1. Press **Run the agent**. The trace shows three steps running at the same time.
2. Press **Kill the worker during the parallel steps**. The trace shows a second worker: saved steps are restored, unfinished ones run again.
3. With the first invoice still selected, press **Kill it right after the payment is made**. The payment step repeats, the panel says nothing happened twice, and one payment is listed.
4. Under **Incoming case**, pick **Invoice that asks for more than was ordered** and press **Run the agent**. The invoice is held and no payment is listed. Click a map step to see its input and output.
5. Press **Run the 27-case check**. It runs three invoices, with and without a kill at each step, and shows how many passed.

## What it does

| Part of the page | What it does |
|---|---|
| Incoming case | Picks one of three invoice emails and starts a run, with or without a kill |
| Process map | The eight steps, coloured by state. Click one for its input and output |
| Trace | One bar per step and worker, with its time or state |
| What it changed in the outside world | The payment and email rows the run wrote, and who read the invoice |
| Structured logs | JSON lines with the run's trace id |
| Does it hold at every step? | The kill check on three cases |
| Metrics | Prometheus text, also served at `/metrics` |

## How the AI is kept honest

- **The model reads, code decides.** A model is asked only for the invoice number and amount. Plain code decides: the supplier and order must be found, and the amount must not exceed the approved order. Limit: a wrong reading that passes the check below still reaches that comparison.
- **The reading is checked against the email.** The number must occur in the email, and the amount is compared with the amounts in it. A reading that fails is replaced by the rules, and the page says so. Limit: a shortened number, or a different amount from the same email, passes.
- **A step is handed the outputs it names.** Each step in `process.py` lists what it needs, and the runtime passes those results. Limit: a step also gets the run's case id and store, so the code could read more.
- **Progress is saved after each step.** A replacement worker loads the saved results and carries on. Limit: a run gets three workers, then it is marked failed.
- **Each write has a key made from the run and the step.** The database refuses a second row with the same key. Limit: payments and emails here are rows in that database. A real payment system would have to honour the key itself.

![The process map and trace after a kill](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/process-map-agent-runtime/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> V[Supervisor]
  V -->|starts and replaces| W[Worker process]
  W --> M[Process map steps]
  M -->|invoice email| G[Model gateway, optional]
  A --> D[(SQLite: runs, journal, spans, writes, logs)]
  W --> D
```

## Stack

| Layer | Choice |
|---|---|
| Runtime | Python with asyncio, one OS process per worker |
| API | FastAPI and uvicorn, one static HTML page |
| Data | SQLite in WAL mode |
| AI | An optional chat completions endpoint, with a rule-based reader as fallback |
| Tests | pytest, including a real worker kill |

## Run it

Needs Python 3.11 or newer; no model or key.

```bash
cd projects/process-map-agent-runtime
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
python -m ruff check src tests
pytest -q
python -m processrun.evals
uvicorn processrun.api:app --port 8080
```

Set `LLM_GATEWAY_URL` to have a model read the invoice.

## Technical details

- **Model call:** the app posts to `/v1/chat/completions` at that address. It sends no key or model name. A refused connection or an HTTP error falls back to rules. Some other failures are not caught, such as a reply that is an empty JSON list: the worker exits, and after three workers the run fails.
- **The kill:** a real `SIGKILL` that the worker sends to itself after a step's work and before its result is saved.
- **Check:** `evals.py` runs three cases, with a kill at each of eight steps and once with none, without the model, so it tests the runtime, not reading accuracy.
- **Timeout:** a worker still running after 90 seconds is killed. It counts as one of the three.
- **Data:** run state is kept in a SQLite file, `RUN_DB`. Before a new run is added, old ones are pruned to the newest 200.
- **Not included:** leases across machines, exported traces, real payments or mail, sign-in.
