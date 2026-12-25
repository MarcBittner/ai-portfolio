# Phone request concierge: turn a call into a booked service

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://phone-request-concierge.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Node.js](https://img.shields.io/badge/Node.js-339933?logo=nodedotjs&logoColor=white)](https://nodejs.org/)
[![GraphQL](https://img.shields.io/badge/GraphQL-E10098?logo=graphql&logoColor=white)](https://graphql.org/)

An older adult phones and asks for a ride, a meal or a prescription in ordinary words.
This app reads the call, asks for what is missing, and books a provider. Where there is a
second provider, it tries that one when the first fails.

**Live demo: [phone-request-concierge.demo.tanglement.ai](https://phone-request-concierge.demo.tanglement.ai)**

All callers, places and providers are invented.

![A call read into fields, with the booking result](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/phone-request-concierge/docs/main.webp)

## Try it

1. The first call is loaded. Press **Book it**. Each field shows how it was found, and a provider is booked.
2. Tick **Rides A** on the provider board and press **Book it** again. The second attempt books another van.
3. Untick it. Pick **Wheelchair ride** and **Book it**: a wheelchair van is booked. Pick **Ride, no time given**: the app asks when.
4. Pick **Fall (safety path)**: a person takes over. Pick **Instructions inside the call**: the ride is booked by the same rules as any other.
5. Press **Run the day** for the reliability table. Open the **Eval** tab for the per field results.

## Screens

| Screen | What it does |
|---|---|
| Walkthrough | Sample calls, the fields read, the booking attempts and the simulated day |
| API | A GraphQL query you can edit and run, and the REST routes |
| Eval | Rule results on 13 labelled calls, safety rows and gates |

## How the AI is kept honest

- **Rules read the call first.** A model is asked about gaps, and it does not overwrite a field the rules found. A time or place it gives is matched against the call loosely, so a wrong word, part of a word or bare punctuation can pass.
- **A missing field stops the booking.** A service, a day or time, and an address are needed, and for a ride a destination. The app asks, except on an emergency.
- **Listed emergency phrases go to a person.** A call with a phrase such as "I fell" or "chest pain" in its first 1,200 characters is not booked. Other wordings, such as "she fell", pass.
- **The model's note gets a rough number check.** It can be dropped for an unknown number or a missing full stop, but a wrong number can still slip through. The code's own facts are shown above it.

![The simulated day with and without failover](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/phone-request-concierge/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Page] --> S[node:http server]
  C[GraphQL client] --> S
  S --> X[Rule reader]
  X -->|gaps only| M[Model gateway]
  X --> D[Dispatcher with failover]
  S --> Y[Simulated day]
```

## Stack

| Layer | Choice |
|---|---|
| Web | Plain HTML and JavaScript |
| Server | TypeScript on Node, `node:http`, `graphql` |
| Model | An optional chat completions gateway set by `LLM_GATEWAY_URL` |
| Tests | The Node test runner and an offline evaluation |

## Run it

Needs Node 20. On Node 22 the `npm test` script fails as written.

```bash
npm ci
npm test
npm run eval
npm run build
npm start   # http://localhost:8080
```

## Technical details

- **Booking:** up to three attempts across the providers that can serve the request. A wheelchair ride goes to wheelchair vans. If every attempt fails, the call is handed to a person.
- **Circuit breaker:** it opens after three failures in a row. It carries across requests in the simulated day; each booked call starts with a fresh one.
- **Simulated day:** 400 requests from a fixed seed, with one ride provider down for three hours. The goal is 99% booked.
- **Repeats:** a short call id sent again with text, after the first call has finished, returns the stored result.
- **Data:** calls are kept in memory with no limit or sign-in, and `GET /api/calls` returns what is stored to anyone. Do not type real details.
- **Not included:** telephone audio, real providers and a database.
