# autonomous-research-cockpit

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Autonomous research agents are only useful if you can trust what they report. This is a small cockpit for a fleet of agents that hypothesize, run experiments and claim wins, with a reviewer that replays every claim on fresh data before it reaches the leaderboard.

**Live:** https://autonomous-research-cockpit.demo.tanglement.ai

## What you see

Four simulated research agents work on a small ML problem: predict a noisy target from three inputs. Each one proposes a model (which feature groups to add on top of a baseline, and how much to regularise), runs it on a few random train/validation splits, and claims a win if it beats the baseline. Two of them take the cheap path and test on one split; two use three. Two explore at random; two refine the best claim so far. Over six rounds the fleet makes 24 attempts and 13 claims.

The page opens on the two leaderboards side by side. On the left is what the agents claimed, ranked by the gain they measured. On the right is the same list after the reviewer replicated each claim on 24 splits the agent never saw. Seven of the 13 claims do not survive. Several of them looked good: a gain measured on one lucky split that disappears on fresh data. Click any row to open its evidence trace: the seeds, the per-seed scores against the baseline, the interval on fresh data and the verdict.

## Try it in three minutes

1. Read the two leaderboards. Find a claim that sits high on the left and is marked **rejected** on the right.
2. Open it. The agent saw a positive gain on its own seeds. On fresh seeds the 95% interval reaches zero or below.
3. Press **Ask the analyst**. A real model, through a shared gateway, writes two sentences from the evidence only. If it states a number that is not in the evidence, the page replaces its answer with a template and says so.
4. Under **Be the scientist**, tick the feature groups yourself (the true process uses sin terms and the x2*x3 interaction on top of the baseline) and run it. Then try piling on cubed terms with a tiny alpha and watch it fail review.

## Why it is built this way

- Many agents testing many ideas will find "wins" that are noise. The cost of that grows with the number of experiments, so the check has to be a separate step with data the claimant did not use.
- The reviewer is code, not a model. A model writes the note afterwards; it does not decide the verdict.
- Every claim carries an evidence id, its seeds and its per-seed scores, so a reader can follow a number back to the runs that produced it.
- The agents are simulated and their search is deterministic, so the page is free to run and reproducible. The experiments (ridge regression on synthetic data) are real computations, not canned results.

## Technical details

- Python 3.11, FastAPI, numpy. Problem and reviewer in `src/cockpit/sim.py` and `fleet.py`; model calls in `llm.py` through an OpenAI-style gateway set by `LLM_GATEWAY_URL`.
- Baseline: linear terms plus x2*x3. Candidate: ridge regression on chosen feature groups, 50 training and 40 validation points per seed, scored by R² on the validation points.
- A claim needs a positive paired gain on the agent's own seeds. The reviewer uses 24 fresh seeds (disjoint from the agent's), the same seed for candidate and baseline, and requires the lower end of the 95% interval of the mean paired gain to be above zero.
- Endpoints: `GET /api/problem`, `/api/run`, `/api/claim/{id}`, `POST /api/note`, `/api/experiment`, `GET /health`.
- Tests: `pytest -q` (reviewer logic, seed disjointness, determinism, grounding check, API).
- Container: `Dockerfile`, port from `$PORT`, 384 MB.
