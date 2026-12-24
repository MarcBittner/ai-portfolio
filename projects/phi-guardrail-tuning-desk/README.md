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

1. Read the first line: the guardrail stopped 45 requests, and 28 were real work. Set the first rule, the violence filter on the question, to `LOW`. It frees 6 requests and lets 2 threats through. The verdict reads **Not safe to ship**.
2. Press **Find the smallest safe change**. It frees 27 of 28 by giving clinicians their own guardrail. **Why this change** shows a trauma note and a threat that no shared setting can separate.
3. Press **Add the test-account run**. Four freed questions are now stopped at the answer, and one wrong dose gets through. The verdict falls back to **Not safe to ship**.
4. Press **Find the smallest safe change** again. It frees 25 of 27 and reads **May go to production**. The list says why the other two stay stopped.
5. Press **Write the change** for the Terraform diff, gateway config, test scripts, rollout steps and **Note to security**.

## What it does

| Part | What it does |
|---|---|
| Guardrail tables | Each rule with its setting, the real work it stops and what it rightly stops. A route can get its own guardrail |
| What this change does | Seven checks that decide between not safe, test account and production |
| Why this change | What each move frees, which numbers a narrower pattern misses, and what freeing the rest would let through |
| Requests | The recorded requests, what is masked, and labels you can change. A new label changes the advice |
| Use my own files | Your Terraform, security floor and traces in place of the sample |

## How the AI is kept honest

- **Code makes the decisions.** The replay and the search are plain arithmetic on recorded confidence scores. A model only phrases the note to security. A wrong label gives wrong advice.
- **The model gets no request text.** It gets counts, route names, rule names and settings. Patient data in a route or rule name would go along.
- **Its note is checked.** Code throws it away if it states a number that was not computed, leaves out the name of a changed rule, skips the test account while answers are unchecked, or uses one of a short list of promises. A right number in a wrong place would pass, so code adds the figures and changes underneath.
- **The page says who wrote it.** Without a model, or after a rejected note, plain rules write the text.
- **Unknown is not safe.** A stricter filter than the one recorded has no score to replay, so the desk will not judge it. A stopped question has no answer yet, so production waits for one. One gap: an answer without a grounding score passes that check.

![Why one shared guardrail cannot do it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/phi-guardrail-tuning-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser holds files and draft] --> A[FastAPI]
  A --> T[Terraform and trace readers]
  T --> R[Replay]
  R --> G[Seven release checks]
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
| Model | Gateway in `LLM_GATEWAY_URL` that answers `/v1/chat/completions` without a key, optional `LLM_MODEL` |
| Tests | pytest and Ruff |

## Run it

Needs Python 3.11.

```bash
pip install -e ".[dev]"
python -m uvicorn guardtune.main:app --port 8080
pytest -q
```

## Technical details

- **Search:** exact until a fixed step budget, and the page says when it hits that. A test compares it with brute force.
- **Never proposed:** a content filter or identifier rule switched off, a stricter rule, or a setting below the security floor. A denied topic may go off.
- **Terraform:** only changed values are edited, so comments, keys and tags stay. The result has to read back as the draft, or nothing is exported. The gateway config is for the LiteLLM proxy.
- **Traces:** `ApplyGuardrail` or Converse records. One that does not reproduce under your Terraform is left out and named.
- **Privacy:** the server stores no files. The browser tab holds them, and visitors do not share state. Use de-identified text. Only the values marked `sensitive` count as identifiers.
- **Limits:** 400 traces, 6 routes, 150 rules, 60,000 characters of Terraform and 1.5 MB per call. One guardrail, literal values, no dynamic blocks.
- **What a replay cannot show:** wording nobody has sent yet, or a rewritten topic. The regression script checks questions against the new version in AWS, not answers.
- **Not included:** AWS connection, sign-in, image filters, automated reasoning checks. The test-account run is sample data.
