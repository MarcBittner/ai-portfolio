# device-identity-edge-lab

A browser can quietly shorten or drop the cookie a fraud-detection script uses to recognise a returning device. This lab shows how a TypeScript Web SDK keeps one device identifier alive across Safari, Firefox, Chrome, Brave and in-app WebViews, how a first-party reverse proxy on a customer's own domain changes the outcome, and how identifier longevity and churn are measured per browser and integration mode with an alert when a browser change makes it worse.

**Live demo:** https://device-identity-edge-lab-demo.tanglement.ai

## Try it (about 3 minutes)

1. Press **Run SDK**. The SDK reads a cookie, localStorage and IndexedDB, asks the customer's first-party proxy path for a server cookie, picks one identifier and writes it back to every store. The table shows what each store returned. Reload the page and run again: the identifier is the same and the source reads "server cookie + local stores agree". Tick the CHIPS box to request a partitioned cookie.
2. Read the churn matrix. Each cell is new identifiers per 100 visits for 400 simulated devices over 90 days. With script storage only, Safari and iOS WebView mint a new identifier on about 34 of every 100 visits; with the server-set cookie through the proxy it falls to about 3. Third-party loading fails everywhere except Chrome. Hover a cell for median identifier life.
3. Choose **Safari caps server-set cookies at 3 days** and press **Compare**. The proxy modes on Safari and iOS WebView page out; every other cell stays quiet. Try the Brave and Chrome scenarios too.
4. Enter a customer id, pick Cloudflare, Lambda@Edge, Fastly or NGINX and press **Generate**. Each customer gets a different unguessable path for SDK loading and event ingestion. The config maps it to the vendor upstream and strips the cookie `Domain` so the cookie stays first-party.

## What is real and what is modelled

- Real: the SDK (`src/sdk.ts`, served to your browser as JavaScript), its use of cookie, localStorage and IndexedDB with reconciliation and graceful degradation, the first-party identify endpoint with `Set-Cookie`, `Partitioned` and `SameSite=None` for CHIPS, the per-customer path derivation, the four edge configs, the churn and regression maths.
- Modelled: how each browser treats each store. `src/policy.ts` is an editable table (ITP 7-day caps, ETP partitioning, CHIPS, Brave script-cookie cap). It is not measured from real browser builds, and the cohorts are simulated devices with seeded random visit gaps. The "browser change" scenarios are hypotheticals.
- The edge configs are generated text for review. They are not deployed to any CDN here, and the vendor upstream in them is a placeholder host.

## Why it is built this way

- Identity is one id written to several stores and read back by a fixed order, so one store being wiped or capped does not change the id; only losing all of them does.
- The server cookie is set with no `Domain`, from the customer's own host, because that is the form ITP and Brave keep longest.
- Alerts compare churn against the baseline with a floor (1.5 points and 25 %) so noise in a small cell does not page anyone.
- No dependencies at runtime: Node 22 strips types, and the server strips them again to serve the SDK.

## Run locally

```
npm install && npm test && npm start   # http://localhost:8080
```

## Technical details

Node 22.18 or later, TypeScript run directly (type stripping), `node:http` server, `node:test` tests. Endpoints: `GET /health`, `/api/simulate?scenario=`, `/api/alerts?scenario=`, `/api/scenarios`, `/api/edge/config?customer=&platform=`, `/api/edge/path?customer=`, and the demo customer's proxy routes `/p/<token>/sdk.js`, `/identify`, `/e`. The path token is an HMAC of the customer id (`EDGE_SECRET`). The simulation uses a seeded generator, so a given scenario always gives the same table.
