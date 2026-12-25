# Payments platform control plane

[![run it locally](https://img.shields.io/badge/run_it-locally-1f6feb)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/python-3.11%2B-blue)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A team running card payments needs to know what would break under a sudden rush, and what a fix
would change before anyone makes it. This app models such a platform, lists its weak spots,
proposes each fix with a difference and checks, and applies it to the model alone.

There is no live demo at present, so run it on your own computer. All names and figures are
invented, and nothing is deployed anywhere.

![The findings on the modelled platform](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/payments-platform-control-plane/docs/main.webp)

## Try it

1. Press **1. Analyze the platform**. The findings are listed with the most urgent first.
2. Press **2. Walk the blocked EKS upgrade**, then **Approve**. It is refused because add-ons are too old, and the refusal is logged.
3. Press **3. Open the burst bottleneck**. The burst test fails and shows which stages are slow.
4. Press **4. Render a golden-path service (Terraform + Pulumi)** to get a module call, a component and policy checks.
5. Press **5. Diagnose an incident**. It names a cause, quotes log lines and gives a fix.

## What it does

| Part of the page | What it does |
|---|---|
| Platform now | The key figures and the services with their module versions |
| Findings | Weak spots, each with a proposed change and whether it passes its checks |
| Proposed change | The difference, computed effect, blast radius and approval |
| Burst traffic test | A latency test at a chosen multiple of peak, with a row for each stage |
| Golden path | Sizing, policy checks and generated code for a new service |
| Audit log | The log of approval and apply actions |
| Diagnose an incident | A cause from log patterns and a plan |
| Eval | Scores the findings and diagnosis on generated platforms and logs |

## How the AI is kept honest

- **A change needs approval before it is applied.** An apply without one is refused. The platform state is sent by your browser, and the server does not check how changes got into it.
- **A failed blast-radius check blocks approval.** Some checks compute from the platform, such as version skew and add-on versions. Others are fixed statements that pass.
- **A model's wording gets a number check.** A reply with a figure such as 99999 that appears nowhere in the facts or quoted log lines is dropped. Version numbers, single digits and words can slip through.
- **Causes come from log patterns.** Six patterns decide the cause, and a Terraform plan's usual replacement line for a volume or topic can too.

![A proposed change with its difference and checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/payments-platform-control-plane/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> S[Modelled platform]
  S --> F[Findings and blast checks]
  S --> R[Burst model]
  A --> G[Service renderer]
  A --> D[Log rules]
  A -.->|optional wording| M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file with its script inline |
| Generated code | HCL, Pulumi Python and a YAML manifest, built by string formatting |
| Model | An optional chat completions gateway, set by `LLM_GATEWAY_URL` |
| Storage | In memory, no database |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer and Git.

```bash
git clone --depth 1 https://github.com/MarcBittner/ai-portfolio.git
cd ai-portfolio/projects/payments-platform-control-plane
bash run.sh setup
bash run.sh test
bash run.sh eval
bash run.sh serve
```

Then open http://127.0.0.1:8031.

## Technical details

- **Burst model:** latency and capacity come from fixed formulas over the modelled settings. It is not a load test.
- **Findings:** several come from limits in the platform's policy, such as minimum availability zones and maximum Kafka lag.
- **The score:** generated platforms and logs were written with the rules, so it guards against regressions only.
- **Privacy:** there is no sign-in. With a model on, parts of pasted logs and plans and your address go to the gateway, so do not paste real ones.
- **Not included:** no cloud account, cluster or Terraform run.
