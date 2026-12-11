# research-job-scheduling-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

A job scheduling desk for the platform team that research and trading workloads run on. Submit a job in plain words, see how three prioritization and resource-allocation policies handle the same week of work, triage a failing server, and decide what the platform builds next from measured numbers.

**Live:** https://research-job-scheduling-desk.demo.tanglement.ai. The cluster, jobs and logs are synthetic. A variant of [gpu-queue-ops-desk](../gpu-queue-ops-desk) with research and trading teams.

## Why this fits a platform scheduling role

- **Distributed scheduling and workflow systems:** an event simulator compares first-come-first-served, EASY backfill and fair share on one week of jobs, with node failures and checkpoint restarts.
- **Job prioritization and resource allocation:** trading jobs carry a higher priority than research; fair share then orders by GPU-hours each team has consumed, so the heaviest user waits and the screen shows by how much.
- **Abstracting infrastructure away:** a researcher writes one sentence; the desk returns a Slurm script and a Kubernetes Job for the same request, so the same intake can target on-prem Slurm or a cloud cluster.
- **Reliability and operational excellence:** node lifecycle as a state machine, drain-and-approve triage, and a validation step a repaired node cannot skip.
- **Correctness:** the model reads and words; code decides. Numbers not in the request are rejected, and every result is reproducible from a fixed seed.

## Try it in three minutes

1. **Ask for a job.** Press **Submit request**. A model reads the sentence, code checks it, and you get a Kubernetes Job, a Slurm script, the cost, and how long it would wait under each scheduler. Fair share makes the research team, the heaviest user, wait longer. Then try the two example requests that fail: one does not say how many GPUs, one asks for a shape the cluster cannot place.
2. **Queue and cost.** The same week of jobs and server failures under first-come-first-served, backfill, and backfill with fair share: utilisation, waiting time, queue depth and cost per job.
3. **Node triage.** Click **Triage this log** on gpu-07. The server has lost a GPU; the desk proposes draining it and waits for your **Approve**. Then press **Try: return to service now**: it is refused, because a repaired server has to pass validation first. Click gpu-02, whose log contains instructions aimed at the model: nothing is proposed.
4. **Roadmap.** Five candidate projects, each simulated alone and ranked by money recovered per engineer-week. One of them makes things worse on throughput, and the table says so. **Write the leadership update** turns the ranking into two sentences.
5. **Eval.** Per-class scores for the rule path, with the misses listed. Run the same log cases on the live model and compare.

## Why it is built this way

- The model reads and words; code decides. It cannot invent a GPU count: a number that is not in your request throws its answer away. It cannot change a server: it only names a category, and a person approves.
- A rule that recognises hardware evidence outranks the model. The model matters for logs the rules do not recognise; without it those are marked unknown for a person to read, never healthy.
- The lifecycle is a state machine, so the unsafe shortcut (repair straight back to service) does not exist.
- A roadmap should be argued with numbers that can be re-run. Each is averaged over five synthetic weeks so one lucky week cannot rank a project.
- It works with no model: rules and templates answer, and the screen says so.

## Run it

```bash
cd projects/research-job-scheduling-desk
pip install -e ".[dev]"
uvicorn gpuq.api:app --port 8041      # open http://127.0.0.1:8041
pytest -q && python -m gpuq.evals
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible gateway to use a model.

## Technical details

- **Simulator** (`sim.py`): discrete events over 168 hours, 12 nodes of 8 GPUs. Jobs of up to 8 GPUs sit on one node; larger jobs need whole empty nodes. Backfill is EASY-style: the blocked head job gets a reserved start time and a later job may jump only if it ends before it. Packing is best-fit; "spread" is worst-fit. Fair share orders by priority, then GPU-hours the team has consumed. A node failure kills its jobs back to the last checkpoint and takes the node out for the repair time.
- **Assumptions:** $2.50 per GPU-hour, engineer-week estimates, six-hour checkpoints and 18-hour manual repair today. Recovered dollars are extra useful GPU-hours times the rate.
- **Intake** (`intake.py`): the model returns JSON; unparseable replies and unstated numbers fall back to a regex extractor. Limits: 64 GPUs, 72 hours, multi-node jobs in multiples of 8. The Kubernetes and Slurm files are rendered text; nothing is submitted to a real cluster.
- **Nodes** (`nodes.py`): states provisioning, validating, in service, draining, repair, decommissioned. Logs matching instruction patterns are never sent to the model. The pattern list is a tripwire, not a complete defence; the real protection is that the model has no way to act.
- **Leadership update** (`llm.py`): rejected if it states a number not in the facts or names a different first project.
- **Eval** (`evals.py`): gate of 85% on intake, 70% on triage, 100% on the injection cases.
- **Not covered:** real BMC, Redfish or PXE provisioning, a live Kubernetes or Slurm cluster, multiple GPU types, persistent state.
- **Stack.** Python 3.11, FastAPI, one static page. One container, `$PORT`, `GET /health`, 192 MB.
