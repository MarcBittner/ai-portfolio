# Lesson studio for AI tools

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://ai-tool-lesson-studio-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

People who teach others to use AI tools need to know what a tool gets wrong before they
teach it. This app runs a tool on everyday work, checks each answer, and writes a lesson, a
newsletter item and a short video script from the results.

**Live demo: [ai-tool-lesson-studio-demo.tanglement.dev](https://ai-tool-lesson-studio-demo.tanglement.dev)**

All names, emails and notes are invented.

![Scored answers and the lesson built from them](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-tool-lesson-studio/docs/main.webp)

## Try it

1. Leave **Turn meeting notes into action items** selected and press **Load all sample outputs**. Three answers fill in, each marked as a hand-written sample.
2. Press **Build lesson from these results**. It reports 5 of 7 checks passed. One sample made up a due date, and both of its failures appear under "Where it broke".
3. Under the newsletter item, press **Add a hype sentence**, then **Check claims**. It flags "never" and "saves".
4. Press **Run live model** on one input. If a model answers, its answer replaces the sample and the source line says it is from a live model.

## What it does

The app is one page with these steps.

| Part | What it does |
|---|---|
| Pick a job people do at work | Meeting notes, a customer reply or a release note, with the instruction given to the tool |
| Test it | For each input: load a sample, run the live model, or paste what your own tool said |
| Score it and build the lesson | Pass or fail for each check, then the lesson, newsletter item and video script |
| Edit the newsletter item, then check your claims | Flags sentences with certain words or numbers |

## How the AI is kept honest

- **Code decides pass or fail, not the model being tested.** Each check looks for words, counts words or compares numbers, and shows why. The limit: it is shallow. The answer "Dana Lee March 3" passes the first meeting input.
- **Numbers missing from the input are flagged by comparing digits.** The limit: three of the seven inputs have this check, "the fifteenth of June" passes, and so does a number reused from the input.
- **The lesson and newsletter item say how many inputs were tested and where the answers came from.** The limit: the video script does not, and the source is what the browser sends, not proof.
- **The claim check flags words from a list and numbers missing from the scope line, input names and check results.** The limit: it reports only the first certainty word and the first speed, cost or ranking word in a sentence. "It is infallible" passes unflagged, and the page says an unflagged draft is not proven.

![A hype sentence flagged by the claim check](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-tool-lesson-studio/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> D[data.py: inputs, checks, samples]
  A --> E[engine.py: score, write, check claims]
  A -->|live run only| L[llm.py] --> G[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Pydantic, one HTML page |
| Model | A chat completions gateway, called with the Python standard library |
| Data | Inputs, checks and samples in `data.py` |
| Tests | pytest |
| Container | Docker |

## Run it

Needs Python 3.11 or newer. Samples and pasted answers work without a model.

```bash
cd projects/ai-tool-lesson-studio
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn lessonstudio.api:app --port 8080
```

Open port 8080 on your machine. For live runs, set `LLM_GATEWAY_URL` to a gateway that accepts a chat request with no key and no model name. The Docker image sets one by default.

## Technical details

- **The request to the model:** a short system message, the built-in instruction and the input, asking for at most 120 tokens at temperature zero.
- **No model:** with no gateway set, or one reporting its offline tier, the page says so and points to samples or pasting. A reply of an unexpected shape can fail the request.
- **Privacy:** pasted answers go to this app's server for scoring and are not stored by the code. They are not sent to the model. A live run sends a client address to the gateway in a header.
- **Claim check:** it looks for words of certainty, words about speed, cost or ranking, unknown numbers, and words such as "reliably" used about a topic whose check failed.
- **Limits:** an answer holds up to 4,000 characters and a draft up to 6,000.
- **Tests:** they cover the checks, the made-up date, the scope line, the claim check and a live run with no model.
- **Not included:** accounts, saved lessons, publishing, and tools that need files or images.
