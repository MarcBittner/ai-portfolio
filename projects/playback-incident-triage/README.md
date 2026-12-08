# playback-incident-triage

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

A working demo of how a video-infrastructure team finds out why playback got worse for some users. Playback events from mobile and web players go into an ingest service. Code finds which slice of the fleet is bad (platform, SDK version, CDN edge, rendition, codec, customer) and which release lines up with the start. A model then drafts the note to the customer's developer.

**Live:** https://playback-incident-triage.demo.tanglement.ai

All data is synthetic: 6,000 playback events over 12 hours, with three faults planted in them.

## Try this (about 3 minutes)

1. Press **Send sample stream**. 6,200 events arrive, 200 of them delivered twice and 150 late. The service keeps 6,000 and says how many it dropped.
2. Three incidents appear. Open each one:
   - a slow first frame on one SDK version, which lines up with that SDK's release;
   - rebuffering on one edge and one rendition, which lines up with a transcode ladder change;
   - decoder errors for one customer on one platform and codec, which lines up with that customer turning the codec on.
3. Each one shows the numbers against the rest of the fleet and a recommended fix class: **focused** (one customer's configuration, ship now) or **durable** (the SDK or delivery stack, add a gate so it cannot recur).
4. Press **Draft customer note**. The shared model gateway writes two sentences from the evidence. The page shows which model tier answered; a small fallback model is labelled as one.
5. At the bottom, post the same event twice. The second time it is counted as a duplicate and dropped.

## Why it is built this way

- **Code finds the cause, a model explains it.** The search, the metric, the start time and the fix class are deterministic. The model only phrases the note, and its answer is discarded if it does not use the evidence.
- **Slices, not fleet averages.** An overall bad rate of a few percent hides a fault that is 100% on one SDK version.
- **Smallest slice that explains it.** The search picks the slice that covers the most remaining bad sessions with the fewest dimensions, removes them, and repeats. It stops when no slice is over 40% bad.
- **Release log next to the evidence.** A cause that starts the hour a change shipped is shown with that change.
- **Idempotent ingest.** Delivery is at-least-once, so the event id is the key: a retry or a replay cannot double count.

## Run it

```bash
pip install -e ".[dev]"
uvicorn playback_triage.api:app --port 8080
playback-triage        # prints the incidents from the sample
pytest -q
```

## Technical details

- Python 3.11, FastAPI, in-memory store standing in for PostgreSQL; the ingest contract (id as idempotency key, late events kept, malformed rejected, batch cap 500) is the same.
- `events.py`: seeded event generator, deploy log, `Store`. `analysis.py`: slice search up to three dimensions, minimum 25 events and 40% bad, greedy cover. `llm.py`: gateway client with tier label and a topic check.
- Bad session: error present, first frame over 2,500 ms, or rebuffering over 1,000 ms.
- Container: non-root, `$PORT`, `GET /health`, 256 MB.
