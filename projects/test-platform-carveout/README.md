# test-platform-carveout

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://test-platform-carveout-demo.tanglement.dev

![service boundary screen](docs/screenshot.png)

A company that runs software testing with a network of testers has one application and one database for test cycles, devices, bug reports and payouts. Splitting it can lose a bug report or stall a release. This demo shows what breaks under a chosen split, moves bug reports out without losing any, and triages them with AI that fails in a known way. All data is invented.

## Try it

1. On **1. Service boundaries**, read **3 things break with this split**. Then set **Release readiness** to **Bug service** in the **Runs in** column. The count becomes 4, and each row names the pattern that fixes it. Open **Decision record for this split**.
2. Open **2. Safe cutover**. Tick **Bug service is down**, press **File 10 bug reports**, then **Switch reads**. It is refused: 10 reports are missing and 10 events are waiting.
3. Untick **Bug service is down**, tick **Deliver every event twice**, press **Run the relay**, then **Switch reads**. Reads move to the bug service, with 10 repeats ignored and nothing lost.
4. Press **Start over**. Choose **Direct call after saving**, tick **Bug service is down**, press **File 10 bug reports**. **Updates lost for good** reads 10.
5. Open **3. AI bug triage**. Press **Has personal data**, then **Triage with AI**: email, card and phone are removed before the model sees them. Press **Hostile report** and triage again: the model is not called. Press **Payment bug**, choose **Too slow** under **Break the model on purpose** and triage: rules answer instead.

## Why it is built this way

- Couplings are read from the SQL each operation runs, not drawn by hand, so the picture cannot drift from the statements.
- Events are written in the same transaction as the bug report. An outage delays them instead of losing them.
- Reads move only when both copies match, because a split that cannot be checked cannot be trusted.
- Keyword rules set the lowest severity the model may give. A model can raise a payment crash, never talk it down.

## Technical details

- TypeScript throughout. Node HTTP API, React 18 front end built with Vite, SQLite through better-sqlite3.
- The monolith and the bug service are two separate in-memory databases in one process. A real split would put a broker or queue between them.
- Triage: redaction with a card checksum, injection screen, timeout, answer shape check, severity floor, and a circuit breaker that opens after three failures for 30 seconds.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. Without it, rules answer and the screen says so.
- Tests (Vitest, run in CI): the SQL against the schema, boundary analysis, outage and repeat delivery, redaction, fallbacks and the HTTP routes.
- Not included: sign-in, cloud infrastructure, persistence. Data resets on restart and visitors share it.

One command to run it:

```sh
npm ci && npm run build && npm start
```
