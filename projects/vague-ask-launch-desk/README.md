# Vague ask launch desk: which answers do we need before we build this?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://vague-ask-launch-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/React-149ECA?logo=react&logoColor=white)](https://react.dev/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

Operations writes "small credits for good customers should just go through". An engineer has to build it. How small is small? This desk tries each reading on past requests, shows which answers change a result, and launches what is clear. The rest waits for a person.

**Live demo: [vague-ask-launch-desk-demo.tanglement.dev](https://vague-ask-launch-desk-demo.tanglement.dev)**

All customers, orders and requests are invented.

![The ask, the open questions and the next step](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/vague-ask-launch-desk/docs/screenshot.png)

## Try it

1. The page opens with 109 of 120 past requests open. Press **Take these answers**. Past decisions give 10 of 14, and 30 requests stay open.
2. Gift cards went to a manager 6 times out of 6, and the ask never says so. Press **Add this rule**. That also makes "Large" clear, so press **Take this answer**. Now 5 stay open.
3. Press **Launch version** 1, then **Send the new requests**. It decides 12 and holds CR-1127 and CR-1128.
4. CR-1127 is an old order of an enterprise account. No past request was both. Under **Two sentences cover the same request. Which one wins?** pick "We do not credit old orders." Under "old", pick "delivered more than 90 days ago".
5. Press **Launch version** 2. Both requests are released, and the page says that no earlier decision would differ.

## What it does

| Part | What you get |
|---|---|
| The ask, sentence by sentence | How each sentence was read, and which words are still open |
| Questions | Each answer with the past decisions it fits and the requests it leaves open |
| Message to Operations | The questions to send, and the answers assumed from past decisions |
| New requests | Results from the launched version, held requests, and a form for your own request |
| Past requests | The rows behind each number. Paste your own as CSV |

## How the AI is kept honest

- **A model may only propose how to read the ask.** With `LLM_GATEWAY_URL` set, it turns your ask into rules and possible meanings. Plain code then decides the requests. The limit: a meaning the model leaves out is not asked about, but you can add your own number.
- **A model's reading is used whole or not at all.** Quotes must be in the ask, fields and results must exist, and stated dollar amounts must be in the rule. If one check fails, the built-in word list reads the ask and the page says why. The limit: a wrong meaning in the right form passes.
- **A request is decided only when the open answers agree.** One possible result goes out, more than one is held. The limit: it knows only the meanings listed on the page.
- **Picking one of the listed answers leaves earlier rule decisions as they are.** If you change an answer, or add a number or a rule, the next launch lists the decisions that would differ, also those made by hand. It undoes none.
- **Past decisions are evidence, not truth.** An answer is taken from them when it alone fits at least 90% of three or more decisions. If people were wrong, so is the answer. The message asks Operations to check.

![Version 1 holds two requests and names the question each one waits for](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/vague-ask-launch-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React page, keeps its own steps] --> A[FastAPI]
  A --> R[reader.py: word list or model, one check]
  R -. optional .-> M[Model gateway]
  A --> K[desk.py: replays the steps]
  K --> E[engine.py: open readings]
  A --> D[(SQLite: desk and event)]
```

## Stack

| Layer | Choice |
|---|---|
| Page | React 18, TypeScript, Vite |
| API | Python 3.11, FastAPI, Uvicorn, Pydantic |
| Data | SQLite, one row per step |
| AI | Optional gateway, `LLM_GATEWAY_URL`, called with httpx |
| Tests | pytest, Vitest, ruff |

## Run it

Needs Python 3.11+ and Node 22.

```bash
cd projects/vague-ask-launch-desk
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
cd web
npm ci
npm test
npm run build
cd ..
pytest
python -m uvicorn asklaunch.main:app --port 8080
```

Open http://localhost:8080. Some gateways need `LLM_MODEL` and `LLM_API_KEY`.

## Technical details

- **Two windows:** a step carries the number it follows. A late one gets a 409.
- **Restart:** the server starts empty, and the browser sends its steps back.
- **Repeats:** the same request id sent twice is decided once. Other details under that id are refused.
- **Tests:** the engine is compared with trying each reading and sentence order, on 250 random drafts.
- **Limits:** 400 past requests, 8 rules, 7 vague words. The word list reads English and leaves out sentences with "unless", "not" or "nothing".
- **Main choice:** exact rules, not a model that decides. The price: fixed fields.
- **Left out:** sign-in, paying the credit, sending the message.
- **At ten times the size:** work out questions in a background job.
- **Personal data:** pasted rows stay in the server's temporary SQLite file until reset or restart, and in your browser until reset. A desk unused for a day goes when the next one is opened. A model sees the ask, not the rows. Real names need a legal basis and a retention rule.
