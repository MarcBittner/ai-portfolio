# Prediction-market feed lab

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://prediction-market-feed-lab.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Java 21](https://img.shields.io/badge/Java-21-ED8B00?logo=openjdk&logoColor=white)](https://openjdk.org/)

A trading system takes prices from venues that each write them differently, and one bad price can
show a profit that is not there. This lab turns three feeds into one format, flags the faults,
tests a trade across venues and lets you ask a language model about each alert.

**Live demo: [prediction-market-feed-lab.demo.tanglement.ai](https://prediction-market-feed-lab.demo.tanglement.ai)**

The venues, markets and prices are all synthetic.

![The three feeds normalized, with rejected lines and alerts](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/prediction-market-feed-lab/docs/main.webp)

## Try it

1. Press **Run the 3-venue feed (seed 7)**. It reads 1593 raw lines written as cents, decimal strings and American odds, and shows raw lines beside their common form or the reason for rejecting them.
2. Press **AI triage** on a GHOST_QUOTE alert. You see the policy action, the model's proposal and the final action. If a halt is proposed, press **Approve halt**; the **Audit log** records both steps.
3. Read the backtest. The profit without the guard includes a trade against a ghost quote. With the monitor guard that part is gone.
4. Press **Detector eval**, then **Backtest speed (naive vs indexed)**. The first compares alerts with the injected faults; the second runs the backtest two ways and reports whether the results match.
5. Press **Run the model on 4 context cases**, where a fixed table of actions is often wrong. In the run for this page the small fallback model got 1 of 4.

## What it does

| Part | What it shows |
|---|---|
| Normalize the feeds | Raw lines, their common form, and rejected lines by class |
| Monitor and AI triage | Alerts with a policy action and the model's view |
| Backtest: guarded vs unguarded | Profit and trades with and without suspect quotes |
| Eval and speed | Detection per fault class, timing and the model cases |
| Audit log | Triage results and approvals or rejections, loaded after you act |

## How the AI is kept honest

- **The model can raise an action but not lower it.** Code sets the policy action for each alert kind, and the stronger of the two is used. The limit: a raise from dropping to resubscribing is applied without approval.
- **Only three actions can come out of a reply.** The limit: an action named inside a sentence such as "do not" still counts.
- **A halt that triage proposes waits for a person.** Its triage card shows an **Approve halt** button, and nothing is recorded as applied until someone decides. The limit: the halt is simulated, and after a reload the button is gone.
- **The eval can fail.** Its labels come from the generator that injects the faults, not from the detector. The limit: the detector was written for these same fault types.

![The backtest and the eval table](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/prediction-market-feed-lab/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  G[Seeded feed generator] --> N[Normalizer] --> M[Monitor]
  M --> B[Backtest]
  M -->|alert| T[Triage] --> L[LLM gateway, if set]
  T --> A[Approval and audit log]
  G -->|labels| E[Eval]
  M --> E
```

## Stack

| Layer | Choice |
|---|---|
| Language | Java 21, JDK only |
| Server | `com.sun.net.httpserver` |
| Page | One HTML file with an inline script |
| State | In memory |
| Model | LLM_GATEWAY_URL (optional) |

## Run it

You need JDK 21. From this folder:

```sh
javac -d out $(find src/main/java -name '*.java')
cp src/main/resources/index.html out/
javac -cp out -d out-test src/test/java/lab/Tests.java
java -cp out:out-test lab.Tests
java -cp out lab.Server
```

Then open http://localhost:8080. Without LLM_GATEWAY_URL, triage returns the policy action alone.

## Technical details

- **Monitor.** It works on the time stamps in the data. A kx or pm feed is flagged stale when an accepted line from another venue for its market comes more than 30 s after its last accepted one.
- **Backtest.** Buys on one venue and sells on the other when the two quotes are within 30 s, both are new since the last trade and the edge covers a 1.5 point fee plus 1 point, up to 300 contracts per market. Money is held as integers.
- **Endpoints.** `GET /health`, `/api/run`, `/api/eval`, `/api/bench`, `/api/eval-model`, `/api/audit`, and `POST /api/triage`, `/api/decide`.
- **Tests.** A dependency-free checker in one file, run in CI and inside the image build.
- **Speed.** Timings depend on the host, and the parallel run is not always faster.
- **Not included.** A database, real venue connections or real orders.
