# Recruiting Workflow Run Triage

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://recruiting-workflow-run-triage.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

When an automated hiring run fails, just running it again can email a candidate twice or
duplicate their record. This demo reads the run's event log and proposes a next step for
a person to approve.

**Live demo: [recruiting-workflow-run-triage.demo.tanglement.ai](https://recruiting-workflow-run-triage.demo.tanglement.ai)**

The run logs, candidates and customers are invented.

![A recovery for a timed-out sync, with its checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/recruiting-workflow-run-triage/docs/main.webp)

## Try it

1. Choose **The ATS sync times out** and press **Run it**. The log shows a timeout with no write, so the step is to retry under the same key.
2. Press **Apply recovery (simulated)**. The change is simulated.
3. Choose **The worker died after the outreach went out** and press **Run it**. The email is already logged, so the step is marked done.
4. Under Bad proposals, press **Retries an activity whose email already went out**. It is rejected with the reason.
5. Choose **The ATS sync times out** again and press **Ask the model first**.

## What it does

| Part | What it does |
|---|---|
| Cases | Six run logs, one of them with nothing to recover |
| Workflow event log (activities, ATS writes, outreach, tenant ids) | Shows the log, with the two run buttons |
| Recovery steps | What to do next, with approve and reject buttons |
| Bad proposals | Seven bad proposals written by hand |
| Audit | Recent decisions, kept in memory |
| Eval | The six cases and seven bad proposals against the expected result |

## How the AI is kept honest

- **Code works out the answer from the log.** A proposal with a different action, activity, record or delay from the rules is rejected. The limit: the rules look for a few known signs and settle one problem per log.
- **A logged send is not repeated.** When the rules settle on a failed activity that has a side effect line, they mark it done. The limits: the line is matched by activity name, not candidate, and an acknowledged ATS write does not count, so a later timeout still leads to retry.
- **A write under another tenant is quarantined.** ATS write lines are compared with the run's tenant first. The limit: the tenant on outreach and activity lines is not compared.
- **A duplicate record is merged.** Unless the log has another tenant's write anywhere, two ATS writes with one idempotency key point to the second record. The limit: the same candidate written under two keys is not found.
- **Cited events must be the deciding ones.** A proposal that cites a line not in the log, or a different line, is rejected. The limit: the summary text is only checked for length.

![Unsafe recoveries being rejected](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/recruiting-workflow-run-triage/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> R[Rules read the event log]
  A -.-> M[Optional model gateway]
  R --> V[Verifier]
  M --> V
  V --> P[Recovery steps]
  P --> D[Approve or reject]
  D --> L[Audit list in memory]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11+, FastAPI, Pydantic, uvicorn |
| Page | One static HTML file |
| AI | Optional chat completions gateway, called with the standard library |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/recruiting-workflow-run-triage
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m gate.evaluate
uvicorn gate.api:app --port 8080   # open http://127.0.0.1:8080
```

Set `LLM_GATEWAY_URL` to a gateway with a `/v1/chat/completions` route to use **Ask the model first**. The app sends no API key and no model name.

## Technical details

- **Privacy:** for logs that need recovery, that button sends the event log and the address the request reports for the visitor to the gateway.
- **Fallback:** if the gateway is not reached or a well-formed answer fails a check, the rule answer is shown. A badly shaped reply can fail the run.
- **Run ids:** once more than 200 runs have been made, ids repeat and a decision can be recorded against another run.
- **Rate limits:** the delay comes from the failed event's retry-after value.
- **Approval:** there is no login. The audit list is shared by all visitors and lost on restart.
- **Eval:** the cases were written with the rules, so it guards against regressions only.
- **Not included:** no real queue, database or ATS, and nothing is changed outside the app.
