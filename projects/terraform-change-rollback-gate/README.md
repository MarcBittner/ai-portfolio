# Deciding how to undo a Terraform change before applying it

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://terraform-change-rollback-gate.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

A team about to change its cloud setup needs to know how risky the change is and how to undo
it. This demo reads a Terraform plan, scores each resource it changes, names a rollback strategy and
says whether to apply, ask a person or stop.

**Live demo: [terraform-change-rollback-gate.demo.tanglement.ai](https://terraform-change-rollback-gate.demo.tanglement.ai)**

The example service and its plans are invented. No real cloud is touched.

![A reviewed plan with its verdict, strategy and findings](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/terraform-change-rollback-gate/docs/main.webp)

## Try it

1. The page opens on a new release of an API, marked as needing approval. Press **Approve apply** at once and the refusal lists the conditions not yet ticked.
2. Tick the conditions, fill **Approver name**, approve, then press **Rehearse a bad deploy**.
3. Pick `Tidy-up: rename the jobs database`. It is blocked, because the plan destroys a database.
4. Pick `Quick debugging access for a provider integration`, which opens port 22 to the internet, then the bigger database example.
5. Press **Ask the model for the reviewer note**, then **Run the labelled cases**.

## What it does

| Part | What it does |
|---|---|
| Review plan | Scores an example or a pasted plan and shows each finding |
| Change record | Lists the conditions to confirm and takes an approval |
| Rehearse a bad deploy | Plays a scripted rollback for the chosen strategy |
| Ask the model for the reviewer note | Writes a short note on the main risk and the way back |
| Does the gate get it right? | Compares the gate with a block-on-delete rule on nine cases |

## How the AI is kept honest

The score, verdict and strategy come from code. A model is optional and only writes the reviewer note.

- **A blocked plan is refused approval.** The server answers with a refusal. The limit: the checks miss things.
- **Approval asks for each listed condition.** A plan that needs approval also asks for a name. The limit: conditions are tick boxes, and nothing checks that a snapshot or monitor exists.
- **Some model notes are thrown away.** The limit: the check matches text, so a wrong note can pass.
- **A plan with no rollback gets no rehearsal.** The server refuses a drill for it. The limit: only the listed data store types are treated that way, and the rehearsal is a script.

![A database rename blocked because no rollback exists](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/terraform-change-rollback-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI app]
  J[Plan JSON] --> A
  A --> R[Scoring rules] --> V[Verdict and strategy]
  A --> D[Scripted drill]
  A --> N[Note writer] -->|optional| M[Model gateway]
  C[Command line] --> R
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file with its own script |
| Model | Optional gateway, set by `LLM_GATEWAY_URL` |
| Storage | No database; the audit list is kept in memory |
| Tests | pytest and nine labelled plans |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/terraform-change-rollback-gate
python3 -m venv .venv
. .venv/bin/activate
pip install -e '.[dev]'
pytest -q
python -m rollgate.evaluate
uvicorn rollgate.api:app --port 8080
```

Then open http://localhost:8080 in a browser.

## Technical details

- **In a pipeline:** `python -m rollgate plan.json` exits 0 to apply, 1 for approval needed and 2 for a blocked plan. A missing file or cut-off JSON also exits 2.
- **Scoring:** the top finding plus a quarter of the rest (rounded down), capped at 100. A plan is blocked for a finding of 70 or more, or when there is no rollback.
- **Data stores covered:** RDS instances and clusters, DynamoDB, S3, EFS and SQS. Deleting other stores is scored like a stateless resource.
- **Gaps in the checks:** the open-port check reads inline ingress rules with `0.0.0.0/0` and skips any rule that starts at port 443. The wildcard check looks for the text `"Action":"*"`.
- **Audit list:** the last 20 entries, with approver names, are shared by all visitors and readable at `/api/audit`.
- **Privacy:** when a gateway is set, it receives the top three findings, the rollback text and the caller's network address as the server sees it.
- **Model replies:** an unset or unreachable gateway gives a note written by code. A badly written address or an unexpected reply can still cause an error.
- **Tests:** pytest covers the labelled plans, approval, drill refusal, note checks, bad plans and exit codes.
