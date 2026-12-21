# post-training-run-orchestrator

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

The control layer a research team needs under model post-training: how supervised fine-tuning, reinforcement learning and on-policy distillation runs are scheduled across GPU workers, what happens when a worker dies, and how every run and model checkpoint stays tracked and reproducible. It runs on a simulated 16-GPU cluster, so you can break things and see the cost.

**Live:** https://post-training-run-orchestrator.demo.tanglement.ai. Stage times, faults and loss curves are synthetic; no GPU is used.

## Try it in three minutes

1. **Find the bottleneck.** Pick reinforcement learning and press **Run synchronous**. Eight rollout GPUs generate, the reward is computed, then eight learner GPUs update, and each stage waits for the one before. The slowest rollout sets the step time, so the report names stragglers as the bottleneck. Press **Run overlapped**: rollout generation of the next batch runs while the learner works on the last one. Turnaround drops by about a third and goodput GPU use rises from 35% to 55%. The cost is that the learner trains on rollouts one policy version old, and the reward curve shows it. Try distillation too: the teacher model's inference is the extra stage.
2. **Break a worker.** A worker dies at step 42 of 60. With no checkpoints the run restarts from step 0 and recomputes 42 steps; with a checkpoint every 10 it recomputes 2. Either way the final curve matches a fault-free run exactly. **NaN loss** is caught by a guard, the poisoned batch is quarantined and the run rolls back. **Sweep checkpoint interval** averages crashes at seven different points of the run and shows the trade between write cost and lost work.
3. **Tracking and reproducibility.** The run table shows each config, dataset version and curve hash; the lineage table links every model checkpoint to its parent. **Replay** re-executes a stored run from its config and confirms an identical result.

## Why it is built this way

- Utilisation is counted as goodput: GPU time that ends up in the finished run. Recomputation after a fault, idle waits and communication do not count, so a fault shows up as lost throughput rather than hiding in a high busy percentage.
- A run is a pure function of its config and seed. That is what makes recovery checkable (the recovered curve must equal the clean one) and replay meaningful.
- The bottleneck message comes from rules over measured stage times, not from a model.

## Run it

```bash
cd projects/post-training-run-orchestrator
pip install -e ".[dev]"
uvicorn ptrun.api:app --port 8042      # open http://127.0.0.1:8042
pytest -q
```

## Technical details

- **Simulator** (`sim.py`): per step, stage durations come from a seeded generator. RL and distillation rollouts are lognormal per worker on 8 GPUs, so the step waits for the maximum. Synchronous wall time is the sum of stages; overlapped is `max(rollout, rest)` after a first step that fills the pipeline (for fine-tuning, overlap hides data loading). Learner and teacher stages use 8 GPUs, fine-tuning uses 16.
- **Faults:** worker loss costs half a step, 30 s heartbeat detection, 45 s replacement and 15 s checkpoint load, then replays from the last checkpoint. NaN loss is detected at the end of the step, costs the load, and replays. Checkpoint writes cost 12 s each and block the run.
- **Tracking** (`api.py`): runs are keyed by a hash of their config, held in memory per session (40 runs, 300 sessions). Dataset versions are a hash over a 64-shard manifest. Model versions are `run/step-N` with the previous checkpoint as parent.
- Loss and reward curves are formulas plus seeded noise, not training. Constants are in `sim.py`.
