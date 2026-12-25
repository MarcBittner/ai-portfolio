# Payer Document AI Go-Live Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://payer-document-ai-golive.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-20232a?logo=react)](https://react.dev/)

A health plan wants software to read prior authorization requests and pass them to its claims system. The person running the rollout has to show the reading is right, the hand-over works and a reviewer checks the output. This app tracks a reading score, the hand-over and requests waiting for review that fail a plan check.

**Live demo: [payer-document-ai-golive.demo.tanglement.ai](https://payer-document-ai-golive.demo.tanglement.ai)**

The plan, members and documents are invented. Some of the sample provider ID numbers match real entries in the public registry.

![The go-live screen with three open checks and the request queue](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/payer-document-ai-golive/docs/main.webp)

## Try it

1. On **Go-live** you see three open checks. Click PA-7001 in the queue, then **Approve and send**.
2. Open **Integration**. The log shows a 422 with reasons. Set **Member ID** to **digits only**, **Dates** to **MM/DD/YYYY** and **Diagnosis code** to **without the dot**. Retry PA-7001 for a 201. Then press **Receive forged webhook** for a 401.
3. Open **Test set**. Choose rules v3 to read why it is blocked. Choose rules v2 and release it.
4. Open **Review** and pick PA-7003. The service date is before coverage starts. In the override row choose **Date of service**, enter 2027-05-02 and a reason, then press **Override**.
5. Open **Security and guide** and press **Download the guide**.

## Screens

| Screen | What it does |
|---|---|
| Go-live | Three release checks, the request queue and recent activity. |
| Review | The source text with read values highlighted, plan checks, override, approval and a box for your own sample. |
| Integration | Mapping to the claims system, retry, delivery log and two webhook buttons. |
| Test set | Accuracy by field for each version of the reading rules, with the misses. |
| Security and guide | Requirement answers, including what is not met, and a guide to download. |

## How the AI is kept honest

- **A model value is searched for in the document.** A value the server does not find in the text is dropped and holds the request. Limit: a value in the wrong field, or cut short at a dot, can pass this search.
- **Sending follows a reviewer action.** A request is sent when someone presses **Approve and send** or Retry, and the server refuses while a plan check fails. Limit: there is no sign-in, so the log does not say who pressed.
- **A change to the reading rules is scored before release.** Release is refused under 95% of fields right, or if a field does worse than the rules in use. Limit: the test set is the six queued documents, and a reviewer's correction changes the expected answer until the request is read again.
- **The model is optional.** Written rules read the queue first. If the model call on a queued request fails, the earlier reading is kept. Limit: the rules read the layouts they were written for.

![The delivery log with a rejected request, the retry and a forged webhook](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/payer-document-ai-golive/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  U[React screens] --> A[FastAPI]
  A --> R[Rules reader]
  A --> G[Model gateway]
  G --> S[Source text search]
  R --> C[Plan checks]
  S --> C
  C --> H[Reviewer approves]
  H --> M[Field mapping]
  M --> K[Stand-in claims system]
```

## Stack

| Layer | Choice |
|---|---|
| Front end | TypeScript, React 18, Vite |
| Back end | Python, FastAPI, Uvicorn |
| Model | An optional chat-completions gateway |
| Integration | JSON, idempotency keys, HMAC SHA-256 signed webhooks |
| Data | Held in memory, separate for each visitor |

## Run it

Needs Python 3.11 or newer and Node.

```bash
cd projects/payer-document-ai-golive
cd web
npm ci
npm run build
cd ..
pip install -e ".[dev]"
pytest -q
uvicorn payerlive.main:app --port 8080    # open http://127.0.0.1:8080
```

Set `LLM_GATEWAY_URL` to a model gateway to use the model buttons.

## Technical details

- **Privacy:** enter invented data only. With a model button, the document text and a session id go to the gateway.
- **Sessions:** a cookie keeps each visitor's queue apart. At most 300 are kept, and a restart clears them.
- **Claims system:** it runs inside the same process. It asks for six-digit member numbers, US dates and diagnosis codes without the dot.
- **Webhooks:** the two buttons use the same signature check as the webhook route.
- **Sample box:** text is cut at 3000 characters and not stored.
- **Tests:** the pytest file covers the release check, mapping errors, repeat sends, coverage rules, dropped model values and webhook signatures.
- **Not included:** image reading, X12 278, FHIR, sign-in and a database.
