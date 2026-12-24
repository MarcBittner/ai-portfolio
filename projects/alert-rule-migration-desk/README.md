# Alert rule migration desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://alert-rule-migration-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

An operations team is moving its alert grouping rules to a new platform. A rule can convert
without error and still drop alerts or group them wrongly. This app replays a day of alerts
through the old and new rules, shows the differences and tracks whether it is safe to switch.

**Live demo: [alert-rule-migration-desk.demo.tanglement.ai](https://alert-rule-migration-desk.demo.tanglement.ai)**

The rules, alerts and owners are invented.

![Both cutover waves on hold with the first rule's differences](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/alert-rule-migration-desk/docs/main.webp)

## Try it

1. The page opens on rule R1 with both waves on HOLD. The converted rule misses an upper-case database host and picks up two cache hosts.
2. Press **Try an over-broad suggestion**. A match-everything pattern is rejected because replay shows alerts that do not belong, and a rule-based repair follows.
3. Press **Propose a fix**, then **Approve this fix**. The page says whether a model or the fallback wrote the pattern.
4. Pick R2, then R3, and repeat until wave 1 says GO. R4 and R5 each need two fixes: one for matching, one for the grouping field.
5. Read the ticket preview and the customer status update at the bottom. **Start over** clears your fixes.

## What it does

| Part | What it does |
|---|---|
| Cutover plan | Two waves, each GO, HOLD or WAITING, with an owner for each blocking rule |
| Rules | Five rules with the count of old incidents reproduced |
| Old platform rule and new policy | The two versions side by side |
| What differs on replay | While a rule differs: missed and wrongly added alerts, and both incident lists |
| Ticket this policy would open | A preview for the first incident; the app does not send it |
| Status update for the customer | A text summary built from the replay |

## How the AI is kept honest

- **Replay judges each suggestion.** A pattern that clears the pattern check is accepted when the new incidents equal the old ones. It is also accepted if no alert is missed or added, the old version missed some, and no matching incident is lost. In that case grouping still differs.
- **Waves open in order.** A wave says GO when its rules reproduce the old incidents and each earlier wave says GO. This covers these 27 alerts only, not tomorrow's.
- **The server rechecks patterns.** Approved fixes stay in the browser. When a replay request carries a fix for a known rule, an empty or over-120-character pattern or a syntax error is refused. The server does not check that a fix passed replay.
- **Some runaway patterns are refused.** For example, `(a+)+` is rejected. The test reads the pattern text narrowly, so other patterns that can hang still pass.
- **A model answer that fails replay gets a fallback.** The repair is derived from the old rule and labelled. Some replies, such as null content or a huge repeat count, can fail the request instead.

![An over-broad suggestion rejected by replay](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/alert-rule-migration-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page holds fixes] --> A[FastAPI api.py]
  A --> S[suggest.py]
  A --> E[engine.py: convert, replay]
  S --> E
  E --> D[data.py: rules and alerts]
  S -->|optional| L[llm.py]
  L --> G[Chat completions server]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file with inline scripts |
| Data | Sample rules and alerts in `data.py`, no database |
| AI | Optional chat completions server |
| Tests | pytest, Ruff |

## Run it

Needs Python 3.11 or newer and bash. From the repository root:

```bash
cd projects/alert-rule-migration-desk
./run.sh setup
./run.sh test
./run.sh serve
```

Then open http://127.0.0.1:8047. Set `LLM_GATEWAY_URL` before serving to get model suggestions.

## Technical details

- **Old rules:** matching ignores case, and `like` is a wildcard match over the whole value.
- **Converter:** turns each line into `EQUALS`, `IN`, `CONTAINS` or `REGEX`, which respect case.
- **Model call:** `POST` to `/v1/chat/completions` under `LLM_GATEWAY_URL`, with no API key and no model name. The prompt holds the old pattern and up to four example values of each kind, or the extraction pattern. The `x-visitor-id` header carries the first `x-forwarded-for` value, or is empty.
- **No answer:** no address, an `offline` reply or a status 429 leads to the fallback.
- **Storage:** nothing is saved on the server. Reloading the page loses your fixes.
- **Not included:** a real alerting platform, ticket delivery, sign-in.
