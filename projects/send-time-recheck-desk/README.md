# Send-Time Recheck Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://send-time-recheck-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)

A lending app texts members when a repayment is due. The list of who to text is built hours
before the texts go out. By then some members have repaid or replied STOP. This demo checks
each member again at the moment of sending. When the text provider stops answering halfway,
it finds out who already has the text before it sends the rest.

**Live demo: [send-time-recheck-desk-demo.tanglement.dev](https://send-time-recheck-desk-demo.tanglement.dev)**

All members, phone numbers, times and events are invented. No real text is sent.

![The list after the recheck, with each held text and its reason](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/send-time-recheck-desk/docs/screenshot.png)

## Try it

1. Open the page. 14 repayment texts are queued from a 6:00 AM list, and three members have changed since. Press **Recheck against live data**.
2. The heading says 7 of 14 texts would be wrong. The **Why** column gives the reason for each one: 6 are held and 1 has an old amount.
3. Press **Draft wording with AI** if you like. The page says whether a model wrote the text or the standard wording stays, and why.
4. Press **Send**, which now reads "Send 8 texts". The provider times out on purpose. All 8 show **Unknown**, and two more members change.
5. Press **Retry safely**. The heading says 7 members were texted once and 0 twice. A red box shows what sending all 8 again would have done. **Reset sample data** starts over.

## What it does

- **Recheck against live data** shows which texts are still right, and changes nothing else.
- **Draft wording with AI** asks a model for the text, then checks the answer in code.
- **Retry safely** settles a send that got no answer.
- **Counters for this run** shows sends, timeouts, lookups and held texts.

![After the retry: who already had the text, who got it now, who was held](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/send-time-recheck-desk/docs/detail.png)

## Why it is built this way

- **The rules run again inside the send.** A list or an open tab can be hours old, so the send does not trust the recheck screen. The limit: a change that lands after the provider has the text is too late, and the page says so.
- **A timeout is recorded as unknown, not as failed.** A plain send is refused until the retry has settled it. The retry asks the provider which texts it has, then rechecks the other members. The limit: this needs a provider that can look a text up by its key.
- **The message key is the campaign plus the phone number.** Two profiles with one phone, or two attempts, share a key and lead to one text. The limit: this relies on the provider refusing a key it has seen, as the stand-in here does.
- **A model may write the wording, but code decides.** Code fills in the amount and the date. It rejects a draft with its own numbers, a link, a blocked word or no STOP line. The limit: a word list does not catch bad tone, so a person should still read it.

## Architecture

```mermaid
flowchart LR
  B[React page] -->|visitor id| E[Express server]
  E --> C[Campaign in memory]
  C --> R[Send-time rules]
  C -->|batch and lookup by key| P[Stand-in text provider]
  E -->|wording only| G[Model gateway, optional]
  G --> K[Wording checks] --> C
```

## Stack

| Layer | Choice |
|---|---|
| Page | TypeScript, React 18, built with Vite |
| Server | TypeScript on Node 22, Express |
| Tests | Vitest |
| Package | One Docker image |

## Run it

Needs Docker, or Node 22.

```bash
docker build -t send-time-recheck-desk .
docker run --rm -p 8080:8080 send-time-recheck-desk
```

Without Docker:

```bash
npm ci
npm test
npm run build
npm start
```

Then open `http://localhost:8080`.

## Technical details

- **State:** each browser tab has its own campaign, held in memory. A reload keeps it, a server restart clears it. The server keeps 300 campaigns and drops the one unused for longest.
- **Model:** set `LLM_GATEWAY_URL` to a gateway that speaks the OpenAI chat format and needs no key or model name. With no gateway, no answer within 20 seconds, or a rejected draft, the standard wording stays.
- **Answers:** a provider timeout is 424 and an unsafe send is 409. Both carry the current state, so the page can recover.
- **Monitoring:** `/health` answers 200. `/metrics` gives the counters of all visitors since the server started, as plain text.
- **Tests:** the send-time rules, the timeout, a second timeout during the retry, the wording checks, separate visitors and the HTTP answers.
- **Not included:** sign-in, a real provider, a database, delivery receipts from phone networks, a schedule for texts held by quiet hours, a mobile app, and browser tests.
- **Rules:** quiet hours, the weekly limit and the STOP handling are examples, not legal advice.
