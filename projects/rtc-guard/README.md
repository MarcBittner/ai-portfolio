# rtc-guard: access tokens for live audio and video

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://rtc-guard.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Whoever runs a voice or video room has to decide who may join, listen, speak or send messages.
This app issues signed, short-lived passes with those rights, checks them, attacks them, and
reviews a proposed pass for rights it should not have.

**Live demo: [rtc-guard.demo.tanglement.ai](https://rtc-guard.demo.tanglement.ai)**

The names and rooms in it are invented sample data.

![Minting and checking a token, with the grant auditor below](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/rtc-guard/docs/main.webp)

## Try it

1. Press **Mint token →**. The signed token appears, with a tick or cross for each right.
2. Press **↤ use minted token**, then **Verify →**. The result reads VALID.
3. Press **Wrong room**. The same kind of token is checked against another room and is rejected for a room mismatch.
4. Press **Audit grant →**. The sample pass has no room, a lifetime of one day and publishing rights for a viewer. The auditor lists what it finds. With a model answering, the list can differ from run to run.
5. Scroll to the attack table and the threat list.

## What it does

| Part | What it does |
|---|---|
| Mint | Signs a token from one of four templates: viewer, publisher, agent or data_only |
| Verify | Checks the signature, the time window, the join right and, if given, the room |
| Grant auditor | Explains a proposed grant and lists rights or lifetimes that look too wide |
| Attack table | Runs eight attacks against the token code and shows why each was stopped |
| Threat list | Eight written threats for a live audio and video pipeline, with mitigations |

## How the AI is kept honest

- **Tokens are checked by code, not by a model.** Signing and verifying use an HMAC signature and fixed rules. The room is compared only when the caller names an expected room.
- **Rules review the grant when no model answers.** For a role that has a template, the rules compare the rights with it. They also flag a missing room or a long lifetime. When the server gets an answer from a model, the model's findings replace the rules' findings. The model can miss a problem. A reply that cannot be read as JSON shows as no findings, a finding without a known severity is dropped, and some oddly shaped replies end in an error.
- **The browser's own model does not write the findings.** When the page gets an explanation from a model on your machine and sends it along, the findings come from the rules, and the server's models are not asked. A local model that the server calls itself is treated like other models.
- **Attacks run as real code.** Whether each was stopped is worked out by running it. The attacks call the token functions directly, not the web address. The reuse attack is stopped because the test gives the verifier a memory of used tokens. The web check has no such memory, so a token can be verified again until it expires.

![The attack table, with the reason each attack was stopped](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/rtc-guard/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  B -->|optional| L[Model on your machine]
  A --> T[Token mint and verify]
  A --> X[Attack suite]
  X --> T
  A --> G[Grant auditor]
  G --> M[Model, if set up]
  G --> R[Rule checks]
  A --> H[Threat list]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Uvicorn, Pydantic |
| Tokens | JWT with an HS256 signature, written with the Python standard library |
| Page | One static HTML file |
| Models | Optional hosted or local models over HTTP; rules when none answers |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
./run.sh setup
./run.sh demo
./run.sh test
./run.sh serve
```

Then open http://127.0.0.1:8013. Set `RTC_GUARD_SIGNING_KEY` to your own secret before real use.

## Technical details

- **Signing key:** without `RTC_GUARD_SIGNING_KEY` the app signs with a demo key that is written in the source. Anyone who reads it can forge a token.
- **Lifetimes:** a new token lasts 300 seconds unless you choose otherwise, and the web mint accepts 1 to 86400 seconds. The rules flag more than 3600 seconds as medium and 86400 or more as high.
- **The web check:** it does not ask who is calling, and it does not remember used tokens.
- **Labelled set:** ten example grants with expected findings score the auditor at `/evals`. The rules were written by the same hand as the labels, so their score is not evidence of accuracy.
- **Voice agent sample:** `samples/voice_agent.py` shows how an agent would ask for its token. A full voice session needs a media server and model services, and is not run here.
- **Not included:** a media server, encryption of audio and video, sign-in and rate limits.
