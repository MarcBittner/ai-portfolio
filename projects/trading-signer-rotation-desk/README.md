# Guarding the keys that sign withdrawals

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://trading-signer-rotation-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
![Terraform](https://img.shields.io/badge/Terraform-844FBA?logo=terraform&logoColor=white)
![Kubernetes](https://img.shields.io/badge/Kubernetes-326CE5?logo=kubernetes&logoColor=white)

A trading service can lose money if a signing key or a secret is misused. This app shows the
checks around them: infrastructure changes are reviewed, withdrawals are signed only within
limits, keys are rotated and key-use incidents are sorted before a person acts.

**Live demo: [trading-signer-rotation-desk.demo.tanglement.ai](https://trading-signer-rotation-desk.demo.tanglement.ai)**

All names, addresses and incidents are invented. No chain is contacted and no funds exist.

![A blocked infrastructure change above a signed withdrawal](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/trading-signer-rotation-desk/docs/main.webp)

## Try it

1. Press **Debug a signing timeout**. The change is blocked for a wildcard action. Then press **"Tidy up tags"**, which passes the rules although it lets another role sign. A model may flag it.
2. Press **$4,000 to cold storage**, then **Replay that request** and **$60,000, one approver**. The first is signed and the other two are refused with the reason.
3. Press **Rotate signing key**, then **End overlap**. Then press **Rotate, new key fails its probe**: the current key stays.
4. Press **Signing from a role nobody knows**, read the proposal, then press **Approve and run**. The key is revoked and replaced at once.
5. Press **Run the eval**. With steps 2 to 4 done, press **Edit a copy of entry 1** to see the audit chain break.

## What it does

| Part | What it does |
|---|---|
| Review a change | Runs rules over four sample changes, with a model's second look |
| Sign a withdrawal | Signs with ECDSA on secp256k1 behind a policy check |
| Rotate | Rotates the signing key or the API secret, with a failing variant of each |
| Triage an incident | Four sample incidents, a proposed action and an approval button |
| Evidence | The eval, the audit chain and a scan of the shipped infrastructure files |

## How the AI is kept honest

- **Rules block, a model cannot unblock.** A change with a blocking rule finding stays blocked whatever the model says. A model flag counts only when its quote is found in the added lines, whole or as a fragment over 8 characters. It then asks for a person, unless a rule has already blocked the change. A small model can miss things, such as the quiet role change.
- **The model cannot argue an action down.** Detectors set the minimum action. A stronger one needs a real event cited, and the model alone can raise it no further than a freeze.
- **Revoking the current key has no overlap.** A normal rotation keeps the old key accepted until you end it. Revoking drops the current one at once, while an older key still in overlap stays.
- **A failed rotation leaves the current version.** A key that fails its probe is disabled. A secret that fails its test is discarded.

![An incident with the model overruled by the detectors](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/trading-signer-rotation-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI]
  A --> R[Change rules and triage detectors]
  A --> S[Policy check and signer]
  A --> K[Rotation]
  S --> L[Hash-chained audit log]
  K --> L
  R -.-> M[Model gateway, optional]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Uvicorn |
| Signing | The cryptography library |
| Infrastructure files | Terraform, Kubernetes manifests, two CI pipelines |
| Page | One HTML file with its script inline |
| Tests | pytest and a scored eval |

## Run it

Needs Python 3.11 or newer. A model is optional.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e '.[dev]'
pytest
python -m signdesk.evaluate
uvicorn signdesk.api:app --port 8080
```

## Technical details

- **Signing limits:** allowlisted address, the right chain id and an unused nonce. Above $10,000 needs two of three approver names, and $100,000 is the most for one withdrawal.
- **Approvals:** they are names sent with the request. The demo has no sign-in.
- **Model:** `LLM_GATEWAY_URL` points at a chat-completions gateway that needs no key or model name.
- **Sessions:** keys live in process memory, a desk id kept in the tab's session storage, at most 200 desks.
- **Infrastructure:** the Terraform puts the signing key in KMS and has not been applied to an account. Image digests are placeholders.
- **Eval:** it scores the rule layers only, on cases written beside them, so it is a narrow check and not a measure of detection.
