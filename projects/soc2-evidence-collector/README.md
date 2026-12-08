# SOC 2 evidence collector

Two jobs that usually land on one security engineer: proving to an auditor that settings are right, and not handing user data to the wrong person.

**Live:** https://soc2-evidence-collector.demo.tanglement.ai

## Try it (about 3 minutes)

1. Press **Collect evidence**. A made-up company's identity, mail, code, cloud and laptop settings become 13 checks across 9 SOC 2 criteria.
2. Open **IAM-2**: someone who has left can still sign in. Draft the ticket, then approve the fix. Evidence is collected again and the change is listed.
3. Under **Data requests**, log the urgent "emergency" sent from a webmail address. It is held and says why. Log the routine subpoena and complete its checklist to release it.
4. Download the evidence pack; open **Eval** and **Audit log**.

You can also edit the settings text and collect from your own version.

## Why it is built this way

- **Code decides pass or fail.** A field that was not collected fails. It is never skipped.
- **The model drafts and reads.** A ticket draft is rejected if it invents a figure or names another control. A value the model reads from a request is dropped unless the request contains it.
- **Some holds cannot be ticked away.** Message content on a subpoena stays held whoever approves.
- **Fixes are proposed, approved, simulated and logged.** Nothing outside this app is changed.

## What it is not

The settings are synthetic and shaped like provider API answers; there are no live connectors. The request rules are an illustration, not legal advice. A passing matrix is not a SOC 2 report.

## Technical details

Python 3.11, FastAPI, one static page, no database; state is in memory.

| File | Contents |
|---|---|
| `src/sec/controls.py` | 13 checks, criterion mapping, source hashes, drift, simulated fixes |
| `src/sec/intake.py` | request reading, warnings and playbook steps, release gate, check on the model's reading |
| `src/sec/draft.py` | ticket prompt, no-model ticket, draft check |
| `src/sec/evals.py` | regression gate (`python -m sec.evals`) |
| `src/sec/api.py` | HTTP API and hash-chained audit log |

Run locally:

```
pip install -e .[dev]
uvicorn sec.api:app --port 8080
pytest -q
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible gateway to enable model drafts. Without it the rule results and plain tickets still work, and the page says no model was used.
