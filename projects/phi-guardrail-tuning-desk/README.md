# PHI Guardrail Tuning Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://phi-guardrail-tuning-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A hospital's AI assistant refuses a trauma note because it mentions a stab wound, and someone asks
for the filter to be turned down. This desk replays recorded requests against an Amazon Bedrock
guardrail, shows what else a looser setting lets through, and finds the smallest safe change.

**Live demo: [phi-guardrail-tuning-desk-demo.tanglement.dev](https://phi-guardrail-tuning-desk-demo.tanglement.dev)**

All requests, patients and settings are invented.

![Rules that stop real work, with the verdict on a quick fix](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/phi-guardrail-tuning-desk/docs/screenshot.png)

## Try it

1. Read the first line: the guardrail stopped 45 requests, and 28 were real work. Set **Violence filter on the question** to `LOW`. It frees 6 requests and lets 2 threats through. The verdict reads **Not safe to ship**.
2. Press **Find the smallest safe change**. It frees 27 of 28 by giving clinicians their own guardrail. **Why this change** shows a trauma note and a threat that no shared setting can separate.
3. Press **Add the test-account run**. Four freed questions are now stopped at the answer, and one wrong dose gets through. The verdict falls back to **Not safe to ship**.
4. Press **Find the smallest safe change** again. It frees 25 of 27 and reads **May go to production**. The list says why the other two stay stopped.
5. Press **Write the change** for the Terraform diff, gateway config, test scripts, rollout steps and **Note to security**.

## What it does

| Part | What it does |
|---|---|
| Guardrail tables | One row per rule: its setting, the real work it stops, and what it rightly stops. Each route can get its own guardrail |
| What this change does | Six checks that decide between not safe, test account and production |
| Why this change | What each move frees, and what would get through if the rest were freed too |
| Requests | Every recorded request, what is masked in it, and a label you can change. A new label changes the advice |
| Use my own files | Your Terraform, security floor and traces in place of the sample |

## How the AI is kept honest

- **Code makes every decision.** The replay and the search are plain arithmetic on recorded confidence scores. A model only phrases the note to security.
- **The model never sees a request.** It gets counts, route names, rule names and settings.
- **Its note is checked.** Code throws it away if it states a number that was not computed, leaves out a loosened rule, skips the test account while answers are unchecked, or promises safety.
- **The page says who wrote it.** Without a model, or after a rejected note, plain rules write the text and the label says so.
- **Unknown is not safe.** A stricter setting than the one recorded has no score to replay, so the desk refuses to judge it. A question that was stopped has no answer yet, so production waits for one.

![Why one shared guardrail cannot do it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/phi-guardrail-tuning-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser holds files and draft] --> A[FastAPI]
  A --> T[Terraform and trace readers]
  T --> R[Replay]
  R --> G[Six release checks]
  R --> S[Branch and bound search]
  S --> E[Terraform, gateway config, scripts]
  A --> N[Note check] -.->|counts and rule names| M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| API | Python 3.11, FastAPI |
| Terraform | python-hcl2 to read, line edits to write |
| Patterns | RE2 through DuckDB |
| Page | Plain JavaScript modules and CSS |
| Model | Any OpenAI-compatible address in `LLM_GATEWAY_URL` |
| Tests | pytest and Ruff |

## Run it

Needs Python 3.11.

```bash
pip install -e ".[dev]"
python -m uvicorn guardtune.main:app --port 8080
pytest -q
```

## Technical details

- **Search:** each rule setting is the set of requests it stops. The search is exact until a fixed step budget, and the page says when it hits that limit. A test compares it with brute force on random cases.
- **Never proposed:** switching off a content filter or an identifier rule, or going below the security floor.
- **Terraform:** only changed values are edited, so comments, keys and tags stay. The result is read back and has to match the draft, or nothing is exported.
- **Traces:** `ApplyGuardrail` or Converse records. A trace that does not reproduce under your Terraform is left out and named.
- **Privacy:** the server stores no files. The browser tab holds them until it closes, and visitors do not share state. Use de-identified text.
- **Limits:** 400 traces, 6 routes, 150 rules and 1.5 MB per call. It reads one guardrail with literal values, without dynamic blocks.
- **What a replay cannot show:** wording nobody has sent yet, or a rewritten topic definition. The regression script is there to run against the new version in AWS.
- **Not included:** an AWS connection, sign-in, image filters and automated reasoning checks. The test-account run in the demo is sample data.
