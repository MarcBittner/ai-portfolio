# Sealed Model Installer

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://sealed-model-installer.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A drug company will not send its compound structures to a software vendor, so the vendor's
models have to run inside the company. This app checks that environment, refuses to install
while a check fails, and hands the company a signed security report it can test.

**Live demo: [sealed-model-installer.demo.tanglement.ai](https://sealed-model-installer.demo.tanglement.ai)**

The partners are invented and the install is simulated.

![Failed pre-install checks and the connections that would leave the network](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/sealed-model-installer/docs/main.webp)

## Try it

1. The page opens on a pharma partner with the installer's defaults: 7 of 9 checks fail. A table lists the connections this install would open.
2. Press **Seal this install**. The listed fixes are applied and the checks run again.
3. Type your name and press **Approve and install**. A report with claims and evidence appears.
4. Press **Verify report**. Then press **Add a hidden outbound connection**, **Remove a piece of evidence** or **Edit and re-sign with another key**. Each altered copy is rejected.
5. Press **Does any of our data leave our environment?**, then **Are you SOC 2 certified?**. The first is answered with evidence ids, the second is declined as not covered.

## What it does

| Part of the page | What it does |
|---|---|
| Pre-install check | Nine checks on an editable partner file, with a suggested fix for each failure |
| Partner tabs | Six invented environments, among them an altered bundle and a small GPU |
| Approve and install | Ties a named approver to a hash of the checked settings |
| Security report | Five claims built from evidence rows and signed |
| Ask the report | Answers from the report, or declines |
| Run eval | Checks the rules against hand-written answer keys |

## How the AI is kept honest

- **Code picks the claim and the evidence, and writes the verdict.** A question is matched to a claim by keywords. A question that matches none is declined, and keyword matching can pick the wrong claim.
- **The model's reply is kept only if it passes tests.** Most of its longer words have to appear in the evidence. A false sentence can still pass.
- **The report is checked, not trusted.** Verification checks the signature and derives the claims again from the evidence. The evidence itself comes from the simulated installer.
- **Install waits for a clean check and a named approver.** The approval carries a hash of the settings, so a changed setting needs a new approval. The name is typed text and is not checked against anyone.
- **A partner's task sent to an outside model needs agreement.** The task's data has to be listed as allowed to leave, with the partner's own key and an allowlisted address. The data type is fixed for each task, not read from real prompts.

![An altered copy of the report being rejected](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/sealed-model-installer/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  E[Partner file] --> C[Nine checks] -->|all pass and approver| I[Simulated install]
  I --> V[Evidence rows] --> R[Signed report]
  R --> Q[Question routing] -->|if configured| M[Model gateway]
  M --> G[Reply tests] --> A[Answer]
  Q --> A
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11 or newer |
| API | FastAPI, Pydantic, Uvicorn, PyYAML |
| Signing | Ed25519 through cryptography |
| Page | One static HTML file |
| Model | A gateway set with `LLM_GATEWAY_URL`; a template without it |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. The model is optional.

```bash
cd projects/sealed-model-installer
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m sealed.evaluate   # exits 1 if the gate fails
uvicorn sealed.api:app      # http://127.0.0.1:8000
```

## Technical details

- **Partner file:** YAML with a strict schema that refuses unknown fields, limited to 20,000 bytes.
- **GPU placement:** the largest engine goes first, onto the GPU with the least room that still holds it.
- **Signing key:** a fresh one per server start, so a report from before a restart no longer verifies.
- **Simulated:** the install, the network and the outbound probe. The artifacts are small made-up files with real SHA-256 digests.
- **Not included:** a real cluster, a key management service, sign-in or storage of reports.
