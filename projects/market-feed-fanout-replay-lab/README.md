# market-feed-fanout-replay-lab

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

A small market-data feed service you can watch working. A synthetic exchange feed is fanned out to every connected browser over WebSockets. Each tick carries a sequence number. If a client falls behind, the server drops its oldest ticks, says exactly which sequence range was lost, and serves that range again on request. A latency panel shows delivery time per tick. On top of the feed, a model turns plain-English questions into feed queries that code checks and runs, and writes plain notes about data faults.

**Live:** https://market-feed-fanout-replay-lab.demo.tanglement.ai. All prices are synthetic, for six invented symbols.

## Try it in three minutes

1. The page opens on the live feed: about 50 ticks a second, and delivery p50 and p99 in microseconds for your connection and for every subscriber.
2. Press **Stall my connection 3 s**. The server keeps publishing; your small queue overflows. The events panel reports the exact dropped range, your client asks for a replay, the replayed ticks arrive (shown in amber) and "missing in my window" returns to 0. The latency chart shows the spike from ticks that waited in the queue.
3. Open **Ask the feed**. Press the first sample: the question becomes a JSON query, the page shows who read it (model or rules) and which tier of the shared model gateway answered, and code runs it over a fixed 6,000-tick session. *Where did FLUX look choppy?* is a paraphrase the rule reader declines, so the model has to read it. *Buy 500 shares of ACME at market* is refused: the feed is read-only.
4. Open **Data quality**. Detectors find five faults injected into the session (a crossed quote, a 40% price spike, a symbol that goes silent, a duplicated sequence number, a timestamp five seconds in the past), each tied to a sequence number. **Explain** asks the model for a status note; if the note states a number that is not in the facts, the template is shown and the page says so. **Evidence** shows the raw ticks.
5. Open **Eval** for the offline scores and the regression gate.

## Why it is built this way

- Sequence numbers and replay are what let a feed lose data safely. A slow consumer is not allowed to stall everyone else, so it loses ticks, but never silently.
- Code decides, the model reads and narrates. The model only proposes a query as JSON. Metrics, fields and symbols come from a closed list, numbers are non-negative, and a rule reader checks the model's reading. If they disagree, the rule reading wins and the page says so. The model is only trusted alone when the rules cannot read the question.
- Order requests and unknown symbols are refused before any model is asked.
- Honest labels. The shared gateway tries free hosted models, then a small CPU model. The page shows which tier answered and when the template or the rule reader was used instead.
- The eval and tests never call a model.

## Run it

```bash
cd projects/market-feed-fanout-replay-lab
pip install -e ".[dev]"
uvicorn feedlab.api:app --port 8047      # open http://127.0.0.1:8047
pytest -q
python -m feedlab.evaluate --write       # rewrites eval-report.md, exit 1 if the gate fails
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible gateway to enable the model paths.

## Technical details

- **Hub** (`hub.py`). Publishing assigns the next sequence number and appends to a ring buffer of 5,000 ticks (100 s at 50 per second). Each subscriber has a bounded asyncio queue (64 by default); when full, the oldest item is dropped, a counter increments, and the dropped range is recorded as `[first dropped, latest published]` so the subscriber can request that range. Replay reads the ring and reports `truncated` if the requested start has already left it. Delivery latency is measured from publish to the moment the sender writes the frame, kept as the last 4,000 samples per subscriber and globally; percentiles are by sorted index.
- **WebSocket** (`api.py`, `/ws`). Query parameters: `symbols`, `cap` (8 to 256), `from_seq` for resuming after a reconnect. Client messages: `replay {from_seq,to_seq}` and `stall {ms}` (capped at 5 s; it pauses this connection's sender, which is how the demo makes a slow consumer on demand). Server messages: `hello`, `tick`, `gap`, `replay_info`. At most 40 subscribers.
- **Ticks** (`ticks.py`). Seeded random walks for six symbols. `session()` builds 6,000 ticks with five faults at fixed sequence numbers and returns the ground truth; the duplicate does not shift later sequence numbers.
- **Detectors** (`quality.py`). Crossed quote (bid above ask), spike (20 percent or more against the previous last of the same symbol), silent symbol (largest sequence gap at least 12 times the symbol's median gap), duplicate sequence, timestamp more than 1 s behind the running maximum.
- **Ask** (`ask.py`). A pydantic `Spec` with a closed metric list (last, max, min, avg, count, vwap), fields (last, bid, ask, spread, size), validated symbols and non-negative windows. The model call asks for JSON only with 90 tokens; the first JSON object in the reply is parsed and validated. The rule reader handles direct phrasings and refusals. `execute` filters the session and computes with `math.fsum`; the result carries the first and last sequence it covered and the sequence of the extreme.
- **Explain** (`explain.py`). One call of 70 tokens with the finding's facts; the reply is kept only if it names the symbol and every number in it is in the facts.
- **Eval** (`evaluate.py`, report in `eval-report.md`). 15 labelled questions in three classes (direct reading, refusal, paraphrase left for the model) and the five injected faults. The data is synthetic and written alongside the rules, so it shows the harness and the regression gate working, not accuracy on a real feed.
- **Limits.** Python and asyncio, not a production message broker: no persistence, one process, the ring is in memory. UI is Vue 3 served as a vendored file, with no build step. A production fan-out would sit behind a managed WebSocket tier with a durable log (Kafka or similar) as the replay source; this shows the sequencing and recovery contract.
