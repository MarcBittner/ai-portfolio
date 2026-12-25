# Cloud baseline checker

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://cloud-baseline-evidence-checker.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A cloud setting that leaves a door open is easier to fix before it is built. This app reads
a planned change to cloud resources, lists failed security rules, and writes records of its
checks for auditors.

**Live demo: [cloud-baseline-evidence-checker.demo.tanglement.ai](https://cloud-baseline-evidence-checker.demo.tanglement.ai)**

The sample plans, resource names and accounts are invented.

![Failed controls on the sample plan](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cloud-baseline-evidence-checker/docs/main.webp)

## Try it

1. Press **Check the sample plan**. The page shows 11 failed, 9 passed and 2 resources not assessed.
2. Press **Explain** on the first finding to get a note about it, shown in that row.
3. Press **Accept risk** on it, then **Record exception** with the owner empty. It is refused. Fill in an owner and a reason and record it again. The count moves to "accepted exceptions".
4. Press **Check the remediated plan**. The message says how many findings closed, and none fail.
5. Under "4. Evidence records", press **Verify chain**, then **Edit a record, then verify**. On the sample, the page names the record where the chain broke.

## What it does

| Part | What it does |
|---|---|
| Check the sample plan | Runs twelve controls over an AWS and Google Cloud sample |
| Paste your own | Opens a box for your own plan in JSON |
| Explain | Asks for a short note on one finding |
| Accept risk | Records an exception with an owner, a reason and an expiry date |
| Recurring findings | Suggests one common fix when a control does not pass on two or more resources |
| Evidence records | Lists the results of the checks, with a JSON download |
| Not assessed | Names the resources that no control applies to |

## How the AI is kept honest

- **Code decides pass or fail.** Each control is a small function, and the model only writes a note. The limit: each function reads a few settings, so a resource can pass and still be unsafe.
- **A note is screened for new digits.** A run of digits that is not in the facts gets it replaced by a template. The limit: numbers joined or written in other ways, and wrong advice, can pass.
- **A vanished resource is not counted as fixed.** A finding closes only when the same control passes on the same resource. The limit: a resource that is renamed counts as gone.
- **An exception never shows as a pass.** It asks for an owner, a reason of 10 characters or more and an expiry date. The limit: the owner is only checked for length, and nobody is signed in.
- **An edited evidence record breaks the chain.** The records are chained by hash. The limit: it is not a signature, so someone can rebuild the chain or cut records off the end.

![The evidence chain after one record was edited](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cloud-baseline-evidence-checker/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> P[Plan reader]
  P --> C[Twelve controls]
  C --> E[Evidence hash chain]
  E --> A
  A -->|Explain, if configured| M[Model gateway]
  M --> G[Number check]
  G --> A
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic, uvicorn |
| Controls | Plain Python functions |
| Page | One static HTML file with inline script |
| AI | An optional model gateway, called over HTTP |
| Storage | None on the server. Exceptions and the last run live in the open tab |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/cloud-baseline-evidence-checker
pip install -e ".[dev]"
PYTHONPATH=src pytest -q
PYTHONPATH=src uvicorn baseline_evidence.api:app --port 8080
```

Then open port 8080 on your machine. Set `LLM_GATEWAY_URL` to use a model. Without it a template writes the note.

## Technical details

- **Controls:** wildcard access policies, broad project roles, open SSH or RDP ports, passwords in settings, session tokens for instance metadata, public storage, database backups, certificate renewal, the audit trail and owner tags.
- **NIST 800-53:** each control names one. The mapping is a reading aid, not an audit result.
- **Limits:** up to 2000 resource changes in a plan and 100 exceptions. A request that declares more than 500,000 bytes is refused. A very large plan can hit other caps on a later step.
- **Privacy:** no sign-in. A pasted plan is sent to the server. Asking for a note sends details of the finding to the gateway, if one is configured.
- **Not included:** reading a live cloud account, so changes made by hand in a console are not seen.
