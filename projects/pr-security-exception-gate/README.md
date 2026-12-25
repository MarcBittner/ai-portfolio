# Pull request security gate with expiring exceptions

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://pr-security-exception-gate.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A code change with a vulnerable library or a leaked password should not merge quietly.
This app fails a serious one, says why in plain words, and lets it through only with an
exception that names an owner and an end date.

**Live demo: [pr-security-exception-gate.demo.tanglement.ai](https://pr-security-exception-gate.demo.tanglement.ai)**

The repositories, scanner results and people are invented.

![A change that fails on two vulnerable libraries, with the reason for each](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/pr-security-exception-gate/docs/main.webp)

## Try it

The page opens with the vulnerable library change already checked.

1. Press **1. Clean pull request**. It passes and is still logged.
2. Press **3. Live secret in a Support automation**. It fails. Fill in the exception form, press **Add to register**, then **Run the gate**. The exception is rejected, and one reason is that the secret is live.
3. Press **4. Exception with owner and expiry**. The library finding passes under a 21 day exception, and the medium finding stays a warning.
4. Press **5. Expired exception**. The same finding fails, because the exception is three days past its end.
5. Press **Run the labelled-case eval**. You see the results for 13 prepared cases, by verdict.

## What it does

The app is one page with these parts.

- **Pull request:** pick a change and see its findings from dependency, secret and code scans.
- **Exception register:** the exceptions sent with the next run, each with owner, ticket, days and reason.
- **Verdict:** pass, pass with exceptions or fail, with the status of each finding and why an exception was rejected.
- **Evidence log:** logged runs with commit, verdict, mapped SOC 2 controls and a hash, downloadable as JSON lines.
- **Eval:** recall and precision for each of the three verdicts.

## How the AI is kept honest

- **Code decides the verdict.** The model is asked only after a fail, and only when you tick the box. Its answer changes no status.
- **The model's citations are checked.** Ids written like [F1] are read. A text answer with none, or with one that did not block, is marked rejected and still shown. Whether the sentences are true is not checked.
- **A live secret cannot be excepted.** A finding the scanner marked as confirmed stays blocked whatever the exception says. An unconfirmed secret can be excepted.
- **An exception needs an owner, a reason, a ticket and an end.** The owner check only asks for an @ sign. The exceptions come with the request from whoever sends it, unsigned.
- **A fixed end date expires, a day count moves.** A dated exception fails from that day. The page sends a number of days, counted again from today on each run.

![A live secret whose exception was rejected](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/pr-security-exception-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Web page] -->|change and exceptions| A[FastAPI]
  D[data.json: findings and policy] --> G
  A --> G[Gate rules] --> L[(Hash chained log)]
  G --> P
  A -->|failing findings| M[Model gateway] --> C[Citation check] --> P
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Pydantic |
| Gate and log | Python standard library |
| Page | One HTML file with its own script |
| Model | A gateway with a chat completions API |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. `LLM_GATEWAY_URL` is optional.

```bash
cd projects/pr-security-exception-gate
pip install -e ".[dev]"
pytest -q
python -m pr_security_exception_gate.evaluate --check
uvicorn pr_security_exception_gate.api:app --port 8041
```

Then open http://127.0.0.1:8041.

## Technical details

- **Policy:** critical and high findings block, and so does a secret of any severity. Other medium findings warn. A critical exception may run 14 days, a high one 30.
- **Evidence log:** records are chained by hash, and runs at the same moment are not guarded. So editing an older record alone breaks the check. Someone who can recompute the hashes, or drop the newest records, is not caught.
- **Storage:** the log is in memory, holds 500 records and is lost on restart. The page lists the newest 10.
- **Data:** five changes, one of them clean, with findings written by hand. No real scanner runs.
- **Eval:** it uses a fixed date. With `--check` it fails when the overall score falls below `baseline.json`.
- **Privacy:** there is no sign-in. The log keeps what you type as owner, ticket and reason, and other visitors can read it.
- **Not included:** a connection to a code host, so nothing here blocks a real merge.
