# macos-hunt-verifier

A threat-hunting desk for a Mac fleet that does not take the model's word for anything. It holds a fictional day of telemetry from 30 laptops (EDR process and file events, osquery launch items, firewall flows) with an intrusion planted in it and benign activity that looks like it. A language model turns a threat note into a SQL hunt. Code decides whether that query is allowed to page anyone.

**Live:** https://macos-hunt-verifier.demo.tanglement.ai

## What to try (about three minutes)

1. The page opens on **Fake updater LaunchAgent** with a reviewed query loaded. Press **Verify**: four checks, then the matching events, each marked attack or benign.
2. Press **Draft with the model**. The model writes its own query from the same note. It is verified the same way. If it is refused, press **Send failures back to the model** and read the second attempt. A small model gets some of these wrong, and the page shows exactly where.
3. Under Verify, load **Invented indicator**, then **Reads the answer key**, then **Misses rotated domain**. Each is refused for a different reason.
4. Go back to a passing query and press **Enable alert** before approving: refused. **Approve**, then enable. Open a host: one timeline across all four sources, from the pasted command to the first connection out.
5. **Log coverage**: take the firewall offline and see which hunt goes blind.
6. **Eval**: the reference hunts on three unseen days, and every bad query against the check that has to catch it.

## Why it is built this way

- **The model writes real queries, so the guard has to be real.** SQL runs under a deny-by-default authorizer: reads on the four telemetry tables and a short list of functions, nothing else, with a step and row budget.
- **Invented indicators are the quiet failure.** A made-up domain returns no rows and looks like a clean fleet. Every string in a query must appear in the threat note.
- **Accuracy is measured on a day the query was not written against.** Precision and recall must hold on both.
- **A person stays accountable.** Nothing alerts without a named approval of that exact query. Changing one character means verifying again.
- **Honest about the model.** The page names the tier and model that answered, or says that none did and that the text is a person's.

## Run it

```
pip install -e '.[dev]'
uvicorn huntverify.api:app --reload    # http://localhost:8000
python -m huntverify.verify            # eval; exits 1 if the gate fails
pytest -q
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible gateway to enable drafting and notes. Without it every check still runs.

## Technical details

| File | What it does |
|---|---|
| `telemetry.py` | Seeded day of events in in-memory SQLite, plus the answer key |
| `hunts.py` | Four threat notes with ATT&CK technique ids, reference queries, bad queries |
| `verify.py` | Authorizer, grounding check, replay scoring, coverage, eval |
| `agent.py` | Prompting, SQL extraction, the check on the alert note |
| `api.py` | FastAPI: draft, verify, approve, alert, timeline, coverage, eval |

Limits: the telemetry is synthetic and small, so the scores say the checks work, not that these four queries are ready for a real fleet. Grounding is a literal-substring test: it catches invented values, not a real indicator used the wrong way, which is what replay is for. Approvals and the audit log live in memory.
