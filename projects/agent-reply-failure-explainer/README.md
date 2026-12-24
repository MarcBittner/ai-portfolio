# Why didn't my agent answer this email?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://agent-reply-failure-explainer.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A developer's program reads incoming email and replies, and one message got no reply. This
app reads the list of delivery events for that message, names a cause when the events show one, points at
those events and drafts what support would say.

**Live demo: [agent-reply-failure-explainer.demo.tanglement.ai](https://agent-reply-failure-explainer.demo.tanglement.ai)**

The messages, domains and events are invented, and sending is simulated.

![A message timeline and the cause found for it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-reply-failure-explainer/docs/main.webp)

## Try it

1. Pick **Message arrived, agent never woke up** and press **Run it**. The cause is a failing webhook, shown with the first and last failed attempt.
2. Press **Send answer and open the fix (simulated)**. This records a simulated approval.
3. Pick **Mail never reached the inbox** and press **Run it**. The sender failed authentication.
4. Pick **No events at all** and press **Run it**. No cause is proposed.
5. Press **Says the sender's DNS is broken** under **Bad proposals**. It is rejected with the reason.

## What it does

| Part | What it does |
|---|---|
| Cases | Six invented message timelines |
| Run it | Finds the cause in code from fixed rules |
| Ask the model first | A model proposes the answer, then code checks it; not asked when no rule matches |
| Bad proposals | Six hand-written wrong answers you can send to the checker |
| Audit | Recorded decisions |
| Eval (offline, reproducible) | Runs the six cases and six wrong answers and shows each result |

The five causes are failed sender authentication, a blocked sender, a failing webhook, an auto-reply pause and a suppressed recipient.

## How the AI is kept honest

- **Code finds the cause again.** A model answer is used only if its cause, event ids and fix match what the rules find in the events. Its written message is mostly free text, so it can still be wrong.
- **Earlier stages win.** When more than one rule matches, the code checks authentication first, then the allow list, the webhook, the loop guard and suppression. The order is fixed in the code and ignores event times.
- **Some unknown addresses are caught.** A message with a plain email address such as a@b.com that is not in the timeline is rejected. Domain names and unusual address forms are only partly checked.

![A wrong diagnosis rejected with the check that failed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-reply-failure-explainer/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  U[Web page] --> A[FastAPI service]
  A --> R[Cause rules in code]
  A -.optional.-> M[Model gateway]
  M --> V[Verifier]
  R --> V
  V --> P[Result on the page]
  P -->|approve or reject| L[Audit list in memory]
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11 or newer |
| Service | FastAPI, served by Uvicorn |
| Page | One static HTML file with an inline script |
| Model | A chat completions gateway at `LLM_GATEWAY_URL`, called with no key and no model name |
| Tests | pytest, plus an offline eval |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/agent-reply-failure-explainer
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
PYTHONPATH=src pytest -q
PYTHONPATH=src python -m gate.evaluate
PYTHONPATH=src uvicorn gate.api:app --port 8080
```

Then open http://localhost:8080 in a browser. Set `LLM_GATEWAY_URL` to make **Ask the model first** reach a model. Without it the page says no model answered, except where no model is asked.

## Technical details

- **Stages:** receive, auth, policy, webhook and send.
- **Webhook rule:** a 4xx, 5xx or timeout counts only when no webhook event shows 2xx.
- **Model call:** the event list, the instructions and the visitor's address are sent to the gateway. A reply labelled as the gateway's offline tier counts as no answer.
- **Wrong shapes:** a reply whose content is null, or a wrongly typed field, can make the request fail instead of falling back.
- **Privacy and limits:** there is no sign-in. The audit list is shared by all visitors, held in memory and lost on restart. After 200 runs, two people using it at once can approve each other's run.
- **Eval:** the cases were written for this project, so a pass says nothing about accuracy on real mail.
