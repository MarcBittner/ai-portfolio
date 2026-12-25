# Partner API for appointment businesses

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://appointment-partner-api.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![GraphQL](https://img.shields.io/badge/GraphQL-E10098?logo=graphql&logoColor=white)](https://graphql.org/)

Salons and spas keep their bookings in one system, and outside apps want to read or change
them. This demo is the platform side: it limits what an installed app can see, simulates
change notices, keeps a log that can be checked for edits and sorts partner requests.

**Live demo: [appointment-partner-api.demo.tanglement.ai](https://appointment-partner-api.demo.tanglement.ai)**

All businesses, apps, names and numbers are invented.

![The app review step with the permissions an app asks for](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/appointment-partner-api/docs/main.webp)

## Try it

1. Leave **Reminder Bot** selected, untick **use the free model** for a repeatable result, and press **1. Review what the app asks for**. Two extra permissions, including sales, are unticked.
2. Press **2. Install and query**, then **3. Try to get more**. You see appointments with client names and phones, then a sales query refused with the missing permission named.
3. Press **4. Break the webhooks**: the receiver times out after doing the work, so four events are applied twice. Tick **receiver ignores repeated event ids** and press **Deliver 12 events** to see none applied twice.
4. Press **5. Edit the audit log**. Press it once: one row is changed behind the app's back and the page names the row where the chain breaks.
5. Press **6. Triage a partner request**. The sample request is marked as a platform gap, with the list of gaps ranked by partners asking per week of work.

## What it does

The main screen is one page.

| Part | What it does |
|---|---|
| App review: least privilege | Suggests which requested permissions the app needs |
| GraphQL API | Installs the app and runs sample or typed queries |
| Webhooks | Simulates signed delivery to a healthy or faulty receiver |
| Audit trail | Shows the latest log rows, checks the hashes and lets you edit one |
| Partner request to roadmap | Matches a request to a shipped feature, a gap or neither |

## How the AI is kept honest

- **The review grants what is both asked for and needed.** A model pick naming an unknown permission is rejected and keyword rules answer. The limit: the model may keep one the description does not need.
- **Permissions are checked as fields are resolved.** A guard runs on each protected field, so aliases and fragments reach the same check. The limit: an app allowed only to cancel appointments also gets the cancelled appointment's time, service and status back.
- **Query cost is estimated before the query runs.** A list multiplies the cost of the fields under it, and a query costing over 200 is refused. The limit: schema introspection fields are not counted.
- **A query sees one business's data.** The resolvers are handed only the business named in the request. The limit: there is no partner credential, so the caller picks the app and business.
- **The check names where the chain breaks.** Each row is hashed with the one before it, and the check reports the first row that no longer matches. The limit: someone who recomputes the later hashes passes the check.

![A query refused for a missing permission](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/appointment-partner-api/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> G[GraphQL checks in graph.py]
  A --> R[Review and triage in review.py]
  R -.optional.-> M[Model gateway]
  A --> W[Simulated webhooks in events.py]
  A --> L[(Audit chain in memory)]
  G --> D[(Invented business data in memory)]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic, Uvicorn |
| API | GraphQL with `graphql-core` |
| Page | One HTML file with an inline script |
| Tests | pytest and Ruff |

## Run it

Needs Python 3.11 or newer and Bash. Run these from this folder.

```bash
./run.sh setup
./run.sh test
./run.sh serve   # http://127.0.0.1:8080
```

To use a model, set `LLM_GATEWAY_URL` to a server that accepts an OpenAI-style chat request with no key and no model name. Without it the keyword rules answer and the page says so.

## Technical details

- **Webhooks:** nothing is sent over the network. Delivery runs on a simulated clock with up to four attempts, and an event that fails them all is counted as dead-lettered. Events are signed with HMAC and SHA-256.
- **Audit:** reviews and webhook runs are not recorded.
- **Data:** two businesses, three apps and six permissions, all in `data.py`.
- **Privacy:** state is held in memory, keyed by the start of a visitor id, and is lost on restart. When the model is used, your app description or request text goes to the gateway with the visitor id.
- **Tests:** they cover the permission checks, the cost limit, the webhook faults, the audit check, the rules and one request flow over HTTP.
- **Not included:** partner login or tokens, a database, real webhook endpoints and real appointment systems.
