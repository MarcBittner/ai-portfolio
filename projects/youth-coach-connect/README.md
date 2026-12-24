# Youth Coach Connect

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://youth-coach-connect.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=white)](https://react.dev/)

A young person asks for a mental health coach from their phone, often on a weak signal.
This demo shows how that request is retried without being stored twice, what staff see and
how an on-call engineer handles a bad release.

**Live demo: [youth-coach-connect.demo.tanglement.ai](https://youth-coach-connect.demo.tanglement.ai)**

All people and messages are invented.

![A phone screen beside the staff coach queue](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/youth-coach-connect/docs/main.webp)

## Try it

1. Turn on **Simulate poor signal** and press **Ask for a coach**. The phone says it took 2 tries and was saved once.
2. In the **Coach queue**, press **Send reply**. The reply appears on the phone.
3. Open **On-call** and press **Turn on release 2.4.0**. Turn off **Simulate poor signal**, choose **Sleep** and press **Ask for a coach**. The phone keeps the message as not sent, and On-call shows a page, the error rate and the failures in its log.
4. Press **Roll back to 2.3.0**, then **Send saved message** on the phone. The message is delivered and the queue lists it once.

**Reset demo** starts again.

## What it does

| Part | What it does |
|---|---|
| Talk to a coach | Topic, message, send button, poor signal switch and crisis number |
| Coach queue | Requests with urgent ones first, and a reply box |
| On-call | Release switch, error rate, p95 time, stopped duplicates and event log |

## Why it is built this way

- **A retry does not make a second request.** The phone makes one key for each press and reuses it on retries, and the server answers a repeat with the first request. The limit: pressing **Ask for a coach** again makes a new request.
- **Risk wording moves a request ahead of non-urgent ones.** A fixed pattern sets the order, not a model. The limit: it knows a few English phrases and is not a clinical screen.
- **The crisis number stays on the phone screen.** It does not depend on a send working. The limit: the page has to load and reach the server first.
- **The event log leaves out message text.**

![The on-call screen during the bad release](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/youth-coach-connect/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Phone screen] --> O[Outbox with retries]
  O --> S[Node server]
  W[Staff web app] --> S
  S --> C[Request rules and health]
  C --> M[(Memory, one desk for each session)]
```

## Stack

| Layer | Choice |
|---|---|
| Phone screen | React Native components, shown with react-native-web |
| Staff app | React, TypeScript, bundled by esbuild |
| Server | Node's built-in `http` module |
| Data | In memory |
| Tests | The Node test runner, with `tsc` for type checks |

## Run it

Tested with Node 20.20. The last command serves on port 8080.

```bash
npm ci
npm test
npm run build
npm start
```

## Technical details

- **Release 2.4.0:** it has a planted fault. It expects a language field that the phone does not send, so new requests fail.
- **Alert:** On-call shows a page when sends fail during the bad release. Rolling back clears the samples.
- **Care requests:** the topic Finding ongoing care goes to a Care Navigator, other topics to a Coach.
- **Limits:** a queue holds 30 requests and the server keeps 500 sessions.
- **Privacy:** there is no sign-in, and data is lost when the server restarts.
- **Not included:** a database, real alert delivery and an iOS or Android build.
