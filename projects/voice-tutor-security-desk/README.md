# Voice tutor security desk

[![live demo](https://img.shields.io/badge/demo-live-brightgreen)](https://voice-tutor-security-desk-demo.tanglement.dev)
[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
![license](https://img.shields.io/badge/license-proprietary-lightgrey)
![Python](https://img.shields.io/badge/Python-3.11-3776ab)
![FastAPI](https://img.shields.io/badge/FastAPI-009688)
![Vue](https://img.shields.io/badge/Vue-3-42b883)
![model](https://img.shields.io/badge/model-OpenAI--compatible%20gateway-555)

An app where people practise spoken English with an AI tutor hires its first security engineer. This desk shows the first three jobs: guard what the tutor hears and does, catch risky pipeline and cloud changes, and move passwords and keys out of code.

**Live: https://voice-tutor-security-desk-demo.tanglement.dev**

All learners, credentials and log events are invented.

![A spoken prompt injection stopped before the model, with the tool call refused](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/voice-tutor-security-desk/docs/turn.png)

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
| Pull request check | Reads a GitHub Actions workflow or a Terraform file, lists findings and proposes the edit as a diff |
| Secrets and rotation | Ranks invented credentials, runs a rotation drill, prints Terraform and an ExternalSecret manifest |

## How the AI is kept honest

- **The signed-in learner decides what a tool may read.** `authorize` takes the session, the tool and the target, and no model output. The limit: the demo lets you pick the signed-in learner, so it has no real login.
- **Card, phone and email patterns are masked before the model sees the text.** Card numbers must also pass the Luhn checksum. The limit: names, addresses and short numbers are not detected.
- **Text that matches an injection pattern is not sent to the model.** The limit: patterns catch known phrasings, so the tool rule above is the control that holds when one slips through.
- **A reply that repeats the hidden marker is withheld.** The limit: a reply that rephrases the instructions would pass.
- **The label shows which model answered.** A small fallback model or a fixed practice line is named as such.

![A deploy workflow blocked with five findings and a proposed diff](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/voice-tutor-security-desk/docs/pull-request.png)

## Architecture

```mermaid
flowchart LR
  UI[Vue 3 page] --> API[FastAPI]
  API --> T[turn: consent, region, redaction, injection, tools]
  T --> G[OpenAI-compatible model gateway]
  API --> P[prcheck: workflow and Terraform rules]
  API --> S[secrets: inventory, drill, manifests]
```

## Stack

| Part | Used |
|---|---|
| Server | Python 3.11, FastAPI, Uvicorn, Pydantic |
| Page | Vue 3, served from the app, no build step |
| Model | An OpenAI-compatible endpoint, set by `LLM_GATEWAY_URL` |
| Checks | pytest, ruff |

## Run it

Needs Python 3.11 or newer.

```bash
pip install -e '.[dev]'
pytest -q
python -m tutorsec   # http://localhost:8080
```

Set `LLM_GATEWAY_URL` to use a model. Without it the tutor answers with a fixed practice line.

## Technical details

- **Data.** Three invented learners, nine invented credentials, a generated audit log. Nothing is stored: drill progress lives in the browser.
- **Voice.** The input is a typed transcript. No audio is recorded or processed, and region routing is shown as a decision, not a call to two real regions.
- **Pull request rules.** Pattern rules over the file text, not a YAML or HCL parser. They cover the three samples and close variants. Action commits are pinned for two actions only.
- **Manifests.** The Terraform and ExternalSecret text is a starting point and has not been applied to an account.
- **Tests.** Redaction, the injection stop, the consent stop, tool authorization, that each proposed fix passes its own check, both rotation orders and the API.
- **Not included.** Real identity, a real secrets manager, scanning Git history, alerting.
