# Assistant rollout console

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://assistant-rollout-console-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![GraphQL](https://img.shields.io/badge/GraphQL-E10098?logo=graphql&logoColor=white)](https://graphql.org/)

A team adding an AI assistant to a phone app has to choose who gets it, switch it off when it is
slow, and avoid changes that break the app people already installed. This console does those
three jobs for an invented trip-planning app.

**Live demo: [assistant-rollout-console-demo.tanglement.ai](https://assistant-rollout-console-demo.tanglement.ai)**

The app, its users and its figures are invented.

![The rollout console with its guardrail and audit log](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/assistant-rollout-console/docs/main.webp)

## Try it

1. Press **Reset the demo**. On **The app** tab keep `user-1`, press **Check access**, then press **What if it rains?**.
2. Open **Rollout console**. Drag **Share of users** to 100, press **Apply rollout**, then **Add 2 s model delay**.
3. Go back to the app and ask four more times. At the fifth answer the guardrail halts the assistant and its card closes.
4. In the console, read the halt in the **Audit log**, then press **Kill switch** once to clear it.
5. Open **API contract** and press **Check the change**. It lists a removed field and a retyped field as breaking, and an added field as safe.

## Screens

| Screen | What it does |
|---|---|
| The app | The user's view: access check and assistant questions |
| Rollout console | Share of users, kill switch, simulated delay, guardrail figures, a preview of ten sample users and the audit log |
| API contract | Compares the current GraphQL schema with a proposed one |

## How the AI is kept honest

- **A user keeps the same bucket.** A hash of the flag name and user id picks a bucket, so raising the share adds users without removing them. Limit: the kill switch and a halt override it, and the user id is whatever is typed.
- **A slow assistant halts itself.** Once 5 answers are logged, it halts when the 95th percentile of the last 20 passes 1,500 ms. Limit: below 20 answers one slow answer is enough, and it stays halted until the kill switch is turned off, or the demo is reset or restarted.
- **The question is redacted before a model sees it.** Three text patterns replace common forms of email addresses, card-like digit runs and North American style phone numbers. Limit: they miss some forms, such as a card number with dots or one touching a letter, and names and street addresses pass through.
- **An answer is labelled with where it came from.** It says offline answer or shared model with a tier. Limit: a reply of the wrong shape can show an error, and a gateway's own offline tier is labelled as the shared model.
- **A schema change is checked for breaks.** It lists removed types and enum values, and on object and input types removed or retyped fields. Limit: fields of interfaces, union members and default values are not compared, and it reports without blocking a release.

![The contract check naming the two breaking changes](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/assistant-rollout-console/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> Q[GraphQL schema]
  Q --> F[Flag, guardrail, audit in memory]
  Q --> R[Redaction and rate limit]
  R -->|optional| G[LLM gateway]
  A --> C[Schema compare]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic, uvicorn, `graphql-core` |
| Page | one static HTML file with an inline script |
| Model | optional, reached through `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/assistant-rollout-console
./run.sh setup
./run.sh test
PYTHON=.venv/bin/python ./run.sh serve
```

Then open port 8140 on your machine. Without `LLM_GATEWAY_URL`, answers are fixed text picked by keyword, with a default.

## Technical details

- **Shared state:** there is no login. The flag, audit log and delay are one set for all visitors, so anyone who reaches the server can change or reset them. An actor name sent by a caller is logged as given, cut to 40 characters.
- **Rate limit:** 20 questions per minute per visitor, where the visitor is taken from `x-forwarded-for` or the connection. A caller can change that header.
- **Length:** a question is cut to 400 characters before redaction.
- **Privacy:** with a gateway set, the redacted question and your address (as `x-visitor-id`) are sent to it.
- **Delay:** the 2 s delay is added to the measured time; nothing actually waits.
- **Storage:** state is in memory and lost on restart; the audit log keeps the last 200 entries.
- **Not included:** user accounts, several flags, percentage changes on a schedule, a real phone app.
