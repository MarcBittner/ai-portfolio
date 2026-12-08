# marketing-incrementality-readout

A marketing team spends money on several channels and asks two questions: did this channel actually cause extra sales, and where should the next dollar go? Ad platforms answer the first one generously (they count buyers who would have bought anyway). This demo answers it the careful way, on synthetic data, and then has a model explain the result in plain language while code checks every number the model writes.

**Live:** https://marketing-incrementality-readout.demo.tanglement.ai (synthetic data; no real customers or spend).

## Try this (about 3 minutes)

1. The page opens on a **geo-holdout test**: ten regions get a streaming-video campaign, ten are held out. The page shows the lift, the extra revenue, the return per $1 with its range, and the ad platform's own claim next to it. The real lift is there, but it is smaller than the platform says, and the range includes break-even.
2. Press **Write the readout**. A model drafts three sentences for a non-statistician. If any number in the draft is not in the analysis, the draft is thrown away and the page shows the code-written text instead, saying so. The page also says which tier answered; a small fallback model is labelled as small.
3. Switch to **Branded search ads**. The platform claims 6.4 per $1; the holdout finds no lift. The same buyers would have come anyway.
4. Switch to **Podcast sponsorship, small test**. Eight regions, four weeks: the page says the test cannot see lifts below about 5%, so "no effect" would be the wrong conclusion.
5. In section 2 press **Fit the model**. A marketing-mix model estimates each channel's next-dollar return with a range and proposes a reallocation at the same total budget, with the share of refits that agree the gain is positive.
6. In section 3 press a sample question ("Should we move budget from search to video?"). The model picks a method; code validates the pick. Ask the before/after question and code flags it as not decision-grade, because it has no control group.
7. In section 4 press **Run the eval**: coverage of the true lift, false-positive rate on regions with no real lift, channel ranking by the mix model, and a check that the number guard rejects invented figures.

## Why it is built this way

- **Code decides, the model narrates.** Lift, ranges, p-values, returns and the reallocation come from tested code. The model only writes the explanation and suggests a method.
- **Every number in the model's text is checked** against the numbers in the analysis. A mismatch means the draft is rejected and shown as rejected. The check covers numbers, not wording: a small model can still compare them badly, so the page says so and shows the code's own cards and finding above the draft.
- **Honest about a small model.** The free fallback model is slow and loose with numbers; the page labels which tier answered and why a template was used.
- **Ranges, not points.** Marketing decisions get made on point estimates; the page shows how wide the range is and whether it crosses break-even.
- **Known weak spot, stated.** The mix model overstates paid search when search spend follows demand. The eval shows the error; the holdout test is the check.

## Run it

```
pip install -e '.[dev]'
pytest -q
PYTHONPATH=src uvicorn readout.api:app --port 8080
```

Set `LLM_GATEWAY_URL` to a gateway that serves `/v1/chat/completions`. Without it the page uses code-written readouts and rules for the method pick, and says so.

## Technical details

- Python 3.11, FastAPI, numpy; one static page with hand-written SVG charts and no front-end build step (a React/TypeScript front end would be the next step for a real product). Container listens on `$PORT`, `GET /health`, 256 MB, no database.
- `geo.py`: synthetic weekly revenue for 8 to 20 regions (log-normal size, shared weekly shock, per-region drift, 3% noise), matched-pair assignment by size. Estimate: per-region change of mean revenue (post vs pre), treated minus control. p-value by label permutation (2000 shuffles); 95% range by bootstrap within each arm; return per $1 = effect x treated pre-period revenue / spend. Minimum detectable lift: (z 0.975 + z 0.8) x sd x sqrt(1/n_t + 1/n_c). Verdicts: pays back, lift but payback unproven, underpowered (minimum detectable lift above 4%), no lift.
- `mmm.py`: weekly revenue from baseline demand (trend plus annual cycle) plus three channels with geometric adstock and x/(x+half) saturation. Fit: ordinary least squares with trend and seasonal controls, negative channel coefficients dropped and refit, decay and half-saturation per channel chosen by coordinate descent on a 13-week holdout. Ranges: 60 refits on residual bootstrap with the transforms fixed. Reallocation: 1% steps from the lowest to the highest next-dollar return, each channel kept within 50% to 150% of current spend.
- `assistant.py`: gateway call with `x-visitor-id`, a 110-token readout and an 8-token method pick. `unsupported()` extracts every number from a reply and requires a match (within 3%, also as thousands) with a number in the facts text. The method pick must name exactly one valid option or the rules decide.
- `evaluate.py`: 60 geo draws with the planted 4.5% lift (CI must cover it at least 88% of the time; real lift detected at least 80%) and 60 draws with no lift (false positives at most 12%); 20 mix-model draws (video ranked first at least 85%); a fixed set of good and invented replies for the number guard.
- Limits: all data is synthetic and generated from the same functional forms the model fits (adstock, saturation); a real series would be messier. Model calls are capped at 12 per visitor.
