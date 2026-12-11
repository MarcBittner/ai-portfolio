# partial-rebuild-serve-guard

Product pages are rebuilt every night and served from a cache. When the rebuild dies halfway through, the cache has to decide, page by page, what is safe to keep serving before a shopper sees a wrong price. This page takes one rebuild run and makes that call for each page: serve the new build, keep the cached copy, or pull the page. A model may propose the calls; code checks them against one invariant, no served page shows a price the source of truth does not have, and rejects anything that breaks it. Applying is simulated.

**Live:** https://partial-rebuild-serve-guard.demo.tanglement.ai · all data is made up.

## Try this (about three minutes)

1. **The rebuild died 60% of the way through.** Press "Run it". p-101 and p-102 built and match the source: serve them. p-103 failed but its cached copy still matches: keep it. p-104 was never reached and its price changed since the cache was built: pull it. p-105 was never reached, unchanged: keep it.
2. **Built, but from a stale index.** The build says ok, yet p-301 rendered last week's price. The new page is refused and the cached copy, which still matches, is served instead.
3. **Second night in a row.** p-401's cache is 50 hours old, past the 48-hour limit: pulled even though the price did not move.
4. **The price feed is missing.** Nothing can be proven either way, so the page makes no call: freeze the cache and page the owner.
5. **Bad proposals.** Six wrong answers (keep a page whose price changed, ship every page a green build marked ok, serve an expired cache, pull everything, skip a page, decide for a page that does not exist). Each is rejected with the reason.
6. Press **Ask the model first** on any case to see the shared small model propose the calls; code verifies them the same way.

## Why it is built this way

- **The invariant is written as code, not as a policy.** "No served page shows a price the source does not have" is one check every proposal must pass, whoever made it.
- **A green build is a claim.** A page that built is still compared to the source before it is served.
- **Pulling everything is also wrong.** Over-caution takes good pages down, so the rule decides each page and a proposal must match it.
- **No source, no call.** When the truth itself is missing, the honest output is to freeze and page someone.

## Why this fits an AI infrastructure seat

Serving a large page surface that is rebuilt every night has a hard part that is not the rebuild: deciding, after a partial failure, what the cache may keep serving. This demo makes that decision explicit, per page, and backs it with a checkable invariant and tests. Agent output gets the same treatment: a model can propose, and a deterministic gate decides whether the proposal may ship.

## Run it locally

```bash
cd projects/partial-rebuild-serve-guard
pip install -e ".[dev]"
PYTHONPATH=src uvicorn gate.api:app --port 8080
PYTHONPATH=src python -m gate.evaluate      # exits 1 if the gate fails
pytest -q
```

Set `LLM_GATEWAY_URL` to turn on "Ask the model first". Everything else is identical without it.

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page. State is in memory; 256 MB container, `GET /health`, `$PORT`.
- **Rule** (`domain.py`): serve_new if the build is ok and its price equals the source; else keep_cached if a cached copy exists, is at most 48 h old and equals the source; else pull. A missing source abstains.
- **Verifier:** the decision map covers every page and only real pages; no served price differs from the source; no cached copy past 48 h is served; every decision matches the rule (so safe pages are not pulled).
- **Eval:** 11 checks (5 cases incl. one abstain, 6 wrong proposals), `python -m gate.evaluate`.
- **Shared model:** the proposal comes from the shared gateway; the UI labels the tier that answered, and falls back to the deterministic answer when the reply is unusable or fails verification.
