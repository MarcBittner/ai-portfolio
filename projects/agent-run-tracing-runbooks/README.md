# agent-run-tracing-runbooks

AI agents fail in ways request logs do not show. A tool times out in step three, or an agent calls the same tool ten times, spends five times the money and still reports success. This traces every model call and tool call with OpenTelemetry, raises an alert from the traces, and starts a runbook with the evidence attached.

**Live:** https://agent-run-tracing-runbooks.demo.tanglement.ai (synthetic data, no sign-in)

## Try this (about three minutes)

1. **Support replies start failing** is already selected. Two agents are alerting. Press **Investigate**: the failing tool and its new release are named, each claim links to a trace, and the runbook that is safe to undo has already run.
2. Click **open trace** to see the five second timeout inside one run.
3. Pick **The bill jumps, nothing errors** and investigate. No error alert would catch this; cost per run does. Rolling back a prompt changes what users get, so it waits for **Approve**.
4. Pick **A short burst of errors**. Nothing pages.
5. In **What can you afford to keep?**, untick the keep rules and drag the slider to 1%. The storage bill collapses and so do the alerts.

## Why it is built this way

- **One span per model call and per tool call.** An agent run is only debuggable if you can see each step, what it cost and which release served it.
- **Code decides, the model explains.** Alerts, diagnosis and runbook choice are tested code. A model reads the same evidence and gives its own answer; if it cites evidence that does not exist the answer is thrown away, and if it disagrees a person decides.
- **Reversible steps run, the rest wait.** Opening a circuit breaker runs by itself. A prompt rollback or a model reroute needs a name on it.
- **Sampling after the run.** Failed, slow and runaway runs are always kept; ordinary runs are sampled and re-weighted so rates stay honest.

## Run it

```bash
pip install -e .[dev]
PYTHONPATH=src uvicorn agentspans.api:app --port 8080
pytest -q
python -m agentspans.evaluate
```

## Technical details

- `instrument.py` is the API a product engineer calls. Span names and attributes follow the OpenTelemetry GenAI semantic conventions (`invoke_agent`, `chat`, `execute_tool`, `gen_ai.usage.*`); local ones are under `app.`.
- `fleet.py` generates one hour of three agents through the real OpenTelemetry SDK with seeded ids, so every run of the demo is identical.
- `analyze.py` computes rollups, three alert types (success target burn rate, cost per run, p95 run time), the evidence rows and tail sampling.
- `runbooks.py` holds the runbooks and the rule for which may run unattended.
- `diagnosis_llm.py` sends the evidence to a model through the shared free gateway (`LLM_GATEWAY_URL`) and validates the reply. Without a model the rules' diagnosis is shown and the page says so.
- The evaluation runs 48 seeded hours, 12 per class, at four fault strengths. All 48 are diagnosed correctly. The data comes from the same generator the rules were written against, so read it as a regression gate, not as accuracy on production traffic.
- Not included: a collector, a trace store, or real remediation. Storage prices and token prices are illustrative.
