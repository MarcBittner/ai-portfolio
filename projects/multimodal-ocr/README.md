# Redaction that blacks out words on the page

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://multimodal-ocr.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Before a scanned form is shared, someone has to black out the private details. This app
finds email addresses, phone numbers, card numbers and US social security numbers in a
document, and draws black boxes over the words that hold them.

**Live demo: [multimodal-ocr.demo.tanglement.ai](https://multimodal-ocr.demo.tanglement.ai)**

All sample documents and the people in them are invented.

![The receipt sample with its private words blacked out](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/multimodal-ocr/docs/main.webp)

## Try it

1. Under **Try this**, press **Receipt**. The redacted page covers the email address, phone number and card number. The detections table lists each by type and length.
2. Press **Patient intake form**. The email address, social security number and phone number are covered. Whether the patient's name is covered depends on the model that answers. In one of our runs a small fallback model left it visible.
3. Press **Receipt, rules only**. The **LLM NER** box is cleared, and the same three details are still covered by patterns alone.
4. Choose a document under **sample document** and press **Detect & redact** to run it yourself.

## What it does

The app has one screen.

| Part | What it does |
|---|---|
| Try this | Three one-press examples |
| Pipeline | Holds the document, provider, model and name step controls |
| Document | Shows the words at their positions |
| Redacted | Shows the same page with black boxes |
| Detections | Lists each finding, with the extracted and redacted text side by side |
| Settings | Default sample, name step, theme, routing mode, model and provider status |

The samples are plain lines of text laid out as word boxes. They stand in for the output of a text reader on a scan.

## How the AI is kept honest

- **Patterns outrank the model.** Where a model answer overlaps a pattern match, the pattern match is kept and the model's is dropped. This protects the four pattern types, not names.
- **The model can only point at text that is there.** An answer is used only if it is labelled a person, organization or place, and its words appear exactly in the document. Only the first match of those letters is covered, even inside a longer word, so a later mention can stay visible.
- **Card numbers must pass a checksum.** A run of digits is treated as a card only if it passes the Luhn check. A card number with dots between its groups is not matched as a card.
- **It works with no model at all.** With no model provider set up and no Ollama, the four patterns still run. Names, organizations and places then pass through.

![The patient intake form after redaction](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/multimodal-ocr/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI service]
  A --> J[Join words into text]
  J --> P[Patterns and card checksum]
  J -->|optional| M[Model finds names]
  B -->|optional| O[Ollama on your machine]
  O --> B
  P --> X[Merge, patterns first]
  M --> X
  X --> R[Boxes and redacted text]
```

## Stack

| Layer | Choice |
|---|---|
| Service | Python 3.11+, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file |
| Detection | Regular expressions and a Luhn check |
| Names | Optional: OpenRouter, Anthropic, OpenAI, Ollama or a gateway address |
| Real scans | Optional: Tesseract through `pytesseract` and Pillow |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. No key is needed.

```bash
cd projects/multimodal-ocr
./run.sh setup
./run.sh test
./run.sh demo
./run.sh serve
```

Then open http://127.0.0.1:8008. The demo command redacts the receipt in the terminal.

## Technical details

- **Privacy:** when the name step is on, the whole document text, private details included, is sent to the models the service tries. A run with **LLM NER** cleared skips the step. The two sample buttons tick it again.
- **Model routing:** `OPENROUTER_API_KEY`, `ANTHROPIC_API_KEY`, `OPENAI_API_KEY` and `LLM_GATEWAY_URL` are read from the environment. With the routing mode in Settings on auto or local, the page looks for Ollama on ports 11434 and 11435 of your machine.
- **Your own data:** `POST /process` accepts your own words with their positions. `POST /ocr` reads an uploaded image when Tesseract and the `ocr` extra are installed. The page itself offers only the two samples.
- **Pattern limits:** phone numbers need separators, as in 415-555-0148. Social security numbers need hyphens.
- **Limits:** there is no sign-in.
- **Not included:** editing the image file itself. The app returns box positions and redacted text.
