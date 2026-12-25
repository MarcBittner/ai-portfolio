# PII redactor

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://pii-redactor.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Before text is shared, the personal details in it should come out. This app finds emails,
card numbers, phone numbers and the like with fixed rules and can ask a model for names
and places. It misses things, so check the result yourself.

**Live demo: [pii-redactor.demo.tanglement.ai](https://pii-redactor.demo.tanglement.ai)**

The sample text is invented.

![Sample text with each found item highlighted and the redacted copy](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/pii-redactor/docs/main.webp)

## Try it

1. Press **Tokens**. The sample text loads, and found items become numbered tokens. With the model on, the highlights and the output can differ.
2. Press **Partial mask** to keep a few characters of longer values.
3. Press **Hash** to replace each value with a short digest.
4. Type your own invented text under Input and press **Detect & redact**. Read the Detected panel against your text.
5. Type the same name twice and run it again. A repeated name may stay in the output.

## What it does

| Part | What it does |
|---|---|
| Input | Takes pasted text or the bundled sample |
| Detected | Counts of the items found, by type |
| Redacted output | Rewrites the text in one of five styles |
| Settings | Turns the model pass on or off and picks its route |

## How the AI is kept honest

- **Structured details are found without a model.** Patterns match them, and card numbers, IBANs and IP addresses are also validated. The limit: other forms pass, such as a social security number without dashes.
- **A pattern match wins over a model match.** Where the two overlap, the model's item is dropped. The limit: the model is only asked for people, organisations and places.
- **A model's item must appear in the text.** Each one is located by its exact wording. The limit: each wording the model returns is located once, so a repeated name can stay in the output.
- **The rewriting itself uses no model.** The five styles are plain code. The limit: what a model finds can differ from run to run.

![A repeated name, replaced once and left once](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/pii-redactor/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  T[Text] --> R[Patterns and validation]
  T --> M[Model names, optional]
  R --> G[Merge, patterns win]
  M --> G
  G --> S[Redaction style] --> O[Output]
```

## Stack

| Part | Used |
|---|---|
| Language | Python 3.11 or later |
| Server | FastAPI, Pydantic and Uvicorn |
| Page | One static HTML file |
| Model | Optional: a gateway, Ollama, Anthropic, OpenAI or OpenRouter |

## Run it

Needs Python 3.11 or later with the venv module, and bash.

```bash
./run.sh setup
./run.sh demo
./run.sh test
./run.sh serve
```

The server listens on http://127.0.0.1:8001.

## Technical details

- **Styles.** token, label, mask, partial and hash.
- **Hash style.** The digest is unsalted, so a short value such as a social security number can be guessed from it.
- **Privacy.** The model pass is on by default and sends your text to each model it tries. Turn the pass off in Settings to use patterns alone.
- **API.** `POST /detect` and `POST /redact` take up to 100000 characters.
- **Missed forms.** Phone patterns expect the North American shape, and street patterns expect an English street ending.

### Benchmark

The table scores the patterns alone, without a model, on the synthetic set in `bench/dataset.jsonl`. A match counts only when type and position are exact. The script `bench/bench.py` prints it.

<!-- bench:start -->
| Entity type | TP | FP | FN | Precision | Recall | F1 |
|---|---:|---:|---:|---:|---:|---:|
| EMAIL | 48 | 0 | 0 | 1.000 | 1.000 | 1.000 |
| IBAN | 44 | 0 | 0 | 1.000 | 1.000 | 1.000 |
| SSN | 47 | 0 | 0 | 1.000 | 1.000 | 1.000 |
| CREDIT_CARD | 44 | 1 | 0 | 0.978 | 1.000 | 0.989 |
| PHONE | 46 | 0 | 12 | 1.000 | 0.793 | 0.885 |
| IP_ADDRESS | 44 | 0 | 0 | 1.000 | 1.000 | 1.000 |
| STREET_ADDRESS | 43 | 0 | 10 | 1.000 | 0.811 | 0.896 |
| **micro-avg** | 316 | 1 | 22 | 0.997 | 0.935 | 0.965 |
<!-- bench:end -->
