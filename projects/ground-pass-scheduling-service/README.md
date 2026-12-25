# Ground pass scheduling service

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://ground-pass-scheduling-service.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

Several satellite teams share a few ground antennas, and each needs time on them to bring its
data down. This app takes a request in plain words, plans the antenna passes, books them after
you approve, and marks the data delivered only when it has arrived whole.

**Live demo: [ground-pass-scheduling-service.demo.tanglement.ai](https://ground-pass-scheduling-service.demo.tanglement.ai)**

All satellites, missions and passes are invented. The radio link is simulated.

![The planner with a proposed plan of antenna passes](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ground-pass-scheduling-service/docs/main.webp)

## Try it

1. Press **Plan contacts** on the sample request. You see the passes that carry the data, and a list of ruled-out passes with the reason for each.
2. Press **Approve and book**, then **Run the downlink**. Some segments are lost on the way, they are sent again, and you read "Delivered, checksum verified".
3. Press **Second mission, shared antenna**. One pass is left out because that antenna is already booked for that time. It does not say by whom.
4. Press **Try another mission's satellite**. The request is rejected: there is no such satellite in this mission.
5. Press **Too much data**. You see how many gigabytes are short, and **Approve and book** stays greyed out.

## What it does

The app's main screen is one page.

| Part | What it does |
|---|---|
| Ask for a downlink | Pick a mission and write the request, with an option to use a language model |
| Proposed plan | The passes chosen, the passes ruled out with the reason, approval and the downlink |
| Audit trail for this mission | The mission's latest events |
| Checks on labelled requests | Results of fixed test requests run through the rules |
| Integrate with it | A sample `curl` command and a link to the API reference |

## How the AI is kept honest

- **The model's reading never changes the plan.** Built-in rules read your sentence, and the plan uses what they read. The optional model reads it too, and the page notes differences it finds. The limit: an oddly shaped reply from the model gateway can make the request fail with an error.
- **Another mission's satellite is answered like a made-up one.** A made-up name shaped like ZZZ-9 gets the same words. Plans, bookings and the audit trail are filtered by mission. The limit: the demo mission keys are public, so this shows the separation and protects nothing.
- **Booking takes a separate approve call.** A plan that went stale while waiting is refused. The limit: no person is identified, so a script with the demo key can approve its own plan.
- **Incomplete data is held.** A downlink is marked delivered only when the segments are all there and the SHA-256 checksum matches. The limit: a tiny request, such as 1 MB, can end up held because rounding eats the spare capacity.

![The result of a downlink, pass by pass](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ground-pass-scheduling-service/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> R[Rules reader in parse.py]
  A -.optional compare.-> G[Model gateway]
  R --> S[Planner in scheduler.py]
  A --> T[Simulated downlink in transport.py]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Page | One HTML file with an inline script |
| Tests | pytest, plus labelled requests at `/api/eval` |

## Run it

Needs Python 3.11 or newer. Run these from this folder, inside a virtual environment.

```bash
pip install -e '.[dev]'
pytest -q
uvicorn passsvc.api:app --reload    # http://127.0.0.1:8000
```

To compare a model's reading, set `LLM_GATEWAY_URL` before starting. The gateway must accept an OpenAI-style chat request with no key and no model name. Without it the page says the rules read the request.

## Technical details

- **Reading a request:** name the satellite as three letters, a dash and a digit, the amount in GB or MB and the deadline as "by 07:00" or "before 07:00". A comma inside a number is misread: "1,200 GB" is read as 200.
- **Planner:** it drops passes on the wrong band, ending after the deadline or overlapping a booking on the same antenna. Words such as "urgent", "asap" or "priority" pick the passes that end first, even in "not urgent". Otherwise the largest passes are taken.
- **Delivery:** 200 numbered segments, a fixed loss pattern, retransmission and a checksum over the whole file.
- **Privacy:** no login. State is held in memory, keyed by the start of a visitor id, is lost on restart, and the server keeps 200 visitors. When the model is used, your sentence goes to the gateway.
- **Checks:** `/api/eval` runs labelled requests of six kinds (complete, urgent, cannot fit, missing detail, other tenant, injection) through the rules. It does not measure the model.
- **Not included:** real antennas, real orbit prediction, real authentication and a database that survives a restart.
