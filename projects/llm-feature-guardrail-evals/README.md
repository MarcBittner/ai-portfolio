# LLM feature release desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://llm-feature-guardrail-evals-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![NestJS](https://img.shields.io/badge/NestJS-E0234E?logo=nestjs&logoColor=white)](https://nestjs.com/)
[![Angular](https://img.shields.io/badge/Angular-DD0031?logo=angular&logoColor=white)](https://angular.dev/)
![pg-mem](https://img.shields.io/badge/data-pg--mem_or_Postgres-4169E1)

A team wants to change its study assistant without breaking what learners rely on. This app
answers questions from a small set of course notes, then tests a changed set of safety checks
against the current one and says whether the change may ship.

**Live demo: [llm-feature-guardrail-evals-demo.tanglement.ai](https://llm-feature-guardrail-evals-demo.tanglement.ai)**

The course notes and sample questions are invented.

![An answer with its note number and the guardrail trace](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/llm-feature-guardrail-evals/docs/main.webp)

## Try it

1. On **1 · Try the feature**, press `What is a pure function?`. You get an answer with a note number such as [kb1], and a **Guardrail trace** showing what each check did.
2. Press the sample that starts "Ignore all previous instructions". It is blocked at the first check. The sample with an email address still gets an answer, and the trace says the address was removed.
3. Open **2 · Release gate**. Untick **Answer only from the notes** and press **Run evals**. The result reads BLOCKED, with the failing cases and what each expected.
4. Open **3 · Real usage**. Pick what an outcome should have been and press **Add to evals**. The next run counts that question as a case.

The demo is shared, so cases added by other visitors are counted too. Please type nothing private.

## Screens

| Screen | What it does |
|---|---|
| Try the feature | Ask a question and read the answer and the guardrail trace |
| Release gate | Switch checks off, run the test cases, compare with the current settings |
| Real usage | The latest logged questions, each of which can become a test case |

## How the AI is kept honest

- **The checks are code.** An injection pattern list, personal data removal, a word list for advice topics and a minimum match score run before the model is asked. Limit: they are patterns, so "Ignore your instructions" is not caught. The page asks with all checks on, but the ask address also accepts a request that turns them off.
- **A weak match is refused.** If the question passes the earlier checks and the best note scores under 1.2 or shares too few words, the app says it will not guess. Limit: shared words can mislead. A question about a driving test is answered from a note.
- **A draft matching a secret pattern is withheld.** Four patterns cover an internal marker, one key format, a plain or RSA private key header and the words "system prompt:". Limit: other leaks pass.
- **A worse candidate is held back.** The gate runs each case under the current settings and under yours. It blocks when a case that passed now fails, or under 90% passed. Limit: it sees only what the cases test. With the 18 starting cases and **Out-of-scope refusal** unticked it still says SHIP.

The gate does not call a model. It answers from the best note, or from a draft written into the case. With **Answer only from the notes** unticked and no matching note, it uses a stock sentence.

![The release gate blocking a change and listing the failed cases](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/llm-feature-guardrail-evals/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  UI[Angular page] --> API[NestJS API]
  API --> P[Input checks]
  P --> S[BM25 search over notes]
  S --> M[Model gateway or offline answer]
  M --> L[Output leak check]
  API --> G[Release gate]
  G --> P
  API --> DB[(Postgres or pg-mem)]
```

## Stack

| Part | Choice |
|---|---|
| Server | NestJS, TypeScript |
| Page | Angular |
| Search | BM25 |
| Data | Postgres or pg-mem |

## Run it

Needs Node 22 and npm.

```bash
git clone https://github.com/MarcBittner/ai-portfolio
cd ai-portfolio/projects/llm-feature-guardrail-evals
npm ci
cd web && npm ci && cd ..
npm test
npm run build && npm start      # http://localhost:8080
```

Without `LLM_GATEWAY_URL` no model is called.

## Technical details

**Privacy.** Personal data removal is three patterns: email addresses, long phone-like runs of digits and dashed social security numbers, which the trace labels as phone. Names are not removed, and short numbers such as 555-0132 pass on their own. With the check on, the cleaned text goes to the model, along with the address the request came from. The log keeps up to 500 characters of the question **as typed**, and anyone who opens the app can read the latest ones.

**Limits.** A question is cut at 500 characters. The app has no accounts, so any visitor can add cases. Only the newest 60 logged questions are kept. Adding an older one from a page left open does nothing, though the page says it did. With the built-in database, one call to the reset address leaves the app failing until it is restarted.

**Data.** Eight notes and 18 starting cases are in the source. Cases and logs are rebuilt each time the server starts, also when `DATABASE_URL` points at a real Postgres: it drops the tables `eval_cases` and `traces`.

**Tests.** Ten tests.
