# Prototype A/B significance lab

[![run it locally](https://img.shields.io/badge/run_it-locally-1f6feb)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A small team builds two versions of a feature and must pick one. Trying a few examples
can fool you. This app scores both versions on the same labelled messages and says whether
the gap is real or luck, and how many examples you would need to know.

There is no hosted demo; run it on your own machine. All messages are invented.

![A verdict with both accuracy figures and their intervals](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/prototype-ab-significance-lab/docs/main.webp)

## Try it

1. Press **Support inbox triage**. At 200 cases version A scores 62.5% and version B 85.0%, and the verdict is that B is better.
2. Press **20 (a day)**. The same two versions now read "Not enough evidence yet", with an estimate of the cases needed.
3. Press **Inbound lead qualification**, then **60**, then **200**. The verdict moves from no significant difference to B is better.
4. Press **Run model on 12 cases**. It needs a model gateway. Without one, the page says none is configured. Six presses are allowed per visitor address.
5. Press **Run the A/A and power check** to see how often the test calls a winner between two equal versions.

## What it does

| Part | What it does |
|---|---|
| Three ideas | Support email, inbound leads and invoice lines |
| Two versions | A is a short keyword list, B a classifier learned from 120 labelled cases |
| Case count | A slider from 10 to 400 cases |
| Result | Accuracy with intervals, the verdict, and up to 6 messages where A and B differ |
| Model version | An optional third version, compared with B |

## How the AI is kept honest

The model is the optional third version. It is compared with B by the same two tests, on 12 cases.

- **Versions are compared case by case.** The verdict needs an exact McNemar test below 0.05 and a paired bootstrap interval that excludes zero. The limit: it measures accuracy only, on generated messages.
- **The main result comes with a size estimate.** For A against B, the page estimates the cases needed to confirm the gap at 80% power. The limit: the estimate uses the gap just seen, which is noisy when cases are few, and a zero gap gives none.
- **The test is checked against itself.** Two classifiers trained on different data are compared on 200 fresh datasets per idea, and the check fails above a 15% false alarm rate. The limit: that bar is looser than the usual 5%.
- **A model reply counts only if it names one label.** A text reply with no label or two labels is scored wrong. The limit: the app cannot confirm which model answered.

![The check of how often the test calls a false winner](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/prototype-ab-significance-lab/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI app]
  A --> G[Seeded case generator]
  G --> V[Keyword rules and learned classifier]
  A -.->|optional| M[LLM gateway]
  V --> S[Statistics]
  M --> S
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Uvicorn |
| Statistics | Python standard library |
| Screen | One HTML page with its own script |
| Model | Optional, through an LLM gateway |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/prototype-ab-significance-lab
pip install -e ".[dev]"
pytest
uvicorn abl.api:app --port 8080
```

Then open http://localhost:8080. Set `LLM_GATEWAY_URL` to use a model.

## Technical details

- **Data:** a seeded generator gives each message one or two words of its class, two noise words and, about half the time, a word from another class. Labels come from the generator.
- **Version A** uses the first three words of each class, taken from the generator's own lists. Both versions are simple on purpose; the subject is the test.
- **Version B** is multinomial naive Bayes with add-one smoothing.
- **Model calls:** each reply is capped at 6 tokens, with up to four requests at a time in each run. A caller can get round the six-press limit by changing a request header.
- **Privacy:** messages sent to the model are the invented ones. No input box takes your text.
- **Not included:** your own data, saved results, sign-in and tests of cost or speed.
