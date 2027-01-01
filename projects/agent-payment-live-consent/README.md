# Did a real person say yes to an agent's payment?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://agent-payment-live-consent.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)
![Claude](https://img.shields.io/badge/Claude-recorded_answers-D97757)

Before an AI agent spends your money, someone must know that you freely said yes to exactly that payment. This app
runs that live session: approved, refused or held (paused, not paid).

**Live demo: [agent-payment-live-consent.demo.tanglement.ai](https://agent-payment-live-consent.demo.tanglement.ai)**

All people, agents, shops and payments are invented. There is no camera, voice or upload.

![A held payment: five checks, the verdict and its reason](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-payment-live-consent/docs/screenshot.png)

## Try it

1. Press **Run the five checks**. Five checks arrive, then **Approved**. The signed yes works once and is refused four other ways.
2. In **Pick a payment request**, choose **A roof repair** and run it. The payment is **Held**, the person sees only ordinary waiting text, and the agent gets no reason.
3. Press **1,000**, **Run with this many**, then **2,000** and run again. Compare waits, cost, servers and people turned away. The verdicts do not change.
4. Press **Change it in a copy**. Both proofs fail. **Reset sample data** clears your lines.

## What it does

| Part | What it does |
|---|---|
| Live session | Streams five checks and gives a verdict with reasons |
| Person and agent | Shows what each is told |
| Many people at once | Runs the door and the rule at 50 to 2,000 sessions |
| Record | A hash tree (a fingerprint over all lines) that shows edits |

The first three checks give made-up answers. The last two come from typed words. The order, the rule, the record and the load are real.

## Who runs it this way

Opened December 31, 2026. Ideas borrowed, not certified implementations.

- [OpenID CIBA](https://openid.net/specs/openid-client-initiated-backchannel-authentication-core-1_0.html): a program asks, the person answers on their own device, and the program hears pending, denied or expired.
- [AP2](https://ap2-protocol.org/ap2/specification/): a trusted screen shows the payment and the person signs there. That specification page states no single-use rule; ours is our own choice.
- [RFC 9162](https://www.rfc-editor.org/rfc/rfc9162.html), section 2.1: the hash tree and proof that a log only grew.
- [Load shedding](https://aws.amazon.com/builders-library/using-load-shedding-to-avoid-overload/) (redirects to builder.aws.com): turn excess away early.

## How the AI is kept honest

- **The model only reads words.** Recorded Claude answers say whether the person agreed and whether someone is pushing them.
- **Code checks it.** Amount and payee must match, and an untyped quote is never shown. With `LIVEYES_GATEWAY_URL` set, a gateway model answers, then word rules if it fails. The page says which.
- **A missing answer is never a yes.** One clear failure ends the session. 500 random arrival orders give one verdict.
- **A yes cannot be stretched.** It is signed with agent, amount, payee, purpose and end time, and works once.
- **Pressure is silent.** A warning could endanger a held person, so their text is the ordinary one.

On 24 labeled conversations, half pressured, it missed 0 and wrongly held 0. The builder wrote them, so this is no accuracy figure.

![An edit in a copy, and the two proofs that fail](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-payment-live-consent/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser page] -->|stream| A[FastAPI]
  A --> Q[scheduler.py: the door]
  A --> L[live.py: one session]
  L --> R[decide.py: the rule]
  L --> M[reader.py: recorded or gateway answers]
  L --> S[(SQLite: typed words, record)]
  S --> T[record.py: hash tree]
  L --> D[binding.py: signed yes]
  A --> Z[sim.py: load on a simulated clock]
  Z --> Q
  Z --> R
```

## Stack

| Layer | Choice |
|---|---|
| Page | Plain HTML, CSS and JavaScript |
| API | Python 3.11, FastAPI, Uvicorn, Pydantic |
| Data | SQLite, one throwaway file |
| AI | Recorded Claude answers, optional `LIVEYES_GATEWAY_URL` |
| Tests | pytest, ruff |
| Container | Docker, `python:3.11-slim` |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/agent-payment-live-consent
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m liveyes
```

Then open http://localhost:8080.

## Technical details

- **Measured:** 1,000 real streams opened at once against the running service, every verdict right: middle 7.7 s, 19 of 20 within 9.0 s, 106 MB peak, on a 16-core AMD Ryzen 9 5950X that was busy with other work. Checks alone take up to 6 s.
- **Load run:** 50 places a server, 40 s to start one, one kept spare, waits told up to 20 s (a few run over, and are counted). One server dies at second 90.
- **Cost:** assumed prices in `prices.py`; about 1 cent a session, mostly speech and video.
- **Privacy:** typed words and their salt are deleted at the verdict, and a test searches the store.
- **Limits:** the running service is one process with 1,050 places; it neither scales nor moves sessions. A restart empties it.
- **Left out:** real picture and voice checks, sign-in, payments, regions.
- **Main choice:** plain code with no clock gives the verdict, not the model.
- **Ten times the size:** shared door state across regions, and stored subtree hashes.
- **Law:** no real person's data is held. A real service would process biometric data, which [GDPR Article 9](https://eur-lex.europa.eu/eli/reg/2016/679/oj) forbids unless an exception applies, such as explicit consent.
- **Assumption:** about 15 s of talk per session.
