# Remote access desk for industrial sites

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://ot-remote-access-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

An outside technician needs to change one setting on a pump at a water plant, and a standing
VPN account would let them reach far more than that. This desk grants access to one device
for a set number of simulated minutes, checks the commands sent through it and keeps a record.

**Live demo: [ot-remote-access-desk.demo.tanglement.ai](https://ot-remote-access-desk.demo.tanglement.ai)**

The plant, the people and the work orders are invented, and the controllers are simulated.

![A vendor request with its rule results, the session and the device values](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ot-remote-access-desk/docs/main.webp)

## Try it

1. Press **1. Vendor asks to fix a pump**. The request becomes write access to one pump controller for 30 minutes, held for approval.
2. Press **Try approving as the requester**, which is refused. Then press **Approve as Lee (shift operator)**.
3. Press **Write a safe value**, which runs. Press the "too high" button, then **Reach the safety controller**. Both are blocked with a reason.
4. Press **Skip 31 minutes**, try to write again and see the session expired. Press **Write the review**.
5. Press **2. Someone asks to change the safety system**: denied. Then **Try to edit the record**.

## What it does

| Part | What it does |
|---|---|
| Access request | A named person asks in plain words |
| Decision | Allow, hold for approval or deny, with rule results |
| Session | Approve, send commands, cut the session and write the review |
| Devices | Current values, with safe ranges for writable ones |
| Session record | A log of actions, chained by hash |
| Evaluation | Labelled requests scored through the rule parser and the policy |

## How the AI is kept honest

- **Code makes the decision, not the model.** The model reads the request and can write the review. The limit: the device it names feeds the rules, even where the rule parser found none.
- **The model cannot undo a write the rules found.** A write or safety-system reading by the rule parser stands. It uses a short word list: "bump the speed" reads as read, as does text holding "read only".
- **Each command is checked when sent.** Session state, time, device, mode and safe range are tested before a value changes.
- **The record is chained by hash.** Each entry carries the previous hash. Cutting entries off the end, or recalculating the hashes, passes the check.
- **Counts come from the record.** They are printed above the review. The numbers inside a model's review can still be wrong.

![Commands run and blocked in a session, with the manager review](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ot-remote-access-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> P[parse.py: request to fields]
  A --> K[broker.py: rules, sessions, commands, record]
  A --> R[review.py: facts and review]
  P -->|optional| G[Model gateway]
  R -->|optional| G
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Uvicorn |
| Page | One HTML file with its own browser script |
| AI | An optional model gateway with a chat completions endpoint |
| Data | Devices, people and work orders written in code; state in memory |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. No database and no key.

```bash
cd projects/ot-remote-access-desk
./run.sh setup
./run.sh test
./run.sh eval
./run.sh serve
```

The server listens on http://127.0.0.1:8093 by default. Set `LLM_GATEWAY_URL` and tick the language model box to use a model.

## Technical details

- **Rules:** a device picked from the request, the person assigned to it, an open work order for it, and no remote writes to the safety system. Writes and vendor access wait for the shift operator. Write sessions get at most 30 minutes and read sessions 60, on a simulated clock that does not follow real time.
- **No sign-in:** the person asking and the person approving are fields in the request. Anyone who can call the app can name the operator.
- **The model call:** the app posts to `/v1/chat/completions` with no key and no model name. A reply in an unexpected shape can fail the request.
- **Privacy:** with the model on, the request text, the review facts and any forwarded visitor address go to the gateway.
- **Shared state:** visitors share one record. **Reset** clears it, and so does the next request once 40 are stored.
- **Limits:** there is no real industrial protocol or key management. A real broker would also keep the record where it cannot rewrite it.
