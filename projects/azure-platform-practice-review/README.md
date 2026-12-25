# Platform practice review: what should an Azure team fix first?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://azure-practice-review-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Someone who takes over cloud operations has to say how safe the Azure setup is and what to
fix first. This tool scores product teams against written standards, builds a 90 day plan
and applies those standards to a proposed change.

**Live demo: [azure-practice-review-demo.tanglement.dev](https://azure-practice-review-demo.tanglement.dev)**

The teams, their settings and their costs are invented.

![A scorecard of four teams against the platform standards with a 90 day plan](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/azure-platform-practice-review/docs/main.webp)

## Try it

1. On the **Review** tab, find the Quoting row and press the number under Secrets. You see the setting that holds a password, why it matters and a Terraform fix.
2. Set **Engineer days per month for this work** to 8 and press Tab. The plan is rebuilt with a **Does not fit in 90 days** list.
3. Press **Check a change**, keep **Terraform plan with problems** and press **Check change**. It is blocked, with 2 blocking gaps and 1 warning.
4. In **Example** choose **Azure pipeline that passes** and press **Check change**. It passes.
5. Press **Standards**, set SEC-1 to advisory, then press **Review**. Open gaps fall from 31 to 29 and critical gaps from 4 to 2.

## What it does

| Part | What it does |
|---|---|
| Review | Scorecard by team and area, with the evidence and fix behind a gap |
| 90 day plan | Spreads gaps over three months by engineer days per month |
| Standards | Sets a standard to required, advisory or off |
| Check a change | Reads a Terraform plan or pipeline file and says blocked or passed |
| Command line | Runs the same change check in a pipeline |

## Why it is built this way

- **One list of standards serves both jobs.** The scorecard and the change check run the same rules. Limit: a change check reads one file, so rules about restore tests, on-call and targets are not applied to it.
- **Required critical and high gaps block a change.** The rest are warnings. Limit: a standard set to off is skipped.
- **The plan takes the worst severity first.** Within a severity, smaller jobs go first. Limit: it does not go back to fill an earlier month with a smaller job.
- **Secret checks go by name.** They read the settings of three app resource types and top level pipeline variables with names such as password or token. Limit: a plain storage key setting, a job variable or a value in a script line passes.

![A risky Terraform plan that is blocked, with the gaps listed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/azure-platform-practice-review/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  C[Command line] --> G[Change check]
  A --> G
  A --> R[Review and plan]
  S[Invented teams] --> R
  G --> L[List of standards]
  R --> L
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, pydantic |
| Page | HTML, CSS and JavaScript with no build step |
| Files read | Plan JSON, and pipeline files through PyYAML |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/azure-platform-practice-review
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m platreview
```

Then open http://localhost:8080.

## Technical details

- **Standards:** 18, across identity, secrets, network, delivery, observability, recovery and cost. The score is the share of required standards met, weighted by severity.
- **Input:** `terraform show -json plan.out` output, including child modules, and Azure Pipelines YAML that has its own stages, jobs or steps. Templates pulled in from other files are not read.
- **Command line:** `python -m platreview check plan.json azure-pipelines.yml` stops with exit code 2 at a missing file. Otherwise a blocked change gives 1. Some bad files crash it.
- **Dates:** restore test age is judged against a fixed day, 1 June 2026.
- **Data:** restore test, on-call, runbook and target facts are sample data.
- **Privacy:** no database. Pasted text is sent to the server and checked in memory. No AI model is used.
- **Tests:** they cover the sample verdicts, the plan order, some bad input, the API and the command line exit codes.
- **Not included:** no live connection to Azure, no Bicep, no sign-in, no history. The standards are a starting set, not a full security audit.
