# ad-copy-flag-tracer

A compliance flag on an ad is only useful if the reviewer can see where it came from and trust that the same ad gets
the same answer next week. This app reviews ad copy for a card issuer, an airline and a wellness brand with a router
and specialist agents. Every flag shows the rule and its version, the policy section behind it, the logic that fired,
and the closest decision a reviewer made before. Reviewer decisions become eval cases, and a release gate blocks any
rule change that makes one rule worse.

**Live:** https://ad-copy-flag-tracer.demo.tanglement.ai (all brands, ads and rules are fictional).

![A credit card ad with four traced flags](docs/screenshot.png)

## Try it (about three minutes)

1. **The page opens on a credit card ad** with four flags. Each one highlights the words that fired, names the rule
   (for example `FIN-APR v2`), its policy section, what the ad is missing, and the closest prior reviewer decision.
2. **See the routing.** The comparison and health agents were skipped, and the page says why.
3. **Open the wellness drink ad.** "Guaranteed delivery" is flagged, and the closest prior decision on that rule was
   *dismissed*: a shipping promise is not a promised result. Dismiss it too.
4. **Release gate.** "Drop 'prevents'" cuts false alarms but now misses a disease claim: blocked. "Roll the rate rule
   back to v1" is blocked the same way. "Exempt shipping promises" fixes the false alarm you just dismissed: ship.
   Uphold the delivery flag instead and the same change is blocked by your own decision.
5. **Translate a written rule.** Sample 1 is read by code from its quoted terms. Sample 2 has no quotes, so ask the
   model. Either way the result is tested on one ad that must be flagged and one that must pass before it can be used.

## Why it is built this way

- **Code decides, the model translates.** Flags come from compiled rules that give the same answer every time. The
  model only turns a written rule into trigger and required words, and words not in the rule text are dropped.
- **A flag is traceable to three things:** the rule version, the policy section it was written from, and a prior
  example with its verdict.
- **Rules are logic paths a person can read:** "if a sentence says X and the ad lacks Y, flag it". A new rule is
  accepted only when it behaves correctly on its own examples.
- **Agents are routed, and skips are shown.** A skipped agent is a place a miss can hide, so the reason is on screen.
- **The gate is per rule.** A change that helps on average can still stop catching one kind of claim.
- **Reviewer feedback is the training signal.** Each upheld or dismissed flag becomes a labelled case and a precedent
  for the next similar sentence.

## Technical details

Python, FastAPI, one static page. Reviews and feedback are held in memory per browser and reset on restart.

| File | What it does |
|---|---|
| `rules.py` | Eight compiled rules across three industries, the router and the agents |
| `reviews.py` | Reviews with the trace for each flag, nearest-precedent lookup, reviewer feedback |
| `evaluate.py` | 28 labelled ads scored per rule, three proposed changes, the release gate |
| `llm.py` | Rule translation: quoted-term reader, or the shared model gateway; both tested on examples |
| `data.py` | Sample ads, prior decisions, labelled cases |

The model call goes to the shared free model gateway (`LLM_GATEWAY_URL`); the page shows which tier answered.

Limits: the rules are patterns, so paraphrases get through. The labelled ads were written alongside the rules, so the
eval guards against regressions and does not measure accuracy on unseen copy. Precedent matching is word overlap, not
embeddings. The policies are invented and are not legal advice.

```bash
pip install -e ".[dev]"
pytest -q
PYTHONPATH=src python -m adtrace.evaluate
PYTHONPATH=src uvicorn adtrace.api:app --port 8080   # set LLM_GATEWAY_URL for the model
```
