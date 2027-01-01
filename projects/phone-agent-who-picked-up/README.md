# Did the voice agent know who picked up?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://phone-agent-who-picked-up.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A software agent phones medical offices to ask for records. This app shows who it thought answered, what it did,
and where it first went wrong.

**Live demo: [phone-agent-who-picked-up.demo.tanglement.ai](https://phone-agent-who-picked-up.demo.tanglement.ai)**

All clinics, people and calls are made up. Nobody is phoned.

![A screened call taken for a person, with the state diagram beside it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/phone-agent-who-picked-up/docs/screenshot.png)

## Try it

1. The page opens on a failed call, **36. Lantern Hill Practice: Call screener**. A call screener (a recording that asks who is calling) was taken for a person.
2. Tap stretch **1**. You see the words heard, what told the agent, and the lit state.
3. Drag the slider to **4** seconds and press **Run all 60 calls**. 12 calls are mended, none broken, each with its reason. People now wait longer in silence, and the page says how much.
4. Drag it to **0.5** and press the button again. 2 calls are broken. Then press **Reset sample data**.

## What it does

| Part | What it does |
|---|---|
| Timeline | Each stretch of the call, named, with the words or timing that told it |
| State diagram | Drawn from the state file, with the present state and next step |
| Slider | How long the agent listens before deciding who is there, 0.5 to 4 seconds |
| All 60 calls | Calls mended and broken against 1.5 seconds, mistakes by kind, and the silence people sat through |

A call is clean, got through after a wrong turn, or failed. It is mended or broken when that grade moves.

## Why it is built this way

- **The clinic answers back.** A fixed transcript cannot judge a changed agent. The menu waits for a key, a silent line makes a person hang up, and voicemail records after its beep. Same call, same setting, same result.
- **The two mistakes are counted apart.** Talking to a tape and hanging up on a person are different mistakes. There is no single accuracy figure.
- **The state file is the policy.** The program runs [`call_agent.scxml`](src/pickup/data/call_agent.scxml) and the page draws it. A step not written there cannot be taken. It supports nested states, final states, transitions by exact event name and `<send>` on entry.
- **Code decides what may be said.** A Claude model worded one sentence for each of four states, and the answers are recorded. A sentence with the patient's name or birth date is refused unless the agent is asking for records after a spoken yes. On a voicemail it is always refused.

![All 60 calls run again, with mended calls and mistakes by kind](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/phone-agent-who-picked-up/docs/detail.png)

## Who runs it this way

- [LiveKit answering machine detection](https://docs.livekit.io/telephony/features/answering-machine-detection/) sorts answers into screening, menu, voicemail, person and wait. It works on words only, not beeps or music.
- [A preprint](https://arxiv.org/abs/2604.09675) tells voicemail from a person by speech rhythm, and reports the two mistakes apart.
- [Twilio answering machine detection](https://www.twilio.com/docs/voice/answering-machine-detection) offers listening times as settings. Waiting longer can be surer but delays the reply.
- [SCXML](https://www.w3.org/TR/scxml/) is the W3C standard for state machines, drawing on CCXML, a call control language.

## Architecture

```mermaid
flowchart LR
  B[Page] --> A[FastAPI]
  A --> R[replay.py]
  R --> C[clinic.py: scripted clinic]
  R --> E[ears.py: who is there]
  R --> M[chart.py: SCXML file]
  R --> G[guard.py: sentence check]
  G -. optional .-> L[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Page | One HTML file, plain JavaScript |
| API | Python 3.11, FastAPI, Uvicorn |
| Policy | SCXML, read with the standard library |
| AI | Recorded answers of a Claude model; optional `LLM_GATEWAY_URL` |
| Tests | pytest, ruff |
| Container | Docker, `python:3.11-slim` |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/phone-agent-who-picked-up
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
ruff check src tests
pytest -q
python -m pickup
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** no typed text is taken or stored, and visitors do not affect each other.
- **Gateway:** it receives only four saved prompts, with placeholders. It words the viewed call; the 60-call run uses recorded sentences. The page says which you read.
- **Data:** 30 scripted calls to build with, 30 set aside, every trap in both. True names were written before any rule.
- **Rule change:** the pause that counts as waiting was shortened after the 30 set-aside calls had first been run, because the slider did nothing below 2 seconds.
- **Limits:** words arrive from the script, so no speech recognizer runs and no word is ever misheard. There is no audio.
- **Known gap:** if the agent asks during a pause and gets no yes, it does not ask again. Some people then hang up.
- **Tests:** at every setting, patient details only reach a person.
- **Assumptions:** 0.3 seconds a word, and each made-up person has a fixed patience.
- **Left out:** real calls, audio and a trained model.
- **Main choice:** written cue rules, so every decision can be read. Not taken: a trained classifier, because 30 calls are too few to learn from.
- **At ten times the size:** real labels, and a trained model measured against these rules.
- **People's data:** none is held. A real system would hold call audio and patient details, and would need to settle health privacy and recording consent first.
