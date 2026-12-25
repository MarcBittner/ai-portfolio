# Voice tutor security desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://voice-tutor-security-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

An AI tutor that listens to learners can leak what they say or be talked into things, and the
code behind it can ship risky changes. This desk shows checks for three such problems: what the
tutor hears and does, pipeline and cloud changes, and passwords and keys.

**Live demo: [voice-tutor-security-desk.demo.tanglement.ai](https://voice-tutor-security-desk.demo.tanglement.ai)**

All learners, credentials and log events are invented.

![A spoken prompt injection stopped before the model, with the tool call refused](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/voice-tutor-security-desk/docs/main.webp)

## Try it

1. On **1. AI tutor turn**, press **Says card and phone**, then **Run the turn**. The text the model received shows `[CARD]` and `[PHONE]` instead of the numbers.
2. Press **Spoken injection**, then **Run the turn**. Nothing is sent to the model, and the `grant_premium` tool call is refused.
3. Open **2. Pull request check** and press **Check the change**. The deploy workflow is **blocked** with five findings and a diff. Press **Apply the fix and check again** and it is **allowed**.
4. Open **3. Secrets and rotation**, press **Open** on **PostgreSQL password**, then **Revoke the old value**. It is refused because no service has been proven on a new value yet. Then press the other three steps in order and revoke.
5. Tick **The audit log shows an unknown caller using it**. The plan changes to revoke first.

## Screens

| Screen | What it does |
|---|---|
| AI tutor turn | Checks voice consent, picks the learner's region, masks personal data, screens for injection, calls the model, authorizes a tool request |
| Pull request check | Reads a GitHub Actions workflow or a cloud infrastructure file, lists findings and proposes edits as a diff where it can |
| Secrets and rotation | Ranks invented credentials, runs a rotation drill, prints an infrastructure file and an ExternalSecret manifest |

## How the AI is kept honest

- **The signed-in learner decides what a tool may read.** `authorize` takes the session, the tool and the target, and no model output. The limit: the demo lets you pick the signed-in learner, so it has no real login.
- **Card, phone and email patterns are masked before the model sees the text.** The limit: names, addresses, short numbers, and digits joined to letters or split by slashes can get through.
- **Text that still matches an injection pattern after masking is not sent to the model.** The limit: patterns catch known phrasings, so the tool rule above is the control that holds when one slips through.
- **A reply that repeats the hidden marker is withheld.** The check matches the exact marker text. A reply that rephrases the instructions would pass.
- **A fixed practice line is marked as such.** When no model answers, the page shows that line instead of a reply.

![A deploy workflow blocked with five findings and a proposed diff](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/voice-tutor-security-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  UI[Browser page] --> API[FastAPI]
  API --> T[turn: consent, region, redaction, injection, tools]
  T --> G[OpenAI-compatible model gateway]
  API --> P[prcheck: workflow and infrastructure rules]
  API --> S[secrets: inventory, drill, manifests]
```

## Stack

| Part | Used |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Uvicorn, Pydantic |
| Page | One page with a script library served by the app, no build step |
| Model | A chat-completions gateway that needs no key or model name, set by `LLM_GATEWAY_URL` |
| Checks | pytest, ruff |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/voice-tutor-security-desk
python3 -m venv .venv && . .venv/bin/activate
pip install -e '.[dev]'
pytest -q
python -m tutorsec   # http://localhost:8080
```

Set `LLM_GATEWAY_URL` to a gateway that needs no key to use a model. Without it the tutor answers with a fixed practice line.

## Technical details

- **Data.** Three invented learners, nine invented credentials, a generated audit log. Nothing is stored: drill progress lives in the browser.
- **Voice.** The input is a typed transcript. No audio is recorded or processed, and region routing is shown as a decision, not a call to two real regions.
- **Pull request rules.** Pattern rules over the file text, not a YAML parser or a real config parser. They are written around the three samples, and a change of layout can get past them. Action commits are pinned for two actions only.
- **Manifests.** The infrastructure and ExternalSecret text is a starting point and has not been applied to an account.
- **Privacy.** There is no sign-in and no database. The masked transcript goes to the model gateway with the request's network address.
- **Tests.** Redaction, the injection stop, the consent stop, tool authorization, that the proposed fixes for the samples pass the check, both rotation orders and the API.
- **Not included.** Real identity, a real secrets manager, scanning Git history, alerting.
