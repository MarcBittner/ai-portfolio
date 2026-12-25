# Citizen Automation Safety Gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://citizen-automation-safety-gate.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Staff who are not programmers can now get working scripts from an AI assistant that text
customers or move money. This app checks a script first and says: ship it, send it to an engineer,
or block it. A script over 6,000 characters is refused.

**Live demo: [citizen-automation-safety-gate.demo.tanglement.ai](https://citizen-automation-safety-gate.demo.tanglement.ai)**

The demo address answered with a server error when this page was written; run it locally
with the commands below. The scripts, people and payments are invented.

![A texting script sent to engineer review, with the rehearsal counts](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/citizen-automation-safety-gate/docs/main.webp)

## Try it

1. The page opens on **Text everyone who viewed a listing**. The verdict is engineer review, and one rehearsed run sends 3,891 texts, 231 of them repeats and 1,950 at night.
2. Press **Apply the reviewed fix**. The fix gets the verdict ship, with no repeats and no night texts.
3. Press **Send closed deals to a spreadsheet tool**. It is blocked for sending personal data outside, and it is not run.
4. Press **Refund referral fees from the request queue**. A timed-out request is retried and one payee is paid $250 too much.
5. Press **Explain with the model**, then open **2. Eval**. With no gateway the explanation is the rules text, and the Eval page shows the regression gate passing.

## Screens

| Screen | What it does |
|---|---|
| Review a script | Findings and verdict for one script, with a rehearsal, explanation or fix where they apply |
| Eval | Labelled scripts and made-up model replies and fixes, with what passed |

## How the AI is kept honest

- **Code gives the verdict.** Rules and a rehearsal set it, and the model's reply does not feed into it. The rules are narrow: bulk-send guards are recognised by name, so a variable called `seen` counts as removing repeats even if it does nothing.
- **The rehearsal runs only known text.** A script runs only if its whole text matches a built-in script or stored fix, and the rules did not block it. Other code is read with Python's parser, so its verdict rests on the rules.
- **A model explanation is filtered.** Some new numbers bring back rule text. It is pattern matching, so wrong sentences can pass: "safe to use" does, and so does "3 million".
- **A model fix must score better.** The model's code is reviewed by the same rules. This does not check that the calls work or that the new code does the same job.

![A refund script and its fix, rehearsed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/citizen-automation-safety-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser: one static page] --> A[FastAPI app]
  A --> R[Rules on the syntax tree]
  R --> S[Rehearsal for built-in scripts]
  A --> G[LLM gateway, optional]
  G --> V[Reply and fix checks]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, uvicorn, Pydantic |
| Review | Python's `ast` module |
| AI | Optional chat completions gateway, set with `LLM_GATEWAY_URL` |
| State | No database |
| Screen | One static HTML page with inline script |
| Tests | pytest with the FastAPI test client |

## Run it

Needs Python 3.11 or newer. No keys and no database. From this folder:

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn automation_gate.api:app --port 8000
```

Then open http://localhost:8000. `python3 -m automation_gate.evalrun` runs the labelled cases.

## Technical details

- **Privacy:** **Ask the model to fix it** sends the whole script, including any secret in it, to the gateway. **Explain with the model** sends the request text and review results. A random browser id goes with both.
- **Gateway:** no API key or model name is sent. With a well-formed address, an unreachable gateway gives built-in text or a note. Some errors and unexpected replies can fail the request.
- **Rules:** among other things, they look for network libraries, unsafe imports and calls, long secrets assigned to telling names, unguarded sends in loops and payments without `idempotency_key`. Each has gaps: a bulk campaign call outside a loop passes.
- **Rehearsal:** invented leads, agents, deals and refunds with a fixed seed and clock. It is not a sandbox for untrusted code.
- **Not included:** sign-in, real connectors or any sending.
