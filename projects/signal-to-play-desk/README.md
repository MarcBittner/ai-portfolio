# Signal to play desk

[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A seller has signals about an account in four places, under slightly different names. This desk
joins them, scores each account, picks the next step and drafts a message. A draft cannot be
approved until every fact in it points at a record.

**Live demo: [signal-to-play-desk-demo.tanglement.dev](https://signal-to-play-desk-demo.tanglement.dev)**

The seller, its product and all the accounts are invented. Nothing is emailed.

![Ranked accounts beside one account's records and its draft message](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/signal-to-play-desk/docs/main.webp)

## Try it

1. Press **Guided tour** for the six-step walk, or go on by hand.
2. With **Harbor Foods** picked, press **Write a draft**, then **Approve and send**.
3. Press **Add a made-up claim** and send again. It is blocked, and the page says why.
4. Pick **Juniper Clinics**: out of seats, but a ticket is open, so there is no message to send.
5. Under **Needs a person**, join the lookalike domain to Sable Hotels and watch its score rise.
6. Under **Try another scoring idea**, move a weight and watch the order change.

## How it decides

| Part | Rule |
|---|---|
| Joining records | Web domain first. A name alone joins only a record with no domain. A matching name on another domain waits for a person |
| Score | Points by kind of signal, times a weight, halved every 21 days (adjustable) |
| Next step | Opt-out and open ticket come before any score |
| Draft check | Unsupported sentences, numbers not in the cited record, private web visits, promises and price offers are refused |
| Send | The server checks the text again; an edit cannot slip past |

A language model may word the draft when a gateway is set (`LLM_GATEWAY_URL`). Its text goes
through the same check, and a fixed template is used when it fails or no model is set.

**Limits.** The check reads patterns, citations and numbers. It does not judge meaning: a cited
sentence that twists its record without a new number would pass, so a person approves every send.
The points are chosen by hand, not learned from results.

## Run it

```bash
pip install -e '.[dev]'
pytest
uvicorn signaldesk.api:app --port 8080
```
