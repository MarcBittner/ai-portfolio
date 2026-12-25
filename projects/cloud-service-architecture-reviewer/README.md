# Architecture review of a cloud service list

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://cloud-service-architecture-reviewer.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Someone who owns a set of cloud services needs to know which ones are fragile, too open to an AI agent or drifting in cost. This app reads one row per service, lists the problems and records a person's approval before a simulated fix.

**Live demo: [cloud-service-architecture-reviewer.demo.tanglement.ai](https://cloud-service-architecture-reviewer.demo.tanglement.ai)**

The sample platform and its figures are invented.

![The ranked findings for the sample services](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cloud-service-architecture-reviewer/docs/main.webp)

## Try it

1. Press **Analyze the sample**. Eight findings appear, ranked by priority.
2. On the card **Stateful service runs in one availability zone** for `doc-store`, press **Apply (simulated)**. You are told that approval is required. Press **Explain** to read a short note.
3. Type a name in the approver box, press **Approve**, then **Apply (simulated)**. The finding disappears, and the **Audit** tab shows two entries.
4. Choose **Edge cases: exact limits, deleted-from-scope, big budget step** and press **Analyze the sample**. The ledger fix is blocked by its added cost, and the catalog split is blocked because three services read it.
5. Open the **Eval** tab to see the score of each rule against the sample answer keys.

## What it does

| Part | What it does |
|---|---|
| **Findings** | Cards with priority, status, fix, **Explain**, **Approve**, **Apply (simulated)** and **Reject**. |
| **Data** | The service rows as a table. |
| **Audit** | The approvals, rejections and applied fixes, each with a hash. |
| **Eval** | Precision, recall and F1 by rule, and a fix check. |
| **Bring your data** | A box for your own rows as JSON, and **Analyze pasted data**. |

## How the AI is kept honest

- **Code finds the problems and the model words them.** Seven rules in [engine.py](src/csar/engine.py) decide what is a finding. With a model gateway set, **Explain** asks the model for a short explanation. The limit: the rules see only the fields in each row.
- **A reply that fails the digit check is replaced by a template.** The check compares runs of digits in the reply with the facts it was given, and drops a long reply too. The limit: a number in words passes, and so does a new decimal built from known digits.
- **Apply is refused without approval.** The server checks the approval. The limit: there is no sign-in, so the approver name is not verified.
- **A fix is checked before it is applied.** The changed rows are run through the rules again, and the finding must clear without a new one. The limit: the change edits the rows here, not a real cloud account.
- **Two kinds of fix are blocked from approval.** A second availability zone whose rounded added cost is over $2,000 a month, and a datastore split with three or more readers listed. The limit: rows are assumed to have different names, and applying the cost fix first can bring a service under the line.

![A blocked finding next to an applied one](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cloud-service-architecture-reviewer/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI app]
  A --> S[Session in memory]
  S --> R[Architecture rules]
  A --> X[Explainer and number check]
  X -. optional .-> M[Model gateway]
  A --> E[Rule eval]
  E --> R
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Page | One HTML file with its own script |
| State | In memory |
| Model | Optional, through a model gateway |
| Packaging | Dockerfile |
| Tests | pytest |

## Run it

Needs Python 3.11+.

```bash
cd projects/cloud-service-architecture-reviewer
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn csar.api:app --port 8030
```

Then open http://localhost:8030. `python -m csar.evaluate` rewrites [eval-report.md](eval-report.md) and exits 1 if a floor is missed.

## Technical details

**Input.** A JSON list of services with the fields `name`, `kind`, `multi_az`, `rpo_min`, `target_rpo_min`, `datastore`, `shared_with`, `alarms`, `dashboards`, `iac`, `ai_agent_role`, `monthly_usd` and `baseline_usd`.

**Rules.** They flag a stateful service in one zone, a stateful service whose recovery point is looser than its target, a service with entries in `shared_with`, missing alarms or dashboards, an AI agent role of `admin`, a service not defined as code and cost more than roughly 40 percent over baseline. Priority is severity times 10, plus one for each `shared_with` entry on a sharing finding.

**Privacy.** When `LLM_GATEWAY_URL` is set, **Explain** sends the gateway the finding's title, meaning, service name, facts and fix, and the first forwarded-for address or, with no such header, the caller's.

**Limits.**

- Sessions are held in memory, up to 200, and are lost on restart.
- A list is refused over 500 services, and a request is refused when its declared size is over 200,000 bytes.
- Each analysis allows 30 explanations.
- A closed port or unknown host gives the template. A reply of an unexpected shape can make the request fail.
- Costs are read from your rows, not from a bill.

**Eval.** The three sample lists have answer keys. A rule passes at an F1 of 0.95 or more, and the run also needs every sample fix to clear its finding.

**Tests.** pytest covers the rules, the gates, approval, the number check, the eval and the API.
