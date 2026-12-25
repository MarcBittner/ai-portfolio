# AppSec scanner orchestration

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://appsec-scanner-orchestration.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

Security teams run several scanners and get several piles of results in different shapes. This
app merges them into one ranked list, says which findings matter, and shows how some of them
add up to an attack.

**Live demo: [appsec-scanner-orchestration.demo.tanglement.ai](https://appsec-scanner-orchestration.demo.tanglement.ai)**

The service being scanned and its findings are invented, and the scanner output is recorded in the code.

![Ranked findings with the detail of the top one](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/appsec-scanner-orchestration/docs/main.webp)

## Try it

1. Press **Run all four scanners**. The page shows 18 raw lines, 17 findings after duplicates are merged, and 12 open.
2. Press **Open the SSRF finding**. It ranks first: the route needs no sign-in and two rules agree. You see the reasons, the **Fix:** and a short developer note with a label under it.
3. Press **Show the cloud-credentials chain**. Three findings join into one path, from a public webhook to customer statements.
4. Press **Generate the Kyverno policies**. The page jumps to three Kyverno policies, each naming the finding it closes.
5. Read the last table. It scores "every raw line" against "orchestrated": 18 pages with 5 false alarms, against 12 with none.

## What it does

| Part | What it does |
|---|---|
| Pipeline | Lights up each stage and counts the lines per scanner |
| Findings | One ranked list from semgrep, trivy, gitleaks and checkov output |
| Detail | A finding's reasons where it has them, its fix and a developer note |
| Chained proofs of concept | Written attack paths built from open findings |
| Kyverno policy-as-code | Policies for the open Kubernetes findings |
| Before and after | Precision and missed findings against labels set for this demo |

## How the AI is kept honest

- **The model writes only the developer note.** Status, score, chains and policies come from code. Limit: the note's wording is not checked, so a note that contradicts the finding would be shown as written.
- **Failed model calls like these fall back to a template.** This covers no gateway, an HTTP error, a reply that is not JSON or is an empty object, and a note that is empty or over 1200 characters. The label says so. Limit: a null note, or a list in place of an object, ends in a server error.
- **A finding that is set aside says why.** Findings in the top `tests/` folder, development-only packages, a sanitised page input and secrets in the top `.env.example` are suppressed. A shipped package flaw marked as having no fix is tracked. Limit: the rules are short and written for this target, and the sanitiser rule trusts a written note about the file instead of reading it.
- **A chain appears when each kind of flaw it needs is open somewhere.** Limit: it matches the kind, not the file in the written steps. The two chains are written by hand, their replies are sample text, and no attack is run.
- **The policies are written templates.** An open finding for privilege escalation, a floating image tag or a missing network policy selects one. Limit: they are not tested on a cluster, the tag rule does not block a missing tag, and neither container rule looks at init containers.

![The attack chains built from open findings](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/appsec-scanner-orchestration/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  S[Recorded scanner output] --> N[Normalise and merge]
  N --> T[Triage and rank]
  T --> C[Chains]
  T --> K[Kyverno templates]
  T --> A[FastAPI app]
  C --> A
  K --> A
  A --> B[Browser page]
  A -->|developer note, optional| G[LLM gateway]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic, uvicorn |
| Page | one static HTML file with an inline script |
| Policies | Kyverno YAML held as text |
| Model | optional, reached through `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/appsec-scanner-orchestration
./run.sh setup
./run.sh test
./run.sh eval
./run.sh serve   # port 8031
```

To have a model write the note, set `LLM_GATEWAY_URL` to a server that answers `/v1/chat/completions` without a key.

## Technical details

- **Merging:** two lines merge when file, line and category match. Semgrep and checkov categories come from a fixed table, so an unknown rule from either stops the run. Trivy uses the advisory id.
- **Ranking:** severity, plus points for a reachable file, an open route with no sign-in, and more than one merged line. Set-aside findings score zero.
- **Privacy:** there is no login and no database. When a gateway is set, your address (from `x-forwarded-for`, or the connection) is sent as `x-visitor-id` with the finding's title, category, file, line, status, reasons and fix.
- **Model call:** no model name and no key are sent, and each read from the gateway times out after 40 seconds.
- **Data:** the scanners are not run. Their output, the file list and the right answers are fixed in `data.py`, so the scores show how the pipeline works, not a real hit rate.
- **API:** `/health`, `/api/target`, `/api/scan`, `/api/explain`, `/api/evaluate`.
- **Not included:** running real scanners, reading a repository, applying a policy, opening tickets.
