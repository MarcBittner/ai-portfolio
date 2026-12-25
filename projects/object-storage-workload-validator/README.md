# Object Storage Workload Validator

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://object-storage-workload-validator.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![boto3](https://img.shields.io/badge/boto3-S3-569A31?logo=amazons3&logoColor=white)](https://boto3.amazonaws.com/)

A customer wants to move a workload onto an object store, and someone has to say whether it will
work. This app reads a short description of the workload, estimates its size, runs pass or fail
tests against a storage endpoint and lists what is missing.

**Live demo: [object-storage-workload-validator.demo.tanglement.ai](https://object-storage-workload-validator.demo.tanglement.ai)**

The workloads are invented. The tested endpoint is a small stand-in inside the app, not a real product.

![A backup workload blocked on missing features](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/object-storage-workload-validator/docs/main.webp)

## Try it

1. Untick **Let the model propose features (every proposal must quote the brief)** so results repeat, then press **2. Backup vendor with immutability**. You see the sized workload, the criteria and the results: "Blocked on product gaps", 3 of 6 passed.
2. Scroll to **Evidence for Product and Engineering**. Each missing feature has the need, the answer observed and an interim workaround.
3. Press **3. Media archive migration**. It reads "Ready for a production review", with a migration window of about 10.6 days.
4. Press **1. Training checkpoints and datasets**, then **3. Handover summary** for a short written verdict.
5. Open the **Eval** tab. Or type your own text, then press **1. Analyze the brief** and **2. Run the validation**.

## Screens

| Screen | What it does |
|---|---|
| Validate a workload | Profile, size estimate, pass criteria, test results, gap evidence and handover summary |
| Eval | Scores the text reading on labelled briefs and the test results against expected outcomes |

## How the AI is kept honest

- **Rules read the numbers.** Text patterns read capacity, throughput, retention and object size when the brief words them much as the samples do. The model may only suggest S3 features and a workload type, and the type is not applied. The limit: the patterns do not understand "not", so "without object lock" still adds object lock.
- **A suggested feature needs a quote.** It is kept only if the quoted words are in the brief and contain a hint word for that feature. The limit: hints match inside words, so "We design a mobile app" passes as a hint for presigned URLs.
- **Results come from real S3 requests.** A `501 NotImplemented` answer inside a test made with boto3 is filed as a product gap, and other protocol errors there as configuration or workload problems. The limit: the default endpoint is this app's own, and it does not verify signatures.
- **The summary's digits are checked.** A model summary with a run of digits that is not in the facts is swapped for a template. The limit: wording is not checked. On the live demo a model wrote "ready for a production review" about a blocked workload.

![Evidence records for three missing features](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/object-storage-workload-validator/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> P[Brief profile rules]
  P -.-> M[Optional model gateway]
  P --> Z[Sizing]
  P --> H[Test harness with boto3]
  H --> S[Built-in S3 subset in memory]
  H --> V[Verdict and gap evidence]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11+, FastAPI, Pydantic, uvicorn |
| Tests against storage | boto3 |
| Page | One static HTML file |
| AI | Optional chat completions gateway, called with the standard library |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/object-storage-workload-validator
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn osv.api:app --port 8080   # open http://127.0.0.1:8080
```

For another port, set `PORT` to match. `S3_VALIDATE_ENDPOINT` points the validation run at another S3-compatible endpoint that accepts the demo keys; the Eval tab keeps using the built-in one. `LLM_GATEWAY_URL` turns on the model.

## Technical details

- **Privacy:** with a gateway set, the brief (when the model box is ticked) or the result facts, and a visitor address, are sent to it.
- **Endpoint:** in memory, 96 MiB in total and 40 MiB per object. It is a small subset built for these tests, not a full S3 service.
- **Shared store:** runs at the same time share it and can fail for lack of room.
- **Missing on purpose:** the tests for versioning, object lock, lifecycle rules, replication, event notifications and KMS keys get a 501.
- **Sizing:** migration assumes a 10 Gbps link at 70% use. These are stated assumptions, not measurements.
- **Eval:** 8 hand-labelled briefs, three of them the samples. It checks known phrasings, not real customers. One retention case is a known miss.
- **Not included:** no sign-in, no performance testing, no saved history.
