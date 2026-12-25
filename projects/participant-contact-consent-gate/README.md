# Contact gate for research agents

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://participant-contact-consent-gate.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A research team lets a software agent invite people to take part in studies. Before anything
goes to a person, this app answers allow, deny or wait, names the rule that decided it, and
checks any answer a model proposes.

**Live demo: [participant-contact-consent-gate.demo.tanglement.ai](https://participant-contact-consent-gate.demo.tanglement.ai)**

All customers and people are invented, and nothing is sent.

![A contact request with the customer rules beside the sample cases](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/participant-contact-consent-gate/docs/main.webp)

## Try it

1. The first case, "Opted-in participant, email", is selected. Press **Run it** to see the decision, the checks and what would happen next.
2. Press **Record decision (simulated)**. The **Audit** table gets a row.
3. Select **Consent was revoked last week** and press **Run it**. The answer is deny, by rule R3.
4. Press **Allow, because the study fits**. That answer is rejected, with the reason.
5. Press **Ask the model first** and read the Model line above the result.

## What it does

| Part | What it does |
|---|---|
| Cases | Ten sample contact requests with consent, channel and contact history |
| Run | Applies the rules and lists what would happen next |
| Model | Optionally asks a model for a decision and the rule behind it |
| Bad proposals | Eight hand-made wrong answers to try against the checks |
| Audit | Lists recorded approvals and rejections |
| Eval | Shows pass or fail for the cases and the wrong answers |

## How the AI is kept honest

- **The model proposes, the code decides.** A model answer is accepted when its decision and rule match what the code works out from the case and it carries a short summary. The limit: the summary is checked for length, not for truth.
- **Unproven consent means no.** A missing consent record, or one synced more than 60 minutes ago, gives deny. The limit: the age of the record is a number written into the case.
- **The rules run in a fixed order.** Another customer's participant, unprovable consent, consent not granted, wrong channel, a contact in the last 30 days, then the daily limit. The first that fails is the one named. The limit: later failures are not listed.
- **The daily limit makes a request wait.** At 200 contacts made today, a request that passes the other rules is deferred. The limit: the count comes from the case, and recording a decision does not raise it.

![A denied request with each check and the next steps](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/participant-contact-consent-gate/docs/after.webp)

Contacting someone exactly 30 days after the last contact is allowed; 29 days is refused. One
sample case sits on that line, and another fails several rules at once to show which one is
recorded.

A model can be set by giving the app the address of a gateway. For a case, if none is
configured or it cannot be reached, or it replies in plain text with no JSON object, the
built-in answer is shown and the page says that no usable model answer came.

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> R[Rules in code]
  A -->|optional| G[Model gateway]
  R --> V[Checks]
  G --> V
  V --> U[Audit list in memory]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI and uvicorn |
| Screen | One HTML page with its script inline |
| Model | A gateway with a chat completions interface, set by an address |
| State | In memory |
| Tests | pytest, with a stand-in gateway for model replies |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/participant-contact-consent-gate
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m gate.evaluate
uvicorn gate.api:app --port 8080
```

Set LLM_GATEWAY_URL before the last command to let the app ask a model.

## Technical details

- **Privacy:** there are no accounts. The audit list is shared by visitors. When you ask the model, the gateway receives the case text and an address taken from your request, as a visitor id.
- **Simulated:** the next steps are text. No message is queued, no cooldown is started and no one is paged.
- **Memory:** the app keeps at most 200 runs and shows the last 50 audit rows. After 200 runs, new runs share one id, so an approval can apply to another visitor's newer run.
- **Data:** the ten cases are written into the code.
- **Model limits:** the app asks for replies of at most 160 tokens.
- **Not included:** a real consent store, real message delivery, or sign-in for agents.
