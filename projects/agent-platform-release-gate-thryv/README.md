# Releasing a new AI prompt safely, with a gate, canary and rollback

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://agent-platform-release-gate-thryv.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A team that changes the instructions behind an AI feature can break it without noticing. This
demo sorts employee survey comments to the team that should act, and promotes a new set of
instructions after it passes a test on labelled comments.

**Live demo: [agent-platform-release-gate-thryv.demo.tanglement.ai](https://agent-platform-release-gate-thryv.demo.tanglement.ai)**

All data is invented.

![The prompt registry with a gate report](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-platform-release-gate-thryv/docs/main.webp)

## Try it

1. Press **Show the pipeline result**, then **Run the agent workflow**. Four records are rejected, two are masked, and 7 of 11 comments are handled correctly.
2. On v2 press **Run gate**, then **Canary on delta-retail**, then **Promote**. **Roll back the last release** restores v1.
3. On v3 press **Run gate**. It is blocked: it loses the whole manager theme and costs much more. **Promote** is refused.
4. Press **Replay a week of traffic**. After the steps above with v1 restored, the first press uses up one sample tenant's budget and its further calls are refused.
5. In the tenant view press **Read with its key**, then **Read the next tenant with that key**, which is refused.

## What it does

One page with these parts.

| Part | What it does |
|---|---|
| Data pipeline and agent workflow | Takes 15 records, rejects the bad ones and labels the rest with a theme |
| Prompt registry, release gate, canary and rollback | Versions, gate reports, release log |
| Classify a comment as a tenant | Labels your text with that tenant's version, with an optional live model |
| Per-tenant metering | Calls, tokens, cost and budget for three sample tenants |

## How the AI is kept honest

- **The page and the command line share the gate code.** The `aprg-gate` command prints the report and exits 1 when blocked. The limit: it compares with v1 by default, the page compares with what is in production.
- **Promotion needs a passing report.** The report must match the prompt text and have been run against the current production version. The limit: there is no sign-in, so anyone on the page can promote.
- **The gate does not call a model.** It uses a keyword classifier that reads its themes from the prompt text. The limit: it shows the release process, not how a language model would behave; the live model is a spot check.
- **Classify calls are metered and budgeted.** An answered call writes a row with tenant, version, tier, tokens and cost, and a tenant at its budget is refused. The limit: workflow runs and spot checks are not counted.

![A blocked prompt version with the failed checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-platform-release-gate-thryv/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Web page] --> A[FastAPI app]
  A --> W[Pipeline and triage]
  A --> R[Registry and gate]
  A --> K[Classify and meter]
  K --> D[(SQLite in memory)]
  K -->|optional| M[Model gateway]
  A -->|spot check| M
  C[aprg-gate command] --> R
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11 or later |
| Web framework | FastAPI, served by uvicorn |
| Database | SQLite in memory, for usage events |
| Prompts | JSON files per version |
| Model | Optional, through a gateway address you set |

## Run it

You need Python 3.11 or later.

```bash
pip install -e ".[dev]"
uvicorn feature_platform.api:app --port 8080     # http://127.0.0.1:8080
aprg-gate src/feature_platform/prompts/comment-theme/v3.json    # exits 1
pytest -q
```

Set `LLM_GATEWAY_URL` to use a live model for classification and spot checks.

## Technical details

- **Gate checks** for a version not in production: accuracy of at least 0.80 on 30 labelled comments, at least 0.75 of the pipeline rows routed right, no theme losing more than 0.15 recall, and an estimated prompt token count at most 2.5 times the baseline's.
- **Canary:** pins delta-retail to the new version. The pin stays after promotion and rollback. Another sample tenant starts pinned to v1.
- **Privacy:** the pipeline masks email addresses and phone numbers like 555-014-2290 in the sample records. Text you classify is not masked, and with the live model on it is sent to the model address.
- **Tenant keys:** the page reads all sample keys from a public route, and a second route shows all tenants' usage. This shows the check, not real isolation.
- **State:** versions, releases and usage are in memory, shared by all visitors. **Reset demo** clears them.
- **Cost:** a reference list price per token, not a bill.
- **Tests:** they cover the gate, the engine, the pipeline, the workflow and the API.
