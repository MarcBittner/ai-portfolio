# Page translation: snippet, queue, dashboard

A store adds one script tag to its page. The snippet finds the visible text, sends it to an API, and a queue of background jobs translates it. One click later the page changes language in place, and a dashboard shows every phrase, who translated it, and what failed.

**Live demo:** https://page-translate-snippet-queue.demo.tanglement.ai (all data is made up)

## Try it (about three minutes)

1. The page on the right collected its own phrases through the snippet. Press **Translate to Spanish**, then **Show page in Spanish**. The page changes in place.
2. Tick **Provider times out on the first try** and translate German. The first attempt of each job fails, the queue retries it, and the table shows attempts 2.
3. Tick **Provider drops a placeholder** and translate French. The cart line loses its `{count}`. The validator refuses it three times and the job lands in failed. Press **edit**, put the placeholder back and save.
4. Press **Add a new line to the page**, then translate Spanish again. The new line is not in the glossary, so a language model translates it and the table says so. A translation that breaks a placeholder is refused the same way.

## Why this fits Localize

The Senior Full Stack Product Engineer role covers the Dashboard (React), the Library snippet that translates a page in place, the Public REST API and the BullMQ translation jobs, with machine translation and LLM providers. This demo is those four pieces in miniature, plus an ADR on queueing, and the retry, validation and failed-row editing a translation queue needs.

## What it is built around

| Piece | What it does |
|---|---|
| Library snippet (`public/snippet.js`) | Plain JavaScript. Collects text, keeps placeholders such as `{count}`, swaps text in place, leaves anything untranslated in English. |
| Public REST API (`src/server.ts`) | Node.js and TypeScript. API-key header, JSON, size limits. Collect phrases, queue jobs, deliver translations, edit one. |
| Job queue (`src/queue.ts`) | BullMQ on Redis. One job per phrase, three attempts with growing waits, failed list, a feed line when a batch finishes. |
| Providers (`src/mt.ts`) | A glossary stands in for a machine translation service; a language model handles phrases the glossary lacks. Each translation records which one wrote it. |
| Dashboard (`web/app.tsx`) | A React single-page app over the same API. |

## Why it is built this way

- **The provider proposes, code decides.** Whatever wrote a translation, `validate` checks placeholders, numbers, length and emptiness before it can be delivered.
- **Retries for what is temporary, a stop for what is not.** A timeout is retried. A translation the validator refuses ends in failed with its reason, and a person can fix it.
- **Untranslated is not broken.** The snippet shows the original text rather than a blank or a key.
- **Honest labels.** If a model answered, the row says which. If none answers, the job fails instead of inventing text.

The decision to queue instead of translating inside the request is in [docs/adr-001-queue-translation-jobs.md](docs/adr-001-queue-translation-jobs.md).

## Technical details

- Node 22.18 or later (runs TypeScript directly), BullMQ 5, ioredis, React 18 bundled with esbuild.
- The container starts a local Redis (no persistence, 64 MB cap) and the server. `GET /health` answers 200.
- Language model: `LLM_GATEWAY_URL` (OpenAI-compatible). Without it the model path reports "no model configured".
- API: `x-api-key: demo-public-key` (public on purpose; the demo has no real data). `GET /api/v1/status`, `POST /api/v1/phrases`, `POST /api/v1/jobs`, `GET /api/v1/translations?lang=es`, `PUT /api/v1/translations/:lang/:id`.
- Tests: `npm test` (validator, providers, fault behaviour). The Docker build runs typecheck, tests and the bundle.

```bash
cd projects/page-translate-snippet-queue
npm install && npm run build
redis-server --daemonize yes && npm start
```
