# Single-tenant launch review

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://single-tenant-launch-review.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A large bank wants its own copy of your product, then puts it through a security review.
This app takes one tenant template and shows what that team needs: the Terraform, a review
checklist with evidence, a simulated region-loss test and answers to the bank's questions.

**Live demo: [single-tenant-launch-review.demo.tanglement.ai](https://single-tenant-launch-review.demo.tanglement.ai)**

The tenants are invented and nothing is deployed.

![Review of the first-draft bank tenant with its gaps in order](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/single-tenant-launch-review/docs/main.webp)

## Try it

1. The page opens on **Large bank, as first drafted**. It reads "Not ready to launch" and lists the gaps, blockers first, with a rough effort in engineer-days.
2. Press **Apply the fixes**. The settings and Terraform change, and the checklist and recovery test pass.
3. Press **Large bank, as first drafted** again, then the question that starts "If a whole cloud region goes down". With the model box left ticked and no model available, you get the built-in answer and a note saying so.
4. Under "Try to slip an overclaim past the check", press **Says yes while a gap is open**, **Leaves the gap out** and **Invents a number**. Each is rejected with a reason.

## What it does

| Part | What it does |
|---|---|
| Pick a tenant | A bank as first drafted, the same bank fixed, or a fintech |
| Apply the fixes | Sets each failing setting to its fixed value and caps restore time at 22 minutes |
| Security review checklist | Eight controls, each pass or fail, with the setting that decides it and a SOC 2 criterion |
| Region-loss recovery test | A simulated timeline; with a standby region, judged against 60 minute and 15 minute targets |
| Terraform for this tenant | A module block generated from the settings |
| The bank's security team asks | Four questions, answered by a model draft or by code |
| Try to slip an overclaim past the check | Three hand-written bad answers run through the same check |

## How the AI is kept honest

- **The review decides yes, partly or no.** A model draft is shown only if its claim equals what the controls say: yes when all pass, no when none pass. This checks the claim field, not the wording of the answer.
- **Open gaps must be cited.** A draft is rejected if it cites nothing, cites an outside control, or leaves out a failing one. Citing an ID does not mean the text explains the gap.
- **Digits are checked against the evidence.** Each run of ordinary digits in an answer must appear somewhere in the findings' titles, evidence or fixes, or be 2. Numbers written as words pass, and so can digits recombined, such as a decimal.
- **An unchecked restore fails the test.** A fast, unchecked restore still fails. The flag is a setting; no restore is run.

![A hand-written overclaim rejected by the check](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/single-tenant-launch-review/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI api.py]
  A --> T[tenant.py: controls, module text, recovery]
  A --> Q[answers.py: draft and check]
  Q --> T
  Q -->|optional| L[llm.py]
  L --> G[Chat completions server]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file with inline scripts |
| Data | Sample tenants in `tenant.py`, no database |
| AI | Optional chat completions server |
| Tests | pytest, Ruff |

## Run it

Needs Python 3.11 or newer. From the repository root:

```bash
cd projects/single-tenant-launch-review
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
python -m ruff check src tests && pytest -q
uvicorn launch.api:app --port 8080
```

Then open http://localhost:8080. To try model drafts, set `LLM_GATEWAY_URL` before starting.

## Technical details

- **Model:** the app posts to `/v1/chat/completions` under `LLM_GATEWAY_URL`. It sends no API key and no model name. A reply marked `offline` in `x_tier` counts as unavailable.
- **What leaves the app:** with a model on, the server sends a prompt built from the question and findings, plus an `x-visitor-id` header. The header holds the first `x-forwarded-for` value, unchecked, or else the client address.
- **Storage:** the code saves nothing; the page sends the settings when it assesses, fixes or asks a question.
- **Input:** `/api/assess` validates name, region and number ranges and returns 422 for values such as an empty region.
- **Recovery test:** arithmetic on the template, not a failover. Without a standby region it fails. It also fails if the restore takes over 60 minutes or backups are more than 15 minutes apart.
- **Standby check:** it only asks that a standby region is set. Through the API, the main region itself passes.
- **Verdict:** a gap marked as a blocker, or a failed recovery test, means not ready. Otherwise remaining gaps mean ready with follow-ups.
- **Not included:** deployment, the Terraform module itself, and a full SOC 2 mapping.
