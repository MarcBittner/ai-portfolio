# creator-sample-approval-gate

Brands that sell through creators get a steady stream of requests for free samples, and every approval costs a product and a commission promise. This page takes a brand's written sample policy and one creator's numbers (followers, 30-day sales, how many past samples were actually posted about, category, engagement, budget left). A model proposes approve, decline or review; code applies the five rules to the numbers and rejects a decision, a rule list or a commission tier that the rules do not give. Sending the decision is simulated.

**Live:** https://creator-sample-approval-gate.demo.tanglement.ai · all data is made up.

## Try this (about three minutes)

1. **A strong fit.** Press "Run it": no rule fires, approve, commission 18% (the $1,000 to $5,000 tier). Press the send button.
2. **Big following, never posts.** 90,000 followers, but 1 post out of 6 samples: rule R2 declines. Under "Bad proposals" press *Approve a big account that never posts* to see it rejected.
3. **Few followers, real sales.** Under the follower floor but over the sales floor, so R1 does not fire and the creator is approved at 15%. *Decline on followers alone* is rejected.
4. **Good creator, budget nearly gone.** $10 left, a sample costs $24: review, not decline.
5. **Two triggers at once.** Wrong category (decline) and low budget (review): decline wins. *Send the double trigger to review* is rejected.
6. **Private profile.** No numbers, so the page abstains and says what to ask the creator for.
7. Press **Ask the model first** on any case to see the shared small model propose the call.

## Why it is built this way

- Rule order and thresholds are the brand's, written down; a model that is persuaded by a large follower count would approve the sample collector.
- Review is its own outcome so that a budget problem is never reported to the creator as a verdict on them.
- A commission tier is a promise to a creator; it is computed, not generated.

## Run it locally

```bash
cd projects/creator-sample-approval-gate
pip install -e ".[dev]"
PYTHONPATH=src uvicorn gate.api:app --port 8080
PYTHONPATH=src python -m gate.evaluate      # exits 1 if the gate fails
pytest -q
```

Set `LLM_GATEWAY_URL` to turn on "Ask the model first". Everything else is identical without it.

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page. State is in memory; 256 MB container, `GET /health`, `$PORT`.
- **Rules** (`domain.py`): R1 to R3 decline, R4 and R5 review, decline beats review; commission tiers by 30-day sales; inclusive boundary at $5,000.
- **Verifier:** the rule list, the decision and the commission must each equal the recomputed value.
- **Eval:** 11 checks (6 cases incl. one abstain, 5 hand-made wrong decisions), `python -m gate.evaluate`.
- **Shared model:** the proposal comes from the shared gateway; the UI labels the tier that answered, and falls back to the deterministic answer when the reply is unusable or fails verification.
