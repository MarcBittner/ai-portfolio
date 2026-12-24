# Satellite Requirements from Messy Documents

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://mission-requirements-extraction-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Customers who want a satellite send documents that disagree, hedge and leave things out.
This app pulls out six numbers, shows the line each came from, asks an engineer about the
doubtful ones and then picks a spacecraft body, called a bus.

**Live demo: [mission-requirements-extraction-desk.demo.tanglement.ai](https://mission-requirements-extraction-desk.demo.tanglement.ai)**

All missions, documents and buses are invented.

![Requirements with the quoted lines and the fields that need an engineer](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/mission-requirements-extraction-desk/docs/main.webp)

## Try it

1. The **Wildfire thermal imager** mission opens already read. Four fields are confirmed. Mass is a conflict (18 kg against 21.5 kg) and power is unclear ("about 45 W"). No bus is sized yet.
2. For mass, press "use 21.5 kg", then **Settle**. For power, press "use 45 W", then **Settle**. The sizing appears: the small bus does not fit and the medium bus does.
3. Press **Approve this baseline**. The approval appears in the review log.
4. Pick **Early agency inquiry**. All six fields need an engineer, and the page lists the questions to send back.
5. Press **Peak power passed off as orbit average**, then **A quote that is in no document**. Both are rejected. Back on the first mission, **Ask the model too** shows what a model proposes and which quotes pass.

## What it does

| Part of the page | What it does |
|---|---|
| Pick a mission | Three missions with their documents |
| The documents | Editable text, **Extract requirements** and **Ask the model too** |
| Try to fool the checker | Four prepared wrong answers |
| Requirements and review | Fields with status and quotes, and a box to settle an empty one |
| Spacecraft bus sizing | Six checks against three buses, once the fields are settled |
| Review log | Settling and approval entries |
| Eval | Hand labels scored against the rules |

## How the AI is kept honest

- **A model only proposes.** Its values are listed beside the fields and do not fill them in. Limit: an engineer can still type a wrong value from them.
- **A proposed value needs a quote.** The quote must be in the named document, and it is checked against patterns for that field. Limit: the model picks where the quote starts. "power during calibration: 90 W." passes, because the word "Peak" is cut off. The first number of a range also passes, whatever its unit.
- **Doubt goes to a person.** Conflicting, hedged, ranged and unstated numbers stay empty until an engineer enters a value and a reason of three characters or more. Limit: the rules know a fixed list of hedge words and patterns, and one firm statement with no differing value counts as confirmed.
- **Sizing waits for all six fields.** It is plain arithmetic, with a 20% margin on mass and power. Limit: it knows three invented buses.

![Three buses checked against the settled requirements](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/mission-requirements-extraction-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> E[Rules extractor]
  E --> R[Run held in memory]
  R -->|all six settled| S[Bus sizing]
  A -->|on request| G[Model gateway, optional]
  G --> V[Quote verifier] --> B
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, uvicorn, one static HTML page |
| Data | Missions and buses written in `data.py` |
| AI | An optional chat completions endpoint that proposes values |
| Tests | pytest and an offline eval |

## Run it

Needs Python 3.11 or newer. No model is required.

```bash
cd projects/mission-requirements-extraction-desk
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
PYTHONPATH=src python -m mreq.evaluate
PYTHONPATH=src uvicorn mreq.api:app --port 8080
```

Set `LLM_GATEWAY_URL` to give the model button a model.

## Technical details

- **Extraction:** a pattern per field for number and unit, applied line by line and sentence by sentence. A field is confirmed, conflict, unclear or missing; an engineer's answer marks it reviewed.
- **Sizing checks:** mass, power, pointing, downlink, altitude and design life. The smallest bus that passes is chosen.
- **Eval:** 18 hand-labelled fields, four wrong proposals and one sizing case. It uses no model, so it measures the rules and the verifier.
- **Model call:** the app sends the documents and the names of the fields they leave open, or all six names if none is open. It sends no key or model name. If the gateway is unset or unreachable, or replies in plain prose, the page says so and the rules result stands. Some other replies make the request fail with an error.
- **Privacy:** the document text, including your edits, and your forwarded address go to the gateway when you press the model button.
- **Data:** runs and the review log are in memory, shared by visitors and lost on restart. Extracting again, which the model button also does, starts a new run and drops your answers.
- **Not included:** reading files, sign-in, real engineering analysis.
