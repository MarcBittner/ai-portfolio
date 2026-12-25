# Governed knowledge desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://governed-knowledge-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://sqlite.org/)

Support and finance teams cannot trust an AI answer if the documents under it are old or disagree.
This app gives each source an owner and a review date, drafts replies from what a role may read,
and waits for a person before it writes.

**Live demo: [governed-knowledge-desk.demo.tanglement.ai](https://governed-knowledge-desk.demo.tanglement.ai)**

The company, documents and numbers are invented. Its writes are only listed on the page.

![Sources with owners and review dates, and an agent draft waiting for approval](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/governed-knowledge-desk/docs/main.webp)

## Try it

1. Click the first ticket button, about bulk export. A draft appears with its sources. Click **Write without approval**: refused. Click **Approve**: the Zendesk reply is listed under side effects.
2. Click the third ticket, about how long certificates are kept. Two documents disagree, so no answer is drafted.
3. Click **Help centre corrected to say 5 years**, then **Redraft** on the held item. A draft now appears.
4. Click **Ask the warehouse**. You get the November 2026 count and the SQL behind it.
5. Click **Run eval**. It passes. Untick **permission filter** and run it again: it fails with leaks.

## What it does

| Part of the page | What it does |
|---|---|
| The knowledge layer | Sources, owners, review dates, conflicts and the connector list |
| Tickets | Six sample events that start support, invoice or renewal agents |
| Warehouse | Answers two metrics and runs typed SQL |
| Document changes | Two sample edits that flag affected items still waiting |
| Evaluation gate | 11 golden questions, with two guards you can switch off |
| Audit log | Shows the chain and checks an edited copy |

## How the AI is kept honest

Drafts come from fixed rules that join sentences and fill templates. A model is optional: with `LLM_GATEWAY_URL` set, **Draft with model** rewords a waiting draft.

- **Passages are filtered by role before an agent drafts.** Each source has an audience and each role a list it may read. The limit: there is no login, and visitors share one queue.
- **Disagreeing figures stop the answer.** A pattern reads retention years and refund window days from the passages found. The limit: it checks those two facts only.
- **Connector writes pass an approval step.** The connector layer refuses a write with an empty approver. The limit: the API fills in "Support lead" when no name is sent, the name is not verified, an outdated draft can still be approved, and redrafting an approved item lets it be written again.
- **The model's wording is not what gets sent.** Approval sends the action built by the rules, not the reworded draft. The limit: after an accepted rewording the page shows the model's text, not the reply that is sent.
- **The eval gate fails when a guard is off.** It needs 90% accuracy and no leaked passage. The limit: a failing gate does not stop the agents.

![The eval gate failing with the permission filter switched off](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/governed-knowledge-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Page] --> A[FastAPI app]
  A --> D[Agents]
  D --> K[Knowledge search by role]
  D --> C[Connector registry]
  C -->|approved writes| E[Side effect list]
  A --> W[(SQLite warehouse)]
  D -.->|rewording| M[Model gateway]
  C --> L[(Hash-chained log)]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Uvicorn |
| Data | SQLite in memory and Python lists |
| Search | Python scoring by word rarity, with a small synonym map |
| Model | Optional gateway with a chat completions endpoint |
| Tests | pytest, ruff |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/governed-knowledge-desk
./run.sh setup
./run.sh test
./run.sh serve   # http://127.0.0.1:8032
```

## Technical details

- **SQL guard:** it refuses a statement that does not start with `SELECT`, and `FROM raw_certificates` written plainly. It does not protect the raw table: a comma join, brackets or backticks read it, including its invented email addresses. Do not reuse it.
- **Database:** the agent connection sets `PRAGMA query_only`.
- **Metrics:** issued and revoked certificates by month. Typed questions are matched loosely, so check the month in the answer.
- **Privacy:** the model receives the draft text and a visitor id taken from the request.
- **State:** held in memory. **Reset demo** clears it. The date is fixed at 2026-12-14.
- **Log:** dropping the newest entries or rebuilding the chain passes the check.
- **Not included:** real connectors, a vector index and user accounts.
