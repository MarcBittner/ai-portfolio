# Review gate for AI-written browser-agent code

![Live demo: none](https://img.shields.io/badge/live%20demo-none-lightgrey)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)

A coding agent changes a small script that runs on web pages and collects device signals for
fraud detection. Someone has to check that change before it ships. This app checks it against
written rules and turns away a review that misses a problem or invents one.

**Live demo: [none at present, see Run it](https://github.com/MarcBittner/ai-portfolio/tree/main/projects/browser-agent-change-review-gate#run-it)**

All code under review is invented, and sending a review is simulated.

![A code change with its findings and the checks on the review](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/browser-agent-change-review-gate/docs/main.webp)

## Try it

1. Start the app as under Run it. The first case is open. Press **Run it**. You see a third-party import on line 1, a leftover console call on line 7 and the verdict "request_changes".
2. Press **Send review (simulated)**. The **Audit** table gains a row.
3. Pick **Remote config parsed with eval** and press **Run it**. It flags the `eval` call and a request with no abort signal.
4. Under **Bad proposals**, press **Approve code that uses eval**. It is rejected, with the reason.
5. Pick **A guarded canvas probe** and press **Run it**. The page says "No change proposed".

## What it does

| Part | What it does |
|---|---|
| Cases | Five invented TypeScript changes |
| Change under review (TypeScript, numbered lines) | The open change, with **Run it** and **Ask the model first** |
| Bad proposals | Wrong reviews written by hand, to send through the checks |
| Audit | The latest approve and reject decisions |
| Eval (offline, reproducible) | Scores the cases and the bad proposals, with a pass count |

## How the AI is kept honest

- **The rules in code decide the verdict.** A model review counts as verified when its rule and line pairs match what the code finds and its verdict follows from them. The limit: its one-line summary is only checked for being short text.
- **A wrong review is rejected with the reason.** A missed finding, an invented one, a wrong line or a wrong verdict fails a check, and a rejected model review gives way to the code's review. The limit: the truth is only what the patterns find, and some malformed replies fail the request.
- **The patterns are narrow.** They match text, not the program. Adding markup with "+=" or insertAdjacentHTML passes, and so does a package loaded with require or a bare import line. The limit of the whole gate: a clean result is not a safe change.
- **It runs without a model.** The code builds the review from its own findings. The limit: without a model there is no second opinion at all.

![A hand-written bad review rejected, with its reason](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/browser-agent-change-review-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> R[Rules in code]
  A -->|optional| G[Model gateway]
  G --> V[Verify the review]
  R --> V
  V --> P[Requested changes]
  P --> L[(Audit list in memory)]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Uvicorn, Pydantic |
| Rules | pattern matching over the lines of the change |
| Page | One static HTML file |
| Model | Optional, behind a chat completions gateway |
| Tests | pytest |

## Run it

Needs Python 3.11 or later.

```bash
cd projects/browser-agent-change-review-gate
pip install -e ".[dev]"
pytest -q
PYTHONPATH=src python -m gate.evaluate
PYTHONPATH=src uvicorn gate.api:app --port 8080
```

Then open http://localhost:8080. Set `LLM_GATEWAY_URL` before the last line to have
**Ask the model first** call a model for a case with a change.

## Technical details

- **Rules:** R1 package imports; R2 eval; R3 fetch without an abort signal; R4 console use; R5 HTML injection; R6 size budget; R7 unguarded device calls. These are text patterns that miss some spellings and flag some harmless lines.
- **Verdict:** any finding other than R4 means request changes, only R4 means approve with nits.
- **Size:** comments are stripped and whitespace collapsed by pattern, which only approximates a minifier.
- **Model:** the request carries no key and no model name, so the gateway must supply both. Plain text with no JSON object, or a gateway that errors or answers from its offline tier, leaves the code's review.
- **Privacy:** with a gateway set, **Ask the model first**, on a case with a change, sends it the change and a visitor id taken from your address or a request header.
- **State:** runs and decisions live in memory. There is no sign-in.
- **Eval:** the cases were written for these rules, so a pass says nothing about real code.
- **Not included:** reading a repository, running the change, or posting a review anywhere.
