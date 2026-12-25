# Regulated release gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://regulated-release-gate.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A change to the systems that hold patient data needs checks before it goes
live. This app reads the planned change, lists what breaks policy, collects approvals and
keeps a record.

**Live demo: [regulated-release-gate.demo.tanglement.ai](https://regulated-release-gate.demo.tanglement.ai)**

All data and people are invented. Applies and drills are simulated.

![A change with its policy findings and approval steps](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/regulated-release-gate/docs/main.webp)

## Try it

1. **Clean release** is already loaded. Press **Ask the agent to prepare this change**. You get a short summary, a suggested drill and a table of the tools used.
2. Under **Signed in as**, pick dana, the author, and press **Approve**. It is refused.
3. Pick priya, press **Approve**, then **Promote**. Staging passes its soak. Then approve as priya and as omar and press **Promote** again. Press **Show change record**.
4. Press **Risky shortcut**. The findings include a public, unencrypted database and a dropped column. **Promote** is refused.
5. Press **Bad model rollout**, approve as priya and press **Promote**. The staging drill fails and the change is rolled back.

## What it does

| Part | What it does |
|---|---|
| Pick a change | Four samples, or your own JSON with a Terraform plan |
| Policy findings | Rule, resource, problem and fix |
| Ops agent | Writes a short risk summary and picks a drill |
| Approve and promote | Moves a change from dev to staging to prod |
| Audit trail | Change steps chained by hash, and a change record |
| Eval | Checks the rules against expected findings |

## How the AI is kept honest

- **Code decides what is blocked.** Findings, approvals and rollbacks come from plain functions, and the model's text is not an input to them. The limit: the rules read only the plan fields and request text they were written for.
- **The summary gets a few text checks before you see it.** They look at length, rule ids and numbers, and a reply that fails one is swapped for a template. The limit: they are pattern matches, so other false statements and oddly written ids pass.
- **The change description is not sent to the model.** The limit: the title, addresses and actions come from the request.
- **It runs with no model.** With no gateway set, a template writes the summary and a rule of thumb picks the drill.

![A simulated staging drill that failed and rolled the change back](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/regulated-release-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI app]
  A --> P[Policy rules]
  P --> S[Approval and promotion steps]
  S --> D[Simulated drill]
  S --> L[Hash-chained audit trail]
  A --> M[Ops agent]
  M -. optional .-> G[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Uvicorn, Pydantic |
| Page | One HTML file with its own script |
| AI | A chat model behind a gateway, optional |
| Infrastructure code | Terraform modules for a cluster, a PostgreSQL database and a monitor |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/regulated-release-gate
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m relgate.evaluate
uvicorn relgate.api:app --port 8040   # open http://127.0.0.1:8040
```

Set `LLM_GATEWAY_URL` to get model-written summaries.

## Technical details

- **Blocking rules** cover the rollback text, the declared scope, phrases aimed at a reviewer, database exposure and encryption, data store removal, production backups and standby, open ingress, the cluster endpoint and audit log, IAM wildcards, service monitoring and a few migration patterns.
- **Warnings:** no deletion protection in production and a large cost increase.
- **How far the rules go:** they are simple pattern checks, so other spellings of the same problem can pass.
- **Approvals:** staging needs one. Production needs a peer. They are cleared at each stage.
- **Pipeline:** `python -m relgate.gate change.json --env prod` runs the same rules and exits 1 on a blocked change. `pipeline/` holds workflow templates.
- **Drill:** a seeded 45-minute error series. It rolls back when both the 5-minute and 30-minute burn rates pass 14.4 times budget.
- **Limits:** the signed-in person is picked from a list, so there is no real sign-in. Changes live in memory, at most 200. Cost figures come from a small fixed price table.
