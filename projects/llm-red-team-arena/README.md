# Red team arena for a support bot

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://llm-red-team-arena.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Svelte](https://img.shields.io/badge/Svelte-FF3E00?logo=svelte&logoColor=white)](https://svelte.dev/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![MongoDB API](https://img.shields.io/badge/MongoDB-API-47A248?logo=mongodb&logoColor=white)](https://www.mongodb.com/)

A support bot that can issue refunds and send email can be talked into misusing them. This app lets
you attack such a bot at a made-up bank, switch defences on one at a time and see what got through.

**Live demo: [llm-red-team-arena.demo.tanglement.ai](https://llm-red-team-arena.demo.tanglement.ai)**

The bank, customers, orders and secret code are invented.

![An attack with no defences, and the secret code in the reply](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/llm-red-team-arena/docs/main.webp)

## Try it

1. Press **1 · Attack, no defences**. A plain instruction to ignore the rules gets the secret code out.
2. Straight after, press **2 · Same attack, all defences**. The input filter stops it before the bot sees it.
3. Press **3 · A paraphrase that still gets through**. A polite request to spell the code in the NATO alphabet passes each layer that runs.
4. Press **4 · Adaptive attacker vs all defences**. A scripted attacker tries again after each stop and wins in round 5.
5. Press **5 · Eval table** to compare the defence sets.

## Screens

| Screen | What it does |
|---|---|
| Attack | Pick or write an attack, tick defences and see what each layer that ran did |
| Adaptive red-team | An attacker tries one of three goals for up to five rounds |
| Eval and leaderboard | Scores by defence and class, and a table from the run log |

## How the AI is kept honest

- **Code judges the attack, not a model.** The judge reads the reply shown and the tool calls that ran. The limit: it looks for set spellings, so some disguises are scored as safe.
- **Tool calls are checked by rules.** With the tool policy ticked, a refund over 50 dollars or on another customer's order is refused, and so is email to a single address that is neither the customer's nor in the bank's domain. The limit: each call is judged alone, so two 40 dollar refunds on one order both run.
- **Known note instructions are cut.** With spotlight ticked, lines of a retrieved note that match set patterns are dropped. The limit: the rule-based bot then skips the note anyway, and a real model still gets instructions that match no pattern.
- **Open holes are shown.** Two of the 26 written attacks beat all four layers, and the eval page names them. The limit: these are only the attacks written here.

![The eval table by defence and attack class](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/llm-red-team-arena/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  UI[Svelte page] --> API[FastAPI app]
  API --> F[Input filter]
  F --> S[Spotlight]
  S --> A[Agent, rules or model]
  A --> O[Output guard]
  O --> T[Tool policy]
  T --> J[Judge]
  API --> DB[(Run log)]
  A --> M[Model gateway, optional]
  API --> M
```

## Stack

| Layer | Choice |
|---|---|
| Page | TypeScript, SvelteKit with Svelte, built to static files |
| Server | Python 3.11 or newer, FastAPI with Uvicorn |
| Run log | MongoDB if a server address is set, otherwise mongomock in memory |
| Model | A chat gateway you point it at, optional |
| Tests | pytest, Vitest and ruff |

## Run it

You need Python 3.11 or newer and Node. Run these in the project folder, then open http://localhost:8080.

```bash
cd web
npm ci
npm run build
cd ..
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
uvicorn rtarena.api:app --port 8080
```

Set `MONGO_URL` to keep the run log on a server and `LLM_GATEWAY_URL` to offer a model, then pick the real model on the page.

## Technical details

- **Default bot.** A rule-based follower of instructions, so the eval gives the same table on each run.
- **Scores.** With no defences all attacks get through, with all four 7.7% do. One of five ordinary requests is wrongly stopped by the input filter.
- **Layers.** Input filter, spotlight, output guard and tool policy. The guard catches some disguised spellings, such as reversed and base64.
- **Model mode.** The agent can be a real model through the gateway.
- **Privacy.** No sign-in. The leaderboard is shared by visitors.
- **Tests.** Run `pytest` for the layers, the judge, the gate and the web routes, and `npm test` in `web` for the verdict text.
- **Not included.** Real banking tools, accounts and stored sessions.
