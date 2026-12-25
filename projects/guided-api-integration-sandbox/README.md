# Guided API Integration Sandbox

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://guided-api-integration-sandbox.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

An engineer connecting a new customer to a background-check service has to find out why
status updates go missing or arrive twice. This practice app plans the setup, runs worker
records through a mock service, breaks the receiving end on purpose and names the fault.

**Live demo: [guided-api-integration-sandbox.demo.tanglement.ai](https://guided-api-integration-sandbox.demo.tanglement.ai)**

All customers and workers are invented.

![Webhook delivery attempts for a run with an outdated signing secret](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/guided-api-integration-sandbox/docs/main.webp)

## Try it

1. On **1 Kickoff plan**, pick CareWorks under **Customer:** and press **Build the kickoff plan**. You see a workflow map, a risk marked for a senior architect, six phases and a follow-up note.
2. Open **2 Map HCM records** (HCM is the customer's HR system). With CareWorks picked, four of seven records are rejected with a reason, and one US-style birth date is converted.
3. Pick RideCo, open **3 Run the sandbox**, leave **Receiver fault:** on stale_secret and press **Submit candidates and deliver webhooks**. All 24 delivery attempts get HTTP 401.
4. Open **4 Diagnose + query**. The verdict is stale_secret, with an escalation. Press **Events never delivered successfully** to list six events.
5. In the log box, change each 401 to 200 and press **Diagnose pasted log**. The verdict for those three rows becomes healthy.

## Screens

| Screen | What it does |
|---|---|
| 1 Kickoff plan | Workflow map, risks with the sentence or volume that raised them, phases with owners, follow-up note |
| 2 Map HCM records | Turns nested worker records into candidate payloads, or says why not |
| 3 Run the sandbox | Delivers signed status messages (webhooks) under a chosen receiver behaviour and compares both sides |
| 4 Diagnose + query | Names delivery faults, with evidence and a fix, and runs SQL on the run |
| 5 Eval | Scores the rules on hand-labelled logs and worker records |

## How the AI is kept honest

A model is optional. It is asked only when you tick a box, to word the follow-up note or the diagnosis.

- **Rules decide the diagnosis.** Code picks the fault codes, the verdict and the escalation from the delivery rows. The limit: it knows six codes, and an edited log gets a verdict on the edited rows.
- **A model's diagnosis has two checks.** It is kept only if each id written as `evt_` plus digits is among the evidence listed, and it contains a keyword for the main fault. The rest of the text is not checked.
- **The follow-up note has its own checks.** A model note is kept only if each number written in ordinary digits is also in the rules note, and its text contains the flow word. Numbers written as words and other statements are not checked.
- **Signatures are computed, the receiver is simulated.** Events are signed with HMAC-SHA256 and verified against the receiver's secret. Status codes and timeouts come from the chosen behaviour, and no webhook leaves the app.
- **Same customer and behaviour, same delivery log.** Time is a simulated clock, so there is nothing to wait for. Run ids still differ.

With no `LLM_GATEWAY_URL` set, you get the rules text, and a line under it says so.

![The diagnosis with its fault codes, evidence and escalation](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/guided-api-integration-sandbox/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> P[Plan builder]
  A --> H[Record mapper]
  A --> R[Mock API and receiver]
  R --> H
  R --> D[(SQLite in memory)]
  A --> G[Diagnosis rules]
  A --> E[Eval cases]
  P -. optional .-> M[Model gateway]
  G -. optional .-> M
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, pydantic, uvicorn |
| Page | One HTML file with inline script, no build step |
| Data | SQLite in memory, one database per run |
| AI | Optional model gateway, called at `/v1/chat/completions` |
| Tests | pytest |

## Run it

Needs bash and Python 3.11 or newer as `python3`.

```bash
cd projects/guided-api-integration-sandbox
./run.sh setup
./run.sh test
./run.sh eval
./run.sh serve    # http://127.0.0.1:8031
```

To use a model, set `LLM_GATEWAY_URL` to the base address of your gateway before the last command.

## Technical details

- **Delivery:** each event gets up to four attempts, at 0 seconds, 60 seconds, 6 minutes and 36 minutes of simulated time.
- **Pasted logs:** a list of at most 200 rows with the expected fields. Value types are not checked, so a badly typed value can cause a server error.
- **SQL box:** after leading blanks, the text must start with `SELECT`. A semicolon before more text is refused. It reads the database of that run and returns up to 50 rows.
- **Privacy:** there are no logins. The last 40 runs stay in memory, shared by all visitors, and run ids count up, so one visitor can read another's run.
- **What the gateway receives:** a model request carries facts about the customer or fault, and the caller's address, taken from `X-Forwarded-For` or the connection.
- **Data:** three customers and seven worker records, written in `data.py`.
- **Tests and eval:** the eval compares 12 delivery logs and 7 worker records with hand-written labels. It guards against regressions and is not a benchmark.
- **Not included:** a real screening service, HR system connector or customer endpoint.
