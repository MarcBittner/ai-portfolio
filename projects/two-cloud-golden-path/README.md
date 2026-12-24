# Two-cloud golden path: one request to Cloud Run and Fargate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://two-cloud-golden-path-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A small platform team runs services on both Google Cloud and AWS, and those services hold
sensitive support-line conversations. An engineer describes a new service in plain English.
This app checks it against platform standards, writes the infrastructure code, and blocks
any later change that would make production less safe.

**Live demo: [two-cloud-golden-path-demo.tanglement.dev](https://two-cloud-golden-path-demo.tanglement.dev)**

All services, teams and requests are invented. Nothing is ever provisioned.

![A service request with what was understood and the findings against it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/two-cloud-golden-path/docs/review.webp)

## Try it

1. On **1. Request and review**, press **Call transcript scorer, both clouds (messy request)**. **What the platform understood** shows each field and the sentence it came from. **Findings against platform standards** shows six findings, five of them blocking.
2. Press **Apply every platform default**. The findings clear.
3. Open **2. Generated pack** and pick a file: a Terragrunt folder for each cloud and environment, a Cloud Run module, a Fargate module, Datadog monitors and a deploy pipeline. The permissions for each cloud are listed below.
4. Open **3. Approval and audit**. **Provision (simulated)** stays off until you press **Approve**. Then press it and read the audit trail.
5. Open **4. Change gate**, press **Debug fix: open the database**, then **Run the gate**. The merge is blocked, with the offending lines. **Safe change: more replicas** passes.

## Screens

| Screen | What it does |
|---|---|
| 1. Request and review | Reads a request, shows what it understood, lists findings with a fix for each |
| 2. Generated pack | Terragrunt, Cloud Run and Fargate modules, Datadog monitors, pipeline, and permissions per cloud |
| 3. Approval and audit | A named approver, a simulated provision step, and a hash-chained log |
| 4. Change gate | Checks a proposed diff against rules for unsafe changes |
| Eval | Scores the rules against labelled requests and changes |

## How the AI is kept honest

- **Code decides, the model only narrates.** Reading the request, the nine platform rules, the generated files and the change gate are plain tested functions. The model writes a short note on each finding and changes nothing.
- **A note with a new number is thrown away.** Every number in the reply must appear in the facts the code computed. Otherwise a fixed template is shown and the label says why.
- **Permissions come from what the service uses.** A request for an admin role is reported, and the role list is built without ever reading it.
- **One request drives both clouds.** The Cloud Run and Fargate modules come from the same spec, so a dead-letter queue or retention setting is not left to memory on one side.
- **It works with no model.** With no gateway, or if it fails, every note is the template. The tests and the eval never call a model.

![The change gate blocking a diff that opens a database](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/two-cloud-golden-path/docs/gate.webp)

## Architecture

```mermaid
flowchart LR
  R[Plain English request] --> I[intake.py: spec and evidence]
  I --> U[rules.py: nine platform rules]
  U --> G[generate.py: Terragrunt, modules, monitors, pipeline]
  U -->|facts| L[llm.py: note, number check]
  L <--> M[Model gateway, optional]
  D[Proposed diff] --> C[gate.py: nine change rules]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic, Uvicorn, one static HTML page |
| Output | Terragrunt and Terraform text, Datadog monitor definitions, GitHub Actions YAML |
| AI | An optional chat-completions gateway, set with `LLM_GATEWAY_URL` |
| State | In memory, no database |
| Tests | pytest and ruff |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/two-cloud-golden-path
pip install -e ".[dev]"
pytest -q
python -m twocloud.evaluate
uvicorn twocloud.api:app --port 8080
```

Then open `http://localhost:8080`. The change gate also runs as a command, as the generated pipeline does: `git diff | python -m twocloud.gate`.

## Technical details

- **Privacy:** sessions live in memory, keyed by a random id the browser keeps, and at most 200 are held. With a gateway set, the finding facts and the visitor's network address (for rate limiting) are sent to it. The request text is not sent.
- **Limits:** a request can be up to 4,000 characters, a diff up to 6,000, and each session gets 30 model notes.
- **Data:** four sample requests and five sample changes, all invented. Eval results are in `eval-report.md`; a regression fails the tests.
- **Not included:** the generated code is a starting point. It has not been applied to a real account and module variables are not wired to a real network. The change gate matches known patterns line by line. It complements a plan-level policy engine and does not replace one.
