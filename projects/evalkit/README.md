# Evalkit: scoring LLM answers against references

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://evalkit.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

A team that changes a prompt or a model needs to know whether the answers got worse.
This app scores pairs of answer and reference, averages the scores and passes or fails
them against minimums you set. It works as a web page, an HTTP API or a Python function.

**Live demo: [evalkit.demo.tanglement.ai](https://evalkit.demo.tanglement.ai)**

The sample answers are made up. Pairs you evaluate are sent to the server.

![Sample answers scored, with a failed gate](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/evalkit/docs/main.webp)

## Try it

Start with the metric boxes as the page opens them.

1. Press **Score the sample answers**. Four pairs are scored, with an average per metric.
2. Press **Fail the quality gate**. The badge reads `gate: FAIL` and names `contains`, which averages 0.5 against a minimum of 0.75.
3. Press **Check refusals**. `refusal_match` shows where only one side of a pair declined to answer.
4. Tick `llm_judge` and press **Evaluate**. A line under the bars names the model route for the last pair.
5. Type your own pairs, one per line as `prediction ||| reference`, set a minimum beside a ticked metric and press **Evaluate**.

## What it does

| Metric | Score for one pair |
|---|---|
| `exact_match` | 1 when both give the same words in the same order, lowercased and split at anything but a to z and digits |
| `contains` | 1 when the reference, read the same way, is not empty and appears inside the answer |
| `token_f1` | Overlap of words between the two |
| `semantic_similarity` | Overlap of hashed word counts, not of meaning |
| `refusal_match` | 1 when both or neither contain a listed refusal phrase |
| `llm_judge` | 1 or 0 from a model, with a word overlap fallback on the server |

`POST /compare` takes two sets of averages and returns the change per metric. The page has no screen for it.

## How the AI is kept honest

- **Five metrics use no model.** They are plain code, so the same pairs give the same scores. The limit: four of them read only the letters a to z and digits, so two texts in another script can score as identical.
- **The judge has a fallback.** When no model answers the server, or its readable reply holds no true or false verdict, word overlap, rounded to four places, of 0.5 or more counts as correct. The limit: the route line can still name the model, and a verdict from your browser's Ollama skips this fallback.
- **The gate checks each metric on its own.** A metric whose average, rounded to four places, is clearly below its minimum fails the run and is named. The limit: it compares averages, so one bad answer can hide among good ones.
- **A local judge can run from your browser.** With `llm_judge` ticked, Ollama on your machine and the provider on auto or local, the page can ask it and send its verdicts to the server. The limit: the server does not check whether a posted verdict is right.

![The judge score and the line naming what graded it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/evalkit/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> API[FastAPI app]
  C[API client] --> API
  API --> D[Five code metrics]
  API --> J[Judge]
  J -. on llm_judge .-> P[Model providers]
  J --> F[Word overlap fallback]
  D --> G[Averages and gate]
  J --> G
  B -. local judge .-> O[Ollama on your machine]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic, one static page |
| Server | Uvicorn |
| State | No database |
| AI | Optional: Ollama, OpenRouter, Anthropic, OpenAI or a gateway set by `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer, bash and git. The page is then on port 8002, unless `PORT` or `--port` says otherwise.

```bash
git clone --depth 1 https://github.com/MarcBittner/ai-portfolio
cd ai-portfolio/projects/evalkit
./run.sh setup
./run.sh test
./run.sh demo
./run.sh serve
```

## Technical details

- **Input:** 1 to 2000 pairs per request, each text up to 16,000 characters. `/evaluate` refuses unknown metric names.
- **Gate:** through the API, a minimum such as 0.5 on a metric that was not run fails.
- **Privacy:** no sign-in. With `llm_judge`, each pair goes to whichever model provider the server or your browser uses. Do not paste private text into the demo.
- **Providers:** keys come from environment variables. Some malformed model replies fail the request.
- **Tests:** the run skips the tests that need a live server; `./run.sh smoke` runs them.
- **Not included:** stored runs, datasets, user accounts or a real embedding model.
