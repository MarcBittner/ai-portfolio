# promptguard: a filter for model prompts and replies

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://promptguard.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A team that puts a language model into a product has to watch what goes in and what comes out.
This service looks for attempts to hijack the model and for keys or personal data in replies,
then answers allow, flag or block.

**Live demo: [promptguard.demo.tanglement.ai](https://promptguard.demo.tanglement.ai)**

The sample prompts, keys and people are invented.

![A blocked prompt with its findings highlighted](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/promptguard/docs/main.webp)

## Try it

1. Press **Prompt injection**. The verdict is block, and the table names the rules that matched.
2. Press **Jailbreak**. It is blocked as a jailbreak.
3. Press **PII leak in a reply**. The email address and the social security number are found, and the table shows only their lengths.
4. Press the example "benign". The verdict is allow.

## What it does

| Part | What it does |
|---|---|
| Scan console | Takes text, a direction (input, output or both) and a choice of model provider |
| Verdict | Allow, flag or block with a risk score from 0 to 1 |
| Findings | The matched parts highlighted in your text |
| Detections by category | Category, severity, rule and match for each finding |
| Settings | Default direction, theme, routing mode and model |

## How the AI is kept honest

- **The model can add a finding, not remove one.** Rules run first, and the classifier only appends. Limit: a caller can turn the classifier off or send its own verdict in place of it.
- **Secret and personal data rules report a length, not the value.** Limit: they run on replies only, other rules repeat the text they matched, and the model's stated reason may quote the input.
- **Recall is measured and printed.** The rules miss many attacks, as the table below shows. Limit: the test prompts were written by the rule writers.
- **High findings block.** A high or critical rule match blocks, and a lower one flags. Limit: a model verdict of injection also counts as high, so a model mistake blocks a harmless prompt.

![A reply with personal data redacted in the findings](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/promptguard/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  T[Text and direction] --> R[18 regex rules]
  T -.->|input side, optional| M[Model classifier]
  R --> F[Findings]
  M -.-> F
  F --> S[Highest severity gives the score]
  S --> V[Allow, flag or block]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or later, FastAPI |
| Rules | Regular expressions in `src/promptguard/rules.py` |
| Model | Optional: a gateway, Ollama, OpenRouter, Anthropic or OpenAI, with a stand-in when none answers |
| Page | One HTML file, no build step |
| Tests | pytest |

## Run it

Needs Python 3.11 or later.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
python bench/bench.py
uvicorn promptguard.api:app --port 8005
```

Then open http://localhost:8005.

## Technical details

- **Rules:** injection, jailbreak, data sending, secrets and personal data. Each has a direction and a severity.
- **API:** `POST /scan`, plus `GET /rules`, `/providers` and `/health`. Text is limited to 100,000 characters.
- **Privacy:** with a model connected, the input text is sent to that provider. There is no sign-in.
- **Not included:** rate limits, and a measured result for the model classifier.

The benchmark counts a prompt as caught when the rules return flag or block. It uses 216 labelled prompts in `bench/dataset.jsonl`.

<!-- bench:start -->
| Layer | Prompts | TP | FP | FN | TN | Precision | Recall | F1 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Deterministic rules | 216 | 62 | 8 | 43 | 103 | 0.886 | 0.590 | 0.709 |
<!-- bench:end -->
