# driving-longtail-slice-trainer

A small driving model is trained on a log set that is about 98% ordinary driving. Its headline accuracy is 98%, and it still misses nearly every hard brake on car cut-ins. This demo shows that gap, lets you open the clips behind it, and then fixes it in two steps while a ship gate checks every slice, not just the average.

**Live:** https://driving-longtail-slice-trainer.demo.tanglement.ai (synthetic data, fixed seed, nothing leaves the page).

## Try this (about 3 minutes)

1. Open the page on the `baseline` recipe. The headline reads 97.9% and the gate says BLOCKED.
2. Read the slice table: `car_cut_in` and `construction_shift` brake on only a small share of the clips that need it. Click a tail slice to read the exact scenes it gets wrong (for example a cone 17 m ahead, closing at 5 m/s, where the model chose "slow").
3. Press `reweight`: every slice counts equally in training. Rare slices improve, one still fails the gate.
4. Press `mine and reweight`: 200 more clips per tail slice are mined from the archive, then reweighted. All four checks pass and the verdict flips to SHIP.
5. Look at the work board under each recipe: failures become tasks for a policy, a world-model and a data engineer, most severe first.

## Why it is built this way

- Averages hide the long tail. A model is judged per slice (scenario type x conditions), and the gate fails on the worst slice.
- The model has two heads on one trunk: a policy (cruise, slow, brake) and a world head that forecasts the gap 2 s ahead. The two can fail separately, and the gate checks both.
- The three recipes change one thing at a time (loss weights, then data), so the effect of each step is visible.
- Every failure is a readable scene with the true action next to the model's, so a team can triage it without a notebook.

## What it does not claim

- It is a tiny numpy network on 11 hand-made features, not a vision-language-action or generative world model, and the scenes are generated from a physical braking rule rather than recorded video. It shows the evaluation and data-balance workflow, not model quality on fleet data.
- The gate limits (tail brake recall 0.85, production-mix accuracy drop 0.02, per-slice drop 0.03, tail gap error 3.5 m) are chosen for this synthetic set.

## Technical details

- Python 3.11, FastAPI, numpy. `src/ltslice/data.py` generates scenarios and labels; `model.py` is the two-head network with Adam and per-sample weights; `evaluate.py` holds per-slice metrics and the gate; `pipeline.py` runs the recipes (cached) and builds the failure list and board.
- Training set: 6,000 clips at 52/45/1/0.5/1/0.5% across six slices. Test set: 200 clips per slice from a different seed. Headline accuracy weights slices by the training mix.
- API: `GET /api/recipes`, `/api/compare/{recipe}`, `/api/failures/{recipe}/{slice}`, `/api/board/{recipe}`, `/health`.
- Runs offline in about 128 MB; each recipe trains in under a second.
- Tests: `pytest` (labelling rule, skew, weighting, gate behaviour, API).
