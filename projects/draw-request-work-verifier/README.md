# Checking a construction loan draw against the field report

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://draw-request-work-verifier.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A lender pays a builder in stages. The builder claims a percent complete per budget line, and the
inspector reports in sentences. This app shows what the report supports.

**Live demo: [draw-request-work-verifier.demo.tanglement.ai](https://draw-request-work-verifier.demo.tanglement.ai)**

The loan and reports are invented.

![Main screen with a draw request and field report](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/draw-request-work-verifier/docs/main.webp)

## Try it

1. With **Clean draw** loaded, press **Verify draw**. The decision is APPROVE, with a net release of $203,400. Press **Release supported amount** and a row appears in the Audit log.
2. Press **Overclaimed draw**, then **Verify draw**. The decision is HOLD, because the inspection is too old and the lien waiver is unsigned. Framing is also claimed at 90% where the report says 70%. Press **Release supported amount** and it is refused. Type a reason of 15 characters or more and press it again.
3. Press **Prose field report**, then **Verify draw**. Each matched sentence shows the rule or model that read it, or why it stayed unresolved.
4. Press **Clean draw**, change the claimed percent for Framing to 99, and press **Verify draw**. An OVERCLAIM finding appears.
5. Under **Eval and gate**, press **Run eval**. Then choose OVERCLAIM beside "switch off a check" and run it again. The gate fails.

## What it does

| Part | What it does |
|---|---|
| Draw request | Claimed percents, request date and lien waiver box |
| Inspector's field report | Free text you can edit |
| Verify draw | Gives a decision, findings and a table with the evidence for each line |
| Release | Records the supported or the claimed amount, less retainage |
| Audit log | Lists the last 50 releases on the server |
| Eval and gate | Runs labelled sentences and planted defects through the checks |

## How the AI is kept honest

- **The model is asked only about wording the rules cannot number.** Rules look for a whole number followed by %, a count written "3 of 4", "not started" or "no work", or a word such as "complete" with no hedging word. Limit: the rules read words, not meaning, so "not complete" reads as 100% and "85.5%" as 5%.
- **A model answer must be on a short list.** The first run of digits in the reply must be 0, 10, 25, 50, 75, 90 or 100, so "50.7" counts as 50. Limit: the model's choice can still set the money for that line.
- **Code does the money in whole cents.** For a raised claim the supported percent is the lower of claim and report, with the drawn percent as the floor. A line with a sentence left unread stays at the drawn percent. A raised claim more than 5 points above the report is flagged, and retainage of 10% is held back. Limit: this trusts the percent read from the report, mistakes included.
- **A blocked draw needs a written reason to release.** A missing or old inspection date and an unsigned lien waiver block the draw, and releasing the claimed amount needs a reason too. Limit: only the length is checked, 15 characters after trimming spaces, and verifying the same draw again lets it be released again.
- **The eval runs without a model.** It scores the rule reader on labelled sentences and checks that planted defects are caught. Limit: the UNRESOLVED check has no planted defect, so switching it off still passes.

![A held draw with its findings](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/draw-request-work-verifier/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React page] --> A[FastAPI app]
  A --> R[Rule reader]
  R -->|vague sentence| M[Chat completions endpoint]
  R --> V[Money and checks in code]
  M --> V
  V --> D[(SQLite in memory)]
  D --> L[Audit log]
```

## Stack

| Layer | Choice |
|---|---|
| Page | React 18, built with Vite |
| Server | Python 3.11 or newer, FastAPI, Uvicorn |
| Ledger | SQLite, held in memory |
| Model | Optional, an endpoint set by `LLM_GATEWAY_URL` |

## Run it

Needs Python 3.11 or newer, and Node with npm.

```bash
cd projects/draw-request-work-verifier
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
cd web && npm install && npx vite build --outDir ../src/drawverify/static --emptyOutDir && cd ..
pytest -q
python -m drawverify.evals
uvicorn drawverify.api:app --port 8080
```

## Technical details

- **Rules of the decision:** a claim below what was already drawn is `REGRESSION`. A raised claim is `NO_EVIDENCE` when no sentence matches the line's keywords, which also match inside words: "waterproofing" counts as roofing. The whole text line that holds the inspection date is not read. An inspection more than 14 days before the request is stale.
- **Date limit:** an inspection dated after the request passes the age check.
- **Model call:** posted to `/v1/chat/completions` with temperature 0 and at most 6 tokens. No key and no model name are sent.
- **Privacy:** the model call carries the sentence, the line name and, in an `x-visitor-id` header, the visitor's network address or the first forwarded one. Release reasons show in the shared audit log, so type nothing private.
- **Storage:** results and releases are lost on restart. After 300 verifications, new results cannot be released until the server restarts.
- **Not included:** sign-in, uploads or a real loan system.
