# Mid-call timeout recovery

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://mid-call-timeout-recovery-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A voice agent is halfway through a return when the order system stops answering. The caller is
waiting, and nobody knows whether the refund went through. This demo replays that call under three
rules for what the agent does next. It then compares what the caller heard with what the order system holds.

**Live demo: [mid-call-timeout-recovery-demo.tanglement.dev](https://mid-call-timeout-recovery-demo.tanglement.dev)**

The caller, the order and the order system are invented.

![A retry after a timeout paid the refund twice](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/mid-call-timeout-recovery/docs/screenshot.png)

## Try it

1. Open the page. It starts on **Retry on timeout** and **Write succeeds, reply is lost**. The banner says the caller heard about one refund and the order system paid two.
2. Press **Same key, read back, else hand off**. The same call now ends with one refund, and the agent tells the caller it is checking.
3. Press **Write succeeds, then system goes down**. The agent says it cannot confirm the refund, and the call waits for a person.
4. Press **Reconcile while it is still down**. Nothing is sent and the call stays open. Then press **Bring it back, then reconcile**. The refund is found, so it is not sent again, and the confirmation text goes out.
5. Press **Run release check**. Only the third rule reads **Can ship**.

## What it does

| Part | What it shows |
|---|---|
| The call | What was said and which tools ran, with the time of each |
| What the order system holds | How many times each write was recorded, next to what the caller was told |
| Waiting for a person | The unconfirmed write, and two ways to try to finish it |
| Release check | The three rules against the same 13 calls |

## Why it is built this way

- **A timeout is not a failure.** The write happened, did not happen, or is still unknown. With the third rule the agent says "done" after an answer or a read-back. If it has neither, it says so and hands off. The limit: a person must then finish the call.
- **A read-back is not enough.** A slow write can land after the look-up, so a retry pays again. A key made from the order and the action lets the order system refuse the second copy. This needs an order system that honors keys. This key also allows only one refund per order, so partial refunds would need a finer one.
- **The verdict comes from the order system's records.** It compares them with what the agent told the caller. Here the records are simulated, so this tests the rule and not a real integration.
- **A model may word the refund line, and code checks it first.** The check rejects a wrong amount, a time frame, or a "done" that is not confirmed. It is a set of word patterns, so unusual phrasing can get past it. A rejected line is replaced by fixed text.

![The handed-off call after the order system came back](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/mid-call-timeout-recovery/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI]
  A --> E[Call engine and three rules]
  E --> O[Simulated order system]
  E -->|refund line| C[Line check]
  C <-->|optional| M[Model gateway]
  O --> V[Verdict: records against what was said]
  E --> V
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, uvicorn |
| Page | HTML, CSS and JavaScript, with no build step |
| Model | Optional, through a gateway that speaks the chat completions format |
| Tests | pytest and ruff |

## Run it

Needs Python 3.11 or later. Run these in `projects/mid-call-timeout-recovery`, then open port 8080.

```bash
pip install -e ".[dev]"
pytest -q
python -m callrecovery
```

Or with Docker:

```bash
docker build -t mid-call-timeout-recovery .
docker run -p 8080:8080 mid-call-timeout-recovery
```

## Technical details

- **Code:** `engine.py` holds the order system, the rules, the reconcile step and the release check. `speech.py` words and checks the refund line. `api.py` serves them and the page.
- **Time is simulated.** A timeout takes 2 s and an answer 0.4 s. Speech is not timed.
- **Model:** set `LLM_GATEWAY_URL`, and `LLM_MODEL` if the gateway needs a name. The request sends no key. After 3 s without an answer the fixed text is used. The page says which of the two you see.
- **Data:** calls are held in memory, up to 200. A restart drops them, and the page then replays yours. Reset removes only your own call.
- **Tests:** each rule and failure, late copies, reconcile, the release check, the line check, and a model that is down, slow or wrong.
- **Not included:** telephony, speech recognition, a real order system, sign-in and storage.
