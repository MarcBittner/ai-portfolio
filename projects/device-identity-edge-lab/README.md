# Device identity across browsers

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://device-identity-edge-lab-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Node.js](https://img.shields.io/badge/Node.js-339933?logo=nodedotjs&logoColor=white)](https://nodejs.org/)

Fraud checks try to recognise a returning device, but browsers can shorten or drop what
they stored. This lab keeps one device identifier in several places and shows how churn
could differ by browser and setup.

**Live demo: [device-identity-edge-lab-demo.tanglement.ai](https://device-identity-edge-lab-demo.tanglement.ai)**

The device and visit data is made up by a simulation. Browser behaviour is a hand-written table, not a measurement.

![The lab page with the SDK result and the churn matrix](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/device-identity-edge-lab/docs/main.webp)

## Try it

1. Press **Run SDK**. The page shows the chosen identifier and a table with a row for each store. The server row holds the server's answer.
2. Reload the page and press **Run SDK** again. The identifier is the same, marked "server cookie + local stores agree".
3. In the churn table, compare the Safari row. It shows 33.5 new identifiers per 100 visits with script storage and 3 through the first-party proxy path.
4. Choose "Safari caps server-set cookies at 3 days when the proxy is not same-IP" and press **Compare with today's rules**. Four Safari and iOS WebView cells are flagged "page".
5. Keep the customer id "acme-bank", pick **NGINX** and press **Generate** to see that customer's proxy path and configuration.

## What it does

| Part | What it does |
|---|---|
| Run the SDK | Reads a cookie, localStorage and IndexedDB, asks the server for its cookie, and writes one identifier back |
| Which browsers keep the identifier | Churn for six browsers in four integration modes, from 400 simulated devices over 90 days |
| Browser change | Applies a hypothetical rule change and lists the cells whose churn rose enough to raise an alert |
| Edge integration | A proxy path and configuration text for Cloudflare, Lambda@Edge, Fastly or NGINX |

## Why it is built this way

- **One identifier lives in several places.** The server cookie wins, then the script cookie, localStorage and IndexedDB. Clearing only the cookies keeps the identifier. Limit: clearing all of these stores gives a new one.
- **The server cookie is set without a `Domain`.** It stays on the host that served it. Limit: here the proxy path is a route on the demo's own server, so no real proxy is involved.
- **An alert needs a real rise.** Churn must go up by at least 1.5 points and by a quarter of its old value. Such a rise of 5 points or more is marked "page". Limit: the input is a modelled rule table.
- **Each customer gets its own path.** It is derived from the customer id and a secret. Limit: without `EDGE_SECRET`, the secret is a default written in the source, so the path can be computed.

![A browser rule change flagged in the comparison table](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/device-identity-edge-lab/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page and SDK] -->|demo customer's path| S[Node server]
  B --> L[(Cookie, localStorage, IndexedDB)]
  S --> P[Browser rule table] --> M[Seeded simulation] --> A[Alerts]
  S --> E[Edge configuration text]
```

## Stack

| Layer | Choice |
|---|---|
| Server | TypeScript on Node, using `node:http` |
| SDK | TypeScript, with types stripped by the server before it is served |
| Data | A rule table and a seeded simulation, no database |
| Tests | The `node:test` runner |

## Run it

`package.json` asks for Node 22.18 or later; it was tried on Node 22. From the repository root:

```bash
cd projects/device-identity-edge-lab
npm install
npm test
npm start
```

Then open http://localhost:8080.

## Technical details

- **Edge configs:** text to review, not deployed here, with a placeholder vendor host. The Cloudflare, Fastly and NGINX versions include a rule for the cookie domain, which has not been run on those platforms. The Lambda@Edge version has none.
- **Trust:** the server accepts any well-formed identifier that the page sends when there is no cookie, so it is not proof of a device.
- **Cookies:** page scripts can read the server cookie. The CHIPS box adds `Partitioned` and `SameSite=None`.
- **Events:** the server has an events route that keeps the last 200 in memory. The SDK does not send any.
- **Scenarios:** the Brave change, shorter server cookies, flags nothing, because in the proxy modes the table gives Brave no cap on localStorage.
- **Endpoints:** `/health`, `/api/simulate`, `/api/alerts`, `/api/scenarios`, `/api/edge/path`, `/api/edge/config`, `/api/events`, and the demo customer's routes under `/p/` for the SDK, identify and events.
- **Tests:** they cover the path derivation, the cookie rules, the simulation, the alerts and the served SDK. There is no browser test.
