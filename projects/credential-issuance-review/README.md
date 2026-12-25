# Credential issuance review

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://credential-issuance-review.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A government agency wants to issue digital credentials, such as a driving licence on a
phone, from old records. This app plans the work, builds sample credentials, checks them
against a set of rules and explains what fails.

**Live demo: [credential-issuance-review.demo.tanglement.ai](https://credential-issuance-review.demo.tanglement.ai)**

All agencies, people and records are invented.

![The credential issuance review page with an agency engagement](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/credential-issuance-review/docs/main.webp)

## Try it

1. Press **1. Analyze the engagement**. A plan note appears with its source, then a plan of 6 workstreams over 9 weeks and a risk list. Each risk quotes the line that raised it.
2. Press **2. Generate and validate (clean customer)**. The verdict reads "READY: every rule passed".
3. Press **3. Same on the broken customer**. A benefits agency is NOT READY with 8 findings, and only 2 of its 4 credentials are built.
4. Press **4. Diagnose it**. The date format comes first of five causes. The export is month/day, the app reads day/month, and two more records would have been signed with wrong dates.
5. Press **5. Apply the fixes**. One new finding appears: the signing certificate ends too soon. Press **Apply proposed fixes**, and the flow is READY.

## What it does

| Part | What it does |
|---|---|
| Engagement | Choose one of three agencies and read its requirements, environment notes, log and records |
| 1 · Plan and risks | Picks workstreams by keyword, dates them and lists risks |
| 2 · Issuance flow and validator | Builds issuer metadata, an offer and one credential for each record it can read, then checks them |
| 3 · Diagnosis | Shows causes, with evidence |
| 4 · Check your own credential | Checks a pasted W3C or mobile licence (mdoc) JSON document with the credential rules |
| 5 · Eval | Injects known faults into generated cases and scores the rules |

## How the AI is kept honest

- **Code decides the verdict.** The model's reply can fill only the plan note and the diagnosis paragraph. The limit: that wording can still be wrong or leave things out.
- **Model replies get a digit check.** Commas are dropped, then a number with two or more digits in the reply must also appear in the computed text sent to the model. Otherwise the page shows that text. Number words, circled digits and meaning are not caught.
- **An agency record date that does not parse blocks READY.** The record is skipped and reported as a finding. The limit: a date that parses in the wrong order raises no parse finding.
- **A cause shows its evidence.** It lists up to four findings, then log lines that match its keyword. It leaves out lines containing " ok " or ending in ok.
- **READY is narrow.** It means the 17 rules found nothing in what they were given. It is not a conformance test: no signature is verified and no status list is fetched.

![The review page after a check has run](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/credential-issuance-review/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  D[Built-in agency data] --> A
  A --> P[Keyword planner]
  A --> G[Credential builder] --> V[Rule validator]
  B -->|pasted JSON| A --> V
  V --> C[Diagnosis]
  P --> E[Explainer]
  C --> E
  E -.->|optional| M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file, no build step |
| Storage | No database; agency data is in the code |
| AI | A chat completions endpoint set by `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11+ and network access. Then open http://127.0.0.1:8031.

```bash
cd projects/credential-issuance-review
./run.sh setup
./run.sh test
./run.sh demo
./run.sh eval
./run.sh serve
```

Without `LLM_GATEWAY_URL`, the plan note and explanation are computed text.

## Technical details

- **Privacy:** the app has no database. The page holds changed settings and sends them when it plans, builds or diagnoses. With the model box ticked and a gateway set, planning, or diagnosing a flow with findings, sends computed text and a visitor address to the gateway. The address comes from the `X-Forwarded-For` header or else the connection. A pasted document is not sent to the model.
- **Rules:** they cover selected points of OpenID4VCI, W3C Verifiable Credentials 2.0, the Bitstring Status List, ISO 18013-5 and some agency policies. Ages and the plan's start date use a fixed day, 2026-12-01. No rule checks whether a credential has already expired.
- **Limits:** credentials are plain JSON, not signed, SD-JWT or CBOR. Sensitive claims are looked for by exact name in `credentialSubject` or the main mdoc namespace, not elsewhere. A pasted document with an unexpected shape, or a setting of the wrong type sent to the API, can cause a server error.
- **Fixes:** not every rule has a proposed fix. If the records fit no single date format, the proposal falls back to month/day/year.
- **Eval:** 150 generated cases, 52 of them clean, with faults for 10 of the 17 rules. The faults were written alongside the rules, so it guards against regressions and is not a benchmark.
- **Not included:** real wallets, real keys and a live agency system.
