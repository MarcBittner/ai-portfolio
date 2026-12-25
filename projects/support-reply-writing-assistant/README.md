# Support reply writing assistant

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://support-reply-writing-assistant.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A support agent types a reply to a customer. The assistant suggests the next words and points
out spelling slips, harsh tone and risky promises. The agent accepts or dismisses each
suggestion, and can ask a language model for more.

**Live demo: [support-reply-writing-assistant.demo.tanglement.ai](https://support-reply-writing-assistant.demo.tanglement.ai)**

All customers and tickets are invented.

![A draft reply with suggestions to accept or dismiss](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/support-reply-writing-assistant/docs/main.webp)

## Try it

1. Press **Check reply** on the first ticket, "Charged twice". Suggestions appear for typos and promises. Under "What a model is allowed to see" the email address and card number are placeholders.
2. Choose "Third time asking" and press **Check reply**. The tone suggestions soften a reply that blames the customer.
3. Choose "Write from scratch (autocomplete)", type "Thanks for reach" and press Tab, waiting a second between presses.
4. Press **Run the bad answer**. Four of five edits in a hand-written model answer are blocked.
5. Read "Should this autocomplete change ship?". The change that guesses longer is blocked.

## What it does

| Part of the page | What it shows |
|---|---|
| Pick a ticket | Four invented tickets with a draft or an empty box |
| The agent's reply | Autocomplete, **Check reply** and **Ask the language model** |
| What a model is allowed to see | The reply with placeholders for personal data |
| Dashboard | Accepted suggestions, personal items removed in reply checks and response times |
| Browser extension | A download that adds autocomplete and **Check reply** to plain multi-line text boxes outside frames |

## How the AI is kept honest

- **Some personal data is hidden from the model.** Patterns swap many email addresses, card numbers and US phone or social security numbers for placeholders. Others get through, such as a card number followed by more digits.
- **Model edits are checked by code.** An edit must quote the reply exactly, and simple patterns block some new numbers, links and promises. Others pass, such as "we will refund you".
- **The agent decides.** A suggestion changes the text only after Accept or Tab. The assistant sends nothing to a customer.
- **Instant help does not use the model.** Fixed rules and a small word model trained on sample replies run in the server.
- **Autocomplete settings are scored.** A candidate passes if it saves at least as much typing as the baseline and is right 9 times in 10. Most sentences in the 6 test replies are also in the training replies, so the score flatters. It is a report; code names the model in use.

![A hand-written bad model answer with its blocked edits](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/support-reply-writing-assistant/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Dashboard page] --> A[FastAPI]
  X[Browser extension] --> A
  A --> C[Word model]
  A --> R[Fixed rules]
  A --> D[Redaction]
  D -.->|optional| M[Chat completions endpoint]
  M --> K[Edit checks]
  A --> S[Counts in memory]
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11 or later |
| Server | FastAPI, Uvicorn and Pydantic |
| Page | One static HTML file and a shared script |
| Extension | Browser extension, plain script |
| Data | Invented tickets and replies in code |
| Tests | pytest |

## Run it

Needs Python 3.11 or later.

```bash
cd projects/support-reply-writing-assistant
python3 -m venv .venv && . .venv/bin/activate
pip install -e '.[dev]'
PYTHONPATH=src pytest -q
PYTHONPATH=src python -m assist.evaluate
PYTHONPATH=src uvicorn assist.api:app --port 8080
```

Then open http://localhost:8080 in a browser. To use a model, set `LLM_GATEWAY_URL` to the base address, without /v1, of an OpenAI-style chat completions service that needs no key and no model name.

## Technical details

- **Extension:** download `/extension.zip`, unzip it, open `chrome://extensions`, turn on Developer mode, choose "Load unpacked" and pick the folder.
- **Extension privacy:** by default it sends what you type in a multi-line box to the public demo server, unredacted. Change `DEFAULT_API` in `src/assist/static/extension/content.js` to use your own.
- **Model privacy:** the model gets a fixed instruction, the redacted reply and, if the request has one, a forwarded visitor address.
- **API:** `POST /v1/complete`, `/v1/edits`, `/v1/model-edits`, `/v1/feedback` and `GET /v1/stats`.
- **State:** counts are in memory, shared by all visitors and reset on restart.
- **Limits:** no accounts or API keys, and the sample replies are too few to show accuracy on real tickets.
