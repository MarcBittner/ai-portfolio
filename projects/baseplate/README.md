# baseplate

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org)
[![Ruff](https://img.shields.io/badge/lint-ruff-261230.svg)](https://github.com/astral-sh/ruff)

![baseplate](docs/screenshot.png)

A platform-engineering paved road (Terraform modules, k8s base, GitOps, golden CI/CD, SLOs) plus a self-service scaffolder that turns a plain-English service description into a reviewable PR of production-ready files.

**Live:** https://baseplate.demo.tanglement.ai. Synthetic sample data; also runs on your own data.

## Try this

1. Open the live demo and describe a service in plain English.
2. Review the generated Terraform, k8s, GitOps and CI files.
3. Open the SLO view: data-quality pass rate is an SLI beside availability and latency.

## Why this fits a government-cloud platform team

- Repeatable, isolated environment provisioning: the Terraform `service` module and VPC/EKS/RDS foundation stand up the same stack every time, with encryption and logging defaults an assessor can read.
- Promotion with gates: the pipeline moves an image dev -> staging -> prod with a scan gate and a recorded change before deploy.
- Least privilege: IRSA per service, non-root pods, scoped permissions.
- Auditability: every generated file lands as a reviewable PR, so each design decision is written down and diffable.
- Operations: SLO view with burn-rate alerting as the basis for runbooks and incident triage.

Stack: Terraform (AWS), Kubernetes, Argo CD, GitHub Actions, Docker, Python/FastAPI. The Terraform is illustrative and not applied to any account.

## Architecture

- Reusable Terraform `service` module (ECR, IRSA, namespace, RDS) and VPC/EKS/RDS foundation (illustrative, not applied).
- k8s base contract: non-root, probes, HPA, PodDisruptionBudget.
- Argo CD ApplicationSet GitOps and an OIDC → build → test → scan → deploy → smoke → rollback pipeline.
- **LLM proposes a `ServiceSpec`, code templates the files.**
- Data-quality as a first-class SLO with burn-rate alerting.
- FastAPI console; offline, no secrets.

## Run locally

```bash
cd projects/baseplate
./run.sh setup
./run.sh serve   # http://127.0.0.1:8024
./run.sh test
```

## Tests

66 test functions (`tests/`); run on CI by [projects-ci](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml).

## More

Full reference (API, data model, routing, evals, deploy, env): [docs/DETAILS.md](docs/DETAILS.md). Specs: [docs/spec](docs/spec/).

Part of the [ai-portfolio](https://github.com/MarcBittner/ai-portfolio).
