# credit-alert-posting-desk

A credit and identity monitoring pipeline for one day of bureau events. Bureaus deliver at least once, so the same event arrives more than once, the same inquiry arrives from three bureaus with the creditor spelled three ways, and some events cannot be posted at all. The pipeline gives every delivery exactly one disposition, posts each fact to the consumer once, survives a crash between posting and acknowledging, and proves it with a reconciliation report. The AI writes the consumer's message and the on-call brief; code decides everything and checks the AI's words before anyone sees them.

1. **Run the day's feed.** 20 deliveries from three bureaus become 8 alerts: 5 deliveries are the same fact from another bureau (merged into the existing alert as a source), 3 are retries of an event already processed, 1 is a score move under the 15-point threshold, 3 are held with a reason (unknown consumer, no creditor, a date after today).
2. **One fact, one alert, one message.** Draft the consumer's message for any alert. The model writes it from the facts code gives it; code rejects a draft that states a number it was not given, names another consumer, or says "fraud" or promises an action the product does not take, and shows the rejected draft with the reason.
3. **Break it.** Replay the whole feed: nothing new is posted. Then crash the process after it posts an alert and before it acknowledges the event, and resume from the last acknowledged offset. With keyed posting the alert id is a hash of the fact, so the retry finds its own alert. With naive posting (a counter id, duplicates caught only through the ack log) the same consumer is told twice.
4. **Reconciliation report.** Five checks over the whole run: every delivery has one disposition, every event id is resolved, no fact has two alerts, each consumer is told once per fact, every alert traces to acknowledged events. The naive crash fails two of them, which is the point: the report catches the double post before the next run. The model writes a two-sentence brief for the on-call engineer; code rejects a number that is not in the report.
5. **Offline eval** of all of the above, with expected outcomes written by hand.

Everything is fictional and bundled in the app. Nothing real is read or sent.

**Live:** https://credit-alert-posting-desk.demo.tanglement.ai (model-written text uses the shared free gateway and is labelled with the tier that answered).

## Try this (about three minutes)

1. **Run the pipeline.** 8 alerts from 20 deliveries; read the "Why" column for the merged, retried, suppressed and held rows.
2. In the alert list, the Northwind Bank inquiry for Avery K. lists all three bureaus. Press **Draft message** on it, then on Sam T.'s score drop of 42 points.
3. **Replay the whole feed**: alerts stay at 8. **Crash, keyed posting**, then **Resume**: still 8, every check passes. **Crash, naive posting**, then **Resume**: 9 alerts, and the report fails "one alert per fact" and "one notice per fact".
4. **Write the on-call brief** after the naive run: it says which checks failed and that sending must stop.
5. **Run the eval.**

## Run locally

```bash
cd projects/credit-alert-posting-desk
./run.sh setup
./run.sh eval        # offline, prints the eval table, exit code is the gate
./run.sh serve       # http://127.0.0.1:8074
./run.sh test
```

Set `LLM_GATEWAY_URL` to the shared gateway for model-written text; without it the same places use templates and say so.

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page. One container, `$PORT`, `GET /health`, no database, 256 MB; state is in memory, one pipeline per `x-session` header (50 kept).
- **Pipeline (`pipeline.py`):** a fact's fingerprint is consumer, alert type, normalised subject (case, punctuation, `N.A.`/`LLC`/`Inc` suffixes, street abbreviations) and reported date. Order of decisions per delivery: event id already acknowledged (redelivery), invalid (held, with the reason), score delta under threshold (suppressed), fingerprint already posted (merged, bureau added as a source), else post. Posting writes the alert and its notification; acknowledging writes the event id and advances the offset. A crash is injected between the two.
- **Keyed vs naive:** keyed uses `AL-` + the first 8 hex of SHA-256 of the fingerprint as the alert id, so posting is an upsert and the retried event finds its alert. Naive uses a counter and a fingerprint index that is only updated on acknowledge, which is the window the crash lands in.
- **Reconciliation (`reconcile`):** counts per disposition and per bureau, alert and notification totals, and the five checks. The checks read the stored alerts and outbox, not the pipeline's own counters.
- **Text checks (`words.py`):** the consumer message may only contain numbers that appear in its facts (amount, points, dates, address numbers), must name the reported subject unless it is a score change, may not name another consumer, and may not claim fraud or a freeze, lock, closure or dispute. The brief may only contain numbers from the report and must say a check failed if one did. A rejected draft falls back to a template and the page shows both.
- **Eval (`evaluate.py`, `truth.py`):** 20 expected dispositions, 8 alerts, the three-bureau merge, replay idempotency, keyed crash safety, the naive double post, the exact pair of checks that catch it, 4 bad messages rejected and 1 good one accepted. `truth.py` is written by hand and the core modules never import it.
- **Honest labels:** the gateway reports the tier that answered; `fallback` and `offline` are shown next to the text.
- **Tests:** `tests/` covers normalisation, the held reasons, counts, the merge, replay in both modes, crash and resume in both modes, the mid-crash report, the text validators, the API flow, session isolation and the gateway tiers.
