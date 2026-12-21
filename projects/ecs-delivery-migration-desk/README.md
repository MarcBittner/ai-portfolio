# ecs-delivery-migration-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Ruff](https://img.shields.io/badge/lint-ruff-261230.svg)](https://github.com/astral-sh/ruff)

A desk for the day-to-day work of an AWS platform team: review Terraform for ECS services built from reusable modules and per-environment stacks, audit GitHub Actions pipelines that assume AWS roles through OIDC and promote one image digest across dev, staging and production, and move legacy CodePipeline/CodeBuild releases onto GitHub Actions with task-definition templating and automatic rollback on a failed deploy.

All stacks, plans and deploy telemetry are synthetic illustrations; nothing is applied to an AWS account.

## Try this (about 3 minutes)

1. **Terraform stacks.** Pick an environment: dev, staging and prod each have their own AWS account, state file and module calls. The reusable modules cover ECS Fargate, IAM task and execution roles, private S3 with KMS, Secrets Manager, ALB, Cloud Map, MSK and RDS.
2. **Plan review.** Open *prod: upgrade the claims database engine in place*. The verdict is **block**: replacing the RDS instance would drop data, a security group opens to `0.0.0.0/0`, an IAM action widens to `*`, and the documents bucket loses its public-access block. The dev plan passes; the staging plan asks for peer review on a cost jump, deletion protection turned off, and shorter log retention.
3. **GitHub Actions.** Audit four sample pipelines. The good one builds once in a reusable `workflow_call` workflow, assumes one environment-scoped role per environment via OIDC (no static keys), promotes the same image digest to dev, staging and production, gates production behind required reviewers, and rolls back on a failed deploy. The others show the mistakes: static access keys, a shared deploy role, a mutable `latest` tag, no environment, no rollback.
4. **Generate a pipeline.** Type a service name and get both workflow files with the same checks satisfied.
5. **Legacy migration.** Pick a legacy CodePipeline/CodeBuild service and press the scenario. The page maps each legacy stage to a GitHub Actions job, renders the ECS task-definition template from the image digest with Secrets Manager references (no secret values), replays the staged deploy against health gates, and shows the automatic rollback command when a gate breaks. *claims-api: new image serves /healthz* fails on task start-up at the first stage and restores the previous task-definition revision.
6. **Explain with model.** Any result can be sent to the shared free LLM gateway for a two-sentence review note. The page shows which tier answered; if a number in the reply is not in the facts, the template is shown instead. Without a gateway the deterministic template is used and labelled as such.
7. **Eval.** Seeded answer keys cover stack reviews, pipeline audits, rollback outcomes, task-definition secret handling and grounding.

## Why it is built this way

- **Rules decide, the model only narrates.** Plan verdicts, pipeline findings, health gates and rollback decisions are plain tested functions. The model never chooses a verdict, and a reply is accepted only when every number it states appears in the facts.
- **Build once, promote by digest.** The deploy checks reject a mutable tag and require the image digest returned by the reusable build job. Staging and production cannot rebuild.
- **No long-lived keys.** Pipelines must use `id-token: write` with `role-to-assume`; a static access key is a blocking finding. Deploy roles are per environment, and an OIDC trust policy that accepts any branch is blocked.
- **Production is gated.** The production deploy job needs a GitHub environment with required reviewers; rollback is part of the deploy command, not a manual console step.
- **Secrets stay in Secrets Manager.** The task-definition template uses `valueFrom` references; a secret value written into Terraform is blocked, and task containers run read-only as a non-root user.
- **The demo runs without any model.** Eval and tests never call one.

## Run locally

```bash
cd projects/ecs-delivery-migration-desk
pip install -e ".[dev]"
PYTHONPATH=src uvicorn ecsdelivery.api:app --port 8080   # http://127.0.0.1:8080
pytest -q && ruff check src tests
```

## Tests

`tests/test_core.py` and `tests/test_api.py` cover module coverage, per-environment rendering, plan review verdicts and rules, pipeline audits for all four samples, generated workflow compliance, migration rollback outcomes, task-definition secret references and digest pinning, grounding rejection and the eval gate. CI runs them through `projects-ci`.

## Technical details

- Python 3.11, FastAPI, pydantic; one static page, no database, no server state. Container: `Dockerfile`, serves on `$PORT`, `GET /health` reports whether `LLM_GATEWAY_URL` is configured.
- `stack.py`: seven reusable modules with pinned versions and resource lists, three environment stacks rendered as Terraform module calls, and four plan-review cases. Review rules include `stateful-destroy`, `open-ingress`, `iam-wildcard`, `oidc-subject-wildcard`, `long-lived-credential`, `public-bucket`, `unencrypted-storage`, `hardcoded-secret`, `protection-off`, `cost-jump` and `log-retention`. Blocking findings make the verdict `block`; warnings make it `needs_review`.
- `pipeline.py`: two workflow templates (reusable build workflow and release workflow) and four sample pipelines. Audit rules check static keys, OIDC permission and role assumption, environment scoping, one deploy role per environment, digest pinning, automatic rollback, production reviewer marker and reusable workflows. `generate(service)` renders the good pair for any service name.
- `migration.py`: two legacy services (CodeCommit + CodeBuild + CodeDeployToECS) mapped onto GitHub Actions jobs; ECS task-definition templates with `valueFrom` secrets, read-only root filesystem, non-root user and digest placeholder; and four deploy scenarios run through three traffic stages (10%, 50%, 100%) with gates for healthy tasks, start failures, ALB 5xx rate, p99 ceiling and p99 vs baseline. A breach stops the rollout and restores the previous task-definition revision, printing the `aws ecs update-service` command.
- `llm.py`: client for the shared free gateway (`LLM_GATEWAY_URL`); offline and gateway-offline tiers are labelled; a reply is accepted only if every number in it appears in the facts. Deterministic templates back every note.
- `evaluate.py`: seeded eval cases with answer keys, returned by `GET /api/eval`; the test suite asserts it passes.
- Routes: `GET /health`, `GET /`, `GET /api/catalog`, `GET /api/stack/{env}`, `GET /api/plan/{id}`, `GET /api/pipeline/{name}`, `GET /api/pipeline-generated/{service}`, `GET /api/migration/{name}`, `GET /api/taskdef/{legacy}`, `GET /api/eval`, `POST /api/narrate`.

Part of the [ai-portfolio](https://github.com/MarcBittner/ai-portfolio).
