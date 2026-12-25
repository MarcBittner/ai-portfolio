# From a threat warning to what to search and what to block

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://advisory-hunt-flow-bench-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Security teams get threat advisories as free text and must turn them into searches and blocks quickly.
This app reads an advisory, names the attack techniques with the sentence behind each one,
searches sample records and proposes what to contain.

**Live demo: [advisory-hunt-flow-bench-demo.tanglement.dev](https://advisory-hunt-flow-bench-demo.tanglement.dev)**

All advisories, hosts and events are invented, and containment is simulated.

![Techniques mapped from an advisory, each with its sentence](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/advisory-hunt-flow-bench/docs/main.webp)

## Try it

1. With the first sample loaded, press **Run flow**. Each technique shows its advisory sentence, and the "No ransomware has been observed" sentence appears under **Refused by the evidence check**.
2. In the containment table, press **Approve** beside "Isolate DC-01". The domain controller was waiting for you.
3. Press **Ask the model for a cited brief**. The reply is shown as accepted, or as refused with the reason. A small model can take up to a minute.
4. Untick **Evidence check** and press **Run eval gate**. It reads "Release blocked", because precision is 0.88 against a floor of 0.9.
5. Tick **Evidence check** again and press **Run eval gate**. It reads "Release allowed", with the advisories the flow still gets wrong.

## What it does

| Part | What it does |
|---|---|
| Advisory | Three samples or your own text of 10 to 4,000 characters, with choices for retrieval, refanging and the evidence check |
| Techniques | Each mapped technique with its sentence, refused ones and the indicators found |
| Hunt | The search calls and the sample events they match, and two model buttons |
| Containment | Proposed blocks and host isolations, with approval for critical hosts |
| Release gate | Scores the chosen settings on labelled advisories against the flow in service |

## How the AI is kept honest

- **Model tool calls are checked before they run.** A call with an unknown tool, wrong arguments, or an indicator or technique that is not in the advisory is not run. The limit: a host lookup is allowed for any host in the sample list.
- **A model brief gets a verdict.** It is refused if it has no sentence number such as [S1], or if one of that form is out of range. Names shaped like hosts or addresses are compared with the evidence. The limit: other spellings get through, the check does not test whether the sentence supports the claim, and refused text is still shown.
- **A clause that denies a thing is set aside.** With the evidence check on, a clause with a word such as no, not or never adds no technique. The limit: it is a short word list, and another part of the same sentence can still map. "We ruled out ransomware that encrypts files" still maps the technique.
- **Critical hosts wait for a person.** Isolating the payment gateway or domain controller needs approval. The limit: indicator blocks and other host isolations are applied at once, in simulation.
- **Settings are gated on labelled examples.** Precision, recall and indicator recall each have a floor. The limit: there are 12 examples, written for this demo, and the model is not scored.

![The release gate blocking the flow with the evidence check off](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/advisory-hunt-flow-bench/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  A[Advisory text] --> R[Refang and split] --> M[Match technique cards] --> E[Evidence check]
  E --> H[Search sample events] --> C[Containment proposals]
  E --> G[Model gateway, on request] --> K[Code checks the reply]
  L[Labelled advisories] --> Q[Release gate]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Uvicorn, Pydantic |
| Retrieval | Card keywords and 4-character word overlap, computed in code |
| Model | Optional, through a chat completions gateway set by `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. Run these from the project folder, then open http://localhost:8080.

```bash
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn huntflow.api:app --port 8080
```

## Technical details

- **Matching:** it uses no neural embedding. A technique needs a keyword or word-shape score over the threshold for the retrieval mode, and the evidence check can still refuse it.
- **Model input:** the tool call request sends indicators, technique ids and host names. The brief request sends the start of the advisory, up to 1,200 characters, and the hosts that have matched events.
- **Privacy:** the server keeps the latest 200 runs in memory, and the brief button sends advisory text to the model gateway. Do not paste real incident text into the public demo.
- **Without a model:** the flow and the gate still work, and the model buttons say no model answered.
- **Tests:** they cover refanging, the evidence check, tool call checks, brief checks, approvals and the gate.
- **Not included:** real telemetry, sign-in, stored runs or model training.
