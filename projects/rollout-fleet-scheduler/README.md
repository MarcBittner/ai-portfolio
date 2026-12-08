# rollout-fleet-scheduler

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

A small scheduler for the unglamorous part of model training: generating rollouts (agent episodes that produce the data an RL or distillation run learns from) on a pool of GPU workers that can be taken away at any moment. You pick a workload and how often spot GPUs get preempted, then compare six ways to run it: a fixed pool, an autoscaled pool, checkpoint resume, and hedging of slow stragglers. The page shows time, cost, wasted GPU seconds and how many rollouts were lost for good.

**Live:** https://rollout-fleet-scheduler.demo.tanglement.ai. It is a simulation: every number comes from a small model of the fleet, not from real GPUs.

## Try it in three minutes

1. Keep **RL rollouts, long tail** and **storm** (6 preemptions per GPU hour). Read the six policies. Restarting from scratch on a preempted spot worker loses rollouts and wastes thousands of GPU seconds; on-demand never loses one but costs more than twice as much.
2. Click **auto-spot**, then **auto-spot-ckpt**. Same pool, but resuming from a 60 second checkpoint cuts the lost GPU time by roughly three quarters and no rollout is lost.
3. Switch the workload to **Distillation rollouts, uniform**: every rollout is about the same length, so the pool drains evenly and the straggler tail disappears.
4. Pick a goal and press **Ask the advisor**. The model reads the six options and answers with a letter. Code checks the pick against the simulated numbers: it is rejected if it misses the deadline, budget or zero-loss requirement, and it is compared with the true optimum. A rejected or missing model answer is replaced by the code's pick, and the label says so.
5. Press **AI note on selected run** for a two sentence summary. It is shown only if every number it states is in the run's facts.
6. Scroll to **Eval**: known-answer checks on the simulator and on the judge.

## Why it is built this way

- Research speed on a training platform is mostly queueing, preemption and cost, so the demo makes those the controls and the evidence.
- The scheduler is deterministic (seeded preemption times), so every result can be reproduced and every claim in the eval table can fail.
- The model chooses and phrases; code decides what is acceptable. A model that picks a configuration that misses the deadline gets rejected on screen, not trusted.
- The tier that answered (free model, small CPU model, or offline template) is always shown.

## Technical details

- Python 3.11, FastAPI, one static page, no database; state is rebuilt on start.
- `sim.py`: one-second tick simulation. Workers: 90 s startup, billed per second (60 s minimum), spot $0.90 and on-demand $2.80 per GPU hour (toy figures), seeded exponential preemption times per worker. Rollouts: up to 4 attempts, restart or resume from the last checkpoint (a checkpoint write costs 3 s per interval). Autoscaler: every 30 s sizes the pool to running plus queued work within bounds, and drains workers idle for 45 s. Hedging: when the queue is empty, a rollout running over 240 s gets a duplicate on an idle worker; the first to finish wins and the other's work counts as lost.
- `plan.py`: three goals (cheapest within 50 minutes, fastest within $12, zero loss with least waste), feasibility, optimum, and the judge verdicts `optimal`, `feasible-not-optimal`, `infeasible`, `unparseable`.
- `llm.py`: shared gateway client (`LLM_GATEWAY_URL`). Pick uses at most 8 output tokens; the note is accepted only if its numbers are a subset of the facts.
- `evaluate.py`: 22 checks (conservation of rollouts, determinism, checkpoint savings, hedging, autoscaling, judge optimum for every goal and scenario). `python -m rolloutsched.evaluate`.
- Endpoints: `/api/config`, `/api/compare`, `/api/run/{policy}`, `/api/advise`, `/api/narrate`, `/api/eval`, `/health`.
- Not modelled: NCCL or interconnect effects, multi-GPU jobs, real GPU memory, warm image caches, spot price changes.
- Tests: `pytest -q`. Deploy: `Dockerfile`, listens on `$PORT`, 192 MB.
