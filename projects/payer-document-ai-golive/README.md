# Payer Document AI Go-Live Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://payer-document-ai-golive-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-20232a?logo=react)](https://react.dev/)

A health plan wants AI to read prior authorization requests and pass them to its claims
system. The engineer running the rollout has to show that the reading is right, the
integration works and a person checks the output. This desk tracks those three things
until the plan can go live.

**Live demo: [payer-document-ai-golive-demo.tanglement.dev](https://payer-document-ai-golive-demo.tanglement.dev)**

The plan, members, providers and documents are invented. The first visit after a quiet spell can take a minute.

![Go-live screen with three open checks and the request queue](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/payer-document-ai-golive/docs/screenshot.png)

## Try it

1. On **Go-live**, see the three open cards. Press **PA-7001** in the queue, then **Approve and send**.
2. Open **Integration**. The log shows 422 with the reasons. Set **Member ID** to "digits only", **Dates** to "MM/DD/YYYY" and **Diagnosis code** to "without the dot". Press **Retry PA-7001** for a 201. Then press **Receive forged webhook** for a 401.
3. Open **Test set**. Choose "rules v3" under **Version to test** and read why it is blocked. Choose "rules v2" and press **Release rules v2**.
4. Open **Review** and pick PA-7003. The service date is before coverage starts. Set **Field to override** to "Date of service", enter `2027-05-02` and a reason, then press **Override**.
5. Open **Security and guide** and press **Download the guide**.

## Screens

| Screen | What it does |
|---|---|
| Go-live | Three release checks, the request queue and recent activity |
| Review | Source document with read values highlighted, plan checks, override, approval, and a box for a prospect's sample |
| Integration | Field mapping to the claims system, retry, delivery log and status webhooks |
| Test set | Accuracy by field for each version of the reading rules, with the misses |
| Security and guide | Requirement answers, including what is not met, and a downloadable integration guide |

## How the AI is kept honest

- **A model value has to appear in the document.** The server searches the source text for the value the model returned and drops it if it is not there. A value copied into the wrong field passes this search, so a reviewer still reads it.
- **A person approves before the claims system gets a request.** Sending happens when a reviewer presses **Approve and send** or **Retry**, and the server refuses while a plan check fails. There is no sign-in here, so the log does not say who pressed.
- **A change to the reading rules is scored before release.** Release is refused under 95% of fields right, or if a field does worse than the version in use. Six documents is a small set, so a pass says little about new layouts.
- **The model is optional.** The queue is first read by written rules. If the model call fails, the desk says so and keeps the earlier reading. The rules only read the layouts they were written for.

![Delivery log showing a rejected request, the retry and a forged webhook](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/payer-document-ai-golive/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  U[React screens] --> A[FastAPI]
  A --> R[Rules reader]
  A --> G[Shared model gateway]
  R --> C[Plan checks]
  G --> S[Source text search] --> C
  C --> H[Reviewer approves] --> M[Field mapping] --> K[Stand-in claims system]
  K -- signed status webhook --> A
```

## Stack

| Layer | Choice |
|---|---|
| Front end | TypeScript, React 18, Vite |
| Back end | Python, FastAPI |
| AI | An OpenAI-compatible gateway to free open models, set by `LLM_GATEWAY_URL` |
| Integration | JSON over REST, idempotency keys, HMAC SHA-256 webhooks |
| Data | Held in memory, separate for each visitor |
| Delivery | Docker, two-stage build |

## Run it

Needs Python 3.11 and Node 22.

```bash
cd web && npm ci && npm run build && cd ..
pip install -e ".[dev]" && pytest
export LLM_GATEWAY_URL=...   # optional
uvicorn payerlive.main:app --port 8080
```

## Technical details

- **Privacy:** enter invented data only. With the model button, the document text goes to a shared gateway that uses free models. A real health plan's documents would need a model covered by a business associate agreement.
- **Sessions:** a cookie keeps each visitor's queue apart. The oldest of 300 is dropped, and a restart clears them.
- **Claims system:** it runs inside the same process. It insists on six-digit member numbers, US dates and diagnosis codes without the dot. The webhook buttons call the same signature check as `POST /api/webhooks/claims-status`.
- **Model limits:** the gateway limits calls per visitor and may answer with a smaller fallback model. The screen names which one answered.
- **Tests:** the pytest file covers the release check, mapping errors, repeat sends, coverage rules, dropped model values and webhook signatures.
- **Not included:** image reading, X12 278, FHIR, single sign-on and a database.
