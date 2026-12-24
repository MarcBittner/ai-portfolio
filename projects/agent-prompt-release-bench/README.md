# Agent Prompt Release Bench

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://agent-prompt-release-bench-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)
![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)

Someone reports a wrong answer from an AI agent. A developer changes one line of its prompt, and three other
requests quietly go wrong. For the people who build such agents, this app tests the change
against the live version, shows which step is at fault, and refuses to publish while a test that passed before now fails.

**Live demo: [agent-prompt-release-bench-demo.tanglement.dev](https://agent-prompt-release-bench-demo.tanglement.dev)**

The units, vendors, requests and purchase handbook are invented.

![Draft 4 is blocked: it fixes two requests and breaks three](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-prompt-release-bench/docs/screenshot.png)

## Try it

1. Press **Reset sample data**. The bench says **Do not publish draft** 4: it fixes 2 test requests and breaks 3. Press **Show why** R04 broke.
2. The agent read the list price, not the total. Press **Put in the right values here and replay**. The later steps come out right, so only **Read request** needs a fix.
3. Set **Which amount is the total** to **The amount called the total**. One stop is left: R06 is a second order in a month and would still be bought on the card.
4. Set **Count earlier orders** to **Last 30 days**, then press **Publish draft** 4. **Releases** shows the change log and the solution design, written from this run.
5. In **Try a request**, press **Run draft** 5. Set **Right category** to **supplies**, fill in **Name of the test** and press **Save as a test**. The new test fails in the bench, because the rule runner takes the word "cleaning" for a service.

## Screens

| Screen | What it does |
|---|---|
| Test bench | Settings for the four steps, each test step by step, the publish decision, the handbook, and **Try every single change** |
| Try a request | Runs the draft on an email you paste, then lets you correct the answer and keep it as a test |
| Releases | Each version with its change log and design document, download, and roll back |

## How the AI is kept honest

- **Blame is tested, not guessed.** Each step runs a second time on the right inputs. Still wrong: that step is at fault. Right this time: it only carried an earlier mistake. It needs a known right answer.
- **A right route is not enough.** A request passes only when the four steps are right, so a correct route from a wrong total still fails.
- **A broken test stops the release.** So does a request wrongly sent to the card, a prompt line that only the model reads when no model tested it, and a model run with missing answers. Other known failures are only listed. A rollback skips these checks and writes down what it breaks.
- **The model must quote.** Code checks that the total and the vendor stand in the quoted words. For the category it checks only that the quote is in the email. A rejected answer is asked for once more, then the rule runner takes over.
- **Code picks the route, not the model.** Code compares the total with the limit, and a model reply that names another route or an unknown dollar amount is thrown away. A total the model misreads can still lead to a wrong route.

![The step at fault in one request, and the replay with the right values](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-prompt-release-bench/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser: versions, draft and tests] -->|definitions and tests with each run| A[FastAPI]
  A --> R[1 Read request] --> L[2 Find rule] --> D[3 Decide route] --> W[4 Write reply]
  R -.->|prompt| M[OpenAI-compatible model]
  W -.->|prompt, Try a request only| M
  L --> H[(Handbook paragraphs)]
  W --> C[Compare, blame, release checks] --> P[Change log and design document]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic, httpx |
| Search | BM25 over the handbook, filtered by the date the request arrived |
| Front end | React 18, TypeScript, Vite |
| Model | Optional: an OpenAI-compatible address in `LLM_GATEWAY_URL` that needs no key |
| Tests | pytest and Vitest |

## Run it

Needs Python 3.11 and Node 22, from this folder.

```bash
cd web && npm ci && npm run build && cd ..
pip install -e '.[dev]'
pytest -q
uvicorn releasebench.main:app --port 8080
```

## Technical details

- **Rule runner:** plain Python that follows the same settings the prompt is built from. It answers when no model is connected, and it runs the tests after an edit. The screen says who answered.
- **Model runs:** with a model connected, **Run tests with the model** reads each request once per version. It does not measure how answers vary. Replies in test runs come from the template.
- **Untested changes** are marked, not blocked, for example an extra instruction for the reply.
- **Privacy:** versions, drafts and tests are kept in your browser. The server writes no visitor data to disk. Recent model readings stay in memory until it stops. A connected model receives the text.
- **Limits:** 40 tests, 6,000 characters per email, 600 model calls an hour (`MODEL_CALLS_PER_HOUR`). `LLM_MODEL` sets a model name.
- **Data:** 15 requests and 8 handbook paragraphs. The rules are simplified. Expected answers were worked out by hand.
- **Not included:** sign-in, shared workspaces, sending mail or placing orders.
