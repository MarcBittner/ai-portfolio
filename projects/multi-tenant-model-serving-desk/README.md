# Serving one prediction model to several customers

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://multi-tenant-model-serving-desk-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/React-61DAFB?logo=react&logoColor=black)](https://react.dev/)

Several teams want to use the same model without seeing each other's work, and large batches
must survive passing faults. This app puts a versioned prediction service, a retrying batch
queue and usage limits around a small stand-in model.

**Live demo: [multi-tenant-model-serving-desk-demo.tanglement.ai](https://multi-tenant-model-serving-desk-demo.tanglement.ai)**

The tenants, samples and model weights are invented. The predictions are not chemistry.

![A batch job with served and failed rows](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/multi-tenant-model-serving-desk/docs/main.webp)

## Try it

1. With tenant-alpha selected, press **Predict (v2)**, then **Predict (v1)**. The first answer has an interval and a model version. The second has one value and a deprecation notice.
2. Set the logp field to 99 and press **Predict (v2)**. The request is refused with status 422 and names the field.
3. Press **Run sample batch (29 rows)**. Some rows succeed after retries, and the job ends partial with three failed rows listed.
4. Press **Retry failed rows**. The two outage rows now succeed. The rejected row fails again.
5. Choose tenant-beta and press **Try the other tenant's last job**. The answer is status 404. Run the sample batch twice as tenant-beta and the second submit is refused with status 429.

## What it does

| Part | What it does |
|---|---|
| Single prediction | Calls the older or newer version of the service |
| Usage | The tenant's counts and remaining quota |
| Batch job | Queues rows, shows progress, attempts and errors, and retries failures |
| Tenant | Sends a different demo key, to show the separation |

## Why it is built this way

- **Each version has its own contract.** The older route keeps its flat shape and is marked as deprecated while callers move. The limit: both versions are the same kind of small linear formula.
- **Input is checked before the model runs.** Unknown fields and values out of range are refused. The limit: range checks do not catch a combination that makes no sense.
- **A transient fault is retried for that row.** A permanent one is not retried within that run, and the other rows carry on. The limit: the faults are simulated, chosen by the sample's name.
- **A tenant reads jobs under its own key.** Another tenant's job gives the same not-found answer as an unknown one. The limit: the two demo keys are public, so this shows the separation, not security.

![A second tenant being refused](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/multi-tenant-model-serving-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  U[React screen] --> K[API key to tenant] --> V[Field checks]
  V --> Q[Quota] --> P[Versioned model]
  Q --> J[Job queue] --> R[Rows with retries] --> P
  Q --> M[Usage counts]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Pydantic, Uvicorn |
| Screen | React, built with Vite |
| Data | Python objects in memory |
| Deploy | Docker image, with Kubernetes manifests in `deploy/k8s` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer and Node. The last command starts the server at http://127.0.0.1:8080.

```bash
cd projects/multi-tenant-model-serving-desk
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
cd web
npm install
npx vite build --outDir ../src/modelserve/static
cd ..
.venv/bin/python -m pytest -q
.venv/bin/uvicorn modelserve.api:app --port 8080
```

## Technical details

- **Keys:** the demo keys are sent in the `X-API-Key` header.
- **Quota:** rows are charged when a prediction or new job is accepted, and one over the remaining quota is refused. Retrying failed rows is not checked against the quota.
- **Repeat submits:** a non-empty `Idempotency-Key` returns the earlier job without a second charge, provided the quota check still passes.
- **Retries:** a row gets a few attempts with a growing pause between them.
- **Versions:** successful answers from the older route carry `Deprecation` and `Link` headers that point to the newer one.
- **State:** jobs and usage are lost on restart.
- **Not included:** no user sign-in, no database, and no real model.
