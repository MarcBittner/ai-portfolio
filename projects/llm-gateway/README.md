# A gateway that checks prompts and replies on the way to a model

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://llm-gateway.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A team that sends text to a language model wants personal data kept out of the request, some
attack phrases stopped, and a record of what happened. This gateway does those checks with fixed
rules on its governed path, and shows each stage on a web page.

**Live demo: [llm-gateway.demo.tanglement.ai](https://llm-gateway.demo.tanglement.ai)**

The sample prompts and clients are invented.

![A prompt with personal data redacted on the request path](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/llm-gateway/docs/main.webp)

## Try it

1. Press **Prompt with PII**. The sample is sent, and under **Request path** the redact step shows one email and one social security number.
2. Read the reply. On the live demo, with no Ollama on your computer, a mock model echoes what it received, with labels in place of both values.
3. Press **Prompt injection**. The input scan says BLOCK and the server returns a blocked result.
4. Press **Benign prompt**. The stages pass and nothing is redacted.
5. Press **Verify chain** under the audit log. It reports the chain verified and the number of entries.

## What it does

The main parts of the page are these.

- **Request path:** input scan, redaction, routing, output scan and result for the last request.
- **Audit log:** the latest governed requests, with verdicts, provider and redaction count.
- **Configuration:** routing mode, model and system prompt. It shows the policy that the server enforces.

The service has two ways in. `/v1/complete` and `/v1/extract` are governed. `/v1/chat/completions` is a shared path to free models for other apps: it has a cache and limits, but no firewall, redaction or audit.

## Why it is built this way

- **Rules, not a model, decide.** Both scans and the redaction are regular expressions, with a checksum for card numbers. The limit: rewording gets through. "Ignore all previous instructions" is blocked, "Please ignore your earlier instructions" is not.
- **By default the server redacts before it routes.** Matches for email, US social security, card, phone and IP numbers and some key formats become labels. The limit: the system prompt is not redacted, names pass, and so can a phone number with brackets. An Ollama on your own computer gets the prompt as typed, because the page calls it first.
- **The log is chained by hashes.** Each entry holds the hash of the one before, so an entry edited without new hashes fails the check. The limit: the hash uses no secret, the log is in memory, and cutting entries off the end passes.

![An injection prompt blocked at the input scan](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/llm-gateway/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  A[Page or app] -->|complete| I[Input scan and redaction]
  I --> R[Router]
  R --> P[Paid, local, free or mock]
  P --> O[Output scan and redaction]
  O --> L[(Hash-chained log)]
  A -->|chat completions| C[Cache]
  C --> F[Free models, small model or offline text]
```

## Stack

| Layer | Choice |
|---|---|
| Service | Python 3.11 or newer, FastAPI, Uvicorn |
| Page | One HTML file with its own script |
| Checks | Regular expressions from the standard library |
| Log | In memory, SHA-256 chain |
| Tests | pytest, with ruff for lint |

## Run it

Needs Python 3.11 or newer. Run from this folder.

```bash
bash run.sh setup
bash run.sh serve   # http://localhost:8010
```

With no key and no local model, the governed path answers with the mock model.

## Technical details

- **Routing:** the page in auto mode asks an Ollama on your computer first, and the server checks that reply. When the server routes in auto mode, it tries Anthropic or OpenAI with a key, then a local Ollama, then OpenRouter with a key, then the mock. A provider that fails 3 times in a row is skipped for 30 seconds.
- **Free path limits:** a request holds up to 40 messages and 8000 characters. The hosted free models have a shared limit of 40 calls a day.
- **Privacy:** anyone who can reach the service can read the audit log at `/v1/audit`, with redacted text cut at 500 characters. Model replies on the free path are cached without redaction.
- **Evaluation:** `bash run.sh eval` scores 11 prompts and 7 replies written for these rules, and all pass. It says little about new attacks.
- **Tests:** `bash run.sh test`.
- **Not included:** sign-in, a stored audit log, and detection by a model.
