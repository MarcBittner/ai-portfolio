# grant-payment-mismatch-tracer

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://grant-payment-mismatch-tracer-demo.tanglement.dev

![grant totals that differ between four services](docs/screenshot.png)

A foundation's finance team finds that the board report, the ledger and the awards list show three different totals for the same grants. Each system passes its own checks, so no one team sees the fault. This demo follows every grant through four services, names the point where the amount changed, and replays the year with the fix. All data is invented.

The first load can take a minute while the demo wakes up.

## Try it

1. Click **G-102 Community Food Pantry**. The trace shows $45,000.00 awarded and $60,000.00 scheduled, marked *changed here*.
2. Tick **Rebuild the schedule from the newest award version**. G-102 now matches and the banner reads **3 of 5 grants do not reconcile.**
3. Tick the other three boxes. The banner reads **All 5 grants reconcile.**
4. Press **Run 200 replays**. It reports **200 of 200 replays reconciled.**
5. Untick **Post each payment once** and press **Run 200 replays** again. Most replays now fail, and it names one and the grant it left wrong.

## Why it is built this way

- The comparison runs outside the four services, because each service's own check passes while the totals disagree. One SQL query lines up their rows by grant.
- Each fix sits at the boundary where the amount changed and has a short decision record (what, why, cost), so the next engineer can see why it is there.
- A fix is only trusted after shuffled and repeated messages. The single ordered walk would hide faults that depend on delivery order.
- Money is held in whole cents as integers, and leftover cents from a split are handed out one by one.

## Technical details

- Java 21, Spring Boot 3.3 REST API, H2 in-memory SQL database created per request, so visitors do not share state.
- React 18 and TypeScript, built with Vite and served by the same application.
- The four services are modules in one process that exchange in-memory messages.
- Tests: JUnit for each fault, each fix, the 200 replays and the API; Vitest for the screen's totals and marking. Both run in CI.
- Not included: a real message broker, separate deployments, sign-in, saved data.

```sh
docker build -t grant-payment-mismatch-tracer . && docker run -p 8080:8080 grant-payment-mismatch-tracer
```
