# Inbound mail verdicts, scored by replay

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://inbound-mail-verdict-replay.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A request to pay a different bank account can be routine or fraud, depending on who sends it
and how. This app gives each incoming message one verdict with reasons, then replays labelled
mail to show how often the verdicts are right.

**Live demo: [inbound-mail-verdict-replay.demo.tanglement.ai](https://inbound-mail-verdict-replay.demo.tanglement.ai)**

All organisations, people, addresses and messages are invented.

![A quarantined payment request with the points behind the verdict](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/inbound-mail-verdict-replay/docs/main.webp)

## Try it

1. The page opens on **Same words, unknown history**. It is quarantined: an unknown address uses a known supplier's name, asks to change where money goes and pushes for speed.
2. Pick **Same words, 14 months of history**. The message body is identical, and it is delivered.
3. Pick **A payment change with no stock phrases** and press **Read with model**. The patterns miss the request. With no feedback given yet, a finding that code accepts holds the message. Then press **Simulate a model that makes things up**: its answer is not used.
4. Open **Replay: how often is it right?** and read precision, recall and mistakes by kind of message.
5. Press **Test candidate A: swapped-letter domains**, which passes, and **Test candidate B: weigh urgency heavily**, which is blocked at the starting threshold.

## Screens

| Screen | What it does |
|---|---|
| Inbox verdicts | Six messages, each with its score, the points behind it, an optional model reading and your feedback |
| Replay: how often is it right? | Precision and recall over 334 messages, a hold threshold you can move, and the release gate |

## How the AI is kept honest

- **The model can raise a score and does not lower it.** Its finding only adds points, and needs a quote that code finds in the body. The limit: cut-off words or a row of dots can pass, and code does not judge whether the words make the request.
- **A new customer is flagged as low confidence.** An organisation with little history gets less weight on a first contact, and the verdict says so. The limit: it is set per organisation, not per sender.
- **The gate compares each kind of message.** A candidate is blocked if it catches a kind of attack less often or holds more good mail of a kind. The limit: it judges at the threshold you set, on invented mail.

![Replay results by kind of message, with the misses shown](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/inbound-mail-verdict-replay/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> E[Scoring in engine.py]
  A --> R[Model reader in reader.py]
  R -.optional.-> M[Model gateway]
  R --> E
  A --> P[Replay and gate in replay.py]
  P --> E
  E --> D[(Invented mail in data.py)]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Page | One HTML file with an inline script |
| Data | No database |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. Run these from this folder, inside a virtual environment.

```bash
pip install -e '.[dev]'
pytest -q
uvicorn mailverdict.api:app    # http://127.0.0.1:8000
```

To use a model, set `LLM_GATEWAY_URL` to a server that accepts an OpenAI-style chat request with no key and no model name. Without it the verdict comes from code alone.

## Technical details

- **Score:** signals carry points in three groups (history, delivery, content), combined into a score from 0 to 100. The actions are deliver, deliver with warning (from 35), hold for review (from 60) and quarantine (from 85).
- **Results on the invented set at the default threshold:** precision 91% and recall 79%. Taken-over real accounts are the weakest kind. Judging content alone gives recall of 27%.
- **Data:** 334 labelled messages of nine kinds, from a fixed seed. The mail and the weights were written together, so these numbers show the measurement, not real-world accuracy.
- **Feedback:** "This was safe" and "This was an attack" are kept with your page session and do not change the replay. A later safe mark for the same address replaces the earlier one. A safe mark does not by itself make an unknown address trusted.
- **Privacy:** there is no login. Sessions are held in memory, and 200 are kept. A model call includes the message body.
- **Tests:** `tests/test_app.py` covers the same-words pair, the gate, the quote check, feedback isolation and the endpoints.
- **Not included:** a real mailbox, sender authentication checks and trained weights. Content patterns are English only.
