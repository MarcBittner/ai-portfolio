# Ad request latency SLO board

![A slow ad request traced to the platform cause behind it](docs/screenshot.png)

A latency SLO board for an ad decision service running on Kubernetes. An ad request has about 100 ms before the player gives up on it, so this board answers three questions when ad requests get slow: is it worth paging someone, where did the time go (the audience cache, the bidders, the campaign rules, or CPU quota on the pod), and does the proposed platform change really fix it?

**Live:** https://ad-request-latency-slo-board.demo.tanglement.ai · traffic, campaigns and bids are invented.

## Try it (about three minutes)

1. The page opens on **A cache pod restarted during a node upgrade**. The error budget is burning fast enough to page. The slow requests miss the audience cache, and the cluster events show the cache pod was evicted with no PodDisruptionBudget.
2. Press **Add a PodDisruptionBudget and warm a cache replica**. The request drops back under 100 ms with the same audience segments, and the manifest change is shown. Type a name and approve it.
3. Press **One demand partner got slow**. Every request waits for the slowest bidder. Capping the wait at 60 ms passes only because 200 replayed auctions keep at least 97% of the revenue.
4. Press **A config push dropped the targeting index**. Campaign selection evaluates all 40,000 line items. Indexing them picks the same line item from about 670.
5. Press **Slow with no slow span**. Every span is fast, but 100 ms is covered by no span at all: the pod is CPU throttled. Removing the CPU limit passes; every other fix is rejected.
6. Press **A three-minute spike** (nobody is paged), then **Run the eval** and **Show the alert rules**.

## Why it is built this way

- **Page on error budget burn.** A one-hour and a five-minute window have to agree, so a short spike that the autoscaler absorbs stays quiet.
- **Follow the time to a platform object.** "Ad serving is slow" is not something anyone can fix. A pod without a disruption budget, a partner's timeout or a CPU limit is.
- **Time no span covers is evidence too.** CPU throttling never shows up as a slow span. It shows up as a gap, which is why the trace and the throttling metric are read together.
- **Try the fix before believing it.** A fix passes only if the answer holds (same segments, same line item, revenue kept) and the slow request gets back inside the target. The other three fixes are rejected for the same incident.
- **Code decides, a model comments.** The optional model reads the same trace. If it disagrees with the span timings, the page says so and ignores it.

## Run it

```bash
pip install -e '.[dev]'
pytest -q
uvicorn adslo.api:app --port 8080
```

## Technical details

- Python 3.11, FastAPI, one static page. No external services are required. Deployed as a small container with `GET /health`.
- `adserver.py` is the ad decision request being watched and emits spans: parse, audience cache, campaign selection, bidder fan-out, VAST render. The cold cache is a real replay of skewed device traffic into an empty cache. Campaign selection really evaluates 40,000 line items, with or without a country/device index. Each bidder fan-out runs a real second-price auction. Latency is a fixed cost per unit of work, so results repeat exactly; it is not a benchmark. Load figures (req/s, pod count) are labels on synthetic traffic.
- `slo.py` holds the SLO (99% under 100 ms), the multiwindow burn rate and Prometheus rules for the burn and for CFS throttling. `attribute.py` reads only the slow traces and measures time above normal per stage. `trial.py` applies each fix and checks the answer: segments for the cache, the winning line item for the index, revenue over 200 replayed auctions for the bidder cap.
- The kubectl events, config diff and throttling metric lines are simulated text. The manifest changes (PodDisruptionBudget, readiness probe, Helm values set through Terraform) are what would ship.
- `python -m adslo.evaluate` replays five injected faults ten times each with different requests. Because the faults are injected, this checks that the rules tell them apart, not how they do on unseen faults.
- The model is reached through an OpenAI-style gateway set by `LLM_GATEWAY_URL`. Without it everything else works and the page says no model answered.
