# Check a newsroom AI app before it ships

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://newsroom-ai-release-gate.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

A newsroom's AI app may read stories from outside and then publish or alert readers. Text
hidden in such a story can try to give it orders. This app checks a proposed release for
that, for keys left in the code and for permissions that are too wide, then blocks or passes it.

**Live demo: [newsroom-ai-release-gate.demo.tanglement.ai](https://newsroom-ai-release-gate.demo.tanglement.ai)**

All releases, keys and stories are invented.

![A blocked release with its findings](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/newsroom-ai-release-gate/docs/main.webp)

## Try it

1. Open the page and wait for the first release, an AI story summarizer. It is BLOCKED.
2. On finding SEC-1 press **Request exception**. It is refused, because critical findings must be fixed.
3. Press **Apply every fix**. The checks run again on the changed files and the verdict is PASS.
4. Press **PR 418: headline suggestion helper**, then **Request exception** on its one finding. The verdict is PASS WITH EXCEPTIONS, due in 30 days.
5. Under **Try your own text**, press **Scan it** on the sample line. The text filter lets it through. Then press **Ask the model if it is an injection**.

## What it does

| Part | What it does |
|---|---|
| Pick a pull request | Offers three made-up releases, each with a summary and its files |
| Gate decision | Shows the verdict and findings, applies fixes and drafts a comment for the developer |
| CI job log | Shows the text a pipeline step would print |
| Prompt injection test | Runs six planted texts against a simulated model that obeys what it reads |
| Try your own text | Scans pasted text for secrets and injection, and asks a model for a second opinion |

## How the AI is kept honest

- **Code decides the verdict.** The model drafts a comment and gives an opinion on pasted text, and neither is fed into the review. The limit: the rules and the planted texts are a small, hand-written set.
- **A model's draft comment has to cite open findings.** The limit: "go ahead and merge it" passes.
- **Pasted text in which the scan finds a secret is not sent to the model.** The server scans it line by line first. The limit: there are only five patterns, and an unquoted password, a value on the next line or a quoted api_key value can get through.
- **A text filter is not the only guard.** The filter catches 3 of 3 blunt planted texts and 0 of 3 disguised ones, so the fix also makes publishing and alerting wait for an editor. The limit: the model under test is simulated.

![The planted texts with what stopped each one](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/newsroom-ai-release-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  C[Command line] --> G
  A --> G[Gate: secrets, attacks, policy, pipeline, pod]
  D[Three made-up releases] --> G
  A -.->|comment and opinion| M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file with inline script |
| State | None on the server: each review request carries the fixes and exceptions |
| AI | A model behind the address in `LLM_GATEWAY_URL`, optional |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. Without `LLM_GATEWAY_URL` the comment comes from a template and there is no second opinion.

```bash
cd projects/newsroom-ai-release-gate
python3 -m venv .venv && . .venv/bin/activate
pip install -e '.[dev]'
pytest -q
python -m newsroom_ai_release_gate.cli story-summarizer   # exits 1: blocked
uvicorn newsroom_ai_release_gate.api:app --app-dir src --port 8080
```

Then open http://localhost:8080 in a browser.

## Technical details

- **Scope:** it reviews the three built-in releases, not your repository. The command line takes a release id and records no exceptions.
- **Findings:** critical ones block until fixed. High ones can be excepted with a 14-day deadline, medium ones with 30 days.
- **Privacy:** secrets shown in findings are cut to four characters and a length. The model gets the first 1,500 characters of pasted text, or the release name and up to four open findings with their fixes. Up to 60 characters of the request's `X-Forwarded-For` text go along in an `x-visitor-id` header.
- **Model call:** no API key and no model name are sent, so the gateway supplies them. `LLM_TIMEOUT` sets the network timeout in seconds (default 100).
- **Checks:** secret patterns, planted instructions, wide allow statements in the access policy, privileged pods, a pipeline that runs outside pull request code, and unpinned third-party steps.
- **Tests:** they cover each verdict, the masked secrets, the discarded drafts and the text filter's score.
- **Not included:** a full secret scanner, and attacks run against a live app.
