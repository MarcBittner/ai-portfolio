# Promote, hold or roll back a new release

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://canary-release-judge.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)

A team ships a new version of an AI tax assistant to a small share of users first. This app
compares it with the old version, says promote, hold or roll back, lists the next
steps, and waits for a person to approve.

**Live demo: [canary-release-judge.demo.tanglement.ai](https://canary-release-judge.demo.tanglement.ai)**

All releases and measurements are invented, and nothing touches a cluster.

![A rollback verdict with the check table comparing the new and old versions](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/canary-release-judge/docs/main.webp)

## Try it

1. Press **Clean release**. The verdict is promote and no check fails. The error rate shows a warning.
2. Press **Prompt change doubles token use**. The verdict is hold, because each request costs more than twice as many tokens.
3. Press **Redaction misses in the new image**: a hard security gate. Open **Approval and audit**, choose *promote* and press **Approve**. It is refused.
4. Go back to **Judge a release** and press **Errors after a one-way schema change**. Open **Rollback runbook**: it says to ship a forward fix, and the timeline shows detection at minute 3 of 10.
5. Open **Eval** for the results over 180 generated windows.

## Screens

| Screen | What it does |
|---|---|
| Judge a release | Verdict, reasons, change record, check table and small charts, for six samples or your own window |
| Rollback runbook | Steps that depend on the verdict and on what changed, with a timeline |
| Approval and audit | A named approval, a simulated apply and a hash-chained log |
| Eval | The verdict rules scored on generated windows |

## How the AI is kept honest

- **The verdict comes from code, and the model writes the record.** The part of a model reply that is shown must contain the verdict word, even inside a longer word, and no digits missing from the facts, or a template is shown. A leak record must also quote the computed finding. The check is a text match, so "Do not promote" passes for a promote verdict.
- **The new version is compared with the old one.** When the old version burns its error budget at more than 6 times the allowed rate, the verdict is hold. That also holds back a rollback when the new version is far worse, unless the leak gate fires.
- **A small sample does not promote.** Under 600 requests on the new version the best result is hold. Errors or latency can force a rollback from 150 requests, and below that only the leak gate can.
- **A leak of personal data cannot be overridden.** The gate fires when the new version has a redaction miss and more than twice the old version's miss rate, and then only a rollback can be approved. If the old version leaks at a similar rate, the gate stays quiet.
- **Apply needs an approval first.** Going against the verdict needs a reason of at least 15 characters. A rollback verdict cannot be approved as a promotion. The approver's name is typed and not verified, and judging again starts a new log.

![Approval screen with the audit log after a rollback](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/canary-release-judge/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> J[Verdict rules]
  J --> R[Runbook and timeline]
  A --> S[(Sessions in memory)]
  A --> N[Change record]
  N -->|facts| M[Model gateway, optional]
  M -->|reply checks| N
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Page | One HTML file with its own styles and script |
| Data | A seeded generator. No database |
| Model | Optional chat gateway set by `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/canary-release-judge
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m canary.evaluate   # rewrites eval-report.md
uvicorn canary.api:app --port 8040   # open http://127.0.0.1:8040
```

## Technical details

- **Privacy:** the gateway receives the verdict facts, including text from your own window's change fields and service name, plus an address from the request in `x-visitor-id`. Sessions stay in memory, 200 at most.
- **Your own window:** open "Bring your own window" and give 3 to 60 per-minute rows for each version: requests, errors, p95 latency, provider rate limits, tokens, redaction misses and answers without a citation.
- **Limits:** request bodies declared over 40 KB are refused, and each judged release allows 20 change records. A badly shaped window or model reply can cause a server error.
- **Evaluation:** six causes, 30 seeds each. Labels come from how a window was generated. It exits with an error if rollback recall drops below 1.0, any clean or hold case rolls back, or accuracy drops below 0.95.
- **Not included:** real metrics, a real rollout tool, sign-in and storage.
