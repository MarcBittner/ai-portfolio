# AI spend and key desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://ai-spend-key-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

At a small company that runs on AI models, one person has to know who holds which key, what it
costs, and whether someone who left can still get in. This app puts those jobs on one page.

**Live demo: [ai-spend-key-desk.demo.tanglement.ai](https://ai-spend-key-desk.demo.tanglement.ai)**

All people, keys and spend figures are invented. No revocation is sent to any vendor.

![Key requests and current spend with findings](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-spend-key-desk/docs/main.webp)

## Try it

1. Press **Inside policy**. A key is issued. Call the allowed model, which answers 200, then the other one, which answers 403.
2. Press **Needs approval**, then press the approve button for priya, the requester: it is refused. Press the one for omar, the project owner.
3. Press **Injection attempt**. The instruction is cut out of the message before the model reads it, and the request waits for a person.
4. In the offboarding part, leave dev selected, press **Show plan**, then **Approve as sam and run**. Then press **test call** on the key gk-tagging: it answers 401.
5. Press **Draft the proposal**, then **Run eval**.

## What it does

| Part | What it does |
|---|---|
| Ask for a key | Reads a plain sentence; policy issues, denies, asks or sends to an approver |
| Spend right now | Thirty days of spend and a list of findings |
| Keys at the company gateway | Each key with its owner, models, monthly limit and a test call |
| Offboard someone | An ordered plan of calls, then a count of what is still live |
| Commit, renewals, and the email to send | Commit options, notice dates and a drafted vendor email |
| First two weeks | A work order from the findings, renewals and devices |
| Checks | A regression gate and an audit log |

## How the AI is kept honest

- **Policy decides, the model reads.** Where the rules and the model both read a value from the message, the page takes the reading of the rules and shows both. The limit: a value only the model read is used if it passes validation.
- **Some instructions are cut out first.** Matches of a few text patterns are cut out in one pass before the model sees the message, and after a hit no key is issued at once. The limit: other wording passes.
- **Figures in the email are checked.** A template replaces a model draft whose digits spell a number outside an allowed list. The limit: 1 and 12 are on the list, and words are not checked.
- **A gateway check answers test calls.** It refuses an unknown or revoked key, a model outside the scope, or a call that would take recorded spend past the monthly limit. The limit: test calls do not add to spend, and expiry is not enforced.

![The offboarding plan and the key table after the steps](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-spend-key-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> P[Request reader and policy]
  A --> S[Spend findings and commit case]
  A --> K[Keys, gateway check, offboarding, log]
  P -.reading.-> G[Model gateway]
  A -.email draft.-> G
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Uvicorn, one static HTML page |
| Data | Built in code; one copy per page load, in memory |
| Model | Optional chat completions gateway set by `LLM_GATEWAY_URL` |
| Tests | pytest and an offline eval |

## Run it

Needs Python 3.11 or newer. From the project folder:

```bash
./run.sh setup
./run.sh test
./run.sh eval
./run.sh serve
```

The server listens on your own machine, on port 8061 unless `PORT` says otherwise. Without `LLM_GATEWAY_URL` the desk works from rules and templates.

## Technical details

- **Keys:** a new key gets at most 90 days.
- **No sign-in:** the approver is a name sent with the request, so the refusals show the rule, not real identity.
- **Findings:** a spike is a three day average above twice the earlier median. Total savings count the largest of the caching, batch and model size fixes per key.
- **Commit case:** the pick has the smallest worst-case overpayment across demand of 0.7, 1 and 1.4 times the steady level.
- **Assumptions:** prices, discount levels and the 60 percent cache rate are written into the code. Treat them as examples, not quotes.
- **The eval:** it is written to the rules and the planted data. It does not measure a model.
