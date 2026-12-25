# Waitlist and rebooking automation for a practice

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://practice-waitlist-automation.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

When a patient cancels, someone at the front desk phones down the waitlist. This app turns
a rule written in plain English into an automation, checks it, and shows what happens when
message delivery goes wrong.

**Live demo: [practice-waitlist-automation.demo.tanglement.ai](https://practice-waitlist-automation.demo.tanglement.ai)**

All patients and events are invented. Nothing is sent or charged.

![A rule drafted from one sentence, with its trigger and three actions](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/practice-waitlist-automation/docs/main.webp)

## Try it

1. The page opens with a cancellation rule already drafted. Press **Draft the rule** to have the model draft it from the sentence. The page says who drafted it.
2. Press **Same webhook delivered three times**, then **Worker crashes mid-step**. The log shows one run, and a repeat is not sent again.
3. Press **Message provider is down**. The page says what did not go through. Press **Retry (provider is back)**.
4. Press **Failed payment**. If the draft charges the card, it waits for **Approve** or **Decline**.
5. Press **Something it must refuse**, then **Run the checks**.

The model is a shared one, so a draft can be slow.

## What it does

The app is one page with these parts.

- **Describe the workflow:** a sentence box and example buttons.
- **Before you switch it on:** how often the rule fires on 200 made-up events, and an estimate of approvals.
- **Run it, and break it:** normal delivery, repeats, rate limit, worker crash and provider outage, with a log.
- **Reliability checks:** 15 fixed checks on delivery, failure, approval, loops and the draft checker.

## How the AI is kept honest

- **The model drafts from a fixed list.** A readable draft that names an unlisted action is normally rejected, and fixed rules are tried instead. The check does not tell whether the actions match what you asked for.
- **Some requests are refused before the model sees them.** Word patterns look for words such as prescribe, delete, diagnose and refund. A request worded another way is limited by the action list.
- **Charges and chart notes wait for a person.** The engine holds those two actions until someone approves. It does not check who that person is.
- **A repeat is not sent twice.** Each step has its own key, and the stand-in provider drops a key it has seen. This depends on the provider keeping those keys, and it covers one run of the page.

![A charge held until a person approves it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/practice-waitlist-automation/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Web page] --> A[FastAPI]
  A --> R[Refusal patterns] --> M[Model gateway] --> V[Rule checker]
  R --> F[Fixed rules] --> V
  V --> E[Event runner]
  E --> S[Stand-in provider]
  E --> P
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Pydantic |
| Rules and runner | Python standard library |
| Page | One HTML file with its own script |
| Model | A gateway with a chat completions API |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. `LLM_GATEWAY_URL` is optional.

```bash
cd projects/practice-waitlist-automation
pip install -e ".[dev]"
pytest -q
uvicorn automate.api:app --port 8080
```

Then open http://127.0.0.1:8080.

## Technical details

- **Delivery:** after 4 failed tries the run stops and waits for a retry. Time is simulated, so nothing sleeps.
- **Storage:** recent runs are held in memory and are lost on restart.
- **Privacy:** there is no sign-in.
- **Without a model:** fixed rules read the sentence, and the page says so.
- **Tests:** pytest covers the rules, the runner and the API.
- **Not included:** a real booking system, a real message or card provider, and a saved waitlist.
