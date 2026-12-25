# PMS agent integration desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://pms-agent-integration-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A rental guest asks for a late checkout, the agent adds a fee in the property management system
(PMS), and the reply gets lost. Sending it again could charge the guest twice. This demo shows a
layer between the agent and the PMS that reads the booking after a lost reply.

**Live demo: [pms-agent-integration-desk.demo.tanglement.ai](https://pms-agent-integration-desk.demo.tanglement.ai)**

Guests, homes and vendors are invented.

![A late checkout run with its trace, reply and booking state](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/pms-agent-integration-desk/docs/main.webp)

## Try it

1. The page opens on a finished late checkout. The trace shows the booking being read, one fee note chosen, two ignored, and both writes read back. The notes card says why.
2. Press **2 · Reply lost**. The legacy system accepts the fee but the reply times out. The agent reads the booking, finds the fee and does not send it again.
3. Press **3 · Same, naive retry**. It is the same fault with **Read back before retrying** unticked. The page says the guest was charged 2 times.
4. Press **4 · PMS down**, then **5 · Needs a person**. Both end as "handed to a person", and the reply says nothing is final.
5. Under **Controls for the support lead**, set the fee limit to 10 and press **1 · Late checkout**. It now goes to a person. Then press **Run the eval**.

## What it does

| Part | What it does |
|---|---|
| Try these | Five buttons that set a message, system and fault. You can type your own message |
| Trace: what the agent read, tried and checked | The agent's reads, writes, failures, waits and handoffs |
| Reply to the guest | The text sent, the status and the reason for a handoff |
| What the PMS now holds | Checkout hour, charges and maintenance jobs, before and after |
| Policy notes it found | The fee note used and the ones ignored |
| Eval: every fault, both PMS APIs | Intent scores and fault runs, with and without read-back |

## How the AI is kept honest

The model only reads the message.

- **With read-back on, "done" means the PMS shows the change.** After a write is accepted, the booking is read again and compared. With the box unticked, that check is skipped.
- **With read-back on, a lost reply is checked first.** If the fee is the one charge on the booking, it is not sent again. If that read fails, the write can go out again, and the legacy system, which ignores retry keys, can charge twice.
- **The model's quote is looked up in the message.** An unknown intent, or a quote not found there, ignoring case, is dropped. The quote does not have to support the intent, and a null quote is read as the word None.
- **The money rule overrides the model.** A message with words such as "refund" or "waive" goes to a person. It is a short word list, and "discounts" in the plural slips past it.
- **Limits are checked in code.** By default the agent approves checkout up to 14:00 and fees up to $40. Anyone using the page can change both limits.

![The same fault with read-back off and the guest charged twice](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/pms-agent-integration-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI]
  A --> G[Agent: one message]
  G --> R[Message reader]
  R -.->|optional| M[Chat completions endpoint]
  R --> K[Keyword rules]
  G --> N[Policy notes]
  G --> T[Retry and read-back]
  T --> P[Two simulated PMS adapters]
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11 or later |
| Server | FastAPI and Uvicorn |
| Page | One static HTML file with inline script |
| Model call | httpx to an optional chat completions endpoint |
| Data | Two simulated systems in memory, no database |
| Tests | pytest and a fault eval |

## Run it

Needs Python 3.11 or later.

```bash
cd projects/pms-agent-integration-desk
python3 -m venv .venv && . .venv/bin/activate
pip install -e '.[dev]'
pytest -q
python -m pmsdesk.evals    # exits 1 if the gate fails
uvicorn pmsdesk.app:app --port 8080
```

Then open http://localhost:8080 in a browser. To use a model, set `LLM_GATEWAY_URL` to the base address, without /v1, of an OpenAI-style chat completions service that needs no key and no model name.

## Technical details

- **Two systems:** HarborStay uses cents and ISO dates and honours idempotency keys. InnLedger nests its records, writes dates day first and ignores keys. Unticking also drops the key.
- **Retries:** after three failed attempts at one write, the message goes to a person. The back off waits are written in the trace and not slept.
- **Policy notes:** a note for the property beats the portfolio default, then the newer date wins.
- **Privacy:** with **Use model** ticked and an endpoint set, the message goes to it.
- **Eval:** 17 labelled messages, and runs on both systems when healthy and with each of three faults. It scores the keyword rules and the write path, not the model.
- **Limits:** no sign-in, rate limit or webhooks.
