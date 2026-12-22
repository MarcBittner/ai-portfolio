# event-booking-checkout-incident-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://event-booking-checkout-incident-desk-demo.tanglement.dev

![checkout incident desk with the cause found and the fix tested](docs/screenshot.png)

A site that sells event tickets, hotel stays and tours suddenly stops completing payments. Money is stuck, and some travellers may already have paid. This desk finds the cause, tests the fix before it ships, and finishes the stuck bookings without charging anyone twice. All bookings and payment companies are invented.

## Try it

1. The page opens on **A new checkout release**: an alert, 60 stuck bookings and the money they are worth.
2. Press **Find root cause**. **Release 2.15 breaks group bookings** holds. The other causes are rejected, with their numbers.
3. Press **Run the test**. One stuck booking fails on release 2.15 and passes on 2.14.
4. Press **Roll back checkout to release 2.14**, then **Recover stuck bookings**. The alert clears and **Charged twice** stays 0.
5. Set **Incident** to **A payment provider timing out**. Repeat **Find root cause**, **Run the test** and **Route new charges to Harbor Pay**. Untick **Check the old provider before retrying**, press **Recover stuck bookings**, and 80 travellers are charged twice. Press **Start over**, repeat with the box ticked, and none are.

## Why it is built this way

- A suggested cause is only accepted if the data supports it: it must cover at least 90% of failures and leave other bookings unaffected. A plausible wrong answer, from a person or a coding assistant, is rejected the same way.
- The fix button stays disabled until the failing booking has been replayed, and the server refuses a fix the data does not support.
- A timeout means "unknown", not "failed". Each payment provider only remembers its own charges, so recovery asks the first provider before trying another.
- A language model may word the incident update. Code checks that the success rate and stuck count survive and that no other percentage appears. Otherwise the fixed template is used, and the screen says which.

## Technical details

- TypeScript throughout: React 18 front end, Node 22 with an Express REST API, SQLite through the built-in `node:sqlite` with parameterised SQL.
- `src/pricing.ts` holds the release bug, `src/gateway.ts` the two payment stand-ins, `src/analysis.ts` the cause checks, `src/platform.ts` recovery.
- `/health` for probes, `/metrics` for response counts by status class, and one JSON log line per API call.
- Each page load gets its own incident. The last 40 are kept in memory and all are lost on restart.
- Tests (`node --test`, run in CI): the pricing bug, accepted and rejected causes, safe and blind retry, fail-then-pass proof for both incidents, the model check, and the HTTP flow.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible server. Without it the template is used.
- Not included: real payment providers, sign-in, rate limits, a deployment pipeline for the releases it rolls back.

```sh
docker build -t event-booking-checkout-incident-desk . && docker run -p 8080:8080 event-booking-checkout-incident-desk
```
