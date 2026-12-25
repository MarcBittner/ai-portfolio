# Article pipeline with a publish gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://content-enrichment-pipeline.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

Editors of a shop journal forget tags and summaries, and risky marketing claims can slip into
print. This app fills the gaps when a draft is saved, shows where each filled field came from, and holds
publishing until the draft passes its checks and a named person approves.

**Live demo: [content-enrichment-pipeline.demo.tanglement.ai](https://content-enrichment-pipeline.demo.tanglement.ai)**

The shop, the articles and the test cases are invented.

![A draft with its filled fields](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/content-enrichment-pipeline/docs/main.webp)

## Try it

1. Pick Meet the Ridgeline and press **Save draft (fires webhook)**. The delivery log shows tags, summary and SEO title, each with its source.
2. Press **Preview** to see web, email and social versions. Type your name, press **Approve and publish**, and the web version appears under Delivery API.
3. Pick The Summit Jacket, save, then press **Approve and publish**. It is blocked and the claims are listed, such as a lifetime promise.
4. Pick What the crew carried on the long loop and save. No keyword matches. If a model is on, it may suggest a tag, and publishing waits until you check it and press **Confirm tags**.
5. Press **Run eval** and **Export the pattern**.

## What it does

| Part | What it does |
|---|---|
| Drafts in the lake | Six sample articles, a model on or off box and a reset button |
| Document | The draft, where tags, summary and SEO title came from, confirm tags, save, preview and publish |
| Webhook deliveries | The event, each filled field, and the skipped echo of the pipeline's own write |
| Delivery API | Published articles, shown as their web version |
| Eval | Scores for keyword tagging, claim finding and the number check |
| Reusable pattern | Content schema, webhook subscription, keyword rules and gates as JSON |

## How the AI is kept honest

- **Keyword rules go first.** The model is asked for a tag only when no keyword matches. Its answer counts only if its first run of letters a to z is one of the ten allowed tags, and an editor must then confirm it. The check cannot tell a right tag from a wrong one.
- **A model summary is checked for numbers.** It is rejected if it is over 240 characters or has a digit group the article lacks once commas are removed, or if the gateway says it is offline. The fallback is the body up to its first full stop, question mark or exclamation mark that a space or line break follows, shortened if long. Wrong wording, or a number spelled out, gets through.
- **Claim patterns block publishing.** A short list of patterns is run on title, summary and body, covering words such as lifetime, guarantee and 100%. Other phrasings, such as "100 percent", pass, and the SEO title is not scanned by itself.
- **A person approves.** Publishing needs a valid draft, non-empty tags, summary and SEO title, and a name. A summary or title of one space counts as non-empty. The name is not verified: there is no sign-in.

![A publish attempt blocked by the gate](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/content-enrichment-pipeline/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> L[(In-memory content lake)]
  L -- mutation event --> E[Enrichment]
  E -. optional .-> M[Model gateway]
  E --> L
  L --> G[Publish gate]
  G --> D[Delivery API]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI and Pydantic, served by Uvicorn |
| Content | A schema declared as data, and a lake held in memory |
| Model | Optional gateway with a chat completions route that needs no key or model name |
| Page | One plain HTML file with its own script |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. It runs without a model; set `LLM_GATEWAY_URL` to add one.

```bash
cd projects/content-enrichment-pipeline
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m contentops.evaluate
uvicorn contentops.api:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** each page load sends its own random session id and gets its own copy of the articles. New page loads push out older copies once there are 40, and a restart clears them. With a gateway set and the model box ticked, article text and the caller's address can be sent to it.
- **Webhook:** delivered by a function call inside the server, not over the network, and without a queue or retries. The pipeline skips events from its own writes.
- **Editor text:** the pipeline picks the fields that are empty when it starts. A field it filled earlier is not redone when the body changes.
- **Eval:** 18 tagging, 10 claim and 6 grounding cases, written by hand. Tag recall is 0.875 against a gate of 0.85. It scores the rules and checks, not the model.
- **Tests:** schema checks, the gate, the loop skip, rejected model replies and the web routes.
- **Not included:** sign-in, a database, a real queue, a real email or social send.
