# ECS Delivery Migration Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://ecs-delivery-migration-desk-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A platform team has to approve infrastructure changes, check how releases are shipped, and move old
release pipelines to a new system. This desk reads sample changes, says which are safe and why, and
replays a release and shows where a bad one is stopped and undone.

**Live demo: [ecs-delivery-migration-desk-demo.tanglement.ai](https://ecs-delivery-migration-desk-demo.tanglement.ai)**

All plans, workflows and release figures are invented. The app does not connect to a cloud account.

![A blocked database upgrade plan with its four findings](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ecs-delivery-migration-desk/docs/main.webp)

## Try it

1. On **1. Terraform stacks**, press **prod: upgrade the claims database engine in place**. The verdict is BLOCK, with four findings, the first being that replacing the database would drop data.
2. Press **Explain with model** under the findings. A short note appears. If a template wrote it and not a model, the text after it says so.
3. Open **2. GitHub Actions** and press **Legacy export: static AWS keys and a mutable latest tag**. Six findings explain why it is blocked.
4. In the box beside **Generate files**, type a service name and press the button. Two workflow files appear.
5. Open **3. Legacy migration** and press **claims-api: new image serves /healthz instead of /health**. The release stops at the 10% stage, revision 41 is active again, and the rollback command is shown.

## Screens

| Screen | What it does |
|---|---|
| 1. Terraform stacks | Shows the setup of dev, staging and prod, and reviews four planned changes |
| 2. GitHub Actions | Checks four sample release workflows and writes a clean pair for a service name |
| 3. Legacy migration | Maps old pipeline steps to new ones and replays four releases against health limits |
| Eval | Runs the rules on 16 seeded cases with known answers |

## How the AI is kept honest

- **The model does not decide.** Verdicts, findings and rollbacks come from plain Python rules. The model only words a note about the finished result. Limit: the note itself can still be wrong. A test reply calling a blocked plan safe was shown, next to the unchanged verdict.
- **Some made-up numbers are caught.** If a reply has digits that are not in the facts, the page shows the template and says the reply was rejected. Limit: only runs of digits are compared. "0.4 percent" passes when the facts hold a 0 and a 4, and "Nine problems", spelled out, passed in a test.
- **The page works without a model.** With no model address, or one that does not answer, the note comes from a template and is labelled so. Limit: when a model answers, its label is whatever that service reports.
- **A failed health limit stops the replay.** Traffic moves in stages of 10%, 50% and 100%. The first stage that breaks a limit ends the release and brings back the earlier revision. Limit: the health figures come from a seeded generator, not from a running service.

![The stopped release with its failed health checks and the rollback command](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ecs-delivery-migration-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> F[FastAPI]
  F --> S[Plan rules]
  F --> P[Workflow rules]
  F --> M[Release replay]
  S --> N[Facts and template]
  P --> N
  M --> N
  N -->|only if an address is set| L[Chat model]
  L --> C{Digits all in the facts?}
  C -->|yes| B
  C -->|no, template| B
```

## Stack

| Layer | Choice |
|---|---|
| API | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Page | One HTML file, no framework |
| Data | Samples in the Python source, no database |
| Model | Optional chat service, set by address |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. No database and no key.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn ecsdelivery.api:app --port 8080   # http://localhost:8080
```

To get notes from a model, set `LLM_GATEWAY_URL` before the last command. The app posts to `/v1/chat/completions` at that address and sends no key.

## Technical details

- **Plan rules:** they flag a replaced or deleted database, open network access, wide permissions, long-lived keys, public storage, secrets in code and short log retention. A change they do not know passes.
- **Workflow rules:** text patterns, written for the layout of the samples. Production approval is checked by a "required reviewers" comment in the file. The real setting lives in the repository and is not checked.
- **Generated files:** the service name is reduced to lower-case letters, digits and hyphens. The files call a deploy script, `deploy.sh`, that is not part of this project.
- **Health limits:** server errors above 1.5%, slow responses above 600 ms or 1.35 times the baseline, a missing task, or a task that exits on start.
- **Privacy:** there is no sign-in and the app stores no input. With a model set, the facts of the chosen sample and the visitor's network address are sent to it.
- **Tests:** verdicts for each sample, the generated files against the same rules, rollbacks, secret references and the number check.
- **Not included:** uploading your own plan or workflow, applying changes, and running a release.
