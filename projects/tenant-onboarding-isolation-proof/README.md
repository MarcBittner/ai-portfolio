# Adding a tenant to a shared platform, with isolation tests

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://tenant-onboarding-isolation-proof.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

A platform team that hosts several government apps must show that a new one cannot reach
its neighbours. This demo takes a plain request, builds the tenant in a model of the
platform, runs isolation tests and keeps the results as evidence.

**Live demo: [tenant-onboarding-isolation-proof.demo.tanglement.ai](https://tenant-onboarding-isolation-proof.demo.tanglement.ai)**

The tenants are invented and no real cloud is touched.

![A pipeline run with its isolation test results](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/tenant-onboarding-isolation-proof/docs/main.webp)

## Try it

1. Keep **New tenant, passes** and press **Run the pipeline**. The five isolation tests pass.
2. Press **Approve and apply**, then **Offboard tenant**, and read the removal steps.
3. Under "Sneak a bad change into this run", pick **Delete a neighbour's default-deny network policy** and run again. The network test fails and approval is switched off.
4. Press **Risky ask, blocked**, clear the bad change back to none, and run. A request check fails.
5. Press **Draft the decision record**.

## What it does

| Part | What it does |
|---|---|
| Ask for a tenant | Reads name, baseline, size and owner group from a plain request |
| Isolation tests | Checks identity, network, data, logs and compute |
| What this run provisions | Shows each value, who read it, the steps and three request checks |
| Evidence for the assessor | Lists test results with a hash chain and drafts a decision record |
| Generated Terraform and Kubernetes | Shows files written from the tenant model |
| Eval | Plants five faults and checks that each fails its own test |

## How the AI is kept honest

A model is optional. It helps read the request and writes the rationale in the decision record. Without it, a parser and a fixed text do the work.

- **A model value has to appear in your request.** It does not override a parsed value that passes the checks. The limit: a word from the request can still be the wrong value.
- **Some model paragraphs are thrown away.** A rationale is dropped if it is over 700 characters or has a number in digits that the facts lack. The limit: a false statement in words passes.
- **A blocked run cannot be approved.** The server refuses it, and the button is switched off. The limit: the risky request check is a short pattern list, and "make the bucket public" passes it.
- **The cross-tenant tests also check own access.** A platform that denies the tenant its own resources fails too. The limit: the tests read a model held in memory and make no cloud call.

![A planted fault caught by the network test](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/tenant-onboarding-isolation-proof/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI app]
  A --> R[Request parser] --> P[Platform model]
  R -->|optional| M[Model gateway]
  P --> T[Isolation tests] --> E[Hashed evidence]
  A --> H[Approve or offboard]
  A --> D[Decision record] -->|optional| M
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file with its own script |
| Model | Optional gateway, set by `LLM_GATEWAY_URL` |
| Storage | No database; runs are kept in memory |
| Tests | pytest and an offline eval |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/tenant-onboarding-isolation-proof
python3 -m venv .venv
. .venv/bin/activate
pip install -e '.[dev]'
pytest -q
python -m tenantproof.evaluate
uvicorn tenantproof.api:app --port 8080
```

Then open http://localhost:8080 in a browser.

## Technical details

- **Defaults:** a field with no usable value gets a platform default. A request with no tenant name can pass as `new-tenant`.
- **Request checks:** the name differs from the two existing tenants, no listed forbidden ask is found, and the size used, which may be a default, is at most 128 vCPU and 512 GiB. The patterns can also block harmless wording such as "no public access".
- **Approval:** one click with no sign-in. Approval and removal only change the model.
- **Evidence:** each entry's hash covers the previous one. The app has no button that verifies the chain.
- **Decision record:** the fixed rationale says a boundary test failed even when only a request check blocked the run.
- **Generated files:** they are shown, not applied.
- **Privacy:** there is no database. When a gateway is set, it receives your request text, facts about the run and the first forwarded address, or the word `anon`.
- **Model replies:** an unreachable gateway falls back to the parser and fixed text. A badly written address or an unexpected reply can still cause an error.
- **Tests:** pytest covers the planted faults, the own-access check, invented model values, removal and the web flow.
- **Not included:** this is not an authorization package. The control ids only show where evidence would be filed.
