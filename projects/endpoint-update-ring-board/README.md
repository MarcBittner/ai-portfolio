# Endpoint update ring board

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://endpoint-update-ring-board-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A company has thousands of laptops and phones, and each update must reach most of them by a set day.
This board rolls updates out in rings, shows which one will miss its target, and counts the devices
a security rule would lock out.

**Live demo: [endpoint-update-ring-board-demo.tanglement.dev](https://endpoint-update-ring-board-demo.tanglement.dev)**

The fleet and all its data are invented; no real device is contacted.

![Release calendar with a blocked macOS update](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/endpoint-update-ring-board/docs/main.webp)

## Try it

1. Press **Reset sample data**. You see macOS marked Blocked and the other three releases On track.
2. Press **Promote to next ring**. The answer is Not promoted: 12.3% of online, updated Macs in the early ring have a fault.
3. Press **Push the compatible VPN client**, then **Advance one day**, then **Promote to next ring**. macOS now reads Will miss target, with a forecast of 93% against 95%.
4. Press **File exception** for the 140 held Macs. The forecast rises to 97% and macOS reads On track.
5. Open **Security controls**, set **Mode** to **Enforce** and press **Preview rule**. The rule is refused: it would lock out 161 devices, shown by region.

## Screens

| Screen | What it shows |
|---|---|
| Release calendar | Four releases, their rings, the gate checks, rollback and a change log |
| Security controls | Encryption and agent coverage, patch deadlines by severity, and the access rule preview |
| Leadership update | A short status text about the four releases |
| Ring policy | The policy file in a text box, with a button that checks your edited copy |

## How the AI is kept honest

- **Code writes the facts.** The status lines come from the fleet, and a model is only asked to reword them. The lines include the exception owner, which a visitor types.
- **A draft is checked before it shows.** It is rejected for new digits, or for a missing macOS, Windows, Ubuntu or iOS. It also rejects the exact strings "due to", "because" and "caused by" when the facts lack them. Two platforms with swapped figures pass, and so does "thanks to".
- **Promotion needs a passing gate.** The gate checks waiting time, installed share, fault share, open blockers, a clean day after a fix and whether the ring is stopped. Installed and fault shares count only devices that are online.
- **Rollback differs by platform.** On Windows and Linux, rolling back removes the update from the current ring. On macOS and phones it only stops the ring. Earlier rings keep the update.
- **The forecast uses the same gate.** Before the deadline, it runs a copy of the fleet forward a day at a time, and after each day opens a ring if its checks pass. It assumes no new fixes or rollbacks.

![The access rule preview refusing to enforce](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/endpoint-update-ring-board/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  P[Policy file] --> F[Fleet simulation]
  A --> F
  A --> S[Security checks]
  S --> F
  A --> U[Leadership update]
  U --> F
  U -->|facts to reword| M[Model server, optional]
  M -->|draft| C[Draft checks]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Uvicorn, Pydantic |
| Screen | One static HTML page |
| State | Held in memory |
| AI | An optional model server, set with `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/endpoint-update-ring-board
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn ringboard.api:app --port 8080
```

For model text, set `LLM_GATEWAY_URL` to the base address of a server that answers `/v1/chat/completions` without a key or a model name.

## Technical details

- **Privacy:** there is no sign-in. Visitors share one fleet, so others can see a typed exception. With a model set, the status lines and a caller address go to it.
- **Data:** 6,350 invented devices in three regions, built from a fixed random seed.
- **Exceptions:** one needs a reason, an owner, a compensating control and a length of 1 to 30 days. It raises the percentage by taking held devices out of the count. It does not patch them.
- **Access preview:** it counts who would be blocked and changes no device. The limit for enforcing is 2% of the fleet, compared after rounding to one decimal.
- **Policy check:** your edit is not applied. `rollback_tested` is a flag in the file, and no rollback is run to prove it. The check skips `clean_days_after_fix` and reads the first 10,000 characters.
- **Model failures:** an HTTP error, a refused connection, an unknown host or a full web page in reply leaves the built-in text. A bad address or a cut-off or malformed reply can cause a server error.
- **Tests:** 21 tests cover gates, the forecast, exceptions, rollback, the preview, the policy check and the draft checks.
- **Not included:** real device management connections, sign-in, storage.
