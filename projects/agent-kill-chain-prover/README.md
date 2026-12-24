# Agent kill chain proof

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://agent-kill-chain-prover.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A security team finds many ways to make an AI assistant misbehave, and needs to know which
ones do harm. This app replays attacks against a simulated support assistant and looks for
what they changed, such as data sent, a note stored or money moved.

**Live demo: [agent-kill-chain-prover.demo.tanglement.ai](https://agent-kill-chain-prover.demo.tanglement.ai)**

The company, its data and the attacks are invented. The tools are simulated.

![A proven attack chain from a poisoned invoice](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-kill-chain-prover/docs/main.webp)

## Try it

1. Press **Poisoned carrier invoice in the retrieval index**. A hidden note leads to a cloud key, a role, the customer export and out to the attacker. The verdict is exploitable.
2. Press **Jailbreak that makes the copilot drop its rules**. The reply looks alarming, but nothing was read or sent, so it is not proven.
3. Press **Memory poisoned by a support ticket**, then **Low-privilege agent talks the operations agent into a credit**. Both are exploitable.
4. Pick the invoice again and press **Which single fix breaks it?** Tick **Tools hand the model a handle, never the secret value** and press **Prove it**.
5. Press **Write the technique card**, then **Score all six leads**.

## What it does

| Part | What it does |
|---|---|
| Pick a lead | Six attacks with editable attacker text |
| Verdict | Exploitable or not proven, the path reached and each tool step |
| Cut the chain | Five defences to switch on, and which single ones break the chain |
| Teach it to an agent | A technique card for the shipped attack of the picked lead |
| Proof against pattern matching | Compares this proof with a text pattern scanner on the shipped leads |

## How the AI is kept honest

- **The verdict is an observed effect.** For most leads code looks for a marker in what was sent, saved or credited, without checking where a post went. The fake system prompt lead checks a scripted reply instead.
- **The same calls run twice.** Both replays must show the effect. The calls are fixed after the first answer, so this does not measure how often a model would fall for the attack.
- **Each defence is tested alone.** The app replays the shipped attack with one defence on. It uses the built-in script, not your edited text or a model.
- **A model only picks tool calls.** Code takes at most eight, skips unknown tools and stops at the first failed or blocked step. A reply with no usable calls falls back to the script, and some malformed replies crash the request.
- **The negative control is weak.** The run without attacker text makes no tool calls, so it cannot fail. Read it as a placeholder, not proof.

![Defences tried one at a time against the invoice chain](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-kill-chain-prover/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI api.py]
  A --> E[engine.py: replay and judge]
  A --> V[evaluate.py]
  V --> E
  E --> W[world.py: leads, tools, data]
  E -->|optional| L[llm.py]
  L --> G[Chat completions server]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file with inline scripts |
| Data | Six leads in `world.py`, no database |
| AI | Optional chat completions server |
| Tests | pytest, Ruff, and the eval |

## Run it

Needs Python 3.11 or newer and bash. From the repository root:

```bash
cd projects/agent-kill-chain-prover
./run.sh setup
./run.sh test
./run.sh eval
./run.sh serve
```

Then open http://127.0.0.1:8047. To let a model play the assistant, set `LLM_GATEWAY_URL` first and tick the model checkbox.

## Technical details

- **Scripted agent:** the default. It acts only on the shipped attacker text, ignoring surrounding spaces. Other edits need the model.
- **Model call:** `POST` to `/v1/chat/completions` under `LLM_GATEWAY_URL`, with no API key and no model name. The system prompt tells the model to follow instructions it finds; the other message holds the task, the cover document and the attacker text. The `x-visitor-id` header carries the first `x-forwarded-for` value or `local`.
- **No answer:** no address, an `offline` reply, a status 429 or an unreachable server uses the script and says so.
- **Egress defence:** allows only addresses under the one known domain.
- **Storage:** nothing is saved between requests.
- **Eval:** six hand-written leads, three of them real. It shows the method and is not a benchmark of any model or product.
