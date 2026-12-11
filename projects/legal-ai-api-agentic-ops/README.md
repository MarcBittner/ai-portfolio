# legal-ai-api-agentic-ops

A legal AI platform exposes research, drafting and citation-check agents through one API. This is the operations side: an ops agent triages each alert, gathers evidence from the model and tool traces, names the release or prompt version at fault, and runs the matching runbook skill only when it is safe to undo. Anything that changes what lawyers receive waits for a person. It is a variant of [agent-run-tracing-runbooks](../agent-run-tracing-runbooks) with legal API agents and tools.

AI agents fail in ways request logs do not show. A tool times out in step three, or an agent calls the same tool ten times, spends five times the money and still reports success. This traces every model call and tool call with OpenTelemetry, raises an alert from the traces, and starts a runbook with the evidence attached.

**Live:** https://legal-ai-api-agentic-ops.demo.tanglement.ai (synthetic data, no sign-in)

## Try this (about three minutes)

1. **Legal research answers start failing** is already selected. Two agents are alerting. Press **Investigate**: the case-law search tool and its new release are named, each claim links to a trace, and the runbook that is safe to undo has already run.
2. Click **open trace** to see the five second timeout inside one run.
3. Pick **The bill jumps, nothing errors** and investigate: the contract drafting agent loops on clause extraction after a prompt change. No error alert would catch this; cost per run does. Rolling back a prompt changes what users get, so it waits for **Approve**.
4. Pick **A short burst of errors**. Nothing pages.
5. In **What can you afford to keep?**, untick the keep rules and drag the slider to 1%. The storage bill collapses and so do the alerts.

## Why this fits a Lead SRE, agentic operations role

- **Agent-first operations:** the agent triages the alert and gathers the evidence from traces before anyone is paged.
- **Runbooks as executable skills:** each runbook is code with an undo step, not a wiki page.
- **Limits set by a person:** reversible steps such as opening a circuit breaker run by themselves; a prompt rollback or a model reroute waits for approval, and when the model and the rules disagree a person decides.
- **Evals that gate changes:** 48 seeded hours are replayed at four fault strengths so a runbook or rule change cannot quietly get worse.
- **Following one request:** every model call and tool call is an OpenTelemetry span with its release, prompt version, tokens and cost, so a customer report maps to one run.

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
