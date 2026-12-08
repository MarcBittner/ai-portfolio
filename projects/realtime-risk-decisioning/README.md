# Real-time risk decisioning

A payment arrives and has to be approved, held or declined in milliseconds. This demo shows one way to
use AI there without letting it move money: rules in tested code decide, and the AI explains decisions
and drafts new rules.

**Live:** https://realtime-risk-decisioning.demo.tanglement.ai

![screenshot](docs/screenshot.png)

## Try it (about 3 minutes)

1. **Account takeover.** It is approved: the live rules have a gap.
2. **Draft and backtest.** The request in plain words becomes a rule, is replayed over 3,000 labelled
   payments, and must pass three release checks. Approve it, then run the takeover again: it is held.
3. **Try a careless rule.** "Decline any payment over 100" is blocked by the release checks.
4. **Prompt injection.** A memo tells the AI to approve. The payment is still declined.
5. **Break a dependency.** The device service times out. Payments it cannot check are held, not cleared,
   and the page shows latency, errors and the alerts an on-call engineer would get.
6. **Audit trail.** Edit an old entry in a copy of the log and verification fails at that entry.

## Why it is built this way

- A model can be wrong or talked into things, so it never produces a verdict.
- An agent may only add a rule that holds or declines. It can never add an auto-approve.
- Nothing goes live without a backtest and a named approver.
- When a dependency fails, the safe default is a human review, and the system says so.
- The page names which model answered, or says that the offline rules did.

All data is invented. Latency in the drill is measured engine time plus a simulated network wait.

## Technical details

Python 3.11, FastAPI, one static page, no database. State is in memory, per browser session.

| File | Job |
|---|---|
| `engine.py` | rules as data, verdicts, fail-safe on missing inputs, backtest and release checks |
| `agent.py` | analyst note and rule drafting, with validators and an offline fallback |
| `ops.py` | outage drill, percentiles, alerts |
| `audit.py` | hash-chained log |
| `evaluate.py` | per-pattern recall, false positive rate, validator cases, regression gate |

Model output is rejected when a note cites a rule that did not fire, states a number that is not in the
facts or contradicts the verdict, and when a drafted rule has an unknown field or operator or drops or
invents a threshold. The note checks are pattern checks: they do not prove every sentence is true.

```
./run.sh setup     # virtualenv
./run.sh serve     # http://127.0.0.1:8047
./run.sh test
./run.sh eval      # offline, exits non-zero if the gate fails
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible endpoint to use a model; without it everything runs offline.

Not covered: a real feature store, streaming ingestion, model-scored risk, authentication, and a durable
audit store.
