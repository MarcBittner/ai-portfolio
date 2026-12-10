# process-map-agent-runtime

![A run whose worker was killed and replaced](docs/screenshot.png)

**Live:** https://process-map-agent-runtime.demo.tanglement.ai

Finding out how a team does a task is half the job. The other half is an agent that does it reliably. Here a recorded process (a supplier invoice arrives, someone checks it and pays it) is a map of eight steps, and a small async Python runtime runs that map as an agent. The page lets you kill the worker process in the middle of a run and watch a new one finish the job without paying twice. All data is synthetic.

## Try it (about three minutes)

1. Press **Run the agent**. Three steps run at the same time, and the trace shows them overlapping.
2. Press **Kill the worker during the parallel steps**. Saved steps are restored, the ones that were in flight run again.
3. Press **Kill it right after the payment is made**. The new worker repeats that step, and the payment is still made once.
4. Pick **Invoice that asks for more than was ordered** and run it. Nothing is paid; the supplier is told it is on hold.
5. Click any step on the map to see exactly what it was given and what it returned.
6. Press **Run the 27-case check**: a real process is killed after every step of every case.

## Why it is built this way

- **The map is the program.** Each step declares what it needs. The runtime starts everything that is ready, so parallelism comes from the map, not from hand-written glue.
- **Each step sees only what it declared.** Context stays small, and any step can be replayed with the same input.
- **Save after every step, assume the process will die.** A replacement worker reads the saved results and carries on.
- **Writes carry a key made from the run and the step.** A crash between doing something and recording it cannot do it twice.
- **The model reads, code decides.** A model pulls the invoice number and amount out of the email. Both must appear in the email word for word, or rules read it instead and the page says so. Whether to pay is plain tested code.
- **You can see what happened.** Every step is a span, every log line carries the run's trace id, and `/metrics` serves Prometheus counters, step duration histograms and peak memory.

## Technical details

- Python 3.11, asyncio, FastAPI, SQLite (WAL). No agent framework.
- `engine.py`: the scheduler (ready steps as tasks, `asyncio.wait` on first completion), journal and replay.
- `supervisor.py`: starts each worker as a separate OS process and replaces one that exits early, three attempts in all. The kill is a real `SIGKILL`.
- `process.py`: the process map, the step handlers and the check on model output.
- `evals.py`: 3 cases times 9 kill points, reported separately for invoices that should be paid and held. It runs without the model, so it tests the runtime, not extraction accuracy.
- The model call goes to a shared gateway (`LLM_GATEWAY_URL`); unset means rules only.
- Limits: one host, so no leases between machines and no detection of a worker that hangs short of a 90 second timeout. The payment and email are rows in a table, not calls to a real system. Spans and logs follow the usual trace id and span shape but are not exported to a collector.

```bash
pip install -e ".[dev]" && ruff check src tests && pytest -q
python -m processrun.evals
uvicorn processrun.api:app --port 8080
```
