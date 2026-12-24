# Release checks for sites with no internet

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://airgap-release-readiness.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Software installed on a network with no internet is hard to fix after it arrives. This app
checks a release against the customer's setup before it is sent, and helps explain a failure
from a file the site sends back.

**Live demo: [airgap-release-readiness.demo.tanglement.ai](https://airgap-release-readiness.demo.tanglement.ai)**

The sites, releases, images and log lines are invented.

![A blocked release with its failed checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/airgap-release-readiness/docs/main.webp)

## Try it

1. Open the page. The first site is loaded and the verdict is **DO NOT SHIP**: 7 of 9 checks fail.
2. Click **Same enclave, patched release**: all checks pass. Click **Bundle altered in transfer**: the signature is invalid.
3. Open **Compatibility matrix**. Release 2.5.1 supports 16 of 16 combinations. Release 2.5 supports none.
4. Open **Support file from the site**. Press **1. Redact and preview**, type a name in the **reviewer at the site** box, then press **2. I reviewed it: release and diagnose**. Two causes appear, each with its log line.
5. Open **Eval** to see the built-in cases and the gate result.

## Screens

| Screen | What it does |
|---|---|
| Ship gate | Runs nine checks for one site and lists each failure with a fix and an owner |
| Compatibility matrix | Runs the checks across four distributions and four identity providers |
| Support file from the site | Redacts a log file, then matches it against six known failures |
| Eval | Compares results with hand-written expectations |

## How the AI is kept honest

A model can write the short note on a result. It does not decide anything.

- **The verdict is code.** Signature, images, software lists, outside addresses, versions, upgrade path, sign-in provider and two platform rules are checked.
- **The note gets a digit check.** A reply with a run of digits that the facts lack is dropped, and so is a very long one. Its words are not checked.
- **The matrix uses the same checks.** It varies distribution and identity provider only. Cluster version and upgrade path are not varied.
- **Redaction works by pattern.** It covers some forms of bearer token, password, IP address and email address. Other secrets pass through, so a person should read the preview.
- **A diagnosis needs a typed name.** An empty name is refused. The server cannot tell who typed it or whether they read the file.

![The support file diagnosis](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/airgap-release-readiness/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[api.py]
  A --> E[engine.py] --> C[checks.py] --> S[bundle.py: signed manifest]
  E --> T[sites.py]
  A --> D[diagnose.py]
  A -->|note| L[llm.py] -->|optional| G[Chat completions server]
  A --> V[evaluate.py]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, Pydantic, Uvicorn |
| Signing | Ed25519 from the cryptography library |
| Page | One static HTML file with inline scripts |
| Data | Invented in code |
| AI | Optional chat completions server |
| Tests | pytest, Ruff, and the built-in cases |

## Run it

Needs Python 3.11 or newer. From the repository root:

```bash
cd projects/airgap-release-readiness
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
python -m pytest -q
python -m airgap.evaluate
uvicorn airgap.api:app --port 8080
```

Then open http://localhost:8080. Set `LLM_GATEWAY_URL` first for model-written notes.

## Technical details

- **Bundle:** a signed manifest that holds image digests and software-list names, among other fields. No image files are built or moved.
- **Signing key:** the demo key is derived from a public string, so anyone with the code can sign. A real release would keep its key in hardware.
- **Support file:** in this demo it is posted to the app's server. No collector runs at a site.
- **Model call:** `POST` to `/v1/chat/completions` under `LLM_GATEWAY_URL`, with no API key and no model name. The request carries facts taken from the result and an `x-visitor-id` header.
- **Fallback:** with no server set, an unreachable server or an `offline` reply with text, the built-in note is shown. Some broken replies are not handled, such as null content. Then no note appears, and on the support file screen no causes either.
- **Not included:** a real registry or cluster, sign-in, storage.
