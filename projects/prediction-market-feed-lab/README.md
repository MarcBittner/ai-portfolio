# Prediction-market feed lab

A small Java service that does the unglamorous core of a trading backend: it takes market data from three venues that all speak differently, turns it into one clean format, watches it for faults, backtests a cross-venue trade on it, and uses a language model to triage the alerts. The data is synthetic and fictional.

Live: https://prediction-market-feed-lab.demo.tanglement.ai

## Try it (about 3 minutes)

1. **Run the 3-venue feed.** About 1,600 raw events come in as cents, decimal strings and American odds. The table shows a raw line next to its canonical form, and the faults that were rejected (crossed book, dollars sent as cents, price out of range, repeated sequence number).
2. **Click "AI triage" on a ghost-quote alert.** Code sets a policy action. The model reads the alert and proposes one of three actions. It can escalate the policy action but never lower it, and anything it says outside the allowed set is dropped. A halt waits for your Approve click, and every step lands in the audit log. The tier label shows which model answered; the shared free fallback is a small CPU model and says so.
3. **Read the backtest.** The same strategy run on every quote shows a profit that includes a ghost quote no venue would fill. With the monitor guard that profit disappears.
4. **Eval and speed.** The detector eval compares alerts to the faults the generator injected, per fault class. The speed button compares a naive rescan with an indexed, per-market parallel backtest and checks the results are identical. The model button runs four context cases where a fixed table of actions is wrong. The small fallback model gets 1 of 4; the page shows that rather than hiding it.

## Why it is built this way

- Prices are integer basis points and money is integer basis-point-contracts, so a parallel run and a naive run give the same answer to the last digit.
- The model never decides. Code owns the action set, the floor, the approval gate and the audit log.
- The eval labels come from the generator that injects the faults, not from the detector, so the eval can fail.

## Technical details

- Java 21, JDK only: `com.sun.net.httpserver`, own small JSON reader, no framework or database. State is in memory and rebuilt from a seed.
- `Normalizer` handles three formats; `Monitor` runs in event time (stale feed after 30 s, ghost quote when a mid is more than 15 points from the de-vigged sportsbook consensus); `Backtest` is a cross-venue arbitrage with fees, a minimum net edge and a position limit; `Triage` calls the shared LLM gateway (`LLM_GATEWAY_URL`) with a one-line `ACTION|reason` contract.
- In production this maps to Postgres for tick and fill storage and GCP for the feed handlers; the demo keeps the same stages without them.
- Endpoints: `GET /health`, `/api/run`, `/api/eval`, `/api/bench`, `/api/eval-model`, `/api/audit`, `POST /api/triage`, `/api/decide`.
- Tests: `Tests.java` (about 100 checks, dependency-free) runs inside `docker build` and in the `projects-ci` job. Run locally: `javac -d out $(find src/main/java -name '*.java') && cp src/main/resources/* out/ && javac -cp out -d out-test src/test/java/lab/Tests.java && java -cp out:out-test lab.Tests`.
- Deploy: `Dockerfile` (temurin 21, non-root, `-Xmx140m`, `$PORT`), `oracle.conf` 256 MB.
