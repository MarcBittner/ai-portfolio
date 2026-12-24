# Translate a web page

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://page-translate-snippet-queue.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![Redis](https://img.shields.io/badge/Redis-queue-DC382D?logo=redis&logoColor=white)](https://redis.io/)

A small script collects the
text on a sample shop page, background jobs translate it, and the page changes in place. A dashboard shows
who translated each phrase and what failed.

**Live demo: [page-translate-snippet-queue.demo.tanglement.ai](https://page-translate-snippet-queue.demo.tanglement.ai)**

The shop and its data are invented. Visitors to the demo share one set of phrases and switches.

![The dashboard with the phrase table, the sample shop page and the queue](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/page-translate-snippet-queue/docs/main.webp)

## Try it

1. Press **Reset**, then **Translate to Spanish**. When the cells say done, press **Show page in Spanish**. The shop page changes to Spanish.
2. Tick **Provider times out on the first try** and press the German translate button. The German cells show two attempts. Untick the box.
3. Tick **Provider drops a placeholder** and press the French translate button. The cart line ends as failed. Untick the box.
4. Press **edit** in that failed cell, type "Votre panier contient {count} articles" and press **Save**.
5. Press **Add a new line to the page**, then **Translate to Spanish**. The new row names the model that answered, or shows a failure.

## What it does

| Part | What it does |
|---|---|
| Translate to Spanish | This button and its neighbours queue a language |
| Phrases | Each phrase with its Spanish, German and French text, who wrote it, and an edit button on translated or failed cells |
| Customer page | A sample shop that loads the snippet, shown in English or a translated language |
| Queue (BullMQ on Redis) | Counts of waiting, active, retrying, completed and failed jobs. The last two stop at 200 |
| #localization feed | Messages about phrases and jobs |

## How the AI is kept honest

- **Code checks a translation before it is stored.** A translation is refused if it is empty after trimming spaces, or longer, after trimming, than three times the source plus 20, counted in UTF-16 units. It must keep the same groups of the digits 0 to 9, and the same `{name}` placeholders written with A to Z and underscores. The limit: meaning is not checked, and numbers written as words are not compared.
- **A failed job is retried, then shown as failed.** A job gets three tries with growing waits. Then its cell shows the reason, and a typed edit goes through the same check. The limit: there is no login, so anyone who opens the demo can edit.
- **No model, no invented text.** Without a gateway, phrases outside the glossary fail. The limit: the glossary holds eight phrases.

![The phrase table with a failed cart line and its reason](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/page-translate-snippet-queue/docs/after.webp)

The choice of a queue over translating inside the request is recorded in [a short decision note](docs/adr-001-queue-translation-jobs.md).

## Architecture

```mermaid
flowchart LR
  P[Shop page with snippet] --> A[Node API]
  D[React dashboard] --> A
  A --> R[(Redis: phrases, translations, queue)]
  R --> W[Queue worker]
  W --> G[Built-in glossary]
  W --> M[Model gateway, optional]
  W -->|checked text| R
```

## Stack

| Layer | Choice |
|---|---|
| Server | TypeScript on Node, run directly, with the API and the worker in one process |
| Queue and data | BullMQ 5 and ioredis on Redis |
| Dashboard | React 18, bundled with esbuild |
| Snippet | One plain script file, `public/snippet.js` |
| Translation | A small built-in glossary, then a gateway set by `LLM_GATEWAY_URL` |

## Run it

`package.json` asks for Node 22.18 or later. You need a Redis server, by default on 127.0.0.1:6379.

```bash
npm install
npm run typecheck
npm test
npm run build
npm start   # then open http://localhost:8080
```

## Technical details

- **API:** requests under `/api/v1/` need the header `x-api-key: demo-public-key`, which is public on purpose.
- **Limits:** phrase, job and fault requests refuse a body over 16,384 bytes. One phrase request takes the first 100 entries.
- **Model calls:** `/v1/chat/completions` with no key and no model name. Without a gateway, phrases outside the glossary fail.
- **Data:** kept in Redis. The container starts its own Redis with saving turned off.
- **Tests:** `npm test` covers the check, the glossary and the faults.
- **Not included:** no accounts, no use of the snippet from another site's page, no translation of attributes such as alt text, and no watching for page changes.
