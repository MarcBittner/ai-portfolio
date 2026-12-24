# Tenant onboarding by pull request

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://pr-tenant-onboarding-eks.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Adding a new customer to a shared Kubernetes platform takes many settings that are easy to get
wrong. This app turns a plain request into one small file, checks it, and merges it only when
the checks pass.

**Live demo: [pr-tenant-onboarding-eks.demo.tanglement.ai](https://pr-tenant-onboarding-eks.demo.tanglement.ai)**

All data is invented. Nothing touches a real cluster.

![A blocked request with its failed policy checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/pr-tenant-onboarding-eks/docs/main.webp)

## Try it

1. Keep **New customer, passes** and press **Open pull request**. A short `tenant.yaml` appears and the checks pass. Press **Merge and deploy** to see the simulated steps.
2. Press **Rushed request, blocked**, then **Open pull request**. An oversized quota, a vulnerable image, plaintext traffic and broad access are caught, each with a fix.
3. Press **Apply suggested fixes**. The file is corrected and can merge.
4. In the file, change `secrets_path` to `tenants/*` and press **Re-run checks**. It is blocked again.
5. Press **Run the evaluation** to see which kinds of bad change the checks catch.

## What it does

| Part | What it does |
|---|---|
| Describe the customer | A request in plain words, with two samples |
| The pull request | The editable tenant file and its actions |
| Review comment | A short summary of the result |
| Policy checks | Name, quota, image, scan, traffic, network, cloud role and secrets |
| Isolation probes | Calls and secret reads that should be refused or allowed |
| What merging applies | The generated cluster, role and deployment files |
| How often the gate is right | Results on labelled cases |

## How the AI is kept honest

- **The model proposes values and code filters them.** A value is kept only if the request text contains it, though not always in the same role: a digit inside an image name can become a memory size.
- **Code decides whether it can merge.** The merge request runs the checks again and refuses a failing file. The checks read the file against a model of the cluster, not a live one.
- **Isolation probes include controls.** Calls that must be refused sit beside calls that must work, so a tenant cut off from itself fails. There are two existing neighbours.
- **Some wrong comments are replaced.** Code looks for new digits and for words such as "cannot" or "blocked". A comment can satisfy those words and still be wrong.
- **Suggested fixes restore safe values.** They do not rename a tenant whose name is taken; a person chooses a new one.

![Isolation probes showing denied and allowed calls](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/pr-tenant-onboarding-eks/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> S[Request reader] --> G[Model gateway]
  A --> C[Policy checks and probes]
  A --> M[File generator]
  A --> R[Review comment] --> G
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python |
| API | FastAPI with Pydantic, served by Uvicorn |
| File format | YAML, read with PyYAML |
| Page | One static HTML file with its own script |
| AI | Optional, over a chat completions gateway |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. Run these in the project folder.

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -e '.[dev]'
pytest -q
python -m prtenant.evaluate
uvicorn prtenant.api:app --port 8080
```

Open http://localhost:8080. Set `LLM_GATEWAY_URL` to a chat completions gateway that needs no key and no model name. Without it, a parser reads the request and a template writes the comment.

## Technical details

- **Checks:** Python rules that act like common policy, mesh, role and secrets tools. They do not run those tools, and the image scan results are made up.
- **Quota limit:** 32 CPU and 128 GiB.
- **Generated files:** shown for review and never applied.
- **Privacy:** there is no login and no database. Model calls send the request text or check results to the gateway with the forwarded address, if any.
- **Tests:** there is no model call in them. The evaluation set is small and hand written.
