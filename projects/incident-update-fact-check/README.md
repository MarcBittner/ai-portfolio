# Incident update fact check

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://incident-update-fact-check-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

An incident commander owes customers an update on a clock, often for several incidents at once. In a hurry it is easy
to say "resolved" too early, give a cause that is only a guess, or leave a statement up after it stops being true. This
demo checks an update against the incident record before it goes out, and asks for a correction when the facts move.

**Live demo: [incident-update-fact-check-demo.tanglement.dev](https://incident-update-fact-check-demo.tanglement.dev)**

The incidents, their numbers and the status page are invented.

![The SEV1 draft with five problems listed next to the incident record](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/incident-update-fact-check/docs/screenshot.png)

## Try it

1. Press **Check draft**. The waiting SEV1 update gets 5 problems: it says resolved, gives a suspected cause, has a wrong number, plays the damage down, and promises no next update.
2. Press **Rewrite from confirmed facts**. The **Update** box now holds a draft built from the record. The line under it says whether a language model or fixed rules wrote it.
3. Press **Publish to status page**. The status page does not answer, and the screen says it is not known whether the update posted.
4. Press **Retry publish**. The app looks for the post first, finds it, and records it once.
5. Press **Add new monitoring reading**. Errors climb to 22%, the update you just sent is marked wrong, and a correction waits in the **Update** box.

## What it does

| Part | What it does |
|---|---|
| Open incidents | Three at once. A needed correction comes first, then an unconfirmed send, then the next update due |
| Check draft | Lists each problem with the sentence it is about |
| Incident record | What is known, who said it and when, and whether it is confirmed |
| Legal sign-off | On the SEV2, customers get an update only after Legal signs that exact text |
| Correction needed | Shows which sent sentence is now wrong, and why |

On the SEV3, **Check draft** finds a sentence that belongs to a different incident.

## Why it is built this way

- **The check runs again when you send.** The server repeats it, so an edited draft gets the same check as a new one. It matches patterns, so a false sentence in words it does not know can pass. A person still has to read the text.
- **A lost reply is not a failed send.** Retry looks for the post first. If it did not arrive, the text is checked against the current facts before it is sent again. This is for the status page. Customer email and leadership notes are only recorded here.
- **Sent updates are read again when a fact changes.** Only the newest update to each audience is checked. The next one there has to say that it is a correction.
- **A language model may write, but code decides.** A model draft that fails the check is dropped, and the rule-based draft is shown with the reason. The check has the same limits here as for a person's text.

![After the new reading: the sent update is marked wrong and a correction is ready](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/incident-update-fact-check/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> R[Fact check rules]
  A --> I[(Incident record in memory)]
  A -->|optional draft| M[Language model gateway]
  M --> R
  A -->|send, then look before retry| S[Stand-in status page]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI |
| Page | HTML, CSS and JavaScript, with no build step |
| Data | In memory, one copy for each browser tab |
| Tests | pytest |

## Run it

Needs Docker. Then open http://localhost:8080 in a browser.

```bash
cd projects/incident-update-fact-check
docker build -t incident-update-fact-check .
docker run -p 8080:8080 incident-update-fact-check
```

The tests need Python 3.11 or newer.

```bash
pip install -e ".[dev]"
python -m ruff check src tests
python -m pytest -q
```

## Technical details

- **Code:** `rules.py` holds the check and the rule-based draft, `store.py` the sending and recovery, `ai.py` the model call, `seed.py` the invented incidents.
- **Model:** set `LLM_GATEWAY_URL` to a gateway that answers `/v1/chat/completions` in the OpenAI format. The request sends no key and no model name, so the gateway has to choose the model. Without the variable, or when the call fails, the rule-based draft is used.
- **Visitors:** each browser tab works on its own copy, so two visitors do not disturb each other. The app keeps the 300 most recently used copies. A restart, or **Reset sample data**, goes back to the start.
- **Clock:** the demo clock stands still until a send is lost or a reading arrives.
- **Tests:** they cover the rules, honest sentences that must pass, both kinds of lost send, corrections, Legal sign-off, separate visitors and the model fallback.
- **Not included:** sign-in, a real status page or email connection, paging people, changing the phase or the cause, and incident reviews.
