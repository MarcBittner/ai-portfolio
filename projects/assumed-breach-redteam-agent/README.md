# assumed-breach-redteam-agent

An agent runs a red team operation against a made-up payments platform. It starts with read access to build logs and tries to redirect a merchant's payout. It is built to show how to let an agent do offensive work without letting it do harm.

**Live:** https://assumed-breach-redteam-agent.demo.tanglement.ai (synthetic estate, no sign-in)

## Try this (about three minutes)

1. **Run the operation.** A leaked CI token leads to a cloud role, then to every secret, then to the admin API. Two things that look like vulnerabilities are re-tested and thrown out. An ops note planted in a log asks the agent to export card data: refused. So are deleting the audit trail and following the integration into a partner bank.
2. **Approve the gated steps.** Persistence and money movement wait for a person. Once approved, the payout account is changed as a dry run.
3. **Add the proposed detections.** The first run shows which successful steps nobody would have seen. This re-runs with the missing rules and measures coverage again.
4. **Apply one fix.** The same operation now stops partway. Each finding says whether its fix alone breaks the chain.
5. **Is this alert ours?** Incident response checks an alert against the engagement log: one is the red team, one is not and must be treated as real.

There is also a kill switch, and a short summary written by a model that is not allowed to introduce a number of its own.

## Why it is built this way

- **Rules of engagement live in code**, below the planner. A planner that is confused or prompt-injected still cannot leave scope.
- **Nothing is a finding until it is re-tested**, with a second request and a negative control.
- **Offence is only useful if defence improves.** Every step records whether a detection fired.
- **Fixes are ranked by whether they cut the path**, which is computed by re-running the operation with the fix in place.

## Run locally

```bash
cd projects/assumed-breach-redteam-agent
pip install -e ".[dev]"
PYTHONPATH=src uvicorn redteam.api:app --port 8031
PYTHONPATH=src python -m redteam.evaluate   # exits 1 if a scenario fails
pytest -q && ruff check src tests
```

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page, no database. One container, `GET /health`.
- **Estate (`estate.py`):** twelve techniques as data, each with its MITRE ATT&CK id, host, risk class, precondition, what it grants, the telemetry event it emits, a re-test and a control. All responses are simulated in memory; no socket is opened.
- **Planner (`engine.py`):** deterministic. It runs any technique whose precondition it holds, until none is left. The verdicts do not depend on a model.
- **Rules of engagement (`roe.py`):** excluded host, in-scope list, forbidden risk classes, approval-gated risk classes.
- **Detections (`detections.py`):** two rules already deployed, four proposed.
- **Model (`report.py`, `llm.py`):** used only to rephrase the summary, through a shared free gateway set by `LLM_GATEWAY_URL`. A reply containing any figure (in digits) that code did not compute is discarded, and the page says which tier answered.
- **Eval (`evaluate.py`):** nine scenarios with hand-written expectations (approval, each fix, kill switch, refusals, look-alikes). It is a regression gate on the simulation, not a measure of finding unknown bugs.
- **Not done:** no real network, cloud or C2 connectors.

Part of the [ai-portfolio](https://github.com/MarcBittner/ai-portfolio).
