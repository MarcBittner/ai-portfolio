# rl-env-platform

![rl-env-platform](docs/screenshot.png)

A run registry and job runner for reinforcement-learning environments. You queue a training job on an environment domain, the platform records which environment code, trainer revision and held-out dataset produced the result, and you compare runs slice by slice. A change that makes any slice worse is blocked by a gate that names the slice.

**Live:** https://rl-env-platform.demo.tanglement.ai

## Try this (about three minutes)

The registry opens with four runs already trained, so every button works at once.

1. Click **1. Compare tuned vs the new candidate**. The new candidate is no better overall (0.75 against 1.00 success), and only the `lava` slice changed. The config diff shows one line: the reward the trainer used for lava.
2. Click **2. Explain the difference (AI)**. A model writes a short explanation from the registry's numbers. Code then checks every number in that text against the registry and rejects the text if it states one that is not there. The label says whether the model or the code-written fallback answered, and which model tier it was.
3. Click **3. Run the regression gate**. It is blocked and names `lava`. The same check exists on the command line: `rlenv gate` exits 1.
4. Click **4. Replay a failed episode**. The candidate walks straight into lava: in training it was paid +2.0 for that (a sign error in reward shaping), and the held-out evaluation uses the true reward.
5. Click **5. Queue a job with a worker fault**. The first attempt fails on purpose, the runner retries, and the job log shows both attempts.
6. Click **6. Reproduce the candidate run**. The run is trained again from its stored config and seed, and the result hash matches the stored one.

Below the guided path you can queue your own job (pick a domain, a preset, a seed and an episode count). Submitting the same config, seed, environment version and dataset again does not train twice: the job points at the existing run, unless you tick **force**.

## Why it is built this way

- **An environment domain is one class.** It declares its slices, actions and a `make(slice, seed)` method. The trainer, evaluator, registry and gate know nothing about a specific domain. The demo ships two: a grid world (open, maze, lava, slip) and support-ticket triage (outage, account, billing, security). Adding a third is one class and one registry entry.
- **A result is only comparable if its provenance is recorded.** Each run stores the environment source hash, the trainer revision, the dataset id, the seed and the full config, and a hash of the result. Re-running reproduces it to the digit.
- **Slices, not one score.** The candidate's overall score drops by a quarter, but the useful fact is that exactly one slice went from 1.00 to 0.00. The gate checks every slice and the overall return.
- **Code decides, the model narrates.** The model only phrases the explanation. Numbers come from the registry, and text that states a number the registry does not hold is thrown away.
- **Reliability is part of the demo.** Jobs have states, attempts, retry with backoff for transient faults, idempotent submission and a log. `/metrics` exposes queue depth, job states, retries, de-duplications, training seconds and summary counts by source and tier.

## Run it

```bash
cd projects/rl-env-platform
pip install -e ".[dev]"
PYTHONPATH=src uvicorn rl_env_platform.api:app --port 8080     # http://127.0.0.1:8080
pytest -q
rlenv gate --reference tuned --candidate regressed; echo $?    # 1
docker build -t rl-env-platform . && docker run -p 8080:8080 --memory 256m rl-env-platform
python walk.py http://127.0.0.1:8080 /tmp/shots                # browser walk of the guided path (Playwright)
```

Set `LLM_GATEWAY_URL` to a gateway base URL for model-written explanations. Unset, the page shows the code-written summary and says so.

## Technical details

**Stack.** Python 3.11, FastAPI, SQLite (in memory, rebuilt on start), one static page, no build step. One container, 256 MB, no GPU. `GET /health` for the host check; `$PORT` is honoured.

**Registry.** `runs(id, idem_key, domain, preset, seed, domain_version, trainer_rev, dataset_id, config, result, result_hash, train_seconds)` and `jobs(id, spec, state, attempts, run_id, error, log, timings)`. `domain_version` is the SHA-256 prefix of the environment source file. `idem_key` is the SHA-256 of domain, config, seed, environment version and dataset id.

**Training and evaluation.** Tabular Q-learning, seeded, one episode per slice in rotation. Evaluation is greedy over 30 fixed held-out seeds per slice (`heldout-seeds-1000..1029`) with the environment's true reward, never the reward the trainer was given. A run stores success rate, mean return, mean steps and hazard rate per slice, the learning curve and up to 24 failed episodes with their trajectories.

**Gate.** Per slice, success may not fall by more than 0.05; overall mean return may not fall by more than 0.05. The result lists every check with reference value, candidate value, change and limit.

**Job runner.** One worker thread over a queue. Transient faults retry up to 3 attempts with linear backoff; other exceptions fail the job with the error stored. Request validation rejects unknown domains and presets and episode counts outside 1..6000.

**AI summary.** `POST /api/summarise` builds a facts block from the comparison and asks the shared gateway for two or three sentences at 160 tokens. Every number in the reply must match a number in the comparison (also as a percentage, and ignoring run ids and revision tags), or the reply is discarded and a deterministic summary is returned with the rejected numbers and text kept for inspection. Gateway errors, including the visitor rate limit, fall back the same way and the label says why. The `x_tier` and `x_label` the gateway returns are shown as they came.

| Endpoint | Purpose |
|---|---|
| `GET /api/domains` | domains, slices, presets, evaluation set |
| `GET /api/runs`, `GET /api/runs/{id}` | registry; one run includes curve and failed episodes |
| `POST /api/runs/{id}/reproduce` | retrain from the stored config and compare result hashes |
| `POST /api/jobs`, `GET /api/jobs[/{id}]` | queue and inspect jobs |
| `GET /api/compare?a=&b=` | per-slice and config/version differences |
| `GET /api/gate?reference=&candidate=` | regression gate |
| `POST /api/summarise` | validated AI summary |
| `GET /metrics`, `GET /health` | observability |

**Limits, stated plainly.** Training is tabular and runs in a worker thread inside the web process: the point is the platform around the run (registry, provenance, gate, retries), not the learning algorithm. The registry is in memory, so a restart returns to the four preloaded runs. A production version would put the queue and registry on PostgreSQL and run workers as separate processes.
