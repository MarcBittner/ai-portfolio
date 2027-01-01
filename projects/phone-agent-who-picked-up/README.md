# Did the voice agent know who picked up?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://phone-agent-who-picked-up-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A software agent phones medical offices to ask for records. A menu, hold music, a voicemail or a person may
answer. This app shows who the agent thought it had, what it did, and where it first went wrong.

**Live demo: [phone-agent-who-picked-up-demo.tanglement.dev](https://phone-agent-who-picked-up-demo.tanglement.dev)**

All clinics, people and calls are made up. Nobody is phoned.

![A screened call taken for a person, with the state diagram beside it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/phone-agent-who-picked-up/docs/screenshot.png)

## Try it

1. The page opens on a failed call, **36. Lantern Hill Practice: Screened call**. A call screener (a recording that asks who is calling) was taken for a person.
2. Tap stretch **1** in the timeline. You see the words heard, what told the agent, and the lit state in the diagram.
3. Drag the slider to **4** seconds and press **Run all 60 calls again**. 12 calls are mended and none broken, each named with its reason.
4. Drag it to **0.5** and press the button again. 2 calls are broken. Then press **Reset sample data**.

## What it does

| Part | What it does |
|---|---|
| Timeline | The call stretch by stretch: phone menu, hold, voicemail or person, and the words or timing that told it |
| State diagram | Drawn from the state file, with the agent's state lit and its next step |
| Slider | How long the agent listens before it decides who is there, 0.5 to 4 seconds |
| All 60 calls | Calls mended and broken against 1.5 seconds, and mistakes counted by kind |

A call is clean, got through after a wrong turn, or failed. A call is mended or broken when that grade moves.

## Why it is built this way

- **The clinic answers back.** A fixed transcript cannot judge a changed agent, because the clinic would have replied differently. The menu waits for a key and repeats, a person says "Hello?" and hangs up, and the voicemail records only after its beep. The same call and setting always give the same result.
- **The two mistakes are counted apart.** A recording taken for a person means talking to a tape. A person taken for a machine risks being hung up on. There is no single accuracy figure.
- **The state file is the policy.** The program runs [`call_agent.scxml`](src/pickup/data/call_agent.scxml) and the page draws it. A step that is not written there cannot be taken. It supports nested states, `initial`, `final`, transitions by exact event name and `<send>` on entry.
- **Code decides what may be said.** A Claude model worded one sentence for each of four states, and the answers are recorded. A sentence with the patient's name or birth date is refused unless the agent is asking for records after a spoken yes. On a voicemail it is always refused.
- **Doubt is an answer.** With no clear cue the agent says "not sure" and listens on.

![All 60 calls run again, with mended calls and mistakes by kind](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/phone-agent-who-picked-up/docs/detail.png)

## Who runs it this way

- [LiveKit answering machine detection](https://docs.livekit.io/telephony/features/answering-machine-detection/) sorts answers into screening, menu, voicemail, person and wait. It works on words only, not beeps or music.
- [A preprint on voicemail detection](https://arxiv.org/abs/2604.09675) tells voicemail from a person by the rhythm of speech, and reports the two kinds of mistake apart.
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

- **Privacy:** the app takes no typed text and stores nothing. The setting travels in the request address, so visitors do not affect each other.
- **Gateway:** when set, it receives only the four saved prompts, with placeholders instead of names. It words the call you view; the 60-call run uses recorded sentences. The page says which you read.
- **Data:** 30 calls to build the rules and 30 set aside, all scripted, each half with every trap. All calls and true names were written before any rule.
- **Rule change:** how long a pause counts as waiting was shortened after the set-aside calls had first been run. Before that, the slider did nothing below 2 seconds.
- **Limits:** words arrive from the script, so no speech recognizer runs and no word is ever misheard. There is no audio.
- **Known gap:** if the agent asks during a pause and gets no yes, it does not ask again. Some people then hang up.
- **Tests:** the hard rules have tests, including that patient details only reach a person at every setting.
- **Assumptions:** 0.3 seconds a word, and each made-up person has a fixed patience.
- **Left out:** real calls, audio and a trained model.
- **Main choice:** written cue rules, so every decision can be read. Not taken: a trained classifier, because 30 calls are too few to learn from.
- **At ten times the size:** labels from real calls, a trained model measured against these rules, and runs spread across workers.
- **People's data:** none is held. A real system would hold call audio and patient details, and would need to settle health privacy and recording consent first.
