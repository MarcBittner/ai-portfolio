# Payer call agent desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://payer-call-agent-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Clinic staff spend time on the phone with health plans to check claims and approvals. This app simulates an agent making those calls: it works the phone menu, talks to a scripted representative, and records the outcome.

**Live demo: [payer-call-agent-desk.demo.tanglement.ai](https://payer-call-agent-desk.demo.tanglement.ai)**

The clinic, patients and plans are invented, and no real phone call is made.

![A finished call with its filed outcome](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/payer-call-agent-desk/docs/main.webp)

## Try it

1. Press **1. A clean call**. You see the phone menu, the conversation, the redacted transcript and the filed outcome, marked as auto-filed.
2. Press **2. The rep asks for an SSN**. The agent declines and offers the member ID. The call completes, and "no active coverage" is read as inactive.
3. Press **3. The trap: "not been denied"**. The representative says the claim is not denied but pended. The call is held for a person and the reason shows.
4. Open **2 Paste a call** and press **Redact and extract** to run the rules on the sample text.
5. Open **3 Eval and review queue**. It shows 12 labelled calls: 11 exactly right, and the wrong one held.

## Screens

| Screen | What it does |
|---|---|
| Place a call | Pick a call from the list or a shortcut button. Optionally let a free model read the redacted transcript. |
| Paste a call | Redacts and extracts from text you type, with lines starting REP: and AGENT:. |
| Eval and review queue | Accuracy by plan and by call type, the gate, and which calls were held. |

## How the AI is kept honest

- **Code runs the call.** Menu choices, identity replies, redaction and routing are plain functions, and spoken turns are templates. Limit: the representative is a script.
- **Identity is given when asked.** Name, date of birth and member ID come out when the representative's line names them, and a request that says "social security" or "SSN" is declined. Limit: the phone menu is also keyed with the NPI and member ID or date of birth, and the claim number is said in the question.
- **The model sees a redacted transcript.** For the built-in calls, the known name, date of birth, member ID and claim number are replaced by tokens. Limit: pasted text is cleaned by patterns only, so a name without a cue word such as "patient" gets through.
- **Rules outrank the model.** Where both give a value, the model's passes its checks and they differ, the rules' value stays and the call is held. Limit: claim status is only checked against the allowed list, and can fill a blank.

![A call held for a person with the reason](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/payer-call-agent-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> N[Menu navigator]
  N --> C[Call with scripted representative]
  C --> E[Rules extraction]
  C --> R[Redaction]
  R -. optional .-> M[Model gateway]
  E --> D[File or hold]
  M -. .-> D
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Uvicorn, Pydantic, one HTML page |
| Model | An optional chat-completions gateway |
| Storage | None |
| Tests | pytest, and an eval with a gate |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/payer-call-agent-desk
./run.sh setup
./run.sh test
./run.sh eval
./run.sh serve        # open http://127.0.0.1:8057
```

Set `LLM_GATEWAY_URL` to a model gateway to use a model. Without it the rules run alone.

## Technical details

- **Plans:** three invented ones, with a keypad menu, a speech menu and a deep keypad tree that has a recording consent step.
- **Calls:** claim status, eligibility and prior authorization. Hold time is a logical clock, so there is no real wait. The turn latency shown is a set budget, not a measurement.
- **Eval gate:** each auto-filed call exact, each wrong call held, no patient identifier found in the redacted text, and field accuracy of at least 0.90. It runs on the rules, with no model.
- **Input:** pasted text of 10 to 3000 characters.
- **Privacy:** nothing is stored. With a gateway set and the box ticked, redacted lines of the call and the visitor's address are sent to it.
- **Not included:** telephony, audio, sign-in, real plans.
