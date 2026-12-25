# Field Station Access Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://field-station-access-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A technician must restart equipment at a remote station where the network drops for hours.
This demo issues short signed access that the station can check offline, and shows what can
still happen if the technician is removed while the link is down.

**Live demo: [field-station-access-desk.demo.tanglement.ai](https://field-station-access-desk.demo.tanglement.ai)**

The people, stations and tickets are invented. Nothing is applied to a real network.

![The access desk with its seven step buttons, station list and grants](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/field-station-access-desk/docs/main.webp)

## Try it

1. Press **1. Ask for access**. Maya asks for six hours to restart the uplink. Four rules pass, the time is capped at two hours, and it waits for a second person.
2. Press **2. Approve it**, then **3. Lose the link, use the grant**. Maya's own approval is refused, the operations lead approves, and the restart runs with the link down.
3. Press **4. Offboard the technician**, then **5. Wait five hours**. The page says until when the offline station can still accept the grant. Later it refuses because the grant expired.
4. Press **6. Link returns**, then **7. Investigate**. An alert says an action ran after offboarding. The collected evidence names it, with a summary.
5. Press **Try to edit the log**, then **Run the labelled cases** to see the checks.

## What it does

| Part | What it does |
|---|---|
| Walk through it | Seven buttons that play the story in order on the page |
| Field systems | Each station's link and last update |
| Grants | Who holds access where, until when, and whether it is live, expired or revoked |
| Ridge station's own log | The latest entries of the station's hash-chained log |
| Network rules from live grants | A sample deny-by-default rule list built from live grants |
| Try your own request | Sends a plain-words request as a chosen person |
| Checks | Labelled requests and station checks, run on demand |

## How the AI is kept honest

- **Code applies the access rules.** Four rules look at employment, station, role and work ticket, and a change also needs the operations lead. There is no login: the caller states who they are.
- **A station decides without the network.** It checks an Ed25519 signature with a key it holds, then its revocation list and the expiry. It knows the revocations that reached it before the link dropped.
- **Grants are short.** Change access lasts two hours at most and read access eight. An offline station that has not heard of a removal can still accept an unexpired grant.
- **A station out of touch for over four hours refuses changes.** Reads still run. A change grant issued before the link dropped expires first, so this rule matters for grants issued later.
- **A model summary is checked against the evidence.** A made-up identifier such as G-009 is rejected, and a reply marked as from the small backup model is dropped. Names and numbers spelled as words are not checked, and a reply the gateway marks offline skips the check.

![An alert after the link returns, with the collected evidence](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/field-station-access-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> R[Request rules]
  R -->|signed grant| S[Simulated stations]
  S -->|log on reconnect| E[Alerts and evidence]
  E -->|optional wording| M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Pydantic, Uvicorn |
| Signing | Ed25519 from the `cryptography` package |
| Page | One HTML file with its script inline |
| State | In memory |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/field-station-access-desk
pip install -e ".[dev]"
pytest -q
python -m fieldaccess.evaluate
uvicorn fieldaccess.api:app --port 8097
```

Set `LLM_GATEWAY_URL` to a service that answers `POST /v1/chat/completions` to get model summaries. The app sends no key and no model name.

## Technical details

- **Reading a request:** keyword rules. Words such as restart, push or update make it a change. "Reboot" is not among those words.
- **Log:** a SHA-256 hash chain checked before upload. An edit that leaves the old hashes is caught. Entries cut off the end are not, and the chain is not signed.
- **Offboarding:** the account and network steps shown are text. The revocations and the alert are computed.
- **Summary:** without the model checkbox, or without a gateway, it is a template. With a gateway, some wrongly shaped answers make the request fail.
- **Privacy:** when a gateway is set and the model box is ticked, the evidence goes to it with the first `X-Forwarded-For` value in a header.
- **Shared state:** one in-memory system serves the visitors of a running copy. Opening the page or pressing **Reset** starts it over for them.
- **Order:** the page enables the seven steps one at a time. The API does not enforce that order; it applies its own rules to each call.
