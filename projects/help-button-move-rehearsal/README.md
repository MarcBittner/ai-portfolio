# Help button move rehearsal

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://help-button-move-rehearsal-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A team runs the desk that answers help buttons for people at home, and is moving it to a new alarm system. One kind of alarm comes from silence: a button that stops reporting. This app plays a recorded day through both systems and says whether the next group may move, and whether going back works.

**Live demo: [help-button-move-rehearsal-demo.tanglement.dev](https://help-button-move-rehearsal-demo.tanglement.dev)**

All people, devices, alarms and figures are made up. This is no medical product and takes no real alarms.

![The answer, the silent button on a time line and the one setting](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/help-button-move-rehearsal/docs/screenshot.png)

## Try it

1. Press **Play the day through both**. The answer reads "No. One alarm would have been lost." Walter B.'s time line shows the old system ringing and the new one never ringing.
2. Under **What moves along with the buttons**, pick **The same, and every 24 hours start at the move**. The new system now rings 10 hours 20 minutes late.
3. Pick **The same, and the hour of each button's last report**. The answer turns to "Yes. Group 3 may move."
4. Read **The way back**. Then press **Open the worst moment** to have that turn played again.

## What it does

| Part | What it does |
|---|---|
| Answer | Yes or no for tonight, from the day just played |
| Story | The silent button on two rows, old system and new system |
| Setting | What the new system is told about each button. The choice stays in the address |
| Other alarms | How many rang in both, and calls made for nothing under each choice |
| The way back | Group 3 handed back at every quarter hour of the 30 hour day |
| Checker figures | Results on 30 days kept aside |
| **Show me round (4 steps)**, **Reset sample data** | A tour; back to the first visit |

## Why it is built this way

- **Silence is tested, not only messages.** Each system keeps its own waiting list in SQLite and its own clock, moved by the recorded day. Comparing replies to messages finds 6 of 18 planted losses on the kept days. Playing the day finds 18 of 18 and refuses 0 of 12 harmless days.
- **Alarms are paired by identity.** Account, kind and message number. A silent alarm uses account and due hour. Never time alone: a test shows it would hide a loss.
- **A repeated message is not a second press.** A resent message keeps its number. A new press gets a new one, and 0001 follows 9999.
- **Only one desk rings.** A shared table holds who is in charge and claims each alarm by a unique key. If the table cannot be reached, both desks ring.
- **The way back is tried.** The old system receives every signal all along. All 120 turns are played from a fresh start at image build, and saved with the input's check sum.

![The way back with the worst moment opened](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/help-button-move-rehearsal/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  D[Recorded day] --> F[Front door: parse, check, acknowledge]
  F --> O[(Old system, SQLite)]
  F --> N[(New system, SQLite)]
  O --> T[(Shared table: in charge, claims)]
  N --> T
  O --> C[Pairing and verdict]
  N --> C
  C --> P[FastAPI and one page]
```

## Stack

| Layer | Choice |
|---|---|
| Page | Plain HTML, CSS and JavaScript |
| API | Python 3.11, FastAPI, Uvicorn |
| Data | SQLite in memory, one store per system and one shared table |
| Messages | SIA DC-09 frames with Contact ID codes, check sum and length computed and checked |
| Tests | pytest, ruff |
| Container | Docker, `python:3.11-slim` |

## Who runs it this way

Replacing a system piece by piece beside the old one, behind a front door, is known as the [strangler fig pattern](https://martinfowler.com/bliki/StranglerFigApplication.html), also described [for cloud systems](https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/strangler-fig.html). British [guidance for digital social alarms](https://www.tsa-voice.org.uk/downloads/digital_social_alarm_protocol_guidance_-_v6.pdf) covers periodic test calls; it is guidance and no American rule. None of these pages opened during the build, so they are unchecked pointers. The message format follows SIA DC-09 from working knowledge and was not checked against the standard's text.

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/help-button-move-rehearsal
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
python -m uvicorn buttonmove.api:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** no sign-in, no visitor data stored. Each request plays the day in its own memory.
- **Limits:** one recorded day and one group. Closing an alarm is not modelled: a claimed alarm is never rung again.
- **Data:** `data.py` builds the day and the 60 cases from a fixed seed. 36 carry one planted loss or delay and 24 only harmless differences.
- **Assumptions:** one report a day, a little under 24 hours apart, and an alarm at exactly 24 hours.
- **Left out:** sign-in, real calls, a board of all six groups, and any AI. Whether an alarm was lost has one right answer, and code can prove it.
- **Main choice:** keep the old system fed during the move. Not taken: copy data back when going back.
- **Front door:** it can be a single point of failure. In use it would run twice; a device with no answer sends again.
- **Ten times the size:** turns take far longer, and the shared table needs a database server.
- **Legal duties:** none for made-up data. A real service holds health related data where it hosts it, and would need the security rules read and met. Nothing here claims that.
