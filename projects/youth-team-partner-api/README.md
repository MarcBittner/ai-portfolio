# Youth Team Partner API

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://youth-team-partner-api.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A youth sports team wants outside apps to use its schedule and roster, but the roster is
children. This is a model of the platform side: apps are installed with chosen permissions,
with a request limit and an audit log.

**Live demo: [youth-team-partner-api.demo.tanglement.ai](https://youth-team-partner-api.demo.tanglement.ai)**

All teams, players, apps and counts are invented.

![The guided steps and the app permission review](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/youth-team-partner-api/docs/main.webp)

## Try it

Leave the app on Game Day Texts.

1. Untick **use the free model**, then press **1. Review what the app asks for**. It grants three of the five permissions asked for, and unticks fee payments and changing games.
2. Press **2. Install and query**. The answer lists games with player first names and guardian phones for one team.
3. Press **3. Try to get more**. The fee query is refused and names the missing permission. In the query list, pick the very expensive nested query and press **Run query**: it is refused on cost.
4. Press **4. Flood it**, then **5. Retire a field**. Of 15 quick requests, ten are answered and five are refused with a wait time. The old location field still answers, marked as deprecated.
5. Press **6. Break the webhooks**, which applies four events twice. Tick **receiver ignores repeated event ids** and press **Deliver 12 game updates**. Then press **7. Edit the audit log** to see the changed row found.

**8. Triage a partner request** tries to match a plain request to a feature or a gap.

## What it does

| Part | What happens |
|---|---|
| App review | Reads an app's description and suggests which permissions it needs |
| GraphQL API | Checks query cost, then checks permission as fields are resolved |
| Rate limit | A bucket for each visitor, app and team: a burst of 10, then 30 a minute |
| Retiring a field | Marks `Game.location` as deprecated, with a removal date |
| Webhooks | Simulated signed delivery with retries and a list of failed events |
| Audit trail | A chain of hashes over the log rows |
| Partner requests | Matches a request and ranks gaps by partners asking per week of work |

## How the AI is kept honest

- **The model can only name permissions that exist.** A list with an unknown name is thrown out and word rules answer instead. The limit: it can still pick the wrong real ones.
- **A review grants no more than the app asked for.** The grant is the overlap of what was asked and what was judged needed. The limit: a person can tick the boxes again, and the install accepts any of the permissions the app asked for.
- **Sensitive fields are checked where data is read.** Renaming a field or using a fragment does not get around the check. The limit: the team, the schema and the plain fields of a game returned by postponing need no read permission.
- **A changed result in the log is detected.** Each row is hashed with the one before it. The limit: the hash has no key, so someone who recomputes the hashes, or cuts rows from the end, is not noticed.

![A query that asks for more than the app was granted](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/youth-team-partner-api/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI]
  A --> R[App review and triage]
  R -.-> M[Optional model gateway]
  A --> L[Rate limit]
  L --> G[GraphQL checks]
  G --> D[(Teams in memory)]
  A --> W[Webhook simulation]
  A --> H[Audit chain]
```

## Stack

| Layer | Choice |
|---|---|
| API | Python, FastAPI, Uvicorn, graphql-core |
| Page | One HTML file with its own script |
| Model | Optional, through a gateway set by `LLM_GATEWAY_URL` |
| Data | In memory, one workspace for each visitor |
| Tests | pytest, and Ruff for lint |

## Run it

Needs Python 3.11 or newer and a shell. The last command serves on port 8080 unless `PORT` is set.

```bash
./run.sh setup
./run.sh test
./run.sh serve
```

Without a model gateway, word rules do the reading and each answer says so.

## Technical details

- **No partner sign-in:** the app and team are named in the request, so this shows permission rules, not identity.
- **Visitors:** the page sends a random id, callers without one share a workspace, and the 200 most recent are kept.
- **Flood step:** it runs on a simulated clock. The `/graphql` route uses the real one.
- **Webhooks:** no request leaves the process. An event is tried up to four times and then set aside, and the receiver can get it twice.
- **Model:** off unless the gateway address is set. The demo has a checkbox to turn it off.
- **Not included:** a database, real partner keys and real webhook calls.
